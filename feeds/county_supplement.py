"""Supplement low-coverage county rosters from public state and association lists.

Snapshots retain their original check date if a dated edition is unchanged.
Never copy telephone numbers, street addresses or email addresses from directories.
"""
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from functools import lru_cache
import hashlib
import html
from io import BytesIO
from .http_client import issue as directory_issue
import json
from pathlib import Path
import re
import time
import unicodedata

from .county_people import _entry, _read

ROOT = Path(__file__).resolve().parents[1]
AZ = 'https://www.countysupervisors.org/leadership'
KS = 'https://www.kansassheriffs.org/association_directory_view.php?position=members&sort_by=county'
ME = 'https://www.mainecounties.org/uploads/1/4/3/2/143228552/2026_directory_complete.pdf'
MT = 'https://sosmt.gov/wp-content/uploads/wpfd/preview_files/Election-Administrator-Contact-Info%28615e032027c116febc187db837139ec9%29.pdf'
UT = 'https://upc.utah.gov/county-attorneys.php'
WA = 'https://countyofficials.org/DocumentCenter/View/3271/2026-WSACA-Assessor-Booklet---Read-Version'
NM = 'https://www.nmcounties.org/member-directory/?_sft_directory_position='
GREENLEE = 'https://greenlee.az.gov/board-of-supervisors/'
MOHAVE = 'https://www.mohave.gov/departments/board-of-supervisors/'
WORTH = 'https://elections.worthcountyiowa.gov/elected_officials/county/'
CUYAHOGA = 'https://boe.cuyahogacounty.gov/docs/default-source/boe/candidates-page/electioncalendar.pdf'
PINAL = 'https://explore.pinal.gov/DocumentCenter/View/1782/Leadership-Organizational-Chart-including-Department-Directors-PDF'
IOWA_BOARDS = {
    'https://www.marshallcountyia.gov/supervisors/': 3,
    'https://www.woodburycountyiowa.gov/supervisors/': 5,
}


def _iowa_boards(url, raw, day):
    """The two county board pages list three and five members respectively."""
    county = 'Marshall' if IOWA_BOARDS[url] == 3 else 'Woodbury'
    for photo in raw.split('<img src="/images/staff/')[1:]:
        header = _plain(photo.split('>', 1)[1].split('Term Expires:', 1)[0])
        if county == 'Marshall':
            m = re.fullmatch(r"(.+?)\s*,\s*(Member|Chair|Vice Chair)(?:\s+\d{3}-\d{3}-\d{4})?", header)
            if not m:
                continue
            title = 'Board of Supervisors - ' + m[2]
        else:
            m = re.fullmatch(r"(.+?) (?:Vice-Chairperson|Chairperson|Supervisor) -\s*(?:\([A-Z]\) )?([1-5])(?:st|nd|rd|th) District", header)
            if not m:
                continue
            title = 'County Supervisor - District ' + m[2]
        year = re.search(r'Term Expires:\s*(20\d\d)', _plain(photo[:900]))
        item = _record('IA', county, m[1], 'governing_board', title, url, day)
        if year:item['endYear'] = int(year[1])
        yield item

NE = 'https://revenue.nebraska.gov/sites/default/files/doc/pad/delinquent_real_prop/2026/web_cntytreasurers_phonelist_2026.pdf'
ARTHUR = 'https://arthurcounty.nebraska.gov/node/13'
NE_BOARDS = {
    'https://arthurcounty.nebraska.gov/node/7': 'Arthur',
    'https://blainecounty.nebraska.gov/board-commissioners': 'Blaine',
    'https://logancounty.ne.gov/county-board/': 'Logan',
    'https://mcphersoncounty.ne.gov/county-board/': 'McPherson',
}


def _ne_treasurers(raw, day):
    pages = _pdf(raw)
    if 'as of February 12, 2026' not in pages[0]:
        raise ValueError('Nebraska publication date changed')
    for page, text in enumerate(pages, 1):
        for line in text.splitlines():
            m = re.match(r"^(.+?) (\d{2}) Treasurer (Von Seggern|[A-Za-z'-]+) ([A-Za-z .'-]+) \(", line)
            if not m:continue
            county, num, last, first = m.groups()
            # The state sorts Madison and McPherson in the reverse of FIPS order.
            fips = {'59':'31119','60':'31117'}.get(num,'31'+str(int(num)*2-1).zfill(3))
            if _geo()['NE',_norm(county)]!=fips:raise ValueError('NE county mismatch')
            # The county's own roster and the state DMV agree on the name
            # for Arthur. The revenue PDF uses a different first name.
            if county=='Arthur':continue
            item=_record('NE',county,first+' '+last,'treasurer','County Treasurer',NE+'#page='+str(page),day)
            item['asOf']='2026-02-12'
            yield item


