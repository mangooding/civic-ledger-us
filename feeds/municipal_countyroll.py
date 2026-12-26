"""County rosters in Kansas and the Dakotas.

HTML lists can refresh from their original jurisdiction-specific table. Old
registers remain directory leads, including if their bytes are unchanged.
A changed PDF or Word edition has to be reviewed before it replaces the
transcribed one. No phone, address, email or affiliation is imported.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import re

from .municipal_mayor import ROOT, _key, _name, _package, _plain, _read
from .http_client import issue

TITLE={'board':'Township Trustee','chair':'Township Board Chair',
       'vicechair':'Township Board Vice Chair','treasurer':'Township Treasurer',
       'clerk':'Township Clerk','clerk_treasurer':'Township Clerk/Treasurer',
       'assessor':'Township Assessor','town_officer':'Township Officer'}


def _person(s):
    name=_name(s)
    if not name or not re.fullmatch(r"[A-Za-z][A-Za-z.' ,’\-]{2,65}",name):return None
    if not 2<=len(name.split())<=5:return None
    if re.search(r'\b(?:county|vacant|unknown|open|office|vacancy|clerk|address|supervisors?|chair|township|treasurer|town|tax|phone|email|trustee|street|road|hwy|avenue)\b',name,re.I):return None
    return name


def _marshall(raw):
    html=raw.decode('utf-8','replace')
    seen=False
    for block in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',html):
        cells=[_plain(c)for c in re.findall(r'(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>',block)]
        if [_key(x)for x in cells[-3:]]==['trustee','treasurer','clerk']:
            seen=True
            continue
        if not seen or len(cells)!=4:continue
        for n,r in zip(cells[1:],('board','treasurer','clerk')):
            yield cells[0],n,r


def _smith(raw):
    town='';pending=''
    for part in re.split(r'(?i)<br\b[^>]*>|</(?:p|li|tr|h[1-6]|div)>',raw.decode('utf-8','replace')):
        line=_plain(part).strip(' ~')
        if not line:continue
        line=line.replace('Blaine Towship','Blaine Township')
        if pending:
            if _person(line):yield town,line,pending
            pending=''
        title=re.fullmatch(r'([A-Za-z .-]{2,42}) Township',line,re.I)
        if title:
            town=title[1]
            continue
        person=re.fullmatch(r'(Trustee|Clerk|Treasurer)\s*[-–:]\s*(.*)',line,re.I)
        if town and person:
            role=person[1].lower()
            if role=='trustee':role='board'
            if person[2]:yield town,person[2],role
            else:pending=role


def _live(county,blob,source,geo,day):
    parse={'20117':_marshall,'20183':_smith}[county]
    unit={_key(g['stem']):c for c,g in geo.items()
          if g['kind']=='township' and g['counties']==[county]}
    rows=defaultdict(list)
    for town,person,role in parse(blob):
        code=unit.get(_key(town))
        name=_person(person)
        if not code or not name:continue
        if any(p['role']==role for p in rows[code]):raise ValueError('duplicate post')
        rows[code].append(dict(name=name,role=role,title=TITLE[role],url=source,
                               checked=day,reviewBy=(date.fromisoformat(day)+timedelta(days=90)).isoformat()))
    if len(rows)<23 or sum(map(len,rows.values()))<65:raise ValueError('partial register')
    return dict(rows)


def _current(county,blob,source,geo,day):
    """Parse the reference name and office in their township's section."""
    units={_key(g['stem']):code for code,g in geo.items()
           if g['kind']=='township' and g['counties']==[county]}
    rows=defaultdict(list)
    def add(town,name,role,pg=None,end=None):
        code=units.get(_key(town))
        person=_person(name)
        if not person or not code:return
        if end and not int(day[:4])<=end<=int(day[:4])+5:return
        same=next((p for p in rows[code]if _key(person)==_key(p['name'])),None)
        if same and {same['role'],role}=={'clerk','treasurer'}:
            same.update(role='clerk_treasurer',title=TITLE['clerk_treasurer'])
            return
        if same or any(p['role']==role and role!='board' for p in rows[code]):
            raise ValueError('duplicate office or holder')
        title='Township Supervisor' if role=='board' and county=='46039' else TITLE[role]
        record=dict(name=person,role=role,title=title,url=source+(f'#page={pg}' if pg else ''),checked=day)
        if end:
            record.update(endYear=end,reviewBy=f'{end}-12-31')
        else:
            record['reviewBy']=(date.fromisoformat(day)+timedelta(days=90)).isoformat()
        rows[code].append(record)
    if county=='20073':
        body=blob.decode('utf8','replace')
        parts=[_plain(s) for s in re.split(r'(?i)<br\b[^>]*>|</(?:h\d|p|li|tr|td|div)>',body) if _plain(s)]
        town=''
        for i,x in enumerate(parts[:-1]):
            if re.search(r' Township$',x,re.I):
                town=x[:-9] if _key(parts[i+1])=='townshipofficers' else ''
            elif town and x in ('Trustee:','Treasurer:','Clerk:'):
                add(town,parts[i+1],'board' if x=='Trustee:' else x[:-1].lower())
    else:
        from pypdf import PdfReader
        pdf=PdfReader(BytesIO(blob))
        pages=[p.extract_text(extraction_mode='layout') for p in pdf.pages]
        if county=='20001':
            if 'ALLEN COUNTY TOWNSHIP OFFICERS' not in pages[0]:raise ValueError('Allen format')
            for pg,page in enumerate(pages,1):
                lines=[s.strip()for s in page.splitlines()if s.strip()]
                for i,x in enumerate(lines[:-2]):
                    heading=re.fullmatch(r'([A-Z ]+) TOWNSHIP FOR (20\d\d) to (20\d\d)',x)
                    if not heading or int(heading[2])>int(day[:4]):continue
                    if int(heading[3])-int(heading[2])!=3:raise ValueError('Allen term')
                    post=lines[i+1]
                    if post not in ('CLERK:','TRUSTEE:','TREASURER:'):continue
                    add(heading[1],lines[i+2],'board' if post=='TRUSTEE:'else post[:-1].lower(),pg,int(heading[3]))
        elif county=='46039':
            if _key(pages[0].splitlines()[0])!=day[:4]+'townshipofficers':
                raise ValueError('Deuel edition')
            # Hidewood spans two pages in the 2026 register.
            town=''
            for pg,page in enumerate(pages,1):
                for raw in page.splitlines():
                    cells=re.split(r'\s{2,}',raw.strip())
                    if len(cells)==1 and cells[0]:
                        town=cells[0] if _key(cells[0])in units else ''
                        continue
                    if len(cells)<2 or not town:continue
                    role={'CHAIRMAN':'chair','SUPERVISOR':'board','CLERK':'clerk',
                          'TREASURER':'treasurer'}.get(cells[0])
                    if role:add(town,cells[1].title(),role,pg,int(day[:4]))
    if len(rows)<{'46039':16,'20073':14,'20001':9}[county]:
        raise ValueError('missing township')
    if any(sum(q['role']=='board'for q in group)>(2 if county=='46039' else 1)
           for group in rows.values()):raise ValueError('extra supervisors')
    return dict(rows)

