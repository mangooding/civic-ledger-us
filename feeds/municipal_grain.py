"""County and regional rosters in Iowa and Minnesota.

Check single-town HTML against a role and a full name. Names in multi-town
reports are only a change detector. Preserve their review dates, deadlines
and original election IDs through network failures and edition changes.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
import re
from time import sleep
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def _eligible(p, day):
    return (p['reviewBy'] >= day and p.get('end', day) >= day
            and int(p.get('endYear', 9999)) >= int(day[:4]))


def _check(url, body, pairs, digests):
    host = urlsplit(url).hostname.removeprefix('www.')
    if url in digests and host != 'lakeandrewtwp.gov':
        if sha256(body).hexdigest() != digests[url]:
            raise ValueError('review changed county publication')
        return False
    if body.startswith(b'%PDF-'):
        from pypdf import PdfReader
        pages = PdfReader(BytesIO(body)).pages
        if not 1 <= len(pages) <= 50:
            raise ValueError('unexpected PDF length')
        by_page = {}
        for _, p in pairs:
            page = int(p['url'].split('#page=')[-1])
            if page not in by_page:
                by_page[page] = _key(pages[page-1].extract_text())
            if _key(p['name']) not in by_page[page]:
                raise ValueError('review seat or page change')
        # For an indexed edition we have no reviewed binary digest.
        # Do not promote a text hit to a fresh office or a longer term.
        return False
    raw = body.decode('utf8', 'replace')
    text = _key(_plain(re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', raw)))
    if host == 'wadenacounty.gov' and '/273/' not in url:
        town = url.rstrip('/').rsplit('/', 1)[1].removesuffix('-Township')
        if _key(town+' Township') not in text or 'townshipofficials' not in text:
            raise ValueError('missing township')
        for _, p in pairs:
            title = p['title'].removeprefix('Township ')
            if _key(p['name']+title) not in text:
                raise ValueError('review office change')
        # Only this live single-town source can renew its undated entries.
        return True
    if host == 'lakeandrewtwp.gov':
        for _, p in pairs:
            title = {'board':'Supervisor', 'chair':'Supervisor Chairman',
                     'clerk':'Clerk', 'treasurer':'Treasurer'}[p['role']]
            expiry = str(p.get('endYear', 'Appointed'))
            if _key(title + p['name'] + 'Term Expiration' + expiry) not in text:
                raise ValueError('review term or office')
        return False
    if host not in ('mmrdc.org', 'wadenacounty.gov') or 'clerk' not in text:
        raise ValueError('expected clerk table or county PDF')
    if any(_key(p['name']) not in text for _, p in pairs):
        raise ValueError('review clerk table')
    return False


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_grain.json').read_bytes())
    old = previous or seed
    groups = defaultdict(list)
    for code, rows in old['rows'].items():
        for p in rows:
            if _eligible(p, day):
                groups[p['url'].split('#')[0]].append((code, p))
    sites = defaultdict(dict)
    for url in groups:
        sites[urlsplit(url).hostname.removeprefix('www.')][url]=groups[url]

    from .directory_checks import retry_town_pages
    retry,kept=retry_town_pages(old,seed,day,None,sites)
    if not old.get('hostPolicy') and any('retained after host failure' in w and w.startswith(('s27159','s27169')) for w in old.get('warnings',[])):
        retry,kept=None,[]
    if retry==set():return old

    def update(urls):
        result = []
        halted = False
        for index, url in enumerate(urls):
            renewed, warning = False, None
            if retry is not None and url not in retry:
                result.append((url,False,None))
                continue
            if halted:
                warning = 'retained after host failure'
            else:
                if index:
                    sleep(.4)
                try:
                    body = reader(url, limit=18_000_000)
                    renewed = _check(url, body, groups[url], seed['digests'])
                except Exception as exc:
                    warning = issue(exc)
                    halted = not isinstance(exc, (ValueError, IndexError)) and warning != 'HTTP 404'
            result.append((url, renewed, warning))
        return result

    out, warnings = defaultdict(list), kept
    with ThreadPoolExecutor(4) as pool:
        for checks in pool.map(update, sites.values()):
            for url, renewed, warning in checks:
                if warning:
                    warnings.append(groups[url][0][0]+' ('+warning+')')
                for code, p in groups[url]:
                    if renewed:
                        cutoff = (today+timedelta(days=60)).isoformat()
                        p = dict(p, checked=day, reviewBy=min(cutoff, p.get('end', cutoff)))
                    out[code].append(p)
    result = dict(_package(out, day, warnings, seed['digests']), sources=seed['sources'])
    result['hostPolicy']=2
    if retry is not None:result['transientRetry']=day
    if not result['rows']:
        result['expired'] = True
    return result
