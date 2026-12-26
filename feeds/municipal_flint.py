"""County directories in the Plains. No private fields are persisted.

Township sections in a county's staff directory are matched by state, county
and town. Prior-year lists are retained only as provisional records. Indexed
documents do not gain a new verification date on download alone.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from hashlib import sha256
from io import BytesIO
import json
import re

from .municipal_countyroll import TITLE,_person
from .municipal_mayor import ROOT,_key,_package,_plain,_read
from .http_client import issue


def _tables(raw):
    # Richland has already decoded its individual township sections.
    text=raw if isinstance(raw,str) else raw.decode('utf8','replace')
    for row in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',text):
        yield re.findall(r'(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>',row)


def _bowman(raw):
    town=''
    for cells in _tables(raw):
        if len(cells)!=2:continue
        title,name=map(_plain,cells)
        h=re.fullmatch(r'([A-Z ]+), 1[23]\d-\d{2,3}(?: & \d+)?',title)
        if h:
            town=h[1]
            continue
        if title.endswith(('DISTRICT','BOARD')):break
        role={'Supervisor':'board','Chairman':'chair','Clerk':'clerk',
              'Treasurer':'treasurer','Clerk/Treasurer':'clerk_treasurer',
              'Clerk/Treas':'clerk_treasurer'}.get(title)
        if town and role and name:yield town,name,role


def _renville(raw):
    for row in _tables(raw):
        if len(row)!=2:continue
        town=_plain(row[0])
        for item in re.split(r'(?i)<br\s*/?>',row[1]):
            x=_plain(item).split(' - ')[0].strip()
            name,_,title=x.partition(',')
            role={'Chrm':'chair','Clerk-Treas':'clerk_treasurer','Clerk':'clerk',
                  'Treasurer':'treasurer','Assessor':'assessor','':'town_officer'}.get(title.strip())
            # The county lists some board colleagues without a specific title.
            if town=='Brandon' and role=='chair':continue  # conflicting chair labels
            if role and name:yield town,name,role


def _richland(raw):
    text=raw.decode('utf8','replace')
    for heading,body in re.findall(r'(?is)<h3\b[^>]*>(.*?)</h3>(.*?)(?=<h3\b|$)',text):
        name=_plain(heading)
        if not name.endswith(' Township'):continue
        for cells in _tables(body):
            if len(cells)<3:continue
            entry=_plain(cells[1])
            if entry and entry!='Officer Name':yield from _entry(name[:-9],entry)


def _entry(town,x):
    # "Isben" is the county's spelling for Ibsen; do not match across counties.
    if town=='Isben':town='Ibsen'
    if '@' in x:return
    if ',' not in x and x.endswith(' Clk/Trs'):x=x.replace(' Clk/Trs',', Clk/Trs')
    name,_,suffix=x.partition(',')
    if suffix.strip()=='Jr':name,suffix=x,''
    role={'Chm':'chair','Clk':'clerk','Trs':'treasurer','Assr':'assessor',
          'Clk/Trs':'clerk_treasurer','':'town_officer'}.get(
              suffix.replace(', Zoning','').replace('/Zoning','').replace('/Permits','').strip())
    if role and name:yield town,name,role


def _live(f,records,url,day,units):
    out=defaultdict(list)
    for town,name,role in records:
        code=units.get(_key(town))
        if not code:continue
        name=_person(name)
        if not name:continue
        current=out[code]
        match=next((p for p in current if _key(p['name'])==_key(name)),None)
        if match:
            if {role,match['role']}=={'clerk','treasurer'}:
                match.update(role='clerk_treasurer',title=TITLE['clerk_treasurer'])
            elif role=='assessor' and match['role']=='clerk_treasurer':
                match['otherOffices']=[dict(role='assessor',title=TITLE['assessor'],url=url,checked=day)]
            elif match['role']!=role:raise ValueError('duplicate officer')
            continue
        if role not in ('board','town_officer') and any(p['role']==role for p in current):
            raise ValueError('repeated office')
        title='Township Supervisor' if role=='board' else TITLE[role]
        current.append(dict(name=name,role=role,title=title,url=url,checked=day,
                            reviewBy=(date.fromisoformat(day)+timedelta(days=60)).isoformat()))
    if len(out)<{'38011':21,'38075':20,'38077':33}[f]:
        raise ValueError('incomplete county table')
    return dict(out)


LIVE={'38011':_bowman,'38075':_renville,'38077':_richland}


def _inspect(f,raw,rows,geo):
    """Check that the published PDF is still present; do not roll forward terms."""
    from pypdf import PdfReader
    pdf=PdfReader(BytesIO(raw))
    pages={int(p['url'].split('#page=')[-1]) for group in rows.values() for p in group}
    blocks={pg:_key(pdf.pages[pg-1].extract_text()) for pg in pages}
    for code,group in rows.items():
        for p in group:
            pg=int(p['url'].split('#page=')[-1])
            block=blocks[pg]
            if _key(p['name']) not in block:raise ValueError('county list changed')
            if _key(geo[code]['stem']) not in block:
                # Mayville spans pages two and three.
                if f!='38097' or pg!=3 or geo[code]['stem']!='Mayville':
                    raise ValueError('directory moved')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_flint.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day and not any('AttributeError' in s for s in old.get('warnings',[])):return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    grouped=defaultdict(dict)
    for c,ps in old['rows'].items():
        f=c if c.startswith('p') else c[1:6]
        for p in ps:
            if f=='38061' and day>'2026-12-31':continue
            if p.get('reviewBy','9999')<day:continue
            item=dict(p)
            if f=='46011' and day>'2026-12-31':
                item['evidence']='directory'
            grouped[f].setdefault(c,[]).append(item)
    def update(f):
        saved=grouped[f]
        source=seed['countySources'][f]
        try:
            if f not in LIVE and f!='p4607580' and not saved:raise ValueError('review overdue')
            raw=reader(source)
            if f=='38061':
                if sha256(raw).hexdigest()!=seed['digests'][f]:
                    raise ValueError('Mountrail directory revised')
                return {c:[dict(p,checked=day) if p.get('currentOffice') else p for p in ps]
                        for c,ps in saved.items()},None
            if f=='p4607580':
                text=_key(_plain(raw.decode('utf8','replace')))
                if 'bonniefostercityclerk' not in text or 'brookings' not in text:
                    raise ValueError('city clerk changed')
                return {f:[dict(seed['rows'][f][0],checked=day,
                                reviewBy=(date.fromisoformat(day)+timedelta(days=60)).isoformat())]},None
            if f in LIVE:
                units={_key(geo[c]['stem']):c for c in seed['rows'] if c[1:6]==f
                       and geo[c]['kind']=='township' and geo[c]['counties']==[f]}
                fresh=_live(f,LIVE[f](raw),source,day,units)
                if not set(saved)<=set(fresh) or sum(map(len,fresh.values()))<.9*sum(map(len,saved.values())):
                    raise ValueError('partial county roster')
                return fresh,None
            _inspect(f,raw,saved,geo)
            return saved,None
        except Exception as exc:
            return saved,f'{f} ({issue(exc)})'
    rows={};warnings=[]
    with ThreadPoolExecutor(4) as pool:
        for result,warning in pool.map(update,sorted(seed['countySources'])):
            rows.update(result)
            if warning:warnings.append(warning)
    doc=dict(_package(rows,day,warnings),sources=seed['sources'],countySources=seed['countySources'],digests=seed['digests'])
    if not rows:doc['expired']=True
    return doc
