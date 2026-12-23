"""Municipal office rosters. Read fixed sources only; never follow links in records."""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
import gzip
from html import unescape
from io import BufferedReader, BytesIO
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit

import yaml
from .http_client import get

ROOT = Path(__file__).resolve().parents[1]
CP = 'https://github.com/CivicPatch/open-data'
CP_ARCHIVE = 'https://codeload.github.com/CivicPatch/open-data/tar.gz/refs/heads/main'
NYC = 'https://data.cityofnewyork.us/City-Government/Council-Members/uvw5-9znb'
NYC_MEMBERS = 'https://data.cityofnewyork.us/resource/uvw5-9znb.json?$limit=1000'
NYC_ASSIGN = 'https://data.cityofnewyork.us/resource/aabe-yfm9.json'
NYC_DISTRICTS = 'https://council.nyc.gov/districts/'
CHI = 'https://www.chicago.gov/city/en/about/wards.html'
LA = 'https://clerk.lacity.gov/articles/current-elected-officials'
SOURCES = [CP, NYC, NYC_ASSIGN, NYC_DISTRICTS, CHI, LA]
SCHEMA = 2
ROLE = {
    'member':'council', 'council-member':'council', 'chair':'chair',
    'president':'chair', 'supervisor':'supervisor', 'city-manager':'manager',
    'mayor':'mayor', 'vice-mayor':'deputy', 'mayor-pro-tempore':'deputy',
    'deputy-mayor':'deputy', 'assistant-mayor':'deputy',
    'vice-president':'council', 'vice-chair':'council',
    'council-president-pro-tem':'council', 'president-pro-tempore':'council',
    'chair-pro-tem':'council', 'deputy-council-president':'council',
}
ORDER = ['mayor','chair','deputy','supervisor','council','manager']
# Geographic IDs with authoritative primary-source council rosters.
PRIMARY = {'p3651000': 'NYC', 'p0644000': 'LA', 'p1714000': 'Chicago'}

def _read(url, limit=3_000_000, cache=None):
    headers={'If-None-Match':cache['etag']} if cache and cache.get('etag') else {}
    with get(url, timeout=(9, 60),stream=True, headers=headers) as response:
        response.raise_for_status()
        if response.status_code==304 and headers:return None
        if cache is not None:cache['etag']=response.headers.get('ETag','')
        raw=bytearray()
        for block in response.iter_content(131072):
            raw.extend(block)
            if len(raw)>limit:
                raise ValueError('Oversized municipality source')
        return bytes(raw)

def _flatten(s):
    return ' '.join(unescape(re.sub('<[^>]*>',' ',s)).split())

def _source(u):
    try:
        p=urlsplit(u)
        return p.scheme in ('http','https') and p.hostname and '.' in p.hostname and not p.username and not re.search(r'[\s<>"\\]',u)
    except (ValueError,TypeError):
        return False

def _record(day,name,role,title,url,district='',asof='',end=''):
    name=' '.join(str(name).split())
    name=re.sub(r'^(?:Mayor|Mr\.|Ms\.)\s+|\s+\([DRI]\)$','',name,flags=re.I)
    if (not 3<=len(name)<=120 or len(name.split())<2 or
            re.search(r'[\d<>@]|https?://|\b(vacant|vacancy|unfilled|open seat|nominee|unknown|deceased|appointed by)\b',name,re.I)):
        raise ValueError('Invalid member name')
    entry=dict(name=name,role=role,title=title,url=url,checked=day)
    if district:entry['district']=str(district)
    if asof:entry['asOf']=asof
    if end:entry['termEnd']=end
    return entry

def _current(p,day):
    asof=p['asOf']
    end=p.get('termEnd')
    # Partial term dates remain at their original precision.
    if end and end<day[:len(end)]:return False
    return bool(end) or (date.fromisoformat(day)-date.fromisoformat(asof)).days<=365

def _snapshot(raw):
    """Read only bounded roster/identity files in memory; ignore all other members."""
    docs={}
    size=0
    with gzip.open(BytesIO(raw)) as zipstream:
        with tarfile.open(fileobj=BufferedReader(zipstream,262144),mode='r:') as arc:
            for f in arc:
                if f.offset+f.size>650_000_000:
                    raise ValueError('CivicPatch expanded archive limit')
                if not f.isfile() or f.size<15:continue
                path=f.name.partition('/')[2]
                if not re.fullmatch(r'data/[a-z]{2}/local/[^/]+\.yml|data_source/[a-z]{2}/local/jurisdictions\.yml',path):
                    continue
                size+=f.size
                if size>110_000_000 or f.size>8_000_000:
                    raise ValueError('Unexpected CivicPatch roster size')
                docs[path]=yaml.load(arc.extractfile(f).read(),Loader=getattr(yaml,'CSafeLoader',yaml.SafeLoader))
    return docs

