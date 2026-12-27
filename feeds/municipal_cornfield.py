"""Iowa township canvasses, always represented as election evidence.

These are fixed election editions. A current HTTP response does not establish
that a winner took office. A newer edition needs a new township/office review.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _read


def check(body, records, geo, digest):
    if not body.startswith(b'%PDF'):
        raise ValueError('missing election document')
    if digest:
        if sha256(body).hexdigest()!=digest:
            raise ValueError('county edition changed')
        return

    # For indexed transcriptions check the cited page, jurisdiction and
    # every name. Keep indexed status, dates and the election evidence.
    from pypdf import PdfReader
    pages=PdfReader(BytesIO(body)).pages
    text={}
    for code,p in records:
        n=int(p['url'].partition('#page=')[2])
        if n not in text:text[n]=_key(pages[n-1].extract_text())
        label='clerk' if p['role']=='clerk' else 'trustee'
        if not all(part in text[n] for part in (_key(geo[code]['stem']),_key(p['name']),label)):
            raise ValueError('canvass requires review')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_cornfield.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if (previous and previous.get('checked')==day and previous.get('sources')==seed['sources']
            and not previous.get('warnings')):return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    docs=defaultdict(list)
    rows=defaultdict(list)
    for c,group in seed['rows'].items():
        for p in group:
            if p.get('evidence')!='election':raise ValueError('canvass cannot prove office')
            if p['since']<=day<=min(p['end'],p['reviewBy']):
                docs[p['url'].partition('#')[0]].append((c,p))
                rows[c].append(p)
    def inspect(item):
        url,records=item
        try:
            check(reader(url),records,geo,seed['digests'].get(url))
        except Exception as exc:
            return urlsplit(url).hostname+' '+records[0][0]+' ('+issue(exc)+')'
    with ThreadPoolExecutor(3) as pool:
        warnings=[w for w in pool.map(inspect,docs.items()) if w]
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
