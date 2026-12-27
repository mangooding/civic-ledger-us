"""Iowa township appointments, public term rolls and county canvasses.

Renew neither election outcomes nor time-limited appointments on a name hit.
A changed PDF requires a new review. Individual expiries are hard cutoffs.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def _check(url, records, digest, reader):
    raw = reader(url)
    if digest:
        if sha256(raw).hexdigest() != digest:
            raise ValueError('appointment document changed')
        return
    if raw.startswith(b'%PDF'):
        from pypdf import PdfReader
        pages = PdfReader(BytesIO(raw)).pages
        by_page = {}
        for p in records:
            page = int(p['url'].split('#page=')[1])
            if not 1 <= page <= len(pages):
                raise ValueError('missing roster page')
            if page not in by_page:
                by_page[page] = _key(pages[page-1].extract_text())
            if _key(p['name']) not in by_page[page]:
                raise ValueError('review indexed name or page')
    else:
        if '/auditor/elected-officials' not in url:
            raise ValueError('expected appointment document')
        text = _key(_plain(raw.decode('utf8', 'replace')))
        if any(_key(p['title'].split()[-1]+p['name']) not in text for p in records):
            raise ValueError('review office in auditor directory')


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT/'data/municipal_harvest.json').read_bytes())
    old = previous or seed
    if old.get('checked') == day and old.get('sources') == seed['sources']:
        return old
    rows = defaultdict(list)
    groups = defaultdict(dict)
    for code, records in old['rows'].items():
        for p in records:
            if min(p['reviewBy'], p.get('end', p['reviewBy'])) < day:
                continue
            rows[code].append(p)
            url = p['url'].split('#')[0]
            host = urlsplit(url).hostname.removeprefix('www.')
            groups[host].setdefault(url, []).append(p)

    def verify(item):
        host, pages = item
        problems = []
        for url, records in pages.items():
            try:
                _check(url, records, seed['digests'].get(url), reader)
            except Exception as exc:
                problem = issue(exc)
                problems.append(host+' ('+problem+')')
                if problem in ('HTTP 401', 'HTTP 403', 'HTTP 429'):
                    break
        return problems

    with ThreadPoolExecutor(4) as pool:
        warnings = [w for bucket in pool.map(verify, groups.items()) for w in bucket]
    result = _package(rows, day, warnings, seed['digests'])
    result['sources'] = seed['sources']
    if not result['rows']:
        result['expired'] = True
    return result