def _civic_rows(docs,day,geo):
    """Join by Census identifier AND state/name. Avoid accidental county imports."""
    ids={}
    for path,doc in docs.items():
        if not path.startswith('data_source/'):continue
        st=path.split('/')[1].upper()
        for entry in doc.get('jurisdictions',[]) if isinstance(doc,dict) else doc:
            geoid=entry.get('geoid') or ''
            key=('p' if len(geoid)==7 else 's')+geoid
            city=geo.get(key)
            if not city or city['state']!=st or city.get('subordinate') or entry.get('status')=='inactive':continue
            local=re.sub(r' \([^)]*\)$','',entry['name'])
            if local.casefold()!=city['name'].casefold():continue
            ids[entry['id']]=key
    assignments=defaultdict(dict)
    for path,doc in docs.items():
        if not path.startswith('data/'):continue
        for person in doc:
            urls=[u for u in person.get('source_urls',[]) if _source(u)]
            if not urls:continue
            asof=str(person['updated_at'])[:10]
            if date.fromisoformat(asof)>date.fromisoformat(day):continue
            for r in person.get('roles') or []:
                code=ids.get(r.get('jurisdiction_ocdid'))
                role=ROLE.get(r.get('role_id'))
                if not role or not code or code in PRIMARY:continue
                title=' '.join(r['name'].split())
                if re.search(r'[- ]elect\b|^former\b',title,re.I):continue
                if title=='Village President':role='mayor'
                start=str(r.get('start_date') or '')
                end=str(r.get('end_date') or '')
                if start and start>day[:len(start)]:continue
                if end and not re.fullmatch(r'\d{4}(?:-\d\d(?:-\d\d)?)?',end):continue
                division=r.get('division_ocdid') or ''
                d=re.search(r'/(?:council_district|ward|precinct):([^/]+)$',division)
                district=d.group(1).replace('_',' ').upper() if d else ''
                link=next((u for u in urls if urlsplit(u).hostname.endswith(('.gov','.us'))),urls[0])
                try:entry=_record(day,person['name'],role,title,link,district,asof,end)
                except ValueError:continue
                if not _current(entry,day):continue
                token=entry['name'].casefold()
                previous=assignments[code].get(token)
                if not previous or ORDER.index(role)<ORDER.index(previous['role']):
                    assignments[code][token]=entry
    rows={}
    for key,persons in assignments.items():
        choices=list(persons.values())
        mayors=[p for p in choices if p['role']=='mayor']
        if len(mayors)>1:
            choices=[p for p in choices if p['role']!='mayor']
        if choices:rows[key]=choices
    if len(rows)<3500 or sum(map(len,rows.values()))<16000:
        raise ValueError('CivicPatch incomplete or stale snapshot')
    return rows

def _civic(previous,day):
    # Fetch a single immutable snapshot from codeload. Its git archive PAX
    # comment identifies the exact revision without relying on API rate limits.
    cached=previous.get('schema')==SCHEMA and previous.get('checked','')[:7]==day[:7]
    cache={'etag':previous.get('etag','')} if cached else {}
    raw=_read(CP_ARCHIVE,65_000_000,cache)
    if raw is None:
        rows={}
        for k,group in previous['rows'].items():
            if k in PRIMARY:continue
            current=[dict(p,checked=day) for p in group if _current(p,day)]
            if current:rows[k]=current
        return previous['commit'],rows,cache['etag']
    with tarfile.open(fileobj=BytesIO(raw),mode='r:gz') as archive:
        head=archive.pax_headers.get('comment','')
    if not re.fullmatch('[0-9a-f]{40}',head):
        raise ValueError('Invalid CivicPatch revision')
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    return head,_civic_rows(_snapshot(raw),day,geo),cache['etag']

