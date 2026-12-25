"""County election office lookups from the Federal Voting Assistance Program.

A guide is an office locator, never proof of the name or term of an official.
Page anchors apply only to the reviewed edition of each PDF.
"""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
import json

from .municipal_mayor import ROOT
from .http_client import get


@lru_cache(maxsize=1)
def edition():
    return json.loads((ROOT / 'data/election_guides.json').read_bytes())


def read(url):
    with get(url, timeout=(5, 15), stream=True, allow_redirects=False) as r:
        r.raise_for_status()
        buf=bytearray()
        for block in r.iter_content(65536):
            buf.extend(block)
            if len(buf)>16_000_000:
                raise ValueError('Guide too large')
    return bytes(buf)


def refresh(previous, day, reader=read):
    book=edition()
    if day > book['edition'][-4:]+'-12-31':
        return {'attempted':day, 'expired':True}
    if previous.get('attempted')==day and previous.get('edition')==book['edition']:
        return previous
    status={'attempted':day,'edition':book['edition']}
    if book['checked']==day:
        return dict(status, available=sorted(book['urls']), changed=[])
    def check(code):
        try:
            raw=reader(book['urls'][code])
            if not raw.startswith(b'%PDF-'):
                return 'unavailable'
            return 'available' if sha256(raw).hexdigest()==book['digests'][code] else 'changed'
        except Exception:
            return 'unavailable'
    with ThreadPoolExecutor(2) as pool:
        for key,answer in zip(book['urls'],pool.map(check,book['urls'])):
            status.setdefault(answer,[]).append(key)
    return status


def public(index):
    book=edition()
    status=index.get('guides') or refresh({},book['checked'])
    if status.get('expired') or status.get('edition')!=book['edition']:
        return {}
    # If a PDF moved, use the other independently paginated official edition.
    available=set(status.get('available',[]))
    output={}
    for f,(state,local,full) in book['pages'].items():
        links=[book['urls'][k]+'#page='+str(page)
               for k,page in ((state,local),('US',full)) if k in available]
        if links:
            output[f]=links
    return output
