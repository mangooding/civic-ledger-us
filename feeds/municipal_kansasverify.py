"""Kansas FY 2026 township budget notices. The signature is historical evidence only."""
from datetime import date
import json
from time import sleep

from .http_client import issue
from .municipal_mayor import ROOT, _read, _package
from .municipal_sunridge import _matches


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT / 'data/municipal_kansasverify.json').read_bytes())
    if reader is _read and day == seed['checked']:
        return seed
    old = previous or {}
    if old.get('sources') != seed['sources']:
        old = {}
    if reader is _read and old.get('checked') == day:
        return old
    # Never treat the passage of another fiscal year or an unchanged PDF
    # as proof of incumbency. Revalidate only source integrity.
    rows = {c: [p for p in people if p['checked'] <= day <= p['reviewBy']]
            for c, people in seed['rows'].items()}
    rows = {c: ps for c, ps in rows.items() if ps}
    codes = sorted(rows)
    failures = {c: msg for c, msg in old.get('failures', {}).items() if c in rows}
    blocked = set(old.get('hold', ())).intersection(codes)
    if codes:
        size = min(6, len(codes))
        start = ((date.fromisoformat(day) - date.fromisoformat(seed['checked'])).days - 1) * size % len(codes)
        for c in (codes + codes)[start:start + size]:
            try:
                content = reader(rows[c][0]['url'].partition('#')[0])
                if _matches(content, seed['digests'][c]):
                    blocked.discard(c)
                    failures.pop(c, None)
                else:
                    blocked.add(c)
                    failures[c] = 'edition review'
            except Exception as exc:
                failures[c] = issue(exc)
                if failures[c] in ('HTTP 401', 'HTTP 403', 'HTTP 429'):
                    break
            if reader is _read:
                sleep(.75)
    for c in blocked:
        rows.pop(c, None)
    warnings = [c + ' (' + failures[c] + ')' for c in sorted(failures)]
    result = dict(_package(rows, day, warnings), sources=seed['sources'],
                  failures=failures, hold=sorted(blocked))
    if not result['rows']:
        result['expired'] = True
    return result
