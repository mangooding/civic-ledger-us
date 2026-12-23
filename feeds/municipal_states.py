"""State and county government directories. Retain only verified public office fields."""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from html import unescape
from io import BytesIO
import re
from threading import Event
from time import sleep

from .municipal_mayor import Directory, _clean, _fresh, _key, _name, _package, _plain, _read

KY_INDEX = 'https://kydlgweb.ky.gov/Cities/16_CityHome.cfm'
WAUPACA = 'https://public4.co.waupaca.wi.us/CountyDirectory'
MCHENRY = 'https://mchenrycountynd.gov/boards/township-boards/'
MCLEAN = 'https://www.mcleancountynd.gov/image/cache/2026_Township_Officers_List-Accessible.pdf'
SOURCES = [KY_INDEX, WAUPACA, MCHENRY, MCLEAN]

ROLES = {
    'Mayor': 'mayor', 'City Council': 'council', 'City Commission': 'board',
    'City Manager': 'manager', 'City Administrator': 'manager',
    'Interim City Administrator': 'manager', 'City Clerk': 'clerk', 'Clerk': 'clerk',
    'City Treasurer': 'treasurer', 'Treasurer': 'treasurer',
    'City Attorney': 'attorney', 'Fire Chief': 'fire_chief', 'Police Chief': 'police_chief',
    'Chief of Police': 'police_chief', 'Public Works Director': 'works',
    'Public Works/Utility Director': 'works', 'Finance Director': 'finance',
    'Chairman': 'chair', 'Chair': 'chair', 'Supervisor': 'board',
    'Clerk/Treasurer': 'clerk_treasurer', 'Clerk-Treasurer': 'clerk_treasurer',
    'Village Trustee': 'board', 'President': 'executive',
}

KY = 'https://kydlgweb.ky.gov/Cities/16_CityView.cfm?City_ID='


def _ky_officials(raw):
    if isinstance(raw, bytes):
        try:
            raw = raw.decode('utf-8')
        except UnicodeDecodeError:
            raw = raw.decode('cp1252', 'replace')
    heading = re.search(r'<h1\b[^>]*>\s*City of ([^<>]*)</h1>', raw, re.I)
    if not heading:
        return None
    cells = re.findall(r'<tr\b[^>]*>\s*<td\b[^>]*>([^<>]*)</td>\s*'
                       r'<td\b[^>]*>([^<>]*)</td>\s*<td\b[^>]*>([^<>]*)</td>', raw, re.I)
    valid = False
    officials = []
    for first, last, title in cells:
        if title == 'TITLE' and first == 'FIRST NAME' and last == 'LAST NAME':
            valid = True
        elif valid and title.strip() in ROLES:
            officials.append([unescape(x).strip() for x in (first, last, title)])
    return (unescape(heading.group(1)).strip(), officials) if valid else None


def _add(directory, code, url, records, asof=None):
    # One profile per person, even when multiple offices are held concurrently.
    by_name = defaultdict(dict)
    for name, title, role, district in records:
        name = _name(name)
        if not name or not role or re.search(r'[\ufffd/]|(?:^|\s)(?:vacant|none|open|vacancy|department|pllc|llp|psc|inc)\b', name, re.I):
            continue
        by_name[_key(name)].setdefault(role, (name, title, district))
    for roles in by_name.values():
        preferred = next((k for k in ('mayor', 'executive', 'chair', 'board', 'council', 'manager')
                          if k in roles), next(iter(roles)))
        name, _, district = roles[preferred]
        if preferred in ('clerk', 'treasurer') and {'clerk', 'treasurer'} <= roles.keys():
            preferred = 'clerk_treasurer'
        title = ' / '.join(dict.fromkeys(t for _, t, _ in roles.values()))
        directory.add(code, name, preferred, title, url, district=district, asOf=asof)


def _kentucky(directory, number, page):
    if not page:
        raise ValueError('missing city officers table')
    city, officials = page
    # Match the full incorporated name first to distinguish Clay from Clay City.
    label = {'Middlesboro': 'Middlesborough'}.get(city, city)
    code = directory.match('KY', label + ' city', 'city') or directory.match('KY', label, 'city')
    if not code or not city:
        raise ValueError('unknown city')
    rows = [(_clean(first + ' ' + last), title, ROLES.get(title), None)
            for first, last, title in officials if first and last]
    _add(directory, code, KY + str(number), rows)
    if sum(p['role'] == 'mayor' for p in directory.rows[code]) > 1:
        raise ValueError('conflicting mayors')
    return code


def _waupaca(directory, raw):
    chunks = re.split(r'<h3\b[^>]*id="(item-\d+)"[^>]*>([^<>]*)</h3>', raw.decode(), flags=re.I)
    for anchor, label, section in zip(chunks[1::3], chunks[2::3], chunks[3::3]):
        unit = re.fullmatch(r'(TOWN|CITY|VILLAGE) OF (.+)', _plain(label), re.I)
        if not unit:
            continue
        code = directory.match('WI', unit[2], unit[1].lower(), 'Waupaca')
        records = []
        for raw_title, raw_name in re.findall(r'<p class="card__title">([^<>]*)</p>\s*'
                                              r'<p class="card__name">([^<>]*)</p>', section):
            title, name = _plain(raw_title), _plain(raw_name)
            role, district = ROLES.get(title), None
            if title.startswith('Aldermanic District '):
                role, district = 'council', title.partition(',')[0].split()[-1]
            elif re.match(r'(?:(?:East|West) Side )?Supervisor\b', title):
                role = 'board'
            elif title.startswith('Chair/'):
                role = 'chair'
            elif title == 'President' and unit[1].upper() == 'VILLAGE':
                title = 'Village President'
            records.append((name, title, role, district))
        _add(directory, code, WAUPACA + '#' + anchor, records)


