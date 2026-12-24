"""County township boards in Iowa and Minnesota.

The initial edition records only township, office, dates and the name published
by the county. An election-only roster gets individual corroboration, never a
board replacement. Changed or inaccessible editions retain their review dates.
"""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import urlsplit
from time import sleep
import json
import re

from .municipal_mayor import ROOT, _key, _plain, _name, _package, _read
from .municipal_prairie import _town, _iowa
from .http_client import issue

DAY_LIMIT=90
SITES={'19045':'Clinton','19077':'Guthrie'}
ROLES={'Clerk':'clerk','Trustee':'board','Supervisor':'board','Treasurer':'treasurer',
       'Chairman':'chair','Chairwoman':'chair','Vice Chair':'vicechair','Chairperson':'chair'}


def _table(body):
    for tr in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',body):
        yield [_plain(t) for t in re.findall(r'(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>',tr)]


def _iowa_cards(fips,html,label):
    if fips in SITES:
        for town,name,office,year in _iowa(html,SITES[fips]):
            if year:yield town.split(' - ')[0],name,office,year+'-12-31'
    elif fips=='19039':
        for town,block in re.findall(r'(?is)<h3\b[^>]*>(.*?)</h3>(.*?)(?=<h3\b|$)',html):
            town=_plain(town)
            if not town.endswith(' Township'):continue
            for row in _table(block):
                if len(row)>=3 and re.fullmatch(r'20\d{2}',row[0]):
                    yield town,row[2],row[1],row[0]+'-12-31'
    elif fips in ('19053','19113'):
        if _key(label)+'township' not in _key(_plain(html)):raise ValueError('wrong township')
        for row in _table(html):
            if len(row)!=3:continue
            if fips=='19053':
                if re.fullmatch(r'20\d{2}',row[2]):
                    yield label,row[1],row[0],row[2]+'-12-31'
            elif re.fullmatch(r'\d\d/\d\d/\d\d',row[2]):
                month,d,y=row[2].split('/')
                yield label,row[0],row[1],date(2000+int(y),int(month),int(d)).isoformat()


def _otter(html,label):
    if _key(label)+'township' not in _key(_plain(html)):raise ValueError('wrong township')
    section=re.split(r'(?i)Township Officials',html,1)[1]
    section=re.split(r'(?i)Monthly Meeting',section,1)[0]
    for row in _table(section):
        if len(row)==2:yield label,row[1],row[0].replace(' & Supervisor',''),None
    for item in re.findall(r'(?is)<li\b[^>]*>(.*?)</li>',section):
        match=re.fullmatch(r'(.+?)\s*\((Supervisor|Chairman|Clerk|Treasurer)\)',_plain(item))
        if match:yield label,match[1],match[2],None


def _pdf_match(raw,prior,geo):
    from pypdf import PdfReader
    text=' '.join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
    body=_key(text)
    for code,group in prior.items():
        town=_key(geo[code]['stem'])
        if code.startswith('s27131'):
            if 'chairmansupervisorsupervisorsupervisor' not in body:raise ValueError('Rice columns')
            part=body.partition(town)[2][:160]
            if not all(_key(p['name']) in part for p in group):raise ValueError('Rice edition')
        else:
            if town+'township' not in body or any(_key(p['name']) not in body for p in group):
                raise ValueError('Linn edition')


def _update(url,prior,geo,day,reader):
    raw=reader(url)
    if raw.startswith(b'%PDF'):
        if not any(prior.values()):raise ValueError('review period ended')
        _pdf_match(raw,prior,geo)
        return prior
    html=raw.decode('utf-8','replace')
    fips=next(iter(prior))[1:6]
    idx={_town(geo[c]['stem']):c for c in prior}
    label=geo[next(iter(prior))]['stem']
    cards=_otter(html,label) if fips=='27111' else _iowa_cards(fips,html,label)
    out=defaultdict(list)
    for town,name,office,end in cards:
        code=idx.get(_town(town))
        if not code or office not in ROLES:continue
        if fips[:2]=='19' and office not in ('Clerk','Trustee'):continue
        if end and not day<=end<=f'{int(day[:4])+5}-12-31':continue
        if fips=='19039' and end and int(end[:4])>int(day[:4])+3:
            # The county may already display officials for the January turnover.
            # Retain only a matching person still serving the previous term.
            active=[p for p in prior[code] if _key(p['name'])==_key(name) and
                    p['role']==ROLES[office] and p.get('end','')>=day]
            if len(active)!=1:continue
            end=active[0]['end']
        if re.search(r'(?i)\b(vacant|vacancy|open|none|pending|position|seat|contact|unknown|address|email|phone|township|term|trustee|clerk)\b',name):continue
        name=_name(name)
        if not name or not re.fullmatch(r"[A-Za-z][A-Za-z .,’'-]{1,64}",name) or len(name.split())<2:continue
        role=ROLES[office]
        if fips=='27111' and any(p.get('corroborationOnly') for p in prior[code]):
            # Confirm only what was previously paired to the same township
            # and office. Do not append unrelated or potentially stale names.
            matches=[p for p in prior[code] if _key(p['name'])==_key(name)
                     and p['role']==('board' if role in ('vicechair','chair') else role)]
            if len(matches)!=1:continue
            person=dict(matches[0])
        else:
            person=dict(name=name,role=role,title='Township '+office,url=url)
        horizon=(date.fromisoformat(day)+timedelta(days=DAY_LIMIT)).isoformat()
        person.update(checked=day,reviewBy=min(end or horizon,horizon))
        if end:person['end']=end
        if person not in out[code]:out[code].append(person)
    for code,group in prior.items():
        counts=Counter(p['role']for p in out[code])
        if not out[code] or len(out[code])<len(group) or counts['board']>5 or any(n>1 for r,n in counts.items()if r!='board'):
            raise ValueError('ambiguous or incomplete offices')
    return dict(out)


def refresh(previous,day,reader=_read):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_cedar.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day:return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    by_host=defaultdict(list)
    by_url=defaultdict(dict)
    for code,group in seed['rows'].items():
        url=group[0]['url']
        retained=[p for p in old.get('rows',{}).get(code,[]) if p['reviewBy']>=day and p.get('end',day)>=day]
        by_url[url][code]=retained
    for url in by_url:by_host[urlsplit(url).hostname].append(url)
    def site(host):
        urls=sorted(by_host[host])
        offset=(today.toordinal()*11)%len(urls)
        # Cycle through larger sites with at most 12 pages per host and day.
        # A denied request stops that host for this run.
        selected=(urls[offset:]+urls[:offset])[:12]
        merged={c:v for u in urls for c,v in by_url[u].items() if v}
        errors=[]
        for url in selected:
            try:
                if reader is _read:sleep(.35)
                prior=by_url[url]
                # After the cutoff the county HTML tables can supply a new
                # dated roster. An expired corroboration-only township must
                # never turn into a complete board through the same path.
                if not any(prior.values()) and any(
                    p.get('corroborationOnly') for c in prior for p in seed['rows'][c]
                ):raise ValueError('new individual review required')
                fresh=_update(url,prior,geo,day,reader)
                merged.update(fresh)
            except Exception as err:
                errors.append(issue(err))
                if errors[-1] in ('HTTP 403','HTTP 429','SSLError','ConnectionError','ReadTimeout'):break
        return merged, [f'{host} ({errors[0]})'] if errors else []
    rows={};warnings=[]
    with ThreadPoolExecutor(4)as pool:
        for group,issues in pool.map(site,by_host):
            rows.update(group);warnings.extend(issues)
    result=dict(_package(rows,day,warnings),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
