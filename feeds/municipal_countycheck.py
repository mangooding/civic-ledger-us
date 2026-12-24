"""Peoria County Clerk's 2026–27 Officials and Services Directory.

Only supply a current office when the county's same township, title and
name independently corroborate one Lincoln election entry. Do not treat
the individually checked subset as a complete township board.
"""
from hashlib import sha256
from io import BytesIO
import json
import re

from .municipal_mayor import ROOT, Directory, _key, _package, _read

BOOK = 'https://www.peoriacounty.gov/DocumentCenter/View/295/Peoria-County---at-Your-Service-PDF'
HEADINGS = {'board':'Trustee', 'clerk':'Clerk', 'supervisor':'Supervisor'}


def _confirm(raw, original, day):
    from pypdf import PdfReader
    pages = [p.extract_text() or '' for p in PdfReader(BytesIO(raw)).pages]
    first = _key(' '.join(pages[:3]))
    if 'peoriacounty' not in first or '20262027' not in first:
        raise ValueError('unreviewed directory edition')
    directory = Directory(day)
    selected = {}
    for code, entries in original.items():
        place = directory.geo[code]
        if place['counties'] != ['17143'] or place['kind'] != 'township':
            raise ValueError('jurisdiction mismatch')
        labels = [_key(x) for x in (place['stem'], place['name'])]
        for page in pages:
            if 'townshipofficials' not in _key(page):
                continue
            active = False
            for line in page.splitlines():
                label = _key(line)
                if label in labels:
                    active = True
                if not active:
                    continue
                if 'townshipboardmeeting' in label:
                    break
                if ':' not in line:
                    continue
                role, name = map(_key, line.split(':',1))
                for p in entries:
                    if role == _key(HEADINGS[p['role']]) and name == _key(p['name']):
                        selected.setdefault(code,{})[(name,role)] = dict(p, checked=day)
    return {c:list(q.values()) for c,q in selected.items() if q}


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT/'data/municipal_countycheck.json').read_bytes())
    prior = previous or seed
    if day > '2027-12-31':
        return dict(_package({},day), sources=[BOOK], expired=True)
    if prior.get('checked')==day and not prior.get('warnings'):
        return prior
    warnings = []
    digests = dict(prior.get('digests',{}))
    rows = prior['rows']
    try:
        raw = reader(BOOK)
        digest = sha256(raw).hexdigest()
        if digest == digests.get(BOOK):
            rows = {c:[dict(p,checked=day) for p in group] for c,group in rows.items()}
        else:
            found = _confirm(raw,seed['rows'],day)
            if not found:
                raise ValueError('unrecognized county table')
            rows = found
            digests[BOOK] = digest
        if sum(map(len,rows.values())) < sum(map(len,seed['rows'].values())):
            warnings.append('Peoria township roles changed')
    except Exception as exc:
        warnings.append(f'Peoria County IL ({type(exc).__name__})')
    return dict(_package(rows,day,warnings,digests),sources=[BOOK])
