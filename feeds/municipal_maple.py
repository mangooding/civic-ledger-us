"""Township office lists with reviewed page sections and bounded retention."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _package, _read
from .municipal_summit import text, witness


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_maple.json').read_bytes())
    if seed['checked'] == day:
        return seed
    if previous and previous.get('checked') == day and previous.get('digests') == seed['digests']:
        return previous
    groups = defaultdict(list)
    for code, people in seed['rows'].items():
        for p in people:
            groups[p['url']].append((code, p))

    def verify(url):
        entries = groups[url]
        current = [(c, p) for c, p in entries if day <= p['reviewBy']]
        if not current:
            return [], ''
        host = urlsplit(url).hostname
        try:
            body = reader(url)
        except Exception as exc:
            # Keep only unexpired previously seen offices on a network error.
            prior = previous or seed
            held = [(c, p) for c in {c for c, _ in current}
                    for p in prior['rows'].get(c, []) if p['url'] == url and day <= p['reviewBy']]
            return held, host + ' (' + issue(exc) + ')'
        try:
            digest = witness(text(body), [p['name'] for _, p in entries])
            if digest == seed['digests'][url]:
                return [(c, dict(p, checked=day)) for c, p in current], ''
        except ValueError:
            pass
        # A change of office, vacancy or replacement needs a fresh name/role check.
        return [], host + ' (roster changed)'

    rows = defaultdict(list)
    warnings = []
    with ThreadPoolExecutor(4) as pool:
        for group, warning in pool.map(verify, seed['sources']):
            if warning:
                warnings.append(warning)
            for code, person in group:
                rows[code].append(person)
    result = dict(_package(rows, day, warnings, seed['digests']), sources=seed['sources'])
    if not rows:
        result['expired'] = True
    return result
