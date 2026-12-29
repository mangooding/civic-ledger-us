"""Township officers listed on Nebraska Auditor of Public Accounts budget forms.

Read the two official columns only. Never include the preparer or contact data.
An unchanged archive does not establish continued service.
"""
from datetime import date
from hashlib import sha256
import json
from time import sleep

from .http_client import issue
from .municipal_mayor import ROOT, _read, _package


def _matches(data, proof):
    return data.startswith(b'%PDF-') and sha256(data).hexdigest() == proof['pdf']


def refresh(previous, day, reader=_read):
    return check_packets(previous, day, reader, 'platteroll', 5, 12_000_000)


def check_packets(previous, day, reader, source, batch, limit):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT / f'data/municipal_{source}.json').read_bytes())
    if day == seed['checked']:
        return seed
    old = previous or {}
    if old.get('checked') == day and old.get('sources') == seed['sources']:
        return old
    rows = {}
    for code, group in seed['rows'].items():
        usable = [p for p in group if p['checked'] <= day <= p['reviewBy']]
        if usable:
            rows[code] = usable
    # One state archive hosts the whole collection. Rotate bounded daily
    # reads and retain earlier failures until their source is checked again.
    codes = sorted(rows)
    failures = {c: message for c, message in old.get('failures', {}).items()
                if c in rows and old.get('sources') == seed['sources']}
    if codes:
        size = min(batch, len(codes))
        offset = (today - date.fromisoformat(seed['checked'])).days - 1
        first = (size * offset) % len(codes)
        for code in (codes + codes)[first:first + size]:
            try:
                url = rows[code][0]['url'].split('#')[0]
                data = reader(url, limit=limit) if reader is _read else reader(url)
                if _matches(data, seed['digests'][code]):
                    failures.pop(code, None)
                else:
                    failures[code] = 'edition review'
            except Exception as exc:
                failures[code] = issue(exc)
                if failures[code] in ('HTTP 403', 'HTTP 429'):
                    break
            if reader is _read:
                sleep(.6)
    warnings = [c + ' (' + failures[c] + ')' for c in sorted(failures)]
    result = dict(_package(rows, day, warnings), sources=seed['sources'], failures=failures)
    if not result['rows']:
        result['expired'] = True
    return result