def _ne_local(url,raw,day):
    html_text=raw.decode('utf8')
    tag='strong' if '.nebraska.gov/' in url else 'h2'
    names=[_plain(s) for s in re.findall(fr'<{tag}\b[^>]*>(.*?)</{tag}>',html_text,re.S)]
    if len(names)!=(1 if url==ARTHUR else 3):raise ValueError('NE directory changed')
    if url==ARTHUR:
        if names!=['Theresa M. Bowlin']:raise ValueError('Treasurer name requires review')
        yield _record('NE','Arthur',names[0],'treasurer','County Treasurer',url,day)
        return
    for entry in names:
        m=re.fullmatch(r"([A-Za-z .'-]+?)( – Chairperson| Vice Chairman| Chairman)?( District [123])?",entry)
        if not m or len(m[1].split())<2:raise ValueError('Invalid county commissioner')
        title='County Commissioner'+(m[3] or '')+(m[2] or '')
        yield _record('NE',NE_BOARDS[url],m[1],'governing_board',title,url,day)

LOCAL = {
    **IOWA_BOARDS, ARTHUR: 1, **{url:3 for url in NE_BOARDS},
    GREENLEE: 3, MOHAVE: 5, WORTH: 6, CUYAHOGA: 12, PINAL: 5,
    'https://www.lapaz.gov/231/Board-of-Supervisors': 3,
    'https://www.navajocountyaz.gov/493/Leadership': 11,
    'https://www.santacruzcountyaz.gov/m/directory/department?did=14': 3,
    'https://www.rileycountyks.gov/143/Elected-Officials': 3,
}
NM_OFFICES = {
    'commissioner': ('governing_board', r'Commissioner - District [1-9](?: - Chair)?|Councilor'),
    'manager': ('administrator', r'(?:Finance Director/Admin Assistant/Acting as |Interim |Acting )?County Manager(?: and Indigent Administrator| ?/Undersheriff|/Detention Administrator/Finance|/Emergency Manager/911 Director)?'),
    'sheriff': ('sheriff', 'Sheriff'),
    'assessor': ('assessor', r'(?:(?:Curry )?County )?Assessor'),
    'treasurer': ('treasurer', 'Treasurer'),
    'probate-judge': ('probate_judge', 'Probate Judge'),
}
ME_OFFICES = {
    'County Administrator': 'administrator', 'County Manager': 'administrator',
    'County Administrator/Finance Director': 'administrator', 'County Clerk': 'clerk',
    'Treasurer': 'treasurer', 'Judge of Probate': 'probate_judge',
    'Register of Probate': 'court_clerk', 'Register of Deeds': 'recorder',
    'Register of Deeds North': 'recorder', 'Register of Deeds South': 'recorder',
}


def _plain(s):
    return ' '.join(html.unescape(re.sub(r'(?is)<(script|style).*?</\1>|<[^>]+>', ' ', s)).split())


def _norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', s).casefold().replace('&', 'and'))


@lru_cache(maxsize=1)
def _geo():
    data = json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    return {(v['state'], _norm(v['name'].removesuffix(' County'))): f for f, v in data.items()}


def _record(state, county, name, role, title, url, day, expires=None):
    fips = _geo()[state, _norm(county.removesuffix(' County'))]
    person = 'county-directory:' + _norm(name)
    if re.search(r'[\d@:/\\]|(?:\b(?:telephone|tel|fax|contact|email|vacant)\b)', name, re.I):
        raise ValueError('Invalid directory entry')
    item = _entry(fips, person, role + ':' + _norm(title), name, role, title, url, day)
    if not item:
        raise ValueError('Invalid directory entry')
    if expires:
        item['expires'] = expires
    return item


def _pdf(raw):
    from pypdf import PdfReader
    return [page.extract_text() for page in PdfReader(BytesIO(raw)).pages]


def _kansas(s, day):
    for segment in re.findall(r'(?is)<div class="fbold">(.*?)</div>', s):
        m = re.fullmatch(r'(.+?) • (.+?) County Sheriff', _plain(segment))
        if m:  # Riley is served by a county police department.
            yield _record('KS', m[2], m[1], 'sheriff', 'County Sheriff', KS, day)


