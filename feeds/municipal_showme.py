"""Missouri Auditor municipal contact index. A filing is not a term of office.

Join the auditor's own county numbering to Census counties by name. Require
the incorporated place type, exact normalized place name, a named official
with a recognized title, and a dated recent annual filing. Only publish the
public search page and filing key. The underlying correspondence fields
are never included in the feed.
"""
from collections import Counter
from datetime import date, timedelta
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _read

SITE='https://auditor.mo.gov/LocalGov/'
SEARCH=SITE+'SearchPolysubFinancialReports'
TITLES={
    'city clerk':'clerk','clerk':'clerk','village clerk':'clerk','town clerk':'clerk',
    'treasurer':'treasurer','city treasurer':'treasurer','village treasurer':'treasurer',
    'clerk/treasurer':'clerk_treasurer','city clerk/treasurer':'clerk_treasurer',
    'clerk-treasurer':'clerk_treasurer','city clerk-treasurer':'clerk_treasurer',
    'mayor':'mayor','mayor pro tem':'vicechair','chairman':'chair',
    'chairperson':'chair','chairman of the board':'chair','board chairman':'chair',
    'village chairman':'chair','chairwoman':'chair','trustee':'board',
    'city manager':'manager','city administrator':'manager','administrator':'manager',
    'finance director':'finance','finance officer':'finance','director of finance':'finance',
    'alderman':'council','alderwoman':'council','council member':'council'
}


def catalogue(reader):
    page=reader(SEARCH).decode('utf8','replace')
    found=re.search(r'\bcountyOptions:\s*(\[\{[^\r\n]+?\}\])',page)
    if not found:raise ValueError('county labels')
    by_number={r['County_Code']:_key(r['county_name']) for r in json.loads(found[1])}
    if len(by_number)<114:raise ValueError('partial county labels')
    seen=set()
    rows=[]
    total=None
    for page in range(10):
        url=SITE+'SearchLatestFinancialReports?page='+str(page)+'&size=200&SearchPolysubName=&SearchPolysubTypeCode=09&SearchCounty=&SearchCountyCode=&SearchPolysubKey='
        group=json.loads(reader(url))
        if total is None:total=group['numTotalRecords']
        if not 850<=total<=1500 or total!=group['numTotalRecords']:raise ValueError('inconsistent report count')
        for entry in group['data']:
            unit=entry['Polysub']
            key=unit['polysub_key']
            if key in seen or not re.fullmatch(r'09-\d{3}-\d{4}',key):raise ValueError('unit ID')
            seen.add(key)
            report=entry.get('Report') or {}
            rows.append((by_number.get(key[3:6]),key,unit.get('polysub_name',''),unit.get('official') or '',
                         (report.get('filed_date') or '')[:10],(report.get('report_date') or '')[:10]))
        if len(rows)==total:return rows
    raise ValueError('incomplete filing pages')


def office(text):
    if text.count(',')!=1:return
    name,title=[' '.join(s.split()) for s in text.split(',')]
    role=TITLES.get(title.casefold())
    if not role or not re.fullmatch(r"[A-Za-z][A-Za-z’.' -]{2,62}",name):return
    if not 2<=len(name.split())<=5 or len(name.split()[-1])<2:return
    if re.search(r'\b(?:vacant|office|board|clerk|mayor|city|village|trustees?|finance|treasurer|manager|unknown|former|acting|interim|president|chairman|town|llc|none|county)\b',name,re.I):return
    return name,title,role


def extract(records, geo, counties, allowed, day):
    index={}
    for c,g in geo.items():
        if g['state']!='MO' or not c.startswith('p29'):continue
        for fips in g['counties']:
            county=_key(counties[fips]['name'].removesuffix(' County'))
            key=county,g['kind'],_key(g['stem'])
            index[key]=c if key not in index else None
    rows={}
    counts=Counter()
    for county,key,unit,official,filed,ending in records:
        m=re.fullmatch(r'(city|village|town) of (.+)',unit.strip(),re.I)
        if not m or not county:continue
        c=index.get((county,m[1].lower(),_key(m[2])))
        if c not in allowed:continue
        counts[c]+=1
        hit=office(official)
        if not hit or not ending or not filed or not ending<=filed<=day:continue
        cutoff=(date.fromisoformat(filed)+timedelta(days=366)).isoformat()
        if cutoff<day or (date.fromisoformat(filed)-date.fromisoformat(ending)).days>370:continue
        name,title,role=hit
        rows[c]=[dict(name=name,title=title,role=role,url=SEARCH,checked=day,
                      unitCode=key,filingContact=True,asOf=filed,periodEnd=ending,
                      evidence='directory',reviewBy=min(cutoff,(date.fromisoformat(day)+timedelta(days=30)).isoformat()))]
    return {c:g for c,g in rows.items() if counts[c]==1}


def refresh(previous, day, reader=_read):
    seed=json.loads((ROOT/'data/municipal_showme.json').read_bytes())
    if reader is _read and day==seed['checked']:return seed
    old=previous or seed
    if day==old.get('checked') and not old.get('warnings'):return old
    warnings=[]
    try:
        geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
        counties=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
        rows=extract(catalogue(reader),geo,counties,set(seed['targets']),day)
        if not rows and day<=max(p['reviewBy'] for g in seed['rows'].values() for p in g):
            raise ValueError('no matching annual records')
    except Exception as exc:
        rows={c:g for c,g in old['rows'].items() if g and g[0]['reviewBy']>=day}
        warnings=['MO municipal filings ('+issue(exc)+')']
    result=dict(_package(rows,day,warnings),sources=[SEARCH])
    if not rows:result['expired']=True
    return result