def _wells(blob, rows, geo):
    """Verify one whole roster line. Entries at page boundaries previously
    inherited a neighboring page number. Keep the original year and status."""
    from pypdf import PdfReader
    roles={'board':'Supervisor','clerk':'Clerk','treasurer':'Treasurer',
           'clerk_treasurer':'Clerk/Treas','chair':'Chairman','assessor':'Assessor'}
    lines=[]
    for n,page in enumerate(PdfReader(BytesIO(blob)).pages,1):
        for line in page.extract_text(extraction_mode='layout').splitlines():
            m=re.match(r'^\s*([A-Za-z .-]+?)\s+\d{3}-\d{2}\s+(.*)$',line)
            if m:
                # Header fields are Position, First Name and Last Name.
                fields=re.split(r'\s{2,}',m[2].strip())
                lines.append((_key(m[1]),_key(''.join(fields[:3])),n))
    output=defaultdict(list)
    for code,items in rows.items():
        town=_key(geo[code]['stem'])
        for p in items:
            expected=_key(roles[p['role']]+p['name'])
            hits=[n for location,office,n in lines if location==town and office==expected]
            if len(hits)!=1:
                raise ValueError('Wells township, office or name changed')
            url=p['url'].partition('#')[0]+'#page='+str(hits[0])
            output[code].append(dict(p,url=url))
    return dict(output)


def _shawnee(blob, rows, geo):
    # Use the exact h4, not the last mention in fire district navigation.
    text=blob.decode('utf8','replace')
    sections=defaultdict(list)
    for label,part in re.findall(r'(?is)<h4\b[^>]*>(.*?)</h4>(.*?)(?=<h[1-4]\b|$)',text):
        title=_key(_plain(label))
        if not title.endswith('township'):
            continue
        for heading,content in re.findall(r'(?is)<h5\b[^>]*>(.*?)</h5>(.*?)(?=<h5\b|$)',part):
            if _key(_plain(heading))=='townshipofficials':
                sections[title].append(_key(_plain(content)))
    for code,group in rows.items():
        key=_key(geo[code]['stem'])+'township'
        candidates=sections.get(key,[])
        if len(candidates)!=1:
            raise ValueError('missing or repeated township heading')
        for person in group:
            wanted=_key(person['title']).removeprefix('township')+_key(person['name'])
            if candidates[0].count(wanted)!=1:
                raise ValueError('Shawnee office changed')


