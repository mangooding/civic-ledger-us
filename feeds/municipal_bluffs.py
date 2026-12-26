"""Reviewed IA/MN officer lists. Never infer a whole board from an election.

The stored records include office, name and jurisdiction only. Some reviews
use an indexed county publication for which original PDF bytes were not
available. Preserve its date and require a new review if seats change.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from io import BytesIO
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def _valid(row, day):
    return (row['reviewBy'] >= day and row.get('end', day) >= day and
            row.get('endYear', 9999) >= int(day[:4]))


def _check(url, body, records, geo, day):
    """Return dates only for the live, single-town county officer pages."""
    names = {code: geo[code]['stem'] for code, _ in records}
    if urlsplit(url).hostname in ('aitkincountymn.gov', 'www.aitkincountymn.gov'):
        text = _key(_plain(body.decode('utf-8', 'replace')))
        if len(names) != 1 or _key(next(iter(names.values()))+' Township') not in text:
            raise ValueError('wrong township')
        for _, row in records:
            office = row['title'].removeprefix('Township ')
            if any(_key(title+row['name']) not in text for title in office.split('/')):
                raise ValueError('review office')
        return True
    if body.startswith(b'%PDF'):
        from pypdf import PdfReader
        pages = PdfReader(BytesIO(body)).pages
        if not 1 <= len(pages) <= 60:
            raise ValueError('unexpected page count')
        text = _key(' '.join(page.extract_text() for page in pages))
    elif urlsplit(url).hostname == 'www.millelacs.mn.gov':
        text = _key(_plain(body.decode('utf-8', 'replace')))
        if 'townshipofficers' not in text or 'supervisor' not in text:
            raise ValueError('wrong table')
    else:
        raise ValueError('missing PDF')
    # A name anywhere in a large file is only a change detector. Never
    # update the checked date or extend a term for these rows.
    if any(_key(n) not in text for n in names.values()) or any(
            _key(row['name']) not in text for _, row in records):
        raise ValueError('review publication')
    return False


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_bluffs.json').read_bytes())
    old = previous or seed
    if old.get('checked') == day and old.get('sources') == seed['sources']:
        return old
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    by_url = defaultdict(list)
    for code, group in old['rows'].items():
        for row in group:
            if _valid(row, day):
                by_url[row['url']].append((code, row))
    # Serialize requests per county and allow parallelism between counties.
    hosts = defaultdict(list)
    for url in by_url:
        hosts[urlsplit(url).hostname.removeprefix('www.')].append(url)

    def update(urls):
        out = []
        failure = None
        for url in urls:
            live = False
            note = 'retained after host failure' if failure else None
            if not note:
                try:
                    live = _check(url, reader(url, limit=18_000_000), by_url[url], geo, day)
                except Exception as exc:
                    note = issue(exc)
                    if not isinstance(exc, ValueError) and note != 'HTTP 404':
                        failure = note
            out.append((url, live, note))
        return out

    warnings, rows = [], defaultdict(list)
    with ThreadPoolExecutor(4) as pool:
        for results in pool.map(update, hosts.values()):
            for url, live, note in results:
                if note:
                    warnings.append(by_url[url][0][0]+' ('+note+')')
                for code, row in by_url[url]:
                    if live:
                        cutoff = (today + timedelta(days=60)).isoformat()
                        row = dict(row, checked=day, reviewBy=min(row.get('end', cutoff), cutoff))
                    rows[code].append(row)
    result = dict(_package(rows, day, warnings), sources=seed['sources'])
    if not result['rows']:
        result['expired'] = True
    return result
