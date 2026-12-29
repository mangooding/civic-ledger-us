"""Named public officers transcribed from county township directories.

The seed contains the office columns only. An archived directory is a lead.
The only corroborated entries have either an exact, unexpired Minnesota state
election match or a second Fayette County roster with a named term end.
Daily text checks detect changed publications. They cannot extend an office.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import re
from urllib.parse import urlsplit

from .county_documents import download
from .edition_checks import page_text
from .http_client import issue
from .municipal_mayor import ROOT, _key, _package


def _text(blob):
    if not blob.startswith(b'%PDF-'):
        return page_text(blob)
    from pypdf import PdfReader
    pages = PdfReader(BytesIO(blob)).pages
    if not 1 <= len(pages) <= 100:
        raise ValueError('document size')
    return '\n'.join(p.extract_text() for p in pages)


def _review(blob, records):
    """Check one file against its own township and person markers only."""
    text = _text(blob)
    if re.search('access denied|just a moment|page not found|verify you are human',
                 text[:900], re.I) or not re.search(r'\btownships?\b', text, re.I):
        return False
    plain = _key(text)
    for town, name, end in records:
        # A section may contain contact columns or a two-township PDF spread.
        unit = _key(town)
        person = _key(name)
        if not any(person in plain[m.start():m.end()+1900]
                   for m in re.finditer(re.escape(unit), plain)):
            return False
        if end:
            year, month, day = end.split('-')
            term = f'{month}/{day}/{year[-2:]}'
            if not any(_key(term) in plain[m.end():m.end()+105]
                       for m in re.finditer(re.escape(person), plain)):
                return False
    return True


def refresh(previous, day, reader=download):
    seed = json.loads((ROOT / 'data/municipal_localroutes.json').read_bytes())
    if day == seed['checked']:
        return seed
    old = previous or {}
    if old.get('checked') == day and old.get('sources') == seed['sources']:
        return old
    rows, groups = {}, defaultdict(lambda: defaultdict(list))
    for code, people in seed['rows'].items():
        for p in people:
            if not p['checked'] <= day <= min(p['reviewBy'], p.get('end', day)):
                continue
            rows.setdefault(code, []).append(p)
            town = seed['towns'][code]
            url = p['url']
            groups[urlsplit(url).hostname][url].append((town, p['name'], None))
            # Election results are already refreshed by the statewide feed.
            support = p.get('support') or p.get('otherDocument')
            if support and support.get('evidence') != 'election':
                url = support['url'].split('#')[0]
                groups[urlsplit(url).hostname][url].append((town, p['name'], p['end']))

    def check(host):
        failures = []
        for url, records in groups[host].items():
            try:
                if not _review(reader(url), records):
                    failures.append('edition review')
            except Exception as exc:
                error = issue(exc)
                failures.append(error)
                if error in ('HTTP 401', 'HTTP 403', 'HTTP 429'):
                    break
        return host + ' (' + ', '.join(dict.fromkeys(failures)) + ')' if failures else None

    with ThreadPoolExecutor(4) as pool:
        warnings = [w for w in pool.map(check, sorted(groups)) if w]
    result = dict(_package(rows, day, warnings), sources=seed['sources'])
    if not result['rows']:
        result['expired'] = True
    return result
