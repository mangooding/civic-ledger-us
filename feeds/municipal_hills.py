"""Dated town election board editions, Orange and Tioga counties, NY."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
from io import BytesIO
import json

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _read


def confirm(raw,url,seed,group):
    digest=seed['digests'].get(url)
    if digest:
        if digest!=sha256(raw).hexdigest():raise ValueError('edition changed')
        return
    from pypdf import PdfReader
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    pages=[page.extract_text(extraction_mode='layout').splitlines()
           for page in PdfReader(BytesIO(raw)).pages]
    for code,entries in group.items():
        town=_key(geo[code]['stem'])
        lines=[(number,_key(line)) for number,page in enumerate(pages,1)
               if any(town in _key(t) for t in page[:12]) for line in page]
        for p in entries:
            matches=[num for num,line in lines if _key(p['name']) in line
                     and _key(p['title']) in line and str(p['endYear']) in line]
            if len(matches)!=1:raise ValueError('office changed')
            p.update(url=url+'#page='+str(matches[0]),indexedRoll=False)


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_hills.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day and old.get('sources')==seed['sources']:return old
    rows={}
    warnings=[]
    def active(source,url):
        group=defaultdict(list)
        for code,people in source['rows'].items():
            for p in people:
                if p['url'].partition('#')[0]==url and p['reviewBy']>=day and p['endYear']>=int(day[:4]):
                    group[code].append(p.copy())
        return group
    for county,url in zip(('36071','36107'),seed['sources']):
        group=active(seed,url)
        if not group:
            warnings.append(county+' (new edition required)')
            continue
        try:
            confirm(reader(url,limit=18_000_000),url,seed,group)
        except Exception as exc:
            warnings.append(county+' ('+issue(exc)+')')
            group=active(old,url)
        rows.update(group)
    out=dict(_package(rows,day,warnings),sources=seed['sources'])
    if not rows:out['expired']=True
    return out
