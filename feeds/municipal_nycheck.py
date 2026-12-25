"""Supplementary municipal name-and-office tests. No independent appointments."""
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import re
from .municipal_mayor import _key,_plain,_read,_package,Directory
from .municipal_hudson import SOURCES as HUDSON,_name_ok

URL={name:HUDSON[name] for name in ('Cattaraugus','Broome','Saratoga','Warren')}
URL.update({
 'Oswego':'https://cms3.revize.com/revize/repository/oswegocountyny/County%20Legislature/2026%20Government%20Directory.pdf',
 'Sullivan':'https://www.sullivanny.gov/sites/default/files/departments/BOL/Directory/2026%20county%20directory_a.pdf',
 'Oneida':'https://oneidacountyny.gov/assets/Finance/Real-Property-Services/2026-Assessors-Listing.pdf',
 'Jefferson':'https://www.jeffersoncountyny.gov/departments/realproperty/town-assessors'})
NAMES={'attorney':'Municipal Attorney','assessor':'Assessor','clerk':'Clerk','clerk_treasurer':'Clerk / Treasurer',
       'tax_collector':'Tax Collector','deputy_clerk':'Deputy Clerk'}
HEADINGS={'assessor':'assessor','assessors':'assessor','sole assessor':'assessor','town assessor':'assessor',
 'attorney for town':'attorney','attorney to the town':'attorney','town attorney':'attorney','legal counsel':'attorney',
 'village attorney':'attorney','attorney':'attorney','tax collector':'tax_collector',
 'town clerk':'clerk','village clerk':'clerk','village clerk/treasurer':'clerk_treasurer',
 'deputy town clerk':'deputy_clerk'}

def candidate(s):
    s=re.split(r'[\d…(@]|\s{2,}|,\s|\s+[Pp]\.?\s*[Oo]\.?\s+[Bb][Oo][Xx]\b|[.]{2,}',s.strip())[0]
    s=s.strip(' ,')
    if _name_ok(s) and not re.search(r'\b(?:hours|fax|road|street|town|village|court|clerk|phone|registrar|supervisor|vacant|address|office|attorney|assessor|deputy|judge|mayor|treasurer|associates|LLP)\b',s,re.I):return s

def extract(d,county,pages,targets):
    from municipal import same_office
    rows=defaultdict(list)
    def put(c,raw,role,pg):
        if c not in targets:return
        name=candidate(raw)
        if not name:return
        record=dict(name=name,title=NAMES[role],role=role,url=URL[county]+('#page='+str(pg)if pg else ''),
                    checked=d.day,corroborationOnly=True,currentOffice=True,reviewBy='2026-12-31')
        if sum(same_office(q,record) for q in targets[c])==1 and record not in rows[c]:
            rows[c].append(record)
    if county in ('Jefferson','Oneida'):
        if county=='Jefferson':
            lines=[_plain(s) for s in re.findall(r'<tr[^>]*>(.*?)</tr>',pages[0],re.S|re.I)]
            if 'assessor' not in pages[0].lower():raise ValueError('assessor list heading')
        else:
            if 'TOWN NAME FIRST NAME LAST NAME' not in pages[0] or '2026' not in pages[0]:raise ValueError('assessor list format')
            lines=pages[0].splitlines()
        for c in targets:
            g=d.geo[c]
            if g['kind']!='town' or not any(f in g['counties']for f in (['36045']if county=='Jefferson'else ['36065'])):continue
            prefix=g['stem'].upper()+' '
            for line in lines:
                if line.startswith(prefix):put(c,line[len(prefix):],'assessor',None if county=='Jefferson' else 1)
        return dict(rows)
    if county=='Oswego':
        if 'TOWN ASSESSORS' not in pages[39] or 'TOWN TAX COLLECTORS' not in pages[42]:
            raise ValueError('county pages changed')
        for pg in range(40,45):
            lines=[s.strip() for s in pages[pg-1].splitlines() if s.strip()]
            for head,line in zip(lines,lines[1:]):
                if not re.fullmatch('[A-Z ]+',head):continue
                code=d.match('NY',head.removesuffix(' TOWN'),'town',county)
                put(code,line,'assessor' if pg<43 else 'tax_collector',pg)
        return dict(rows)
    code=None;first=0
    for pg,page in enumerate(pages,1):
        if pg>first+1:code=None
        lines=[s.strip()for s in page.splitlines()if s.strip()]
        for i,line in enumerate(lines):
            m=re.fullmatch(r'(TOWN|VILLAGE) OF ([A-Z .-]+?)(?: \(continued\))?',line,re.I)
            if m:
                code=d.match('NY',m[2],m[1].lower(),county)
                first=pg
                continue
            if not code or code not in targets:continue
            if county=='Saratoga':
                for title,role in HEADINGS.items():
                    if line.lower().startswith(title+' '):
                        value=line[len(title)+1:]
                        value=re.sub(r'\s+\S*@\S*.*','',value)
                        put(code,value,role,pg)
                continue
            title=line.lower().rstrip(' :')
            if title.startswith(('town clerk/registrar','town clerk/tax collector','town clerk & tax collector')):title='town clerk'
            if title=='assessor (sole)':title='assessor'
            if title=='attorney for the town':title='town attorney'
            if title=='village clerk & treasurer':title='village clerk/treasurer'
            if title.startswith(('assessor –','assessor -')):title='assessor'
            role=HEADINGS.get(title)
            if not role:continue
            for raw in lines[i+1:i+(6 if county=='Cattaraugus' else 4 if title=='assessors' else 2)]:
                if raw.lower().rstrip(' :')in HEADINGS:break
                if re.match(r'^(Hours|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|Office Hours|Phone|Fax|E-mail|Open |Closed )',raw,re.I):continue
                put(code,raw,role,pg)
                if title!='assessors':break
    return dict(rows)

def refresh(previous,day,reader=_read):
    from pypdf import PdfReader
    prior=previous or {}
    if prior.get('checked')==day and not prior.get('warnings'):return prior
    if day>'2026-12-31':return dict(_package({},day),expired=True,sources=list(URL.values()))
    d=Directory(day)
    warnings=[];digests={};rows=defaultdict(list)
    with ThreadPoolExecutor(3)as pool:
        jobs={k:pool.submit(reader,u)for k,u in URL.items()}
        for county,url in URL.items():
            cached={c:[p for p in ps if p['url'].split('#')[0]==url and p['reviewBy']>=day]for c,ps in prior.get('rows',{}).items()}
            cached={c:ps for c,ps in cached.items()if ps}
            try:
                raw=jobs[county].result()
                digest=sha256(raw).hexdigest()
                if digest==prior.get('digests',{}).get(county):
                    group={c:[dict(p,checked=day)for p in ps]for c,ps in cached.items()}
                else:
                    pages=[raw.decode('utf8')]if county=='Jefferson' else [p.extract_text()for p in PdfReader(BytesIO(raw)).pages]
                    group=extract(d,county,pages,cached)
                    if not group and cached:raise ValueError('source layout')
                    if sum(map(len,group.values()))<sum(map(len,cached.values())):warnings.append(county+' 部分职务需复核')
                digests[county]=digest
            except Exception as exc:
                from .http_client import issue
                group=cached
                warnings.append(county+' 佐证名录读取失败 ('+issue(exc)+')')
            for c,ps in group.items():rows[c].extend(ps)
    result=dict(_package(rows,day,warnings,digests),sources=list(URL.values()))
    if not result['rows']:result['expired']=True
    return result
