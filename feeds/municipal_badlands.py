"""Bounded rechecks of county township rosters in South Dakota."""
from collections import defaultdict
from datetime import date, timedelta
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import _key, _package, _read, ROOT
from .municipal_summit import text


def _matches(body, people):
    content = _key(text(body))
    town = _key(people[0]['url'].rsplit('/', 1)[-1])
    if town == 'stongetownshipboard':
        return ('stongetownshipboard' in content and 'townshipboardmembers' in content
                and all(_key(p['name']) in content.split('townshipboardmembers', 1)[1]
                        for p in people))
    if town + 'township' not in content:
        return False
    section = content.split(town + 'township', 1)[1]
    return all(_key(p['name'] + p['title'].removeprefix('Township ')) in section
               for p in people)


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT / 'data/municipal_badlands.json').read_bytes())
    if day == seed['checked']:
        return seed
    old = previous or seed
    if old.get('checked') == day and old.get('sources') == seed['sources']:
        return old
    rows, warnings = defaultdict(list), set()
    blocked = {}
    for code, people in seed['rows'].items():
        url = people[0]['url']
        # A dated, signed legal notice corroborates only that year's office.
        # The archived notice cannot renew its own verification on a later fetch.
        if people[0].get('corroborationOnly'):
            if day <= people[0]['reviewBy']:
                rows[code] = people
            continue
        host = urlsplit(url).hostname
        if host not in blocked:
            try:
                body = reader(url)
            except Exception as exc:
                blocked[host] = issue(exc)
            else:
                if _matches(body, people):
                    rows[code] = [dict(p, checked=day, indexedRoll=False,
                                       reviewBy=(today + timedelta(days=30)).isoformat())
                                  for p in people]
                    continue
                warnings.add(host + ' (roster changed)')
                continue
        warnings.add(host + ' (' + blocked[host] + ')')
        held = [p for p in old['rows'].get(code, [])
                if p['url'] == url and p['reviewBy'] >= day]
        if held:
            rows[code] = held
    result = dict(_package(rows, day, sorted(warnings)), sources=seed['sources'])
    if not rows:
        result['expired'] = True
    return result
