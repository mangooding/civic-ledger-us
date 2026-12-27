"""County township officers in Iowa and Minnesota.

An official directory can corroborate an individual election record. It does
not turn the rest of a ballot into a board roster. Undated old editions stay
provisional even when downloaded successfully. Never collect address columns.
"""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
import json
import re

from feeds.directory_checks import already_read
from .municipal_mayor import ROOT, _key, _name, _package, _read
from .municipal_prairie import _iowa, _town
from .http_client import issue

HTML = {'19163': 'Scott', '19189': 'Winnebago'}


def _cards(url, raw, codes, geo, day):
    county = HTML[codes[0][1:6]]
    by_name = {_town(geo[c]['stem']): c for c in codes}
    rows = defaultdict(list)
    limit = (date.fromisoformat(day) + timedelta(days=90)).isoformat()
    for town, name, title, year in _iowa(raw.decode('utf-8'), county):
        town = town.replace('Cody (LeClaire)', 'Le Claire')
        code = by_name.get(_town(town))
        if not code or title not in ('Clerk', 'Trustee'):
            continue
        if not year and county == 'Scott':
            continue
        if year and not int(day[:4]) <= int(year) <= int(day[:4]) + 3:
            continue
        if re.search(r'(?i)\b(vacant|vacancy|unknown|address|phone|position|seat|none|pending|contact)\b', name):
            continue
        name = _name(name)
        if not name or not re.fullmatch(r"[A-Za-z][A-Za-z .,’'-]{1,62}", name) or len(name.split()) < 2:
            continue
        role = 'board' if title == 'Trustee' else 'clerk'
        person = dict(name=name, title='Township '+title, role=role,
                      url=url, checked=day, reviewBy=limit)
        if year:
            person['end'] = year + '-12-31'
            person['reviewBy'] = min(person['end'], limit)
        if person not in rows[code]:
            rows[code].append(person)
    if set(rows) != set(codes):
        raise ValueError('incomplete township table')
    for group in rows.values():
        count = Counter(p['role'] for p in group)
        if count['board'] > 3 or count['clerk'] > 1:
            raise ValueError('extra offices')
    return rows


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_glacier.json').read_bytes())
    old = previous or seed
    if old['checked'] == day and not any(w.startswith(('27043 ', '27157 ')) for w in old.get('warnings',[])):
        return old
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    dated = seed['digests']
    by_url = defaultdict(list)
    for code, group in seed['rows'].items():
        by_url[group[0]['url']].append(code)

    def update(url):
        codes = by_url[url]
        keep = {c: [p for p in old['rows'].get(c, [])
                    if p['reviewBy'] >= day and p.get('end', day) >= day
                    and p.get('endYear', 9999) >= int(day[:4])] for c in codes}
        keep = {c: ps for c, ps in keep.items() if ps}
        if already_read(old, day, url, codes[0][1:6]+' ', keep):
            return keep, None
        try:
            raw = reader(url)
            if codes[0][1:6] in HTML:
                result = _cards(url, raw, codes, geo, day)
                if any(len(result[c]) < len(ps) for c, ps in keep.items()):
                    raise ValueError('check vacancies')
                return result, None
            if not raw.startswith(b'%PDF'):
                raise ValueError('missing county document')
            # Indexed transcriptions have no original file digest. A changed
            # edition, including a changed layout, requires seat-level review.
            if url not in dated or sha256(raw).hexdigest() != dated[url]:
                from .edition_checks import check_pdf
                records=[(c,p) for c,g in keep.items() for p in g]
                if not check_pdf(raw,records,geo):return keep, 'verify county edition'
            if not keep:
                return {}, 'review expired'
            # A stable binary confirms the reviewed publication, not a
            # current term. Leave checked, reviewBy and evidence unchanged.
            return keep, None
        except Exception as exc:
            return keep, issue(exc)

    rows, warnings = {}, []
    with ThreadPoolExecutor(4) as pool:
        for url, (group, failure) in zip(by_url, pool.map(update, by_url)):
            rows.update(group)
            if failure:
                warnings.append(by_url[url][0][1:6]+' ('+failure+')')
    out = dict(_package(rows, day, warnings, dated), sources=seed['sources'])
    if not rows:
        out['expired'] = True
    return out