def _confirm(county,blob,rows,geo):
    if county=='20177':
        return _shawnee(blob,rows,geo)
    if county!='20151':
        from pypdf import PdfReader
        pages=[_key(p.extract_text())for p in PdfReader(BytesIO(blob)).pages]
        # Even full page matches only check for changes. They never certify
        # the old office or extend the date on an indexed historical list.
        for code,group in rows.items():
            for p in group:
                page=p['url'].partition('#page=')[2]
                scope=pages[int(page)-1] if page else ''.join(pages)
                if _key(p['name'])not in scope or _key(geo[code]['stem'])not in scope:
                    raise ValueError('PDF roster changed')
        return
    # Confirm the actual office in each township. Never extend a transcribed
    # date from a bare name match, navigation link or adjacent district.
    body=_key(_plain(blob.decode('utf-8','replace')))
    for code,group in rows.items():
        town=_key(geo[code]['stem'])
        anchor=town+'boardoftrustees'
        if anchor not in body:raise ValueError('missing township')
        block=body.rsplit(anchor,1)[1][:980]
        block=block.split('boardoftrustees')[0]
        for person in group:
            title=_key(person['title']).removeprefix('township')
            name=_key(person['name'])
            if name+title not in block:
                raise ValueError('office needs review')


def _mountrail(reader, geo, saved, day):
    """Accept the successor only for an exact, reviewed county PDF edition."""
    seed=json.loads((ROOT/'data/municipal_flint.json').read_bytes())
    source=seed['countySources']['38061']
    if day>'2026-12-31':raise ValueError('Mountrail edition expired')
    if sha256(reader(source)).hexdigest()!=seed['digests']['38061']:
        raise ValueError('Mountrail edition changed')
    # Six prior names remain under review in the original feed. They have
    # a different citation and are not evidence from the successor PDF.
    group={c:[p for p in seed['rows'].get(c,[]) if not p.get('evidence')] for c in saved}
    for c,people in group.items():
        if (not people or geo[c]['counties']!=['38061'] or
                any(p['url'].partition('#')[0]!=source or p.get('reviewBy',day)<day for p in people)):
            raise ValueError('Incomplete Mountrail replacement')
    return group


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_countyroll.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day and not any(w.startswith(('38061 ','38103 ','20177 ')) for w in old.get('warnings',[])):return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    groups=defaultdict(dict)
    for code,group in old['rows'].items():
        if not group:continue
        groups[code[1:6]][code]=group
    sources={code[1:6]:group[0]['url'].partition('#')[0]for code,group in seed['rows'].items()}
    def check(county):
        source=sources[county]
        saved={code:[p for p in row if p.get('reviewBy','9999')>=day]
               for code,row in groups[county].items()}
        saved={code:g for code,g in saved.items()if g}
        try:
            if county=='38061':
                return _mountrail(reader,geo,saved,day),None
            blob=reader(source)
            if county in ('20117','20183','20001','20073','46039'):
                parse=_live if county in ('20117','20183') else _current
                fresh=parse(county,blob,source,geo,day)
                if sum(map(len,fresh.values()))<.9*sum(map(len,saved.values())):
                    raise ValueError('partial register')
                return fresh,None
            if not saved:raise ValueError('review deadline')
            if county=='38103':
                return _wells(blob,saved,geo),None
            if county in seed['digests']:
                if sha256(blob).hexdigest()!=seed['digests'][county]:raise ValueError('edition changed')
            else:_confirm(county,blob,saved,geo)
            return saved,None
        except Exception as exc:
            return saved,f'{county} ({issue(exc)})'
    rows={};warnings=[]
    with ThreadPoolExecutor(4) as pool:
        for result,error in pool.map(check,sorted(sources)):
            rows.update(result)
            if error:warnings.append(error)
    # Advertise the actual citations of the active edition, including any
    # still-retained records if the replacement could not be revalidated.
    urls=sorted({p['url'].partition('#')[0] for group in rows.values() for p in group})
    out=dict(_package(rows,day,warnings,seed['digests']),sources=urls or seed['sources'])
    if not rows:out['expired']=True
    return out
