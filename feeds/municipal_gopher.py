"""Minnesota county rosters, matched by state, county, government type and name.

Only explicit officeholders with a term in the source are included. A year-only
township listing is suppressed before the expiration year, since towns may hold
annual elections in March or November. City election years run through December
(Minn. Stat. 412.02). Month-only boundaries are suppressed from the first of
that month. No artificial start or end dates are assigned.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from copy import copy
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import re
import requests

from .municipal_mayor import ROOT, Directory, _clean, _key, _name, _package, _plain, _read


URL = {
    'Norman': 'https://cms8.revize.com/revize/normancounty/Documents%20Center/Department/Township%20Officers.pdf',
    'Pipestone': 'https://cms3.revize.com/revize/pipestonecomn/Document%20Center/Government/Department/Auditor/2026Officerstownship-city.pdf',
    'Swift': 'https://swiftcounty.gov/index.asp?SEC=7283B0CD-FCCB-4D37-BE20-F401CC9913A7',
    'SwiftCities': 'https://swiftcounty.gov/cityofficals',
    'Clearwater': 'https://clearwatercountymn.gov/vertical/sites/%7BD1BE6F66-A19E-4CC1-ADD8-8DF38E31F1E3%7D/uploads/Clearwater_County_Township_Directory2026.pdf',
    'Becker': 'https://www.beckercountymn.gov/dept/auditor_treasurer/twp_city_info.aspx?Entity=00&Info=OFF',
    'Clay': 'https://www.claycountymn.gov/277/Townships',
}
# These county publications are inaccessible to the live downloader. Keep
# only individually reviewed, unexpired entries, never advance checked dates.
MANUAL = {
    'Renville': 'https://www.renvillecountymn.gov/vidoc/city-and-township-officials/',
    'Murray': 'https://cms9files.revize.com/murraycounty/Government/township%20government/2026%20Township%20Officials%2003-23-26.pdf',
    'Cass': 'https://www.casscountymn.gov/DocumentCenter/View/567/All-Cass-County-Officials-PDF',
    'Benton': 'https://www.bentoncountymn.gov/DocumentCenter/View/7294/2026-Township-Contact-Information-PDF?bidId=',
    'Morrison': 'https://www.morrisoncountymn.gov/DocumentCenter/View/1146/2026-Elected-Officials?bidId=',
    'Meeker': 'https://meekercountymn.gov/DocumentCenter/View/9199/Township-and-City-Officers-Listing-10052026',
    'Stevens': 'https://www.stevenscountymn.gov/DocumentCenter/View/5016/2026-Township-and-City-Officers-list-PDF?bidId=',
}
TITLES = {
    'chair': 'Township Board Chair', 'board': 'Township Supervisor',
    'clerk': 'Clerk', 'treasurer': 'Treasurer', 'clerk_treasurer': 'Clerk/Treasurer',
    'mayor': 'Mayor', 'council': 'Council Member', 'vicechair': 'Township Board Vice Chair',
}


def _current(person, day):
    if person.get('reviewBy', day) < day:
        return False
    if person.get('termMonth'):
        return person['termMonth'] > day[:7]
    year = person['endYear']
    return year > int(day[:4]) or (year == int(day[:4]) and person['role'] in ('mayor', 'council'))


def _add(d, code, role, name, year, url, month=None):
    name = _name(name)
    if not code or not name or not re.fullmatch(r"""[\w.'’"() -]+""", name):
        return
    if re.search(r'\b(box|cell|fax|appointed|city|county|township|home|vacant|office|phone|street|address|position|appoint|supervisor|pending)\b', name, re.I):
        return
    if not re.fullmatch(r'20\d\d', year) or int(year) > int(d.day[:4]) + 6:
        return
    term = dict(endYear=int(year))
    if month:
        term['termMonth'] = f'{year}-{month}'
    if not _current(dict(term, role=role), d.day):
        return
    existing = next((p for p in d.rows[code] if _key(p['name']) == _key(name)), None)
    if existing:
        if {role, existing['role']} == {'clerk', 'treasurer'}:
            existing.update(role='clerk_treasurer', title=TITLES['clerk_treasurer'])
            if term['endYear'] < existing['endYear']:
                existing.update(term)
        if role != 'chair' or existing['role'] != 'board':
            return
        d.rows[code].remove(existing)
    person = d.add(code, name, role, TITLES[role], url)
    if person:
        person.update(term)


def _pages(blob):
    from pypdf import PdfReader
    for i, page in enumerate(PdfReader(BytesIO(blob)).pages, 1):
        yield i, [s.rstrip() for s in page.extract_text(extraction_mode='layout').splitlines() if s.strip()]


def _norman(d, blob):
    for page, lines in _pages(blob):
        url = URL['Norman'] + '#page=' + str(page)
        header = next((s for s in lines if re.match(r'^(Chairman|Mayor)\s{3}', s)), '')
        if not (('Supervisors' in header or 'Council' in header) and 'Clerk' in header and 'Treasurer' in header):
            raise ValueError('unexpected Norman roster columns')
        city = header.startswith('Mayor')
        roles = ('mayor', 'council', 'clerk', 'treasurer') if city else ('chair', 'board', 'clerk', 'treasurer')
        columns = [0] + [header.index(x)-7 for x in ('Council' if city else 'Supervisors', 'Clerk', 'Treasurer')] + [210]
        code = None
        for j, line in enumerate(lines):
            if re.fullmatch(r"[A-Za-z][A-Za-z' -]{1,30}", line):
                code = d.match('MN', line, 'city' if city else 'township', 'Norman')
            if not code or not j or 'term:' not in line.lower():
                continue
            for role, a, b in zip(roles, columns, columns[1:]):
                m = re.fullmatch(r'End of Term:\s*(?:(0[1-9]|1[0-2])/)?(20\d\d)', _clean(line[a:b]), re.I)
                if m:
                    _add(d, code, role, _clean(lines[j-1][a:b]), m[2], url, m[1])


def _swift(d, blob, cities=False):
    html = blob.decode('utf-8')
    marker = 'City Officials - Swift County, MN' if cities else 'Swift County Township Officials'
    if marker not in html:
        raise ValueError('unexpected Swift roster')
    url = URL['SwiftCities' if cities else 'Swift']
    for section in re.split('<h2[^>]*>', html, flags=re.I):
        label, _, body = section.partition('</h2>')
        label = _plain(label)
        if cities and label.startswith('City of '):
            code = d.match('MN', label.removeprefix('City of '), 'city', 'Swift')
            roles = {'Mayor': 'mayor', 'Council Member': 'council'}
        elif not cities and label.endswith(' Township'):
            code = d.match('MN', label, 'township', 'Swift')
            roles = {'Chair': 'chair', 'Super': 'board', 'Clerk': 'clerk', 'Treasurer': 'treasurer',
                     'Clerk/Treasurer': 'clerk_treasurer', 'Treasurer/Clerk': 'clerk_treasurer'}
        else:
            continue
        for row in re.findall('<tr.*?</tr>', body, re.S | re.I):
            cells = [_plain(c) for c in re.findall('<td.*?</td>', row, re.S | re.I)]
            if len(cells) == 3 and cells[0] in roles:
                _add(d, code, roles[cells[0]], cells[1], cells[2], url)


def _clearwater(d, blob):
    code = None
    roles = {'Chairman': 'chair', 'Supervisor': 'board', 'Clerk': 'clerk', 'Treasurer': 'treasurer',
             'Clerk/Treasurer': 'clerk_treasurer', 'Clerk/Treas': 'clerk_treasurer',
             'Mayor': 'mayor', 'Council Member': 'council'}
    for page, lines in _pages(blob):
        url = URL['Clearwater'] + '#page=' + str(page)
        for line in lines:
            if line.startswith(('Clearwater Soil', 'ZIP CODES')):
                code = None
            label = re.match(r'^([A-Z][A-Z ]+?)\s*–', line)
            if label:
                city = label[1].endswith(' CITY')
                code = d.match('MN', label[1].removesuffix(' CITY'), 'city' if city else 'township', 'Clearwater')
            term = re.search(r'\((20\d\d)\)$', line)
            office = re.match(r'^(Clerk/Treasurer|Clerk/Treas|Clerk|Treasurer|Supervisor|Chairman|Mayor|Council Member)\s+(.+)', line)
            if code and term and office:
                name = re.split(r'\s{2,}|\s+\d', office[2], maxsplit=1)[0]
                _add(d, code, roles[office[1]], name, term[1], url)


def _pipestone(d, blob):
    for page, lines in _pages(blob):
        url = URL['Pipestone'] + '#page=' + str(page)
        if not any('Chairman or Mayor' in s for s in lines):
            continue
        code = None
        for line in lines:
            fields = re.split(r'\s{2,}', line)
            if line.startswith('County Commissioners'):
                break
            if fields[0].endswith((' Township', ' Twp')) or fields[0].startswith('City of '):
                city = fields[0].startswith('City of ')
                label = fields[0].removeprefix('City of ').removesuffix(' Twp')
                code = d.match('MN', label, 'city' if city else 'township', 'Pipestone')
                if code and len(fields) >= 8:
                    for role, i in [('clerk', 1), ('treasurer', 3), ('mayor' if city else 'chair', 6)]:
                        name = re.sub(r'\s+\(20\d\d\)$', '', fields[i])
                        _add(d, code, role, name, fields[i+1].split(' ')[0], url)
                elif code and city and len(fields) == 7 and fields[2:4] == ['NA', 'NA']:
                    _add(d, code, 'mayor', fields[5], fields[6].split(' ')[0], url)
            if code:
                # Only the final column lists supervisors/council and years in parentheses.
                result = re.search(r"(?:^|\s{2,})(?:20\d\d\s+)?(?:Seat [A-Z0-9]: )?([A-Za-z.'’ -]+?)\s*\((20\d\d)\)", line[200:])
                if result:
                    _add(d, code, 'council' if city else 'board', _clean(result[1]), result[2], url)


def _becker_row(d, entity, title, name, start, end):
    roles = {'Chairperson': 'chair', 'Supervisor': 'board', 'Clerk': 'clerk', 'Treasurer': 'treasurer'}
    if title not in roles or not entity.endswith(' Twp') or not start <= d.day[:4] < end:
        return
    code = d.match('MN', entity.removesuffix(' Twp'), 'township', 'Becker')
    _add(d, code, roles[title], name, end, URL['Becker'])
    for p in d.rows.get(code, []):
        if p['name'] == name:
            p['startYear'] = int(start)


def _becker(d, blob):
    html = blob.decode('utf-8', errors='replace')
    for row in re.findall('<tr\\b.*?</tr>', html, re.S | re.I):
        cols = [_plain(c) for c in re.findall('<td\\b.*?</td>', row, re.S | re.I)]
        if len(cols) == 7:
            term = re.fullmatch(r'(20\d\d)\s*-\s*(20\d\d)', cols[6])
            if term:
                _becker_row(d, *cols[:3], term[1], term[2])


def _clay_row(d, label, names, terms):
    code = d.match('MN', label, 'township', 'Clay')
    roles = ('chair', 'board', 'board', 'treasurer', 'clerk')
    for role, name, term in zip(roles, names, terms):
        _add(d, code, role, name, term, URL['Clay'])


def _clay(d, blob):
    html = blob.decode('utf-8', errors='replace')
    for section in re.split(r'<table\b', html, flags=re.I)[1:]:
        table = section.split('</table>')[0]
        # Tables can have irregular markup. Require an explicit matching title
        # immediately preceding this table and all five labeled columns.
        before, sep, _ = html.partition(table)
        if not sep:
            continue
        label = re.search(r"([A-Za-z ]{2,32}) Township$", _plain(before[-300:].split('<table')[0]))
        if not label:
            continue
        rows = [[_plain(c).replace('\u200b', '') for c in re.findall(r'<t[dh]\b.*?</t[dh]>', row, re.S | re.I)]
                for row in re.findall(r'<tr\b.*?</tr>', table, re.S | re.I)]
        if len(rows) < 3 or rows[0] != ['Chairman', 'Supervisor', 'Supervisor', 'Treasurer', 'Clerk']:
            continue
        if len(rows[1]) == len(rows[2]) == 5:
            _clay_row(d, label[1].strip(), rows[1], [s.removeprefix('Term Limit: ') for s in rows[2]])


PARSERS = {'Norman': _norman, 'Pipestone': _pipestone, 'Swift': _swift,
           'SwiftCities': lambda d, blob: _swift(d, blob, True),
           'Clearwater': _clearwater, 'Becker': _becker, 'Clay': _clay}


# Same county pages also published under these official hostnames.
# A denied request is final. Only an absent page can use the second host.
ALTERNATE = {
    'Clay': 'https://claycountymn.gov/277/Townships',
    'Becker': 'https://co.becker.mn.us/dept/auditor_treasurer/twp_city_info.aspx?Entity=00&Info=OFF',
}


def _retrieve(county, reader):
    url = URL[county]
    try:
        return reader(url), url
    except requests.HTTPError as exc:
        if county not in ALTERNATE or exc.response is None or exc.response.status_code != 404:
            raise
        other = ALTERNATE[county]
        raw = reader(other)
        if (county.lower() + ' county').encode() not in raw.lower():
            raise ValueError('county heading changed')
        return raw, other


def _failure(county, exc):
    status = getattr(getattr(exc, 'response', None), 'status_code', None)
    reason = f'HTTP {status}' if status else type(exc).__name__
    return f'MN {county} ({reason})'


def refresh(previous, day, reader=_read):
    day = date.fromisoformat(str(day)).isoformat()
    d = Directory(day)
    warnings = []
    prior = {code:list(rows) for code, rows in (previous or {}).get('rows', {}).items()}
    # A persisted daily cache may predate the additional reviewed pages.
    seed = json.loads((ROOT/'data/municipal_gopher.json').read_bytes())
    for code, people in seed['rows'].items():
        for p in people:
            if not (p.get('indexedRoll') and p.get('manual') and p['checked'] <= day
                    and p['url'].split('#')[0] == MANUAL['Morrison'] and _current(p, day)):
                continue
            rows = prior.setdefault(code, [])
            if not any(q['role'] == p['role'] and _key(q['name']) == _key(p['name']) for q in rows):
                rows.append(p)
    digests = dict((previous or {}).get('digests', {}))
    for code, rows in prior.items():
        for p in rows:
            if p.get('manual') and p['url'].split('#')[0] in MANUAL.values() and _current(p, day):
                d.rows[code].append(p)
    # For reviewed annual editions without an automatic parser, check
    # for publication changes without advancing the name verification date.
    monitor=dict((previous or {}).get('editions',{}))
    with ThreadPoolExecutor(max_workers=3) as pool:
        watches={c:pool.submit(reader,url) for c,url in MANUAL.items()}
        for county,job in watches.items():
            try:
                blob=job.result()
                if not (blob.startswith(b'%PDF') or b'<html' in blob.lower()):raise ValueError('directory document')
                observed=sha256(blob).hexdigest()
                if monitor.setdefault(county,observed)!=observed:
                    warnings.append(f'MN {county} edition changed, review pending')
            except Exception as exc:
                warnings.append(_failure(county, exc))
        downloads = {county: pool.submit(_retrieve, county, reader) for county in URL}
        for county, job in downloads.items():
            cached = {k: [p for p in rows if p['url'].split('#')[0] in (URL[county], ALTERNATE.get(county)) and _current(p, day)]
                      for k, rows in prior.items()}
            try:
                blob, actual = job.result()
                fingerprint = sha256(blob).hexdigest()
                # Rereading an unchanged annual file is not a new verification.
                if digests.get(county) == fingerprint and all(p['url'].split('#')[0] == actual for group in cached.values() for p in group):
                    for k, rows in cached.items():
                        if rows:
                            d.rows[k].extend(rows)
                    continue
                local = copy(d)
                local.rows = defaultdict(list)
                PARSERS[county](local, blob)
                if len(local.rows) < max(1, sum(bool(v) for v in cached.values()) * .65):
                    raise ValueError('incomplete roster')
                for k, rows in local.rows.items():
                    if actual != URL[county]:
                        for p in rows:
                            p['url'] = actual
                    d.rows[k].extend(rows)
                digests[county] = fingerprint
            except Exception as exc:
                for k, rows in cached.items():
                    if rows:
                        d.rows[k].extend(rows)
                warnings.append(_failure(county, exc))
    aliases = sorted({p['url'] for group in d.rows.values() for p in group if p['url'] in ALTERNATE.values()})
    return dict(_package(d.rows, day, warnings, digests), editions=monitor, sources=[*URL.values(), *MANUAL.values(), *aliases])
