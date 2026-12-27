"""Iowa township appointments and two county-specific Census name variants.

The current county HTML can renew a listed office. Dated appointment, press
and election documents never move the actual evidence date forward.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _package, _name, _key, _read
from .municipal_prairie import _iowa


# Exact county spelling, town and code. Do not fuzzy-match other townships.
SITES={
    'https://dmcountyelections.iowa.gov/elected_officials/township/':
        ('Des Moines','Yellow Spring (Appointed)','s1905794803'),
    'https://www.crawfordcounty.iowa.gov/about/elected_officials/township/':
        ('Crawford','Nishnabotna','s1904793114'),
}


def _directory(body,url,today):
    county,heading,code=SITES[url]
    day=today.isoformat()
    until=(today+timedelta(days=35)).isoformat()
    seen=set()
    result=[]
    seats=defaultdict(int)
    for town,raw,office,year in _iowa(body.decode('utf8','replace'),county):
        if town!=heading:continue
        seats[office]+=1
        if seats['Clerk']>1 or seats['Trustee']>3:raise ValueError('ambiguous office count')
        name=_name(raw)
        if year and int(year)<today.year:continue
        if year and int(year)>today.year+6:raise ValueError('invalid term')
        if county=='Des Moines' and not year:raise ValueError('term missing')
        if (not name or len(name)>75 or not re.fullmatch(r"[\w ,.'’()\-]+",name)
                or re.search(r'\b(?:address|unexpired|vacancy|trustee|clerk|appointed|elect|supervisor|term|county|tba|board)\b',name,re.I)):
            continue
        identity=_key(name)
        if identity in seen:raise ValueError('duplicate township officer')
        seen.add(identity)
        p=dict(name=name,role='clerk' if office=='Clerk' else 'board',title='Township '+office,
               checked=day,url=url,reviewBy=until)
        if year:
            p['end']=year+'-12-31'
            p['reviewBy']=min(until,p['end'])
        result.append((code,p))
    if not result:raise ValueError('no current township officers')
    return result


def _edition(body,group,geo,digest):
    if not body.startswith(b'%PDF'):raise ValueError('missing appointment document')
    if digest:
        if sha256(body).hexdigest()!=digest:raise ValueError('review changed edition')
        return
    from pypdf import PdfReader
    pages=PdfReader(BytesIO(body)).pages
    by_page={}
    for code,person in group:
        n=int(person['url'].split('#page=')[1])
        if n not in by_page:by_page[n]=_key(pages[n-1].extract_text())
        text=by_page[n]
        title='clerk' if person['role']=='clerk' else 'trustee'
        if not all(k in text for k in (_key(geo[code]['stem']),_key(person['name']),title)):
            raise ValueError('township officer requires review')


def refresh(previous,day,reader=_read):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_heartwood.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous.get('checked')==day and previous.get('sources')==seed['sources']:return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    old=previous or seed
    last={(c,p['url'],p['name'],p['role']):p for c,group in old['rows'].items() for p in group}
    groups=defaultdict(list)
    for code,group in seed['rows'].items():
        for p in group:
            url=p['url'].partition('#')[0]
            if url not in SITES and p.get('end',day)<day:continue
            if url not in SITES and p['reviewBy']<day:continue
            groups[url].append((code,p))

    def load(item):
        url,group=item
        try:
            body=reader(url)
            if url not in SITES:
                _edition(body,group,geo,seed['digests'].get(url))
                return group,None
            return _directory(body,url,today),None
        except Exception as error:
            prior=[(c,p) for (c,source,_,_),p in last.items() if source.partition('#')[0]==url
                   and p['reviewBy']>=day and p.get('end',day)>=day]
            return prior,urlsplit(url).hostname+' '+group[0][0]+' ('+issue(error)+')'

    rows=defaultdict(list)
    warnings=[]
    with ThreadPoolExecutor(3) as pool:
        for group,warning in pool.map(load,groups.items()):
            for code,p in group:rows[code].append(p)
            if warning:warnings.append(warning)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
