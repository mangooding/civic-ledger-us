"""Nebraska Auditor budget register. Links identify filings only."""
from collections import defaultdict
from functools import lru_cache
import json
import re
import requests
from .municipal_mayor import ROOT, _key, _plain

INDEX='https://www.nebraska.gov/auditor/reports/index.cgi'
KINDS=('Townships','Cities and Villages')
YEAR='2026-2027'
# Listed by the register, but the actual document was missing on inspection.
MISSING={'Center_Township_Butler_County_B2627.pdf',
         'Algernon_Township_Custer_County_B2627.pdf',
         'Bone_Creek_Township_Butler_County_B2627.pdf',
         'Chester_Township_Saunders_County_B2627.pdf',
         'Franklin_Township_Butler_County_B2627.pdf'}

@lru_cache(maxsize=1)
def seed():
    return json.loads((ROOT/'data/nebraska_budgets.json').read_bytes())

def parse(raw,kind,geo,minimum):
    # The register renders each field as a separate row across every unit.
    rows=re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',raw.decode('cp1252','replace'))
    cols=[re.findall(r'(?is)<td\b[^>]*>(.*?)</td>',r) for r in rows[:5]]
    if len(cols)!=5 or len(set(map(len,cols)))!=1 or len(cols[0])<minimum:
        raise ValueError('incomplete register')
    counties=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    town=kind=='Townships'
    index=defaultdict(set)
    for c,g in geo.items():
        if g['state']!='NE' or (g['kind']=='township')!=town:continue
        for f in g['counties']:
            index[_key(counties[f]['name']),_key(g['stem'])].add(c)
    found=defaultdict(set)
    for entry in zip(*cols):
        county,subtype,name,year=map(_plain,entry[:4])
        if subtype!=kind or year!=YEAR:raise ValueError('wrong edition')
        suffix=' Township '+county if town else ''
        if suffix and not name.endswith(suffix):continue
        matches=index[_key(county),_key(name.removesuffix(suffix))]
        if len(matches)!=1:continue
        links=re.findall(r'href="(https://auditors\.nebraska\.gov/Budgets_Filed/2027/([a-zA-Z0-9_\. -]+)_B2627\.pdf)"',entry[4])
        if len(links)!=1:continue
        url,stem=links[0]
        if _key(stem.replace('_',' '))!=_key(name) or url.split('/')[-1] in MISSING:continue
        found[next(iter(matches))].add(url)
    result={c:next(iter(v)) for c,v in found.items() if len(v)==1}
    if len(result)<minimum:raise ValueError('incomplete geographic matches')
    return result

def refresh(old,geo,day):
    prior=old if old and old.get('checked','')>seed()['checked'] else seed()
    if day==prior['checked']:return prior
    if old and old.get('attempted')==day:return old
    files={}
    try:
        for kind,minimum in zip(KINDS,(250,450)):
            res=requests.post(INDEX,data=dict(type='budget',subtype=kind,year=YEAR,csv='0'),
                              timeout=(8,30),allow_redirects=False)
            res.raise_for_status()
            files.update(parse(res.content,kind,geo,minimum))
        if len(files)<len(prior['files'])*.98:raise ValueError('missing filings')
        return dict(files=files,checked=day,attempted=day,status='ok')
    except (requests.RequestException,ValueError,KeyError) as exc:
        return dict(prior,attempted=day,status=type(exc).__name__)