def _nyc(day):
    # Historic terms are filtered with dates. The separate primary body roster
    # confirms in-term replacements before their district appears in the term file.
    people=json.loads(_read(NYC_MEMBERS))
    term=NYC_ASSIGN+"?$where=committee_id='1'%20and%20end_date%3E%3D'"+day+"T00:00:00.000'"
    members=json.loads(_read(term))
    serving={r['member_id']:r for r in members if r.get('appointment_type') in ('PRIMARY COUNCIL MEMBERS','PRIMARY SPEAKER')
             and r['start_date'][:10]<=day<=r['end_date'][:10]}
    rows={}
    for p in people:
        if p['term_start'][:10]<=day<=p['term_end'][:10] and p['council_member_id'] in serving:
            district=int(p['district'])
            if district in rows:raise ValueError('Duplicate NYC council seat')
            speaker=serving[p['council_member_id']]['appointment_type']=='PRIMARY SPEAKER'
            rows[district]=_record(day,p['name'],'chair' if speaker else 'council',
                'Council Speaker' if speaker else 'City Council Member',NYC,str(district),end=p['term_end'][:10])
    # Official NYC Council directory and 2026-05-13 appointment, district 3.
    if 3 not in rows and serving.get('7874',{}).get('full_name')=='Carl Wilson':
        rows[3]=_record(day,'Carl Wilson','council','City Council Member',NYC_DISTRICTS,'3',end=serving['7874']['end_date'][:10])
    if not 46<=len(rows)<=51 or not set(rows)<=set(range(1,52)) or len(rows)!=len(serving):
        raise ValueError('NYC council seats require review')
    return [rows[i] for i in sorted(rows)]

def _chicago(day):
    text=_flatten(_read(CHI).decode('utf-8'))
    names=re.findall(r'Ward (\d{1,2}) Served by Alderperson (.+?)(?= Ward \d+ Served by Alderperson | Additional Information)',text)
    if [int(i) for i,_ in names]!=list(range(1,51)):raise ValueError('Chicago ward directory changed')
    return [_record(day,n,'council','Alderperson',CHI,d) for d,n in names if n.lower()!='vacant']

def _la(day):
    raw=_read(LA).decode('utf-8')
    rows=[]; seats=set()
    for table in re.findall(r'<table\b.*?</table>',raw,re.S|re.I):
        if not re.search(r'elected (?:citywide officials|councilmembers)',table.partition('>')[0],re.I):
            continue
        for tr in re.findall(r'<tr\b.*?</tr>',table,re.S|re.I):
            cells=[_flatten(td) for td in re.findall(r'<td\b.*?>(.*?)</td>',tr,re.S|re.I)]
            if len(cells)!=6:continue
            seat,name=cells[:2]
            if seat!='Mayor' and not seat.isdigit():continue
            if seat in seats:raise ValueError('Duplicate LA council seat')
            seats.add(seat)
            if name.lower()=='vacant':continue
            end=datetime.strptime(cells[-1].strip(),'%m-%d-%y').date().isoformat()
            if end<day:continue
            mayor=seat=='Mayor'
            rows.append(_record(day,name,'mayor' if mayor else 'council','Mayor' if mayor else 'City Council Member',
                                LA,'' if mayor else seat,end=end))
    if seats!={'Mayor',*map(str,range(1,16))} or len(rows)<12:
        raise ValueError('Los Angeles directory changed')
    return rows

def _assemble(previous,day):
    with ThreadPoolExecutor(max_workers=4) as ex:
        civic=ex.submit(_civic,previous,day)
        cities={k:ex.submit(f,day) for k,f in [('p3651000',_nyc),('p1714000',_chicago),('p0644000',_la)]}
        warnings=[]
        try:commit,rows,etag=civic.result()
        except Exception as exc:
            if not previous.get('rows'):raise
            commit,etag=previous.get('commit',''),previous.get('etag','')
            rows={k:v for k,v in previous['rows'].items() if k not in PRIMARY}
            warnings.append(f"CivicPatch 读取失败，保留原记录 · {type(exc).__name__}")
        for k,pending in cities.items():
            try:rows[k]=pending.result()
            except Exception as exc:
                if not previous.get('rows',{}).get(k):raise
                rows[k]=previous['rows'][k]
                warnings.append(f"{PRIMARY[k]} 读取失败，保留原记录 · {type(exc).__name__}")
    return dict(rows=dict(sorted(rows.items())),sources=SOURCES,checked=day,commit=commit,
                schema=SCHEMA,etag=etag,warnings=warnings)

def refresh(previous,day):
    """Called by the daily collector. Do not mutate the published snapshot."""
    return _assemble(previous or {},date.fromisoformat(day).isoformat())
