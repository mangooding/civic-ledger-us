"""Iowa county township records, with publication-specific terms.

Only confirm unchanged material. Never convert a canvass into an appointment.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlsplit
from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def check(body, records, geo, digest):
    if digest:
        if sha256(body).hexdigest()!=digest:
            raise ValueError('review new county edition')
        return
    if body.startswith(b'%PDF'):
        from pypdf import PdfReader
        pages=PdfReader(BytesIO(body)).pages
        cache={}
        for code,p in records:
            n=int(p['url'].split('#page=')[1])
            if n not in cache:cache[n]=_key(pages[n-1].extract_text())
            text=cache[n]
            if not (_key(p['name']) in text and _key(geo[code]['stem']) in text
                    and ('trustee' if p['role']=='board' else 'clerk') in text):
                raise ValueError('review township and office')
    else:
        text=_key(_plain(body.decode('utf8','replace')))
        for c,p in records:
            if not (_key(geo[c]['stem']+' Township') in text and _key(p['name']) in text and 'trustee' in text):
                raise ValueError('review township board')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_tallgrass.json').read_bytes())
    if day==seed['checked']:return seed
    old=previous or seed
    if old.get('checked')==day and old.get('sources')==seed['sources']:return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    hosts=defaultdict(lambda:defaultdict(list))
    rows=defaultdict(list)
    for c,group in seed['rows'].items():
        for p in group:
            if day>min(p['reviewBy'],p.get('end',p['reviewBy'])):continue
            rows[c].append(p)
            url=p['url'].partition('#')[0]
            hosts[urlsplit(url).hostname][url].append((c,p))

    def batch(item):
        host,pages=item
        errors=[]
        for url,records in pages.items():
            try:
                check(reader(url),records,geo,seed['digests'].get(url))
            except Exception as exc:
                why=issue(exc)
                errors.append(host+' '+records[0][0]+' ('+why+')')
                if why in ('HTTP 401','HTTP 403','HTTP 429','SSLError'):break
        return errors
    with ThreadPoolExecutor(4) as pool:
        warnings=[s for notes in pool.map(batch,hosts.items()) for s in notes]
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
