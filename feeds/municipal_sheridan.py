"""Sheridan County, ND. Sheet1 labels the township table as 2026 officers.

Only the 15 township panels below row 46 were transcribed. The three cities
and the separate county commission table do not belong in this feed. The
workbook's modification time is neither a term start nor an expiration date.
"""
from datetime import date, timedelta
from hashlib import sha256
import json

from .http_client import issue
from .municipal_mayor import ROOT, _package, _read


INDEX = 'https://www.co.sheridan.nd.us/contact-us'
URL = 'https://www.co.sheridan.nd.us/image/cache/Township_City_Officers_Complete.xlsx'


def refresh(previous, day, reader=_read):
    """Revalidate the reviewed edition. A new workbook requires panel review."""
    today = date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_sheridan.json').read_bytes())
    if seed['checked'] == day:
        return seed
    if (previous and previous.get('checked') == day
            and previous.get('digests') == seed['digests']):
        return previous
    old = previous or seed
    warnings = []
    try:
        raw = reader(URL)
        valid = raw.startswith(b'PK') and sha256(raw).hexdigest() == seed['digests'][URL]
        if not valid:
            warnings.append(URL + ' (edition review)')
    except Exception as exc:
        valid = False
        warnings.append(URL + ' (' + issue(exc) + ')')

    # Only an identical workbook can advance the checked date. Never carry
    # a 2026 annual listing into the next calendar year as current evidence.
    cutoff = (today - timedelta(days=30)).isoformat()
    rows = {}
    for code, group in (seed if valid else old)['rows'].items():
        for person in group:
            if day > person['reviewBy'] or (not valid and person['checked'] < cutoff):
                continue
            updated = dict(person)
            if valid:
                updated['checked'] = day
            if not valid or today.year != 2026:
                updated['evidence'] = 'directory'
            rows.setdefault(code, []).append(updated)
    result = dict(_package(rows, day, warnings, seed['digests']), sources=[URL])
    if not rows:
        result['expired'] = True
    return result
