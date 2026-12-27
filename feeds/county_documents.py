"""Verify county-published township rosters independently of a county homepage.

Downloads tested here are navigation aids, never a basis for extending terms.
Only same-origin HTTPS documents listed in reviewed government publications
may be tried. Keep failed HTTP requests and unmatched documents distinct.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from io import BytesIO
from urllib.parse import urlsplit, urljoin
import json
import re

from .municipal_mayor import ROOT, _key, _plain
from .http_client import get, issue


@lru_cache(maxsize=1)
def catalogue():
    return json.loads((ROOT/'data/county_documents.json').read_bytes())


def download(url):
    host=urlsplit(url).hostname.removeprefix('www.')
    for _ in range(3):
        parsed=urlsplit(url)
        if parsed.scheme!='https' or parsed.netloc not in (host,'www.'+host):
            raise ValueError('unreviewed transfer')
        with get(url,timeout=(6,16),stream=True,allow_redirects=False) as response:
            if response.is_redirect:
                url=urljoin(url,response.headers['Location'])
                continue
            response.raise_for_status()
            buf=bytearray()
            for chunk in response.iter_content(65536):
                buf.extend(chunk)
                if len(buf)>15000000:raise ValueError('oversize')
            return bytes(buf)
    raise ValueError('redirect limit')


def locate(body,places):
    if body.startswith(b'%PDF'):
        from pypdf import PdfReader
        pages=PdfReader(BytesIO(body)).pages
        if len(pages)>160:raise ValueError('long document')
        text=' '.join(page.extract_text() for page in pages)
    else:
        text=_plain(re.sub(r'(?is)<(script|style|nav|noscript)\b.*?</\1>',' ',body.decode('utf8','replace')))
    if len(text)<150 or re.search('access denied|verify you are human|page not found',text[:700],re.I):
        raise ValueError('unavailable')
    if not re.search(r'(?i)\b(?:twp|township|townships|town boards?|town officials|town officers)\b',text):
        return []
    clean=_key(text)
    return sorted(code for code,(town,names) in places.items()
                  if _key(town) in clean and any(_key(n) in clean for n in names))


def refresh(index,day,reader=download):
    old=index.get('documentChecks',{})
    by_host=defaultdict(list)
    for f,rec in catalogue().items():
        by_host[urlsplit(rec['url']).hostname].append(f)

    def batch(counties):
        halted=False
        out={}
        for f in counties:
            entry=catalogue()[f]
            url=entry['url']
            saved=old.get(f,{})
            if saved.get('day')==day and saved.get('url')==url:
                out[f]=saved
                continue
            result=dict(day=day,url=url,towns=[],status='deferred')
            if not halted:
                try:
                    hits=locate(reader(url),entry['places'])
                    result.update(towns=hits,status='located' if len(hits)>=2 else 'review')
                except Exception as exc:
                    result['status']=issue(exc)
                    halted=result['status'] in ('HTTP 401','HTTP 403','HTTP 429')
            out[f]=result
        return out
    with ThreadPoolExecutor(5) as pool:
        checks={f:v for group in pool.map(batch,by_host.values()) for f,v in group.items()}
    return dict(index,documentChecks=checks)


def public(checks):
    output={}
    day=checks.get('attempted')
    for f,v in checks.get('documentChecks',{}).items():
        spec=catalogue().get(f,{})
        if v['day']!=day or spec.get('url')!=v['url']:continue
        if v['status']=='located':
            output[f]=dict(url=v['url'],day=day,towns=v['towns'])
            continue
        # This is a separately downloaded county file from the same day.
        # Preserve the cloud reader's status and never renew an office here.
        proof=spec.get('independent',{})
        if (proof.get('day')==day and proof.get('url')==v['url']
            and len(set(proof.get('towns',[])))>=2 and set(proof['towns'])<=spec['places'].keys()
            and re.fullmatch('[0-9a-f]{64}',proof.get('sha256',''))):
            output[f]=dict(url=v['url'],day=day,towns=proof['towns'],independent=True)
    return output
