"""Ohio and Indiana county government directories of sitting township officers.

Only public names, offices and terms go into the municipal feed. A trustee
in Ohio is one of three board members. Neither an upcoming election date
nor an expired chairmanship is evidence of a new term.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import io
import re

from feeds.directory_checks import already_read
from feeds.municipal_mayor import Directory, _clean, _fresh, _package, _plain, _read

# Direct public county directories. Each import is isolated, so a broken
# document layout cannot discard other counties or renew stale rows.
SOURCES = {
    'Wayne': 'https://wayne-county-engineer.com/township-information/',
    'Butler': 'https://cms2.revize.com/revize/butlercountyboe/Documents/Campaigns/ElectedOfficials.pdf',
    'Allen': 'https://allencountyohtreasurer.com/wp-content/uploads/2026/01/2026-Township-Trustees-Fiscal-Officers.pdf',
    'Lorain': 'https://www.voteloraincountyohio.gov/_files/ugd/2568d0_211f540a94df469fbea23a6809f4989f.pdf',
    'Hamilton': 'https://votehamiltoncountyohio.gov/wp-content/uploads/2026/01/EOD-01052026.pdf',
    'Noble': 'https://noblecountyohio.gov/noble-county-township-trustees/',
    'Defiance': 'https://www.defiance-county.com/engineer/twp%20dir.pdf',
    'Mahoning': 'https://img1.wsimg.com/blobby/go/e4b87dfb-9ecd-4042-b88e-a3e7afa17749/2026%20Mah%20Co%20Directory-00d7bba.pdf',
    'Gallia': 'https://galliacountyoh.gov/trustees/',
    'Warren': 'https://www.warrencounty.in.gov/government/township_trustees.php',
    'Boone': 'https://boonecounty.in.gov/offices/clerk/township-trustee/',
    'Carroll': 'https://www.in.gov/counties/carroll/departments/townships/',
    'Harrison': 'https://www.in.gov/counties/harrison/departments/township-trustees/',
    'Franklin': 'https://www.franklincounty.in.gov/wp-content/uploads/2025/04/FRANKLIN_COUNTY_ELECTED_OFFICIALS.pdf',
    'Johnson': 'https://www.johnsoncountycourtservices.com/townshiptrustees',
}


def _red_text(page):
    """A red space left by the PDF editor does not mark a nonresponse."""
    fonts = page['/Resources']['/Font']
    spaces = set()
    for key, font in fonts.items():
        cmap = font.get_object().get('/ToUnicode')
        if cmap and re.search(rb'<0003>\s*<0020>', cmap.get_object().get_data()):
            spaces.add(key)
    red, font, stack = False, None, []
    for args, op in page.get_contents().operations:
        if op == b'q':
            stack.append((red, font))
        elif op == b'Q':
            red, font = stack.pop()
        elif op in (b'rg', b'g', b'k'):
            red = op == b'rg' and args[0] > max(args[1:])
        elif op == b'Tf':
            font = args[0]
        elif red and op in (b'Tj', b'TJ', b"'", b'"'):
            for item in (args[0] if op == b'TJ' else args[-1:]):
                if isinstance(item, (str, bytes)) and item:
                    raw = getattr(item, 'original_bytes', item)
                    if font not in spaces or not isinstance(raw, bytes) or not re.fullmatch(rb'(?:\x00\x03)+', raw):
                        return True
    return False


def _pages(blob, exclude_red=False):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(blob))
    for number, page in enumerate(reader.pages, 1):
        # The Mahoning association marks unconfirmed responses in red.
        if exclude_red and _red_text(page):
            continue
        lines = [_clean(line) for line in page.extract_text().splitlines() if line.strip()]
        if exclude_red and 'FISCAL OFFICER:' in lines:
            # Some pages encode several left-hand labels before the right
            # column. Use the actual fiscal officer row, not the next label.
            i = lines.index('FISCAL OFFICER:') + 1
            if i < len(lines) and lines[i].endswith(':'):
                layout = page.extract_text(extraction_mode='layout')
                match = re.search(r'(?m)^[ \t]*FISCAL OFFICER:[ \t]{2,}([^\n]+)', layout)
                if match:
                    lines.insert(i, re.split(r'\s{2,}', match[1].strip())[0])
        yield number, lines


def _date(value):
    return datetime.strptime(value, '%m/%d/%Y' if len(value.split('/')[-1]) == 4 else '%m/%d/%y').date().isoformat()


def _html(blob):
    html = re.sub(r'(?is)<(script|style).*?</\1>', '', blob.decode('utf8', 'replace'))
    pieces = re.split(r'</?(?:div|br|td|span|p|strong|li|b|tr|h\d)\b[^>]*>', html, flags=re.I)
    return [item for piece in pieces if (item := _plain(piece))]


class _EditionError(ValueError):
    """Only fixed diagnostics are published, never source text or contacts."""


def _noble(blob, year):
    # One edition per page. WordPress may put the year, office label, name
    # and contact fields in separate inline spans. Keep structural breaks.
    raw = re.sub(r'(?is)<(script|style).*?</\1>', '', blob.decode('utf8', 'replace'))
    raw = re.sub(r'(?i)</?(?:span|strong|b|em|a)\b[^>]*>', ' ', raw)
    lines = _html(raw.encode('utf8'))
    body = ' '.join(lines)
    editions = set(re.findall(r'\bNoble County Township Officials\s+(20\d\d)\b', body, re.I))
    if editions != {year}:
        raise _EditionError('Noble edition missing or not current')
    town = None
    for line in lines:
        if re.fullmatch(r'[A-Z]+', line):
            town = line
            continue
        item = re.fullmatch(r"(Trustee|Fiscal Ofc\.?|Fiscal Officer)\s*:\s*(.+?)\s+(?:\(\d{3}\)|\d{3})[ .-]+\d{3}[ .-]+\d{4}", line, re.I)
        if town and item:
            yield town, item[2], item[1].lower() != 'trustee', None, None, None


def _people(county, blob):
    """Yield township, officer, fiscal flag, date of term end, page and as-of."""
    if county == 'Wayne':
        lines = _html(blob)
        for i, line in enumerate(lines):
            heading = re.fullmatch(r'(.+?) Twp\.?', line, re.I)
            if not heading:
                continue
            for entry in lines[i + 1:i + 5]:
                found = re.fullmatch(r'(.+?),\s*(Trustee|Fiscal Officer)', entry, re.I)
                if found:
                    yield heading[1], found[1], found[2].lower().startswith('fiscal'), None, None, None
        return
    if county == 'Gallia':
        town = fiscal = None
        for line in _html(blob):
            if line.endswith(' Twp.'):
                town, fiscal = line[:-5], None
            elif line == 'Fiscal Officer':
                fiscal = True
            elif line == 'Trustees':
                fiscal = False
            elif line.startswith(('When:', 'Time:', 'Where:', 'Villages')):
                town = fiscal = None
            elif town and fiscal is not None and re.fullmatch(r"[A-Z][A-Za-z .,'’-]+", line):
                yield town, line, fiscal, None, None, None
        return
    if county == 'Noble':
        yield from _noble(blob, '2026')
        return

    for page, lines in _pages(blob, county == 'Mahoning'):
        if county == 'Mahoning':
            if len(lines) < 3 or not lines[1].endswith(' Township') or 'TRUSTEES:' not in lines or 'FISCAL OFFICER:' not in lines:
                continue
            first, last = lines.index('TRUSTEES:') + 1, lines.index('FISCAL OFFICER:')
            for index in [*range(first, last), last + 1]:
                name = re.sub(r'(?<=\b[A-Z]\.)(?=[A-Z][a-z])', ' ', lines[index])
                if re.fullmatch(r"[A-Z][a-zA-Z .’'-]+ [A-Z][a-zA-Z .’'-]+", name):
                    yield lines[1][:-9], name, index > last, None, page, None
        elif county == 'Defiance':
            town = None
            for line in lines:
                header = re.match(r'^([A-Za-z]+) Township\b', line)
                if header:
                    town = header[1]
                    continue
                if not town:
                    continue
                item = re.fullmatch(r'(?:(Trustees:|Fiscal Officer:) )?([A-Za-z .,’\'-]+) \d{3}-\d{3}-\d{4}', line)
                if item:
                    yield town, item[2], item[1] == 'Fiscal Officer:', None, page, None
                if line.startswith(('Fiscal Officer:', 'Meeting:', 'Zoning:')):
                    town = None

        elif county == 'Butler':
            as_of = re.search(r'(\d+/\d+/20\d\d)', lines[0])
            if not as_of:
                continue
            for line in lines:
                item = re.fullmatch(r'Township (Trustee|Fiscal Officer) (.+?) Township (.+?) Non-Partisan 4 .+? \d+/\d+/(20\d\d)', line)
                if item:
                    fiscal = item[1] == 'Fiscal Officer'
                    # ORC 505.01 and 507.01 set the January and April start dates
                    # following the next election listed by Butler County BOE.
                    year = int(item[4])
                    end = f'{year+1}-03-31' if fiscal else f'{year}-12-31'
                    yield item[2], item[3], fiscal, end, page, _date(as_of[1])
        elif county == 'Allen':
            if page == 1:
                revised = re.search(r'REVISED (\d+/\d+/\d+)', lines[0])
            for line in lines:
                item = re.match(r'^([A-Z ]+) (CHAIRMAN|VICE CHM\.|TRUSTEE|FISCAL OFFICER) (.+?) (?:\d+|P\.?O\.? |PO )', line)
                term = re.search(r'\b(\d+/\d+/\d+)\b', line)
                if item and term:
                    yield item[1], item[3], item[2] == 'FISCAL OFFICER', _date(term[1]), page, _date(revised[1]) if revised else None
        elif county == 'Lorain':
            town = fiscal = None
            for index, line in enumerate(lines):
                if line.endswith(' Township'):
                    town, fiscal = line[:-9], None
                if line.startswith('TRUSTEE'):
                    fiscal = False
                if line.startswith('FISCAL OFFICER'):
                    fiscal = True
                item = re.match(r'(.+?) (?:20\d\d|Appointed|APPT\.?) (\d+/\d+/20\d\d)', line)
                if town and fiscal is not None and item:
                    name = item[1]
                    if index and ' ' not in name and re.fullmatch(r"[A-Z]+ [A-Z-]+", lines[index-1]) and lines[index-1] != 'FISCAL OFFICER':
                        name = lines[index-1] + ' ' + name
                    yield town, name, fiscal, _date(item[2]), page, None
        elif county == 'Hamilton':
            heading = next((x for x in lines if x.startswith('TOWNSHIP OF ')), None)
            if not heading:
                continue
            updated = next((x for x in lines if x.startswith('Updated: ')), '')
            revised = datetime.strptime(updated, 'Updated: %A, %B %d, %Y').date().isoformat()
            fiscal = name = None
            for line in lines:
                if line.startswith(('TRUSTEES:', 'FISCAL OFFICER:')):
                    fiscal, name = line.startswith('FISCAL'), None
                    line = line.partition(':')[2].strip()
                if fiscal is None:
                    continue
                line = line.removeprefix("Elected to unexpired term ")
                if re.fullmatch(r"[A-Z][A-Z .,'’-]+", line):
                    name = line
                term = re.search(r'\b((?:0?3|12)/31/\d+)\b', line)
                if name and term:
                    yield heading[12:], name, fiscal, _date(term[1]), page, revised
                    name = None
                    if fiscal:
                        break


# Keep exact county and township boundaries. The state township association
# already covers other trustees in these counties, often using nicknames.
IN_TOWNS = {
    'Warren': ('Adams', 'Jordan', 'Kent', 'Liberty', 'Medina', 'Mound', 'Pike', 'Pine', 'Prairie', 'Steuben', 'Warren'),
    'Boone': ('Clinton', 'Jackson', 'Jefferson', 'Sugar Creek', 'Washington'),
    'Harrison': ('Blue River', 'Franklin', 'Jackson', 'Morgan', 'Webster'),
    'Johnson': ('Blue River', 'Hensley', 'White River'),
    'Carroll': ('Adams', 'Carrollton', 'Deer Creek', 'Democrat', 'Madison', 'Tippecanoe'),
    'Franklin': ('Bath', 'Blooming Grove', 'Fairfield', 'Highland', 'Laurel', 'Metamora', 'Posey', 'Ray', 'Salt Creek', 'Whitewater'),
}


def _indiana(county, blob):
    if county == 'Franklin':
        if not blob.lstrip().startswith(b'%PDF-'):
            raise _EditionError('Franklin expected a PDF')
        if b'%%EOF' not in blob[-2048:]:
            raise _EditionError('Franklin incomplete PDF')
        for page, lines in _pages(blob):
            town = None
            board = False
            for line in lines:
                if line.endswith('TOWN COUNCIL') or line in ('Brookville', 'Butler', 'Springfield'):
                    town = None
                elif line in IN_TOWNS[county]:
                    town, board = line, False
                elif line.endswith(' Advisory Board'):
                    stem = line.removesuffix(' Advisory Board')
                    town = stem if stem in IN_TOWNS[county] else None
                    board = True
                elif town:
                    item = re.fullmatch(r"([A-Za-z .,'’()-]+?) (?:Republican|Democrat) 12-31-(20\d\d)", line)
                    if item:
                        yield town, item[1], board, item[2] + '-12-31', page, None
                        if not board:
                            town = None
        return

    lines = _html(blob)
    for i, line in enumerate(lines):
        if county == 'Warren':
            # The town after the dash is the mailing place, not the township.
            town = re.split(r'\s*[-–]\s*', line)[0]
            if i and town in IN_TOWNS[county]:
                yield town, lines[i - 1], False, None, None, None
        elif county == 'Boone':
            if line in IN_TOWNS[county] and i + 1 < len(lines):
                yield line, lines[i + 1], False, None, None, None
        elif line.endswith(' Township') and line[:-9] in IN_TOWNS[county]:
            town = line[:-9]
            following = ' '.join(lines[i + 1:i + 4])
            patterns = {
                'Harrison': r"Trustee (.+?) - (?:Republican|Democrat)",
                'Carroll': r"(.+?) \([RD]\)\s*\*?\s*Trustee",
                'Johnson': r"Trustee Name:\s*([A-Za-z .'-]+?) (?:Address|Phone|\d)",
            }
            item = re.match(patterns[county], following)
            if item:
                yield town, item[1], False, None, None, None


from feeds.http_client import issue

def refresh(previous, day):
    day = date.fromisoformat(str(day)).isoformat()
    previous = previous or {}
    # Reparse the affected county once after the PDF color fix. An old
    # cloud snapshot can have the same retrieval date and source bytes.
    if previous and day<='2026-12-31' and previous.get('mahoningLayout')!=2:
        seed=json.loads((Path(__file__).resolve().parents[1]/'data/municipal_buckeye.json').read_bytes())
        source=SOURCES['Mahoning']
        if previous.get('digests',{}).get(source)==seed.get('digests',{}).get(source):
            corrected={c:ps for c,ps in seed['rows'].items() if ps[0]['url'].split('#')[0]==source}
            previous=dict(previous,rows={**previous['rows'],**corrected},mahoningLayout=2)
    if previous.get('mahoningLayout')==2 and previous.get('checked') == day and not previous.get('warnings') and previous.get('sources') == list(SOURCES.values()):
        return previous
    directory = Directory(day)
    rows = defaultdict(list)
    warnings, digests = [], {}
    prior_by_url = defaultdict(list)
    for code, group in previous.get('rows', {}).items():
        for person in group:
            if _fresh(person, day) and person.get('reviewBy', day) >= day:
                prior_by_url[person['url'].split('#')[0]].append((code, person))
    done = {url for county, url in SOURCES.items()
            if previous.get('digests', {}).get(url) and previous.get('mahoningLayout') == 2
            and already_read(previous, day, url, county+' County ', prior_by_url[url])}
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {url: pool.submit(_read, url) for url in SOURCES.values() if url not in done}
    for county, url in SOURCES.items():
        if url in done:
            digests[url] = previous['digests'][url]
            for code, person in prior_by_url[url]:
                rows[code].append(person)
            continue
        directory.rows.clear()
        try:
            blob = pending[url].result()
            # Hold a fixed 2026 directory only for that edition. Indiana
            # township trustees require fresh evidence after the election.
            if day>'2026-12-31' and county == 'Mahoning':
                raise ValueError('new county edition required')
            if day>'2026-12-31' and county in IN_TOWNS and (not previous.get('digests',{}).get(url) or hashlib.sha256(blob).hexdigest()==previous.get('digests',{}).get(url)) and not any(p['checked']>'2026-12-31' and p['url'].split('#')[0]==url for group in previous.get('rows',{}).values() for p in group):
                raise ValueError('Indiana transition needs new roster')
            indiana = county in IN_TOWNS
            get_people = _indiana if indiana else _people
            source_rows = _noble(blob, day[:4]) if county == 'Noble' else get_people(county, blob)
            for town, name, secondary, end, page, as_of in source_rows:
                if not re.fullmatch(r"[A-Za-zÀ-ÿ .,'’()-]{3,70}", name):
                    continue
                code = directory.match('IN' if indiana else 'OH', town, 'township', county)
                if indiana:
                    role = 'board' if secondary else 'executive'
                    title = 'Township Advisory Board Member' if secondary else 'Township Trustee'
                else:
                    role = 'fiscal' if secondary else 'board'
                    title = 'Township Fiscal Officer' if secondary else 'Township Trustee'
                link = url + (f'#page={page}' if page else '')
                p=directory.add(code, name, role, title, link, end=end, asOf=as_of)
                if p and day<='2026-12-31' and (indiana or county in ('Noble','Mahoning')):
                    p['reviewBy']='2026-12-31'
                if p and county == 'Noble':
                    p['reviewBy']=day[:4]+'-12-31'
            minimum = max(2, len(IN_TOWNS[county]) - 2) if indiana else 6
            if len(directory.rows) < minimum:
                raise ValueError('incomplete directory')
            if county in ('Noble', 'Gallia', 'Warren', 'Franklin'):
                prior = [p for group in previous.get('rows',{}).values() for p in group
                         if p['url'].split('#')[0]==url and _fresh(p,day) and p.get('reviewBy',day)>=day]
                if sum(map(len,directory.rows.values())) < .94*len(prior):
                    raise _EditionError('incomplete township officer list')
            for group in directory.rows.values():
                if sum(p['role'] == 'board' for p in group) > 3 or sum(p['role'] in ('fiscal', 'executive') for p in group) > 1:
                    raise ValueError('ambiguous township offices')
            digests[url] = hashlib.sha256(blob).hexdigest()
            for code, group in directory.rows.items():
                rows[code].extend(group)
        except Exception as exc:
            reason = str(exc) if isinstance(exc, _EditionError) else issue(exc)
            warnings.append(f'{county} County 名录未能更新，仅保留未过期记录 ({reason})')
            for code, group in previous.get('rows', {}).items():
                kept = [p for p in group if p['url'].split('#')[0] == url and _fresh(p, day) and p.get('reviewBy',day)>=day]
                if kept:
                    rows[code].extend(kept)
            if url in previous.get('digests', {}):
                digests[url] = previous['digests'][url]
    if len(warnings) == len(SOURCES):
        raise ValueError('Township directories could not be updated')
    part = _package(rows, day, warnings, digests)
    part['sources'] = list(SOURCES.values())
    if not any('Mahoning County' in w for w in warnings):part['mahoningLayout']=2
    return part
