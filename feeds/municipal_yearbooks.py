"""2026 county directories, linked to a separate public record for the same office.

An annual roll expires even if it is still being served. Indexed documents
keep the review date. A download alone never establishes a new term.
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


def confirm_document(blob, records):
    from pypdf import PdfReader
    if not blob.startswith(b'%PDF-'):
        raise ValueError('PDF expected')
    pdf=PdfReader(BytesIO(blob))
    text=_key(' '.join(p.extract_text() for p in pdf.pages))
    if '2026' not in text or not all(_key(p['name']) in text for _,p in records):
        raise ValueError('new edition requires review')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_yearbooks.json').read_bytes())
    old=previous or seed
    if day==old['checked']:return old
    books=defaultdict(list)
    rows=defaultdict(list)
    for code,ps in seed['rows'].items():
        for p in ps:
            if p['reviewBy']>=day:
                books[p['url'].partition('#')[0]].append((code,p))
    digests={**seed['digests'],**old.get('digests',{})}
    warnings=[]
    def check(url):
        try:
            blob=reader(url,limit=28_000_000)
            digest=sha256(blob).hexdigest()
            if url not in digests:
                confirm_document(blob,books[url])
                return digest,None
            if digests[url]!=digest:
                return None,'edition changed'
            return digest,None
        except Exception as exc:
            return None,issue(exc)
    with ThreadPoolExecutor(3) as pool:
        for u,(digest,warning) in zip(books,pool.map(check,books)):
            if warning:
                warnings.append(f'{urlsplit(u).hostname} ({warning})')
                if warning=='edition changed':continue
            else:digests[u]=digest
            for code,p in books[u]:rows[code].append(p)
    if not books:warnings.append('2026 county editions expired')
    result=dict(_package(rows,day,warnings,digests),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