def _maine(pages, day):
    if '2026 Maine County Commissioners' not in pages[9]:
        raise ValueError('Unknown Maine directory edition')
    for line in pages[9].splitlines():
        m = re.match(r'^(\d) 12/31/(\d\d) (\S+) (.+?) (?=\d|P\.?O\.?|PO |Box |Route |P O |P\. O)', line)
        if m:
            yield _record('ME', m[3], m[4], 'governing_board', 'County Commissioner - District ' + m[1],
                          ME + '#page=10', day, '20' + m[2] + '-12-31')
    for i in range(10, 42, 2):
        county = re.search(r'\b([A-Z]+) COUNTY\b', pages[i][:130])[1]
        for line in pages[i+1].splitlines():
            title, _, details = line.strip().partition(':')
            if title in ME_OFFICES:
                name = re.split(r'\b(?:Tel|Fax|Email|Phone)\b', details)[0].strip()
                name = re.sub(r',? Esq\.?$', '', name)
                yield _record('ME', county, name, ME_OFFICES[title], title, ME + f'#page={i+2}', day)


def _arizona(s, day):
    text = _plain(s)
    executive, directors = text.split('BOARD OF DIRECTORS', 1)
    board = directors.split('Download Board', 1)[0].strip()
    counties = r'Apache|Cochise|Coconino|Gila|Graham|Greenlee|La Paz|Maricopa|Mohave|Navajo|Pima|Pinal|Santa Cruz|Yavapai|Yuma'
    seen = set()
    for m in re.finditer(r'(.+?) (' + counties + r') - District (\d)', board):
        seen.add(m[2])
        yield _record('AZ', m[2], m[1].strip(), 'governing_board', 'County Supervisor - District ' + m[3], AZ, day)
    committee = executive.split('EXECUTIVE COMMITTEE')[-1].strip()
    for m in re.finditer(r'(.+?), (' + counties + r') County (?:President Elect|President|(?:First|Second|Third) Vice President|Immediate Past President)', committee):
        if m[2] not in seen:
            yield _record('AZ', m[2], m[1].strip(), 'governing_board', 'County Supervisor', AZ, day)


def _new_mexico(position, day):
    role, allowed = NM_OFFICES[position]
    page, total = 1, 1
    while page <= total:
        url = NM + position + (f'&sf_paged={page}' if page > 1 else '')
        time.sleep(.35)
        text = re.sub('(?s)<!--.*?-->', '', _read(url).decode('utf8'))
        m = re.search(r'Page (\d+) of (\d+)', _plain(text))
        if not m or int(m[1]) != page or not page <= int(m[2]) <= 20 or (page > 1 and int(m[2]) != total):
            raise ValueError('Unexpected directory pagination')
        total = int(m[2])
        for block in text.split('<div class="directory-block">')[1:]:
            name = _plain(re.search(r'<h3>(.*?)</h3>', block)[1])
            if re.search(r'\bvacant\b', name, re.I):
                continue
            title = _plain(block.split('</h3>', 1)[1].split('<br', 1)[0])
            county = _plain(re.search(r'<span class="type">(.*?)</span>', block)[1])
            if title == 'Deputy Treasurer':
                continue
            if not re.fullmatch(allowed, title):
                raise ValueError('Unexpected officer title')
            yield _record('NM', county, name, role, title, url, day)
        page += 1

def _utah(s, day):
    for block in re.split(r'(?i)<h3\b[^>]*>', s)[1:]:
        heading, _, body = block.partition('</h3>')
        m = re.match(r'(.+?) (County|District) Attorney\b', _plain(body))
        if m:
            yield _record('UT', m[1], _plain(heading), 'prosecutor', m[2] + ' Attorney', UT, day)


def _county_html(url, raw, day):
    text = _plain(raw)
    if url == GREENLEE:
        for name, title in re.findall(r'class="name second_font"\s*>([^<]+)</a>\s*<p class="job">\s*(Vice Chairman|Chairman|Member)\s*</p>', raw):
            yield _record('AZ', 'Greenlee', _plain(name), 'governing_board', 'Board of Supervisors - ' + title, url, day)
    elif url == MOHAVE:
        for district, name in re.findall(r'District ([1-5]) (.{3,55}?) Send Email', text):
            yield _record('AZ', 'Mohave', name, 'governing_board', 'County Supervisor - District ' + district, url, day)
    elif url == WORTH:
        board = text.split('Elected Officials Board of Supervisors ', 1)[1].split(' Attorney ', 1)[0]
        for name, district, end in re.findall(r'(.+?)(?: [DRI])? District ([1-3]) Term Ends: (\d{4}) Term Length: \d Years', board):
            yield _record('IA', 'Worth', name.strip(), 'governing_board', 'County Supervisor - District ' + district, url, day, end+'-12-31')
        for title, role in [('Attorney', 'prosecutor'), ('Sheriff', 'sheriff'), ('Treasurer', 'treasurer')]:
            m = re.search(' ' + title + r' (.{3,50}?) [DRI] Term Ends: (\d{4})', text)
            if m:
                yield _record('IA', 'Worth', m[1], role, 'County ' + title, url, day, m[2]+'-12-31')


