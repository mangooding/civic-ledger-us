"""Reviewed Ohio township officeholders and older county directory leads.

The independent offices are joined by county and township code. Only the
two reproducibly parsed county publications can introduce new names without
review. A changed indexed roster must be reviewed before it replaces entries.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from io import BytesIO
import json
import re

from feeds.directory_checks import already_read
from .municipal_mayor import ROOT, _key, _name, _package, _read
from .http_client import issue

SANDUSKY = 'https://sanduskycountyoh.gov/uploads/board%20of%20elections/2025/TOWNSHIPOFFICIALS%2011.25.25.pdf'
SHELBY = 'https://shelbycountyhealthdept.org/wp-content/uploads/2026/04/Township-ChairZEO_2026.pdf'


def _iso(us):
    return datetime.strptime(us, '%m/%d/%Y').date().isoformat()


def _layout(raw):
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF-'):
        raise ValueError('not a county directory')
    return '\n'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(BytesIO(raw)).pages)


def _sanduskys(text, day):
    updated = re.search(r'Township Officials\s+Updated\s+(\d+/\d+/20\d\d)', text)
    if not updated or 'COMMENCES' not in text or 'EXPIRES' not in text:
        raise ValueError('unrecognized Sandusky edition')
    edition = _iso(updated[1])
    if edition > day:
        raise ValueError('future edition')
    town = None
    for raw in text.splitlines():
        s = raw.strip()
        heading = re.match(r'([A-Za-z .-]+?)\s+-\s+Meets\b', s)
        if heading:
            town = heading[1]
            fiscal = False
            continue
        dates = re.search(r'(\d+/\d+/20\d\d)\s+(\d+/\d+/20\d\d)\s+20\d\d$', s)
        if not town or not dates:
            continue
        start, end = map(_iso, dates.groups())
        if not start <= day <= end:
            continue
        if re.match(r'Fiscal Officer\b', s):
            fiscal = True
        elif re.match(r'Trustees?\b', s):
            fiscal = False
        label = re.sub(r'^(?:Trustees?|Fiscal Officer)\s+', '', s)
        name = _name(re.split(r'\s{2,}', label)[0])
        if name:
            yield town, dict(name=name, role='fiscal' if fiscal else 'board',
                             title='Township Fiscal Officer' if fiscal else 'Township Trustee',
                             since=start, end=end, asOf=edition, reviewBy=end, url=SANDUSKY, checked=day)


def _shelby(text, day):
    year = re.search(r'(20\d\d) TOWNSHIP REPRESENTATIVES\s*--\s*SHELBY COUNTY', text)
    if not year or year[1] != day[:4]:
        raise ValueError('Shelby edition needs review')
    lines = text.splitlines()
    for i, raw in enumerate(lines[:-1]):
        heading = re.match(r'\s*(?:9999)?([A-Z ]+?) TOWNSHIP CHAIRMAN\b', raw)
        if not heading:
            continue
        name = _name(re.split(r'\s{2,}', lines[i+1].strip())[0])
        if name:
            yield heading[1], dict(name=name, role='chair', title='Township Chairman',
                                    asOf=year[1], reviewBy=year[1]+'-12-31', url=SHELBY, checked=day)


def parse(raw, url, day, targets):
    text = _layout(raw)
    parser = _sanduskys if url == SANDUSKY else _shelby
    found = defaultdict(list)
    for town, person in parser(text, day):
        code = targets.get(_key(town))
        if not code:
            continue
        found[code].append(person)
    if len(found) < len(targets):
        raise ValueError('an office group is missing')
    for group in found.values():
        if len({_key(p['name']) for p in group}) != len(group):
            raise ValueError('repeated officeholder')
        if url == SHELBY and len(group) != 1:
            raise ValueError('ambiguous chair')
        if url == SANDUSKY:
            if not 1 <= sum(p['role'] == 'board' for p in group) <= 3 or sum(p['role'] == 'fiscal' for p in group) != 1:
                raise ValueError('incomplete township board')
    return found


def _compare(raw, records, geo):
    """Check the reviewed edition, without assigning fresh dates to indexed rows."""
    # Crawford publishes a scan without a text layer. Pages 15–20 of the
    # reviewed edition list 44 trustees and 16 fiscal officers, plus four
    # vacant seats. Match both the PDF and its reviewed names and terms.
    if records and records[0][0].startswith('s39033'):
        from hashlib import sha256
        if sha256(raw).hexdigest() != '3cd49dba4c7108bd02d0dba489881f6c3ac5fe45f8234de53adb99553985aba2':
            raise ValueError('Crawford scan changed')
        reviewed = json.loads((ROOT / 'data/municipal_erie.json').read_bytes())['rows']
        def row(code, person):
            return code, person['name'], person['role'], person['end']
        listed = sorted(row(code, p) for code, group in reviewed.items()
                        if code.startswith('s39033') for p in group)
        if sha256(json.dumps(listed, separators=(',', ':')).encode()).hexdigest() != '47f3a8a9ca11195b79b7d3dc73dc6d56d03c7e3274bb36a1003dd2fd8389636a':
            raise ValueError('Crawford roster changed')
        if any(row(code, p) not in listed for code, p in records):
            raise ValueError('Crawford office mismatch')
        return
    from .municipal_direct import visible
    body = _key(_layout(raw)) if raw.startswith(b'%PDF-') else visible(raw)
    if not ('trustee' in body or 'fiscalofficer' in body) or len(body) < 180:
        raise ValueError('no visible township directory')
    if records[0][1].get('evidence') == 'election':
        # A file can confirm the published canvass only, never installation.
        if 'official' not in body or 'unofficial' in body:
            raise ValueError('expected official results')
        for code, p in records:
            unit = _key(geo[code]['stem'])
            name = _key(p['name'])
            if not any(name in body[m.end():m.end()+550] for m in re.finditer(re.escape(unit), body)):
                raise ValueError('canvass changed')
        return
    for code, p in records:
        unit = _key(geo[code]['stem'])
        if code[:6] == 's39147' and unit == 'loudon':
            # The heading uses Louden while the same county list identifies
            # the board by its Loudon Township domain.
            unit = 'louden'
        # A matching text window serves as a change detector only. In
        # particular it cannot advance the edition, name or term of service.
        name = _key(p['name'])
        if not any(name in body[m.end():m.end()+800] for m in re.finditer(re.escape(unit), body)):
            raise ValueError('reviewed office no longer located')


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_erie.json').read_bytes())
    previous = previous or seed
    if previous.get('checked') == day and not any(w.startswith(('OH 39033 ','OH 39123 ','OH 39147 ','OH 39155 ')) for w in previous.get('warnings',[])):
        return previous
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    by_url = defaultdict(list)
    targets = defaultdict(dict)
    for code, group in seed['rows'].items():
        for person in group:
            url = person['url'].split('#')[0]
            targets[url][_key(geo[code]['stem'])] = code
    for code, group in previous['rows'].items():
        for p in group:
            if p['reviewBy'] >= day and p.get('end', day) >= day:
                by_url[p['url'].split('#')[0]].append((code, p))

    def check(url):
        saved = defaultdict(list)
        for code, person in by_url[url]:
            saved[code].append(person)
        label = 'OH ' + next(iter(targets[url].values()))[1:6] + ' '
        if already_read(previous, day, url, label, saved):
            return saved, ''
        try:
            raw = reader(url, limit=22_000_000) if reader is _read else reader(url)
            if url in (SANDUSKY, SHELBY):
                current = parse(raw, url, day, targets[url])
                return current, ''
            try:
                _compare(raw, by_url[url], geo)
            except ValueError:
                from .edition_checks import check_pdf
                code=by_url[url][0][0]
                if code[1:6] not in ('39123','39147','39155') or not check_pdf(raw,by_url[url],geo):
                    raise
            return saved, ''
        except Exception as exc:
            code = next(iter(targets[url].values()))
            return saved, 'OH ' + code[1:6] + ' (' + issue(exc) + ')'

    rows = defaultdict(list)
    warnings = []
    active = [u for u in targets if u in by_url or u in (SANDUSKY, SHELBY)]
    # One county canvass per day on the shared BOE host. These historical
    # results never override a confirmed appointment or name a successor.
    shared = sorted(u for u in active if u.startswith('https://www.boe.ohio.gov/'))
    batch = [u for u in active if u not in shared]
    if shared:
        batch.append(shared[date.fromisoformat(day).toordinal() % len(shared)])
    with ThreadPoolExecutor(4) as pool:
        for returned, reason in pool.map(check, batch):
            if reason:
                warnings.append(reason)
            for code, group in returned.items():
                rows[code].extend(group)
    for url in shared:
        if url not in batch:
            for code, p in by_url[url]:
                rows[code].append(p)
    result = dict(_package(rows, day, warnings), sources=seed['sources'])
    if not rows:
        result['expired'] = True
    return result
