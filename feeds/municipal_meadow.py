"""Dated South Dakota township directories and signed public notices.

A pre-election signature only supports the role on the signing date. Reading
that same notice or a previous year's roster again never advances the date
of a person's evidence or converts a record to an incumbent.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from urllib.parse import urlsplit
import json

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def notice_matches(raw, items, geo):
    """Check the dated signature block, not a name elsewhere on the page."""
    text = _key(_plain(raw.decode('utf8', 'replace')))
    if not items or len({c for c, _ in items}) != 1:
        return False
    code, first = items[0]
    town = _key(geo[code]['stem']) + 'township'
    stamp = {'2026-02-21':'21stdayoffebruary2026','2026-03-03':'3rddayofmarch2026'}.get(first.get('asOf'))
    if not stamp:
        return False
    if town not in text or stamp not in text:
        return False
    part = text.split(stamp, 1)[1][:280]
    for _, person in items:
        name = _key(person['name'])
        if person['role'] == 'clerk':
            if name+'clerk' not in part:
                return False
        elif person['role'] == 'board':
            if 'townshipsupervisors' not in part or 's'+name not in part.split('attest')[0]:
                return False
        else:
            return False
    return True


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_meadow.json').read_bytes())
    if day == seed['checked']:
        return seed
    if previous and previous.get('checked') == day and previous.get('sources') == seed['sources']:
        return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    groups=defaultdict(lambda: defaultdict(list))
    rows=defaultdict(list)
    for code, people in seed['rows'].items():
        for person in people:
            if person.get('asOf',seed['checked']) <= day <= person['reviewBy']:
                url=person['url'].split('#')[0]
                groups[urlsplit(url).hostname][url].append((code, person))
                rows[code].append(person)

    def check(group):
        warnings=[]
        for url, items in group.items():
            try:
                raw=reader(url)
                if url in seed['digests']:
                    # Approved PDF editions have a recorded digest. An updated
                    # file may change the election year, offices or columns.
                    ok=sha256(raw).hexdigest()==seed['digests'][url]
                else:
                    ok=notice_matches(raw, items, geo)
                if not ok:
                    warnings.append(url+' (edition review)')
            except Exception as exc:
                reason=issue(exc)
                warnings.append(url+' ('+reason+')')
                if reason in ('HTTP 401','HTTP 403','HTTP 429','SSLError','ConnectionError'):
                    break
        return warnings

    with ThreadPoolExecutor(3) as pool:
        warnings=[w for replies in pool.map(check, groups.values()) for w in replies]
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not result['rows']:
        result['expired']=True
    return result
