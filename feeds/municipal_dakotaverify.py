"""Dated South Dakota township directories, not evidence of current tenure.

Yankton 2025 has two chairmen for Turkey Valley. Neither is assigned the
chair. Mission Hill already has a separate town directory, so the township
sheet is not mixed into it. The Day County 2026 directory index omits an
unambiguous title for one Bristol entry. Do not infer it from row order.
"""
from datetime import date
from hashlib import sha256
from io import BytesIO
import re
import json
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _read, _package
from .http_client import issue


def matches(raw, url, people):
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF'):
        return False
    pages = PdfReader(BytesIO(raw)).pages
    if len(pages) != 1:
        return False
    town = urlsplit(url).path.split('/')[-1].split('.')[0]
    text = pages[0].extract_text(extraction_mode='layout')
    if not re.search(r'(?i)\b'+town+r'\s+TWP\b', text):
        return False
    lines = [' '.join(s.lower().split()) for s in text.splitlines() if s.strip()]
    for person in people:
        hits = [s for s in lines if person['name'].lower() in s]
        if len(hits) != 1:
            return False
        line = hits[0]
        if person['role'] == 'chair' and 'chm' not in line:
            return False
        if person['role'] == 'board' and any(k in line for k in ('clerk','treasurer','chm')):
            return False
        if person['role'] in ('clerk','treasurer') and person['role'] not in line:
            return False
    return True


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT/'data/municipal_dakotaverify.json').read_bytes())
    old = previous or seed
    today = date.fromisoformat(day)
    if reader is _read and day == old['checked']:
        return old
    hold = set(old.get('hold', []))
    warnings = []
    active = {c: people for c, people in seed['rows'].items()
              if seed['checked'] <= day <= people[0]['reviewBy']}
    for url, digest in seed['digests'].items():
        if not any(ps[0]['url'].partition('#')[0] == url for ps in active.values()):
            continue
        try:
            if sha256(reader(url)).hexdigest() != digest:
                hold.add(url)
            else:
                hold.discard(url)
        except Exception as exc:
            warnings.append('Yankton (' + issue(exc) + ')')
    # The Day County server refused the initial read. Check one indexed PDF
    # per rotation. A new response requires review, never an automatic upgrade.
    indexed = sorted({ps[0]['url'].partition('#')[0] for ps in active.values()
                      if ps[0].get('indexedRoll')})
    if indexed:
        n = (today - date.fromisoformat(seed['checked'])).days
        if n and n % 7 == 0:
            url = indexed[(n//7-1) % len(indexed)]
            try:
                raw = reader(url)
                people = next(group for group in active.values()
                              if group[0]['url'].partition('#')[0] == url)
                if matches(raw, url, people):
                    hold.discard(url)
                else:
                    hold.add(url)
            except Exception as exc:
                warnings.append('Day County (' + issue(exc) + ')')
        else:
            warnings.extend(w for w in old.get('warnings',[]) if w.startswith('Day County ('))
    for url in sorted(hold):
        warnings.append(urlsplit(url).hostname + ' (edition review)')
    rows = {c: people for c, people in active.items()
            if people[0]['url'].partition('#')[0] not in hold}
    return dict(_package(rows, day, warnings, seed['digests']), sources=seed['sources'],
                hold=sorted(hold), expired=not rows)
