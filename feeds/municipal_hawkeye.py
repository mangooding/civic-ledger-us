"""Iowa township directories with a separate end date for each seat.

Use only named current officials, county-constrained township names and
explicit titles. Never roll an expired term forward from an old publication.
"""
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from hashlib import sha256
from io import BytesIO
import re
import requests

from .municipal_mayor import _key,_name,_plain,_package,_read
from .municipal_prairie import _index,_iowa,_town

SITES={
    '19007':'https://appanoosecounty.iowa.gov/wp-content/uploads/2025/01/Township-Officers-Kelly-Howard.pdf',
    '19011':'https://elections.bentoncountyia.gov/elected_officials/township/',
    '19049':'https://www.dallascountyiowa.gov/516/Elected-Officials',
    '19067':'https://www.floydco.iowa.gov/388/Townships',
    '19175':'https://unioncountyiowa.gov/wp-content/uploads/2026/03/Clerk-trustees-3-2026.pdf',
}

# Independently linked county apex host. No retry on denied access.
DALLAS_APEX='https://dallascountyiowa.gov/516/Elected-Officials'

def _source(fips,reader):
    url=SITES[fips]
    try:
        return reader(url),url
    except requests.HTTPError as err:
        if fips!='19049' or err.response is None or err.response.status_code!=404:
            raise
        raw=reader(DALLAS_APEX)
        if b'dallas county' not in raw.lower():raise ValueError('wrong county')
        return raw,DALLAS_APEX

def _union(raw):
    from pypdf import PdfReader
    text=PdfReader(BytesIO(raw)).pages[0].extract_text(extraction_mode='layout')
    if 'TOWNSHIP CLERKS & TRUSTEES' not in text:raise ValueError('unknown layout')
    town=title=None
    for line in text.splitlines():
        if 'Will be on next General Election' in line:break
        heading=re.match(r'^([A-Z ]+) TWP\b',line)
        if heading:
            town=heading[1].strip()
            title=None
            continue
        if line.startswith(('Clerk','Trustee')):title=line.split()[0]
        if town and title and not re.search(r'\d',line[:10]):
            name=re.split(r' {2,}|\d|@',line[10:].strip())[0].strip()
            if len(name.split())>=2:yield town,name,title,None

def _appanoose(raw):
    from pypdf import PdfReader
    for page in PdfReader(BytesIO(raw)).pages:
        text=page.extract_text(extraction_mode='layout')
        if 'Prepared by Appanoose County Auditor' not in text:raise ValueError('edition')
        town=None
        for line in text.splitlines():
            if 'Sundown Lake' in line:break
            if line[20:30].strip() not in ('Trustee','Clerk'):continue
            if line[:19].strip():town=line[:19].strip()
            name=line[40:65].strip()
            # Two "Morris" entries with overlapping terms and ambiguous
            # given names in the printed list. Wait for a corrected edition.
            if town=='BELLAIR' and name in ('Bob Morris','Bobby Morris'):continue
            year=line[31:39].strip()
            if not town or not re.fullmatch(r'20\d\d',year):continue
            # The issue states only the January turnover year, not a day.
            yield town,name,line[20:30].strip(),str(int(year)-1)+'-12-31'

