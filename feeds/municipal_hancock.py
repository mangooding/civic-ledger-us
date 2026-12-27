"""Page-specific 2026 local government directory, Hancock County, Indiana.

The illustrated directory is a fixed edition. It supplements a council,
keeps the source for the original returns and never rolls into a new year.
"""
from hashlib import sha256
from datetime import date
import json

from .municipal_mayor import ROOT, _package, _read
from .http_client import issue

URL='https://celebratehancock.org/wp-content/uploads/Hancock-County-Directory-of-Government-Officials-Feb.-2026.pdf'


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_hancock.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if day>'2026-12-31':
        return dict(_package({},day,[]),sources=[URL],expired=True)
    if previous and day==previous.get('checked') and previous.get('digests')==seed['digests']:return previous
    warnings=[]
    try:
        raw=reader(URL,limit=15_000_000)
        if not raw.startswith(b'%PDF') or sha256(raw).hexdigest()!=seed['digests'][URL]:
            return dict(_package({},day,['Hancock County (edition review)']),sources=[URL],expired=True)
    except Exception as exc:
        warnings.append('Hancock County ('+issue(exc)+')')
    return dict(_package(seed['rows'],day,warnings,seed['digests']),sources=[URL])
