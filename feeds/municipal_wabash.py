"""Indiana township trustees and advisory boards in county rosters.

These are reviewed officeholders. Do not replace the current roster with
a November ballot or carry it into another administration on a download.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
import re

from feeds.directory_checks import already_read
from .http_client import issue
from .municipal_direct import visible
from .municipal_mayor import ROOT, _read, _key, _package
from .municipal_erie import _layout


def _verify(raw, entries, geo):
    text = _key(_layout(raw)) if raw.startswith(b'%PDF-') else visible(raw)
    if 'trustee' not in text or 'township' not in text:
        raise ValueError('township directory not found')
    for code, p in entries:
        town = _key(geo[code]['stem'])
        name = _key(p['name'])
        # A match only detects whether review is necessary. It cannot
        # establish a new term or bump the officeholder's review date.
        if not any(name in text[max(0, m.start()-75):m.end()+680]
                   for m in re.finditer(re.escape(town), text)):
            raise ValueError('county listing changed')


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_wabash.json').read_bytes())
    if previous and previous.get('checked') == day and not any('18155' in w for w in previous.get('warnings',[])):
        return previous
    if not previous and seed['checked'] == day:
        return seed
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    groups = defaultdict(list)
    rows = defaultdict(list)
    for code, people in seed['rows'].items():
        for p in people:
            if p['checked'] <= day <= p['reviewBy']:
                groups[p['url']].append((code, p))
                rows[code].append(p)
    def check(url):
        if already_read(previous or {}, day, url, 'IN '+groups[url][0][0][1:6]+' ', groups[url]):
            return ''
        try:
            raw=reader(url)
            try:
                _verify(raw, groups[url], geo)
            except ValueError:
                from .edition_checks import check_pdf
                if not check_pdf(raw,groups[url],geo):raise
        except Exception as exc:
            return 'IN '+groups[url][0][0][1:6]+' ('+issue(exc)+')'
        return ''
    with ThreadPoolExecutor(3) as pool:
        warnings = [v for v in pool.map(check, groups) if v]
    if not rows:
        warnings.append('IN township terms require new county rosters')
    result = dict(_package(rows, day, warnings), sources=seed['sources'])
    if not rows:
        result['expired'] = True
    return result