def _dallas(text):
    body=text.split('Township Clerks and Trustees',1)[1]
    town=None
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.I|re.S):
        cells=[_plain(x) for x in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',row,re.I|re.S)]
        cells=[c for c in cells if c]
        if not cells:continue
        if len(cells)==1:
            town=cells[0]
            continue
        if len(cells)>=3 and cells[2] in ('Trustee','Clerk'):
            town=cells.pop(0)
        if not town or cells[1] not in ('Trustee','Clerk'):continue
        end=re.fullmatch(r'12[-/]31[-/](20\d\d)',cells[-1])
        if end:yield town,cells[0],cells[1],end[1]+'-12-31'

def _floyd(text):
    if 'Floyd County' not in text:raise ValueError('county mismatch')
    lines=[_plain(t) for t in re.split(r'<(?:br|/?h\d|/?p|/?div)\b[^>]*>',text,flags=re.I)]
    town=None
    for line in lines:
        if not line:continue
        if re.fullmatch(r'[A-Z][A-Za-z .]+ Township|Pleasant Grove',line):
            town=line.removesuffix(' Township')
        elif town and line.startswith('Trustees:'):
            names=re.split(r', and | and |, ',line.split(':',1)[1].strip())
            if len(names)==3:
                for name in names:yield town,name,'Trustee',None
        elif town and line.startswith('Clerk:'):
            yield town,line.split(':',1)[1].strip(),'Clerk',None
            town=None

def _cards(fips,raw):
    if fips=='19007':yield from _appanoose(raw);return
    if fips=='19175':yield from _union(raw);return
    text=raw.decode('utf8','replace')
    if fips=='19011':
        for town,name,role,year in _iowa(text,'Benton'):
            if year:yield town,name,role,year+'-12-31'
    if fips=='19049':yield from _dallas(text)
    if fips=='19067':yield from _floyd(text)

def _rows(fips,cards,index,day):
    rows=defaultdict(dict)
    renewal=(date.fromisoformat(day)+timedelta(days=90)).isoformat()
    for town,raw,title,deadline in cards:
        ids=index.get((fips,_town(town)),())
        if len(ids)!=1 or title not in ('Trustee','Clerk'):continue
        if deadline:
            if not day<=deadline<=str(int(day[:4])+5)+'-12-31':continue
            date.fromisoformat(deadline)
        name=_name(raw)
        if (not name or not re.fullmatch(r"[A-Za-z][A-Za-z .,'’-]{2,58}",name)
             or not ' ' in name
             or re.search(r'\b(vacant|vacancy|vacancies|unknown|pending|trustee|clerk|appointed|unfilled|position|office|TBD)\b',name,re.I)):
            continue
        pid=next(iter(ids))
        p=dict(name=name,role='board' if title=='Trustee' else 'clerk',title='Township '+title,
               url=SITES[fips],checked=day,reviewBy=min(renewal,deadline or renewal))
        if fips in ('19067','19175'):
            # The two undated rosters need a new edition at turnover.
            if day>'2026-12-31':continue
            p['reviewBy']=min(p['reviewBy'],'2026-12-31')
        if deadline and fips!='19007':
            if fips=='19049':p['end']=deadline
            else:p['endYear']=int(deadline[:4])
        old=rows[pid].get(_key(name))
        if old and old['role']!=p['role']:
            # Keep one person with both documented offices. The shorter
            # deadline controls until the next parse of the source.
            p.update(title='Township Trustee / Township Clerk',role='board',
                     reviewBy=min(old['reviewBy'],p['reviewBy']))
        rows[pid][_key(name)]=p
    result={}
    for pid,group in rows.items():
        roles=Counter(p['role'] for p in group.values())
        if roles['board']<=3 and roles['clerk']<=1:result[pid]=list(group.values())
    return result

def refresh(previous,day,reader=_read):
    previous=previous or {}
    sources=list(SITES.values())
    if previous.get('checked')==day and previous.get('sources')==sources and not previous.get('warnings'):
        return previous
    index=_index()
    cached=defaultdict(dict)
    for code,rows in previous.get('rows',{}).items():
        current=[p for p in rows if p['reviewBy']>=day]
        if current:cached[code[1:6]][code]=current
    def load(fips):
        url=SITES[fips]
        old=cached[fips]
        digest=previous.get('digests',{}).get(fips)
        from .directory_checks import already_read
        if digest and already_read(previous,day,url,'IA '+fips+' ',old):
            return old,digest,None
        try:
            raw,actual=_source(fips,reader)
            digest=sha256(raw).hexdigest()
            rows=_rows(fips,_cards(fips,raw),index,day)
            if not rows or len(rows)<.85*len(old) or sum(map(len,rows.values()))<.85*sum(map(len,old.values())):
                raise ValueError('partial directory')
            if actual!=url:
                for group in rows.values():
                    for p in group:p['url']=actual
            return rows,digest,None
        except Exception as exc:
            code=getattr(getattr(exc,'response',None),'status_code',None)
            reason=f'HTTP {code}' if code else type(exc).__name__
            return old,None,f'IA {fips} ({reason})'
    output={}
    warnings=[]
    digests={}
    with ThreadPoolExecutor(3) as pool:
        for fips,(rows,digest,warning) in zip(SITES,pool.map(load,SITES)):
            output.update(rows)
            if digest:digests[fips]=digest
            if warning:warnings.append(warning)
    if any(p['url']==DALLAS_APEX for group in output.values() for p in group):sources.append(DALLAS_APEX)
    result=dict(_package(output,day,warnings,digests),sources=sources)
    if not output:result['expired']=True
    return result
