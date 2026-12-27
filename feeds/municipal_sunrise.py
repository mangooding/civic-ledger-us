"""Kansas county canvasses. A vote total or budget notice never verifies a current office.

Retain a named, individually reviewed result only inside its original term.
The reviewed date is not advanced on a daily replay. Write-in totals without
a name and unresolved ties are excluded in the source transcription.
"""
from datetime import date
import json

from hashlib import sha256
from .http_client import issue
from .municipal_mayor import ROOT, _package, _read, _key
from .municipal_wheat import _document


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_sunrise.json').read_bytes())
    if day == seed['checked']:
        return seed
    if previous and previous.get('checked') == day and previous.get('sources') == seed['sources']:
        return previous
    rows = {}
    for code, people in seed['rows'].items():
        for p in people:
            election = p['evidence'] == 'election' and p['since'] <= day <= p['end']
            notice = p['evidence'] == 'directory' and day <= p['reviewBy']
            if p['checked'] <= day and (election or notice):
                rows.setdefault(code, []).append(p)
    warnings = []
    ballots = {}
    for code, people in rows.items():
        for p in people:
            if p['evidence'] in ('election','directory'):
                ballots.setdefault(p['url'].partition('#')[0], []).append((code, p))
    for url, group in ballots.items():
        county = 'KS ' + group[0][0][1:6]
        try:
            raw = reader(url)
            digest = seed['digests'].get(url)
            if digest:
                if sha256(raw).hexdigest() != digest:
                    warnings.append(county + ' (edition review)')
            else:
                # The Pawnee return was transcribed from the public text index.
                # Verify the docket, office and name within each race.
                body = _key(_document(raw))
                for code, p in group:
                    label = _key(seed['towns'][code] + p['title'].replace('Township', 'TWP'))
                    start = body.find(label)
                    after = body[start + len(label):]
                    office = after.split('twptrustee')[0].split('twptreasurer')[0]
                    if start < 0 or _key(p['name']) not in office:
                        warnings.append(county + ' (office review)')
                        break
        except Exception as exc:
            warnings.append(county + ' (' + issue(exc) + ')')
    result = dict(_package(rows, day, warnings), sources=seed['sources'], towns=seed['towns'])
    if not result['rows']:
        result['expired'] = True
    return result
