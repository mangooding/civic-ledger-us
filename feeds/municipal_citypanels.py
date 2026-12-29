"""Municipal office panels reviewed by place, office and district.

The roster and the complete reviewed section must both match. No address,
phone number, biography or embedded application state is republished.
"""
from collections import defaultdict
from datetime import date
import json
import re
from urllib.parse import urlsplit

from .directory_checks import sources
from .edition_checks import edition_matches
from .http_client import issue
from .municipal_deskroll import clean, reviewed_section
from .municipal_mayor import ROOT, _package, _plain, _read


def office_panel(raw, url, edition):
    if not raw or len(raw) > 6_000_000:
        return ''
    if urlsplit(url).hostname == 'kamascityut.gov':
        # The visible Kamas page is hydrated from literal HTML strings.
        # Decode only published text cards. Never run embedded scripts.
        heading = 'Mayor' if url.endswith('/mayor') else 'City Council'
        if not clean(raw).startswith(heading+' | City of Kamas '):
            return ''
        cards = re.findall(r'"html":\d+\},("(?:[^"\\]|\\.)*")', raw.decode('utf8', 'replace'))
        sections = [_plain(json.loads(item)) for item in cards]
        if not sections or sections[0] != heading:
            return ''
        return 'City of Kamas\n'+'\n'.join(sections)
    return reviewed_section(clean(raw), edition)


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT/'data/municipal_citypanels.json').read_bytes())
    editions = seed['editions']
    old = previous or seed
    if reader is _read and old.get('checked') == day and old.get('editions') == editions:
        return old
    today = date.fromisoformat(day)
    rows = defaultdict(list)
    warnings = []
    stopped = set()
    held = sources(old['rows'])
    for url, records in sources(seed['rows']).items():
        edition = editions[url]
        host = urlsplit(url).hostname
        label = host+urlsplit(url).path
        if not edition['reviewed'] <= day <= edition['until']:
            warnings.append(label+' (edition expired)')
            continue
        error = 'retained after host failure'
        if host not in stopped:
            try:
                raw = reader(url)
            except Exception as exc:
                error = issue(exc)
                if error in ('HTTP 401', 'HTTP 403', 'HTTP 429', 'SSLError', 'ConnectionError'):
                    stopped.add(host)
            else:
                try:
                    text = office_panel(raw, url, edition)
                except ValueError:
                    text = ''
                if not edition_matches(edition, text, records, day):
                    warnings.append(label+' (office review)')
                    continue
                error = None
        if error:
            warnings.append(label+' ('+error+')')
            # Preserve the last actual observation only for this edition.
            records = held[url] if old.get('editions', {}).get(url) == edition else []
        for code, p in records:
            if not p['checked'] <= day <= p['reviewBy']:
                continue
            if p.get('endYear', 9999) < today.year or p.get('termEnd', '9999') <= day:
                continue
            rows[code].append(p if error or p.get('evidence') else dict(p, checked=day))
    result = _package(rows, day, warnings)
    return dict(result, sources=seed['sources'], editions=editions, expired=not result['rows'])
