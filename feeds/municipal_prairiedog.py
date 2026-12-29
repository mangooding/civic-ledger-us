"""Prior South Dakota township directories, kept separate from incumbents.

Reading an old edition again cannot substantiate present service or extend its
review window. A change to the edition calls for an office-by-office review.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from urllib.parse import urlsplit

from .http_client import issue
from .directory_checks import fingerprint
from .municipal_mayor import ROOT, _key, _package, _read

TURNER = 'https://turner.sdcounties.org/uploads/1/4/4/2/144282440/2026-2030.pdf'
TURNER_DIGEST = '3473fc95312ee2da8593b3b9ef2ce74d31c7d32ca94e1855acdda1d9abe951ef'


def edition_present(raw, records, geo):
    # Turner p.14 is an image, reviewed row by row. Bind the exact scan
    # to the complete reviewed subset, with no change to its historical dates.
    if records and records[0][1]['url'].partition('#')[0]==TURNER:
        return (sha256(raw).hexdigest()==TURNER_DIGEST
                and fingerprint(records)=='b52d2e8fe2ea947dc87bb6dfa24a8c4839cc16ffa53dac0b783a7f548a7ad2ec')
    from pypdf import PdfReader
    pages = PdfReader(BytesIO(raw)).pages
    selected = {}
    for code, p in records:
        page = int(p['url'].split('#page=')[1])
        if page not in selected:
            selected[page] = _key(pages[page-1].extract_text())
        text = selected[page]
        stem = _key(geo[code]['stem'])
        if (not text or stem not in text or _key(p['name']) not in text
                or not any(h in text for h in ('township','twp'))):
            return False
        role = p['title'].lower().split()[-1]
        if role not in text and not (role == 'chairman' and 'chm' in text):
            return False
    return True


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_prairiedog.json').read_bytes())
    if day == seed['checked']:
        return seed
    old = previous or seed
    scan_label = urlsplit(TURNER).hostname+' (edition review)'
    if old.get('checked') == day and old['sources'] == seed['sources']:
        # Recheck just the reviewed scan on upgrade. Do not retry separate
        # access failures or discard warnings for unrelated sources.
        if old.get('scanEdition') == TURNER_DIGEST or scan_label not in old.get('warnings', []):
            return old
        previous_warnings = [w for w in old['warnings'] if w != scan_label]
        records = [(code,p) for code,people in seed['rows'].items() for p in people
                   if p['url'].partition('#')[0] == TURNER and day <= p['reviewBy']]
        if not records:return old
        try:
            if not edition_present(reader(TURNER),records,{}):
                previous_warnings.append(scan_label)
        except Exception as exc:
            previous_warnings.append(urlsplit(TURNER).hostname+' ('+issue(exc)+')')
        return dict(old, warnings=previous_warnings, scanEdition=TURNER_DIGEST)
    groups = defaultdict(lambda: defaultdict(list))
    rows = defaultdict(list)
    for code, people in seed['rows'].items():
        for p in people:
            if day > p['reviewBy']:
                continue
            url = p['url'].partition('#')[0]
            groups[urlsplit(url).hostname][url].append((code, p))
            rows[code].append(p)
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']

    def check(item):
        host, urls = item
        warnings = []
        for url, records in urls.items():
            try:
                if not edition_present(reader(url), records, geo):
                    warnings.append(host+' (edition review)')
            except Exception as exc:
                reason = issue(exc)
                warnings.append(host+' ('+reason+')')
                if reason in ('HTTP 401','HTTP 403','HTTP 429','SSLError','ConnectionError'):
                    break
        return warnings

    with ThreadPoolExecutor(3) as pool:
        warnings = [w for group in pool.map(check, groups.items()) for w in group]
    result = dict(_package(rows, day, warnings), sources=seed['sources'], scanEdition=TURNER_DIGEST)
    if not result['rows']:
        result['expired'] = True
    return result
