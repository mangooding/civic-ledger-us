"""Harvey County Election Office, cities table, page 4 of the 2026 edition."""
from datetime import date
from hashlib import sha256
import json

from .municipal_mayor import ROOT,_read,_package
from .http_client import issue

URL='https://www.hvcoksvote.gov/_files/ugd/4d48e8_4cf6757134534da8adfe1ba7863174a0.pdf'

def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_harvey.json').read_bytes())
    if day>'2026-12-31':return dict(_package({},day),expired=True,sources=[URL])
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous.get('attempted')==day:return previous
    warnings=[]
    try:
        raw=reader(URL)
        if not raw.startswith(b'%PDF') or sha256(raw).hexdigest()!=seed['digests'][URL]:
            return dict(_package({},day,['Harvey County (edition review)']),expired=True,attempted=day,sources=[URL])
    except Exception as exc:
        warnings.append('Harvey County ('+issue(exc)+')')
        if previous and previous.get('expired'):
            return dict(previous,warnings=warnings,attempted=day)
    return dict(_package(seed['rows'],day,warnings,seed['digests']),sources=[URL],attempted=day)
