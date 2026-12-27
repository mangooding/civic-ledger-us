"""Kansas township budget notices and governing body roll calls archived by the Department of Administration.

Record when each person appeared on the hearing notice or roll call.
An unchanged archive does not establish continued service.
"""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from time import sleep
from zipfile import ZipFile

from .http_client import issue
from .municipal_mayor import ROOT, _read, _package


def _matches(data, proof):
    if 'pdf' in proof:
        return data.startswith(b'%PDF') and sha256(data).hexdigest() == proof['pdf']
    # Compare only the complete XML sheets, references and string table
    # supporting the reviewed office. Never execute workbook code or formulas.
    with ZipFile(BytesIO(data)) as doc:
        for key, digest in proof.items():
            if doc.getinfo(key).file_size > 1_000_000:
                return False
            if sha256(doc.read(key)).hexdigest() != digest:
                return False
        return bool(proof)


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_sunland.json').read_bytes())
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
        size = min(8, len(codes))
        offset = (today - date.fromisoformat(seed['checked'])).days - 1
        first = (size * offset) % len(codes)
        for code in (codes + codes)[first:first + size]:
            try:
                url = rows[code][0]['url'].split('#')[0]
                data = reader(url)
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
