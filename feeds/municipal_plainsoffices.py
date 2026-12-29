"""Dated public records for Nebraska townships and Reno County, Kansas.

A budget form can name officials at filing, but cannot certify a current
incumbent. The Kansas clerk list is from the preceding election cycle.
Preserve those dates, even when the source is successfully read again.
"""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from time import sleep

from .http_client import issue
from .municipal_mayor import ROOT, _read, _package


def _same_reno_edition(body, names):
    from pypdf import PdfReader
    doc = PdfReader(BytesIO(body))
    if not 1 <= len(doc.pages) <= 24:
        return False
    text = ' '.join(' '.join(p.extract_text() for p in doc.pages).split()).casefold()
    return ('reno county township officers' in text and 'revised 10/18/2024' in text
            and all('clerk ' + name.casefold() in text for name in names))


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_plainsoffices.json').read_bytes())
    if day == seed['checked'] and reader is _read:
        return seed
    old = previous or {}
    if old.get('sources') != seed['sources']:
        old = {}
    if old.get('checked') == day:
        return old
    groups = {}
    for code, people in seed['rows'].items():
        if people[0]['checked'] <= day <= people[0]['reviewBy']:
            source = 'Reno' if code.startswith('s20155') else code
            groups.setdefault(source, {})[code] = people
    failures = {k: v for k, v in old.get('failures', {}).items() if k in groups}
    held = set(old.get('held', ())) & groups.keys()
    # Limit traffic on the state archive. Rotate all packets, including
    # quarantined editions, so a restored file is eventually checked again.
    codes = sorted(set(groups) - {'Reno'})
    size = min(5, len(codes))
    offset = (today - date.fromisoformat(seed['checked'])).days - 1
    start = (size * offset) % max(1, len(codes))
    queue = (['Reno'] if 'Reno' in groups else []) + (codes + codes)[start:start + size]
    for source in queue:
        roster = groups[source]
        url = next(iter(roster.values()))[0]['url'].split('#')[0]
        try:
            body = reader(url, limit=12_000_000) if reader is _read else reader(url)
            if not body.startswith(b'%PDF-'):
                raise ValueError('unexpected response')
            if source == 'Reno':
                valid = _same_reno_edition(body, [v[0]['name'] for v in roster.values()])
            else:
                valid = sha256(body).hexdigest() == seed['digests'][source]['pdf']
            if valid:
                held.discard(source)
                failures.pop(source, None)
            else:
                held.add(source)
                failures[source] = 'edition review'
        except Exception as exc:
            failures[source] = issue(exc)
            if source != 'Reno' and failures[source] in ('HTTP 403', 'HTTP 429'):
                break
        if reader is _read:
            sleep(.6)
    rows = {c: p for k, roster in groups.items() if k not in held for c, p in roster.items()}
    warnings = [k + ' (' + failures[k] + ')' for k in sorted(failures)]
    result = dict(_package(rows, day, warnings, seed['digests']), sources=seed['sources'],
                  failures=failures, held=sorted(held))
    if not rows:
        result['expired'] = not groups
    return result
