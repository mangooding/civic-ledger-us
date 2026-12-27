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
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _read, _plain


def confirm_document(blob, records):
    from pypdf import PdfReader
    if not blob.startswith(b'%PDF-'):
        raise ValueError('PDF expected')
    pdf=PdfReader(BytesIO(blob))
    text=_key(' '.join(p.extract_text() for p in pdf.pages))
    if not text or '2026' not in text or not all(_key(p.get('printedName',p['name'])) in text for _,p in records):
        raise ValueError('new edition requires review')


def trustee_roster(raw, records):
    # These live HTML rosters carry changing CMS metadata. Require the
    # township name in the same row as the trustee, never a page-wide hit.
    text=_key(_plain(re.sub(r'(?is)<(script|style).*?</\1>', ' ',raw.decode('utf8','replace'))))
    if 'trustee' not in text or 'township' not in text:
        raise ValueError('Not a trustee roster')
    matched=[]
    for c,p in records:
        label=p.get('townLabel')
        if not label or not c.startswith('s18') or p['title']!='Township Trustee':
            raise ValueError('Missing township mapping')
        if _key(label+p['name']) in text:
            matched.append((c,p))
    return matched


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_yearbooks.json').read_bytes())
    old=previous or seed
    if day==old['checked'] and not old.get('warnings') and old.get('sources')==seed['sources']:return old
    books=defaultdict(list)
    rows=defaultdict(list)
    for code,ps in seed['rows'].items():
        for p in ps:
            if p['reviewBy']>=day and p.get('end',day)>=day:
                books[p['url'].partition('#')[0]].append((code,p))
    digests={**seed['digests'],**old.get('digests',{})}
    warnings=[]
    observed={}
    def check(url):
        try:
            group=books[url]
            from .directory_checks import already_read
            if (url in old.get('digests',{}) and not group[0][1].get('townLabel') and
                    already_read(old,day,url,urlsplit(url).hostname+' (',group)):
                return old['digests'][url],None
            if all(p['checked']==day for c,p in group) and url in seed['digests']:
                return seed['digests'][url],None
            blob=reader(url,limit=28_000_000)
            if group[0][1].get('townLabel'):
                observed[url]=trustee_roster(blob,group)
                if len(observed[url])!=len(group):return None,'roster changed'
                return sha256(blob).hexdigest(),None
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
            live=books[u][0][1].get('townLabel')
            source=observed.get(u,books[u])
            if warning and live and u not in observed:
                # Preserve a previous withdrawal when the next read fails.
                source=[(c,p) for c,people in old['rows'].items() for p in people
                        if p['url']==u and p['reviewBy']>=day]
            for code,p in source:
                entry=dict(p)
                if live and (u in observed or not warning):entry['checked']=day
                rows[code].append(entry)
    if not books:warnings.append('2026 county editions expired')
    result=dict(_package(rows,day,warnings,digests),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