def _mchenry(directory, raw):
    rows = [[_plain(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S | re.I)[:2]]
            for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', raw.decode(), re.S | re.I)]
    edition = re.search(r'Officers List (\d{4})-(\d{4})', ' '.join(x for row in rows[:3] for x in row))
    if not edition or not edition[1] <= directory.day[:4] <= edition[2]:
        raise ValueError('township roster outside current edition')
    for i, row in enumerate(rows):
        if len(row) != 2 or not row[0].isupper() or row[1]:
            continue
        code = directory.match('ND', row[0], 'township', 'McHenry')
        if not code:
            continue
        # Retain expressly labeled offices only. Unlabeled names could be other positions.
        records = []
        for pair in rows[i+1:i+7]:
            if len(pair) != 2 or not any(pair) or pair[0].isupper():
                break
            title, name = pair
            if title in ('Chairman', 'Clerk', 'Treasurer', 'Clerk-Treasurer', 'Supervisor'):
                records.append((name, title, ROLES[title], None))
        _add(directory, code, MCHENRY, records)


def _mclean(directory, raw):
    from pypdf import PdfReader
    from datetime import datetime
    text = '\n'.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)
    updated = re.search(r'Updated (\w+ \d{1,2}, \d{4})', text)
    asof = datetime.strptime(updated[1], '%B %d, %Y').date().isoformat()
    if asof > directory.day:
        raise ValueError('future township update')
    sections = re.split(r'(?m)^([A-Za-z .]+) Township[ \t]*$', text)
    for label, group in zip(sections[1::2], sections[2::2]):
        label = {'Horeshoe Valley': 'Horseshoe Valley', 'Saint Mary': 'St. Mary'}.get(label, label)
        code = directory.match('ND', label, 'township', 'McLean')
        records, office = [], None
        for line in group.splitlines():
            line = line.strip(' \t•')
            if line in ('Chairman', 'Supervisor', 'Clerk', 'Treasurer', 'Assessor'):
                office = line
            elif office in ROLES and ',' in line:
                records.append((line.split(',')[0], office, ROLES[office], None))
        _add(directory, code, MCLEAN, records, asof)


COUNTIES = {'WI-Waupaca': (WAUPACA, _waupaca, 28),
            'ND-McHenry': (MCHENRY, _mchenry, 35),
            'ND-McLean': (MCLEAN, _mclean, 22)}


def _fetch(source, stop):
    if source in COUNTIES:
        return _read(COUNTIES[source][0])
    sleep(.45)
    if stop.is_set():
        raise ValueError('paused city checks')
    try:
        return _ky_officials(_read(KY + source))
    except Exception as error:
        if getattr(getattr(error, 'response', None), 'status_code', None) in (403, 429):
            stop.set()
        raise


def refresh(previous, day):
    previous = previous or {}
    directory = Directory(day)
    old = defaultdict(lambda: defaultdict(list))
    checks = dict(previous.get('checks', {}))
    for code, people in previous.get('rows', {}).items():
        if code not in directory.geo:
            continue
        for p in people:
            url = p['url'].partition('#')[0]
            source = url[len(KY):] if url.startswith(KY) else next(
                (k for k, (link, _, _) in COUNTIES.items() if url == link), '')
            if source and (source in COUNTIES or source.isdigit()) and _fresh(p, day):
                old[source][code].append(p)
    # The seed is the verified KY DLG City_ID index. Never follow downloaded URLs.
    cities = {k for k in set(old) | set(checks) if re.fullmatch(r'[1-9]\d{0,3}', k)}
    if not cities:
        raise ValueError('missing Kentucky city index')
    todo, warnings = [], []
    for source in [*COUNTIES, *sorted(cities, key=int)]:
        if checks.get(source) == day:
            directory.rows.update(old[source])
        else:
            todo.append(source)
    if not todo and previous.get('checked') == day and previous.get('sources') == SOURCES and not previous.get('warnings'):
        return previous
    stop = Event()
    with ThreadPoolExecutor(3) as pool:
        jobs = {pool.submit(_fetch, source, stop): source for source in todo}
        for task in as_completed(jobs):
            source = jobs[task]
            combined = directory.rows
            directory.rows = defaultdict(list)
            try:
                raw = task.result()
                if source in COUNTIES:
                    _, parser, minimum = COUNTIES[source]
                    parser(directory, raw)
                    if len(directory.rows) < minimum:
                        raise ValueError('incomplete county directory')
                else:
                    code = _kentucky(directory, source, raw)
                    if old[source] and code not in old[source]:
                        raise ValueError('city identifier changed')
                n = sum(map(len, directory.rows.values()))
                if n < sum(map(len, old[source].values())) * .60:
                    raise ValueError('incomplete directory')
                checks[source] = day
            except Exception as exc:
                warnings.append(f'{source if source in COUNTIES else "KY " + source} 保留上次资料 ({type(exc).__name__})')
                directory.rows = old[source]
            combined.update(directory.rows)
            directory.rows = combined
    if not directory.rows or day not in checks.values():
        raise ValueError('no municipal sources refreshed')
    return dict(_package(directory.rows, day, sorted(warnings)), checks=checks, sources=SOURCES)