def _local(url, raw, old, day):
    if url in IOWA_BOARDS:
        return list(_iowa_boards(url,raw.decode('utf8'),day)), ''
    if url==ARTHUR or url in NE_BOARDS:
        return list(_ne_local(url,raw,day)), ''
    if url in (GREENLEE, MOHAVE, WORTH):
        return list(_county_html(url, raw.decode('utf8'), day)), ''
    # Dated election calendars and organization charts have multiple sections.
    # Only confirm the original reviewed names. Never infer changed assignments.
    if url in (PINAL, CUYAHOGA):
        pages = _pdf(raw)
        text = ' '.join(pages[:1] if url == PINAL else pages[65:68])
        digest = hashlib.sha256(raw).hexdigest()
    else:
        text, digest = _plain(raw.decode('utf8')), ''
    normalized = _norm(text)
    if not old or not all(_norm(i['name']) in normalized for i in old):
        raise ValueError('County roster needs review')
    return old, digest


def _verify_lines(url, pages, old, day):
    """Keep previously reviewed PDF column boundaries. Reject changed rosters."""
    lines = (pages[4] if url == WA else '\n'.join(pages)).splitlines()
    prefixes = [_norm(line) for line in lines]
    counties = {f: c for (_, c), f in _geo().items()}
    for item in old:
        start = counties[item['id'].split('-')[2]] + _norm(item['name'])
        if not any(re.sub(r'^\d+', '', s).startswith(start) for s in prefixes):
            raise ValueError('PDF roster needs review')
        yield dict(item, checked=day)


def _read_roster(url, old, previous_digest, day):
    if url.startswith(NM):
        return list(_new_mexico(url[len(NM):], day)), ''
    raw = _read(url)
    if url==NE:
        digest=hashlib.sha256(raw).hexdigest()
        if previous_digest==digest and len(old)==92:return old,digest
        return list(_ne_treasurers(raw,day)),digest
    if url in LOCAL:
        return _local(url, raw, old, day)
    if url in (ME, WA, MT):
        digest = hashlib.sha256(raw).hexdigest()
        if previous_digest == digest and old:
            return old, digest
        pages = _pdf(raw)
        return list(_maine(pages, day) if url == ME else _verify_lines(url, pages, old, day)), digest
    parse = {KS: _kansas, AZ: _arizona, UT: _utah}[url]
    return list(parse(raw.decode('utf-8-sig'), day)), ''


def _check(items, floor):
    if not floor <= len(items) <= max(2*floor, 90):
        raise ValueError('Roster size out of range')
    seats = set()
    for item in items:
        key = (item['id'].split('-')[2], item['role'])
        if item['role'] in ('governing_board', 'recorder'):
            key += (re.sub(r' - Chair$', '', item['title']),)
        if item['title'] == 'Councilor' or item['url'] in NE_BOARDS:
            key += (item['personId'],)
        if key in seats:
            raise ValueError('Conflicting seats')
        seats.add(key)


def refresh(previous, day):
    """Refresh each directory independently. A partial download cannot erase a roster."""
    seed = ROOT / 'data/county_supplement.json'
    if not previous and seed.is_file():
        previous = json.loads(seed.read_bytes())
    previous = previous or {}
    if previous.get('checked') == day and previous.get('rows') and not previous.get('warnings'):
        return previous
    sources = {NE: 92, ME: 122, KS: 100, AZ: 15, UT: 27, WA: 39, MT: 56}
    sources.update(LOCAL)
    sources.update({NM+p: (127 if p == 'commissioner' else 28) for p in NM_OFFICES})
    saved = defaultdict(list)
    for items in previous.get('rows', {}).values():
        for p in items:
            saved[p['url'].split('#')[0].split('&sf_paged=')[0]].append(p)

    def collect(url):
        old = saved[url]
        previous_check = previous.get('checks', {}).get(url, {})
        if previous_check.get('day') == day and old:
            return old, previous_check, ''
        try:
            items, digest = _read_roster(url, old, previous_check.get('digest'), day)
            if items is not old:
                _check(items, sources[url])
            return items, dict(day=day, digest=digest), ''
        except Exception as e:
            return old, previous_check, 'County directory unavailable or changed (' + directory_issue(e) + '): ' + url

    rows = defaultdict(list)
    warnings, checks = [], {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for url, (items, check, warning) in zip(sources, pool.map(collect, sources)):
            if warning:
                warnings.append(warning)
            checks[url] = check
            for item in items:
                if item.get('expires', day) >= day and int(item.get('endYear') or day[:4])>=int(day[:4]):
                    rows[item['id'].split('-')[2]].append(item)
    return dict(rows=dict(sorted(rows.items())), checked=day, sources=list(sources), warnings=warnings, checks=checks)
