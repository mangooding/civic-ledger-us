"""Grant County historical township directory and dated town proceedings.

The road department links to an older edition. A later retrieval date alone
does not establish who held office after the township's annual meeting.
"""
from datetime import date
from hashlib import sha256
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _package, _read


def publication(raw):
    """Read the PDF that the county links from the Township Officers heading."""
    text = raw.decode('utf8', 'replace').replace(r'\/', '/')
    headings = re.findall(
        r'\b(et_pb_text_\d+)\b[^>]*>\s*<div[^>]*>\s*<h3>\s*Township Officers\s*</h3>',
        text, re.I)
    if len(headings) != 1:
        return None
    links = re.findall(r'"class":"([^"]+)","url":"([^"]+)"', text)
    urls = [v for k, v in links if k == headings[0]]
    return urls[0] if len(urls) == 1 else None


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_dakotaridge.json').read_bytes())
    if day == seed['checked']:
        return seed
    if (previous and previous.get('checked') == day
            and previous.get('digests') == seed['digests']):
        return previous
    index, document, *notices = seed['sources']
    warnings = []
    try:
        if publication(reader(index)) != document:
            warnings.append(index + ' (edition review)')
    except Exception as exc:
        warnings.append(index + ' (' + issue(exc) + ')')
    try:
        raw = reader(document)
        if not raw.startswith(b'%PDF') or sha256(raw).hexdigest() != seed['digests'][document]:
            warnings.append(document + ' (edition review)')
    except Exception as exc:
        warnings.append(document + ' (' + issue(exc) + ')')
    # Keep the original observation date. An altered publication is never used
    # to silently update the names, titles, or evidence of an earlier term.
    rows = {c: [p for p in ps if p.get('evidence') == 'directory'
                and p['checked'] <= day <= p['reviewBy']]
            for c, ps in seed['rows'].items()}
    rows = {c: ps for c, ps in rows.items() if ps}
    # Recent board proceedings support only explicit signatories and members.
    for link in notices:
        group = [(c, ps) for c, ps in seed['rows'].items() if ps[0]['url'] == link]
        if len(group) != 1:
            raise ValueError('town proceedings require one jurisdiction')
        code, people = group[0]
        if not all(p['checked'] <= day <= p['reviewBy'] for p in people):
            continue
        try:
            from .municipal_direct import visible
            from .municipal_mayor import _key
            text = visible(reader(link))
            parts = seed['minutes'][code]
            if not all(_key(item) in text for item in parts) or not all(
                    any(_key(p['name']) in _key(item) for item in parts) for p in people):
                warnings.append(link + ' (office review)')
                continue
            rows[code] = people
        except Exception as exc:
            warnings.append(link + ' (' + issue(exc) + ')')
            rows[code] = people
    result = dict(_package(rows, day, warnings, seed['digests']), sources=seed['sources'])
    if not rows:
        result['expired'] = True
    return result
