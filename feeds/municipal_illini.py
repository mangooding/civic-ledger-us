"""Independent Illinois township evidence.

County yearbook and township pages are reviewed rosters. Recheck the office,
town and spelling before advancing a name's check date. Frozen county
results may ONLY corroborate the same state filing, never supply a roster.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import re
import json

from feeds.directory_checks import already_read
from .municipal_mayor import ROOT, _key, _name, _plain, _read, _package
from .municipal_prairie import _town, _index
from .municipal_sangamon import TITLES

YEARBOOK = 'https://dekalbcountyclerkil.gov/wp-content/uploads/2025/11/2025-2026_Yearbook_Web.pdf'
RETURNS = {
    'https://fultoncountyilelections.gov/wp-content/uploads/2025/04/2025-Consolidated-OFFICIAL-results.pdf': ('17057', 'Fulton'),
    'https://iroquoiscountyil.gov/wp-content/uploads/2025/04/CUMULATIVE-RESULTS-4-15-2025-11-02-14-AM-min.pdf': ('17075', 'Iroquois'),
}


def _contests(raw, url, day, index):
    """Single named, uncontested office, complete official tally, no open votes."""
    from pypdf import PdfReader
    fips, county = RETURNS[url]
    result = defaultdict(list)
    if not '2025-05-19' <= day <= '2029-05-20':
        return result
    pages = PdfReader(BytesIO(raw)).pages
    heading = re.compile(r'^([A-Z ]+) TOWNSHIP FOR TOWNSHIP (SUPERVISOR|CLERK)'
                         r' - \(Vote for one\)\n', re.M)
    seen = set()
    for num, page in enumerate(pages, 1):
        text = page.extract_text()
        if not heading.search(text):
            continue
        if (county + f' County, Illinois\nConsolidated Election\n4/1/2025\nPage {num}\nOfficial Results\n') not in text:
            raise ValueError('uncertified or mismatched township returns')
        for m in heading.finditer(text):
            section, sep, rest = text[m.end():].partition('\nOvervotes: ')
            if not sep or ' - (Vote for ' in section:
                continue
            # Fulton has a dedicated unresolved row. Iroquois reports no
            # such field, so require all cast votes to match the named line.
            if fips == '17057' and not re.match(r'[\d ]+\nUnresolved write-in votes: 0 0 0 0(?:\n|$)', rest):
                continue
            if not re.match(r'Precincts\nCounted Total Percent\n([1-9]\d*) \1 100\.00%\n', section):
                continue
            options = section.partition('Choice Party Election Day Early-Grace Vote By Mail Total\n')[2]
            choices, sep, votes = options.partition('\nCast Votes: ')
            if not sep or not re.search(r' [1-9][,\d]* 100\.00%$', votes.splitlines()[0]):
                continue
            lines = [s for s in choices.splitlines() if not s.startswith('No Candidate ')]
            if len(lines) != 1 or not lines[0].endswith(' '+votes.splitlines()[0]):
                continue
            only = re.fullmatch(r"""([A-Z .'"\-]+?) (?:REP|DEM|IND|PC|PRO|GRV)"""
                                r'(?: [,\d]+ [\d.]+%){3} [1-9][,\d]* 100\.00%', lines[0])
            if not only:
                continue
            ids = index.get((fips, _town(m[1])), ())
            name, role = _name(only[1]), m[2].lower()
            if not name or len(ids) != 1:
                continue
            code = next(iter(ids))
            if (code, role) in seen:
                raise ValueError('duplicate township contest')
            seen.add((code, role))
            result[code].append(dict(name=name, role=role, title=TITLES[role],
                checked=day, url=url+f'#page={num}', evidence='election',
                asOf='2025-04-01', since='2025-05-19', end='2029-05-20',
                corroborationOnly=True))
    if sum(map(len, result.values())) < 25:
        raise ValueError('incomplete county contest data')
    return result


def _confirmed(text, town, p):
    plain = _key(text)
    if _key(town) not in plain:
        return False
    name = _key(p['name'])
    label = 'trustee' if p['role'] == 'board' else p['role']
    if p['url'].startswith('https://www.lasallecountyil.gov/'):
        # County columns use "office / surname, given name / …".
        parts = p['name'].split()
        return label + _key(parts[-1]) + _key(' '.join(parts[:-1])) in plain
    # Some boards list four trustees under one common heading.
    if label == 'trustee' and 'trustees' in plain:
        for group in re.findall(r'trustees(.{0,100})', plain):
            if name in group and not re.search(r'clerk|supervisor|assessor|commissioner', group.split(name)[0]):
                return True
    return bool(re.search(rf'{label}(?:township)?{name}|{name}(?:{_key(town)})?(?:township)?{label}', plain))



# The county pages were retired. These three municipalities publish their
# own rosters. Read the name and title together, not other text in the footer.
LOCAL = {
    's1709909057':'https://brucetownshipil.org/officials/',
    's1709959247':'https://perutownshipil.com/elected-officials/',
    's1709966456':'https://rutlandtownshipil.org/officials/',
}


def _town_cards(raw, url, town):
    text = raw.decode('utf8', 'replace')
    title = re.search(r'(?is)<title[^>]*>(.*?)</title>',text)
    if not title or _key(town)+'township' not in _key(_plain(title[1])):
        raise ValueError('municipality not identified')
    offices = set()
    if url == LOCAL['s1709959247']:
        cells = [_plain(x) for x in re.findall(
            r'(?is)<(?:p|h[2-5]) class="elementor-heading-title [^"]+">(.*?)</(?:p|h[2-5])>',text)]
        divider = cells.index('Trustees')
        if divider != 8:
            raise ValueError('unexpected office list')
        for pos in range(0,divider,2):
            offices.add((cells[pos+1],cells[pos]))
        offices.update((name,'Trustee') for name in cells[divider+1:divider+5])
    else:
        for name,position in re.findall(
                r'(?is)<(?:p|a) [^>]*?class="ofi-name(?:-link)?"[^>]*>(.*?)</(?:p|a)>\s*'
                r'(?:</?[^>]+>\s*)*?<p class="ofi-title">(.*?)</p>',text):
            name = _plain(name)
            if url == LOCAL['s1709909057'] and name == 'Robert (Scott) Lucas':
                name = 'Robert Lucas'
            if _name(name):
                offices.add((name,_plain(position)))
    return offices


def _migrate(previous, day):
    # Old daily snapshots still carry the retired host. Only replace the
    # exact locations reviewed here, leaving all other checks untouched.
    changed = [c for c in LOCAL if any(p['url'].startswith('https://www.lasallecountyil.gov/')
                                     for p in previous.get('rows',{}).get(c,[]))]
    jackson='s1719738076'
    if ('2026-12-26'<=day<='2027-01-25' and
            [p['name'] for p in previous.get('rows',{}).get(jackson,[])]==['Matt Robbins']):
        changed.append(jackson)
    if not changed:
        return previous
    seed = json.loads((ROOT/'data/municipal_illini.json').read_bytes())
    rows={**previous['rows'],**{c:seed['rows'][c] for c in changed}}
    if jackson in changed:rows[jackson][0]=previous['rows'][jackson][0]
    return dict(previous,rows=rows)


def _monitor(url, raw, cached, towns, day):
    pages = None
    if url in LOCAL.values():
        code, = cached
        if LOCAL.get(code) != url:
            raise ValueError('unexpected township source')
        offices = _town_cards(raw,url,towns[code])
        rows = []
        missed = 0
        for p in cached[code]:
            if (p['name'],p['title'].removeprefix('Township ')) in offices:
                rows.append(dict(p,checked=day))
            else:
                rows.append(p)
                missed += 1
        return {code:rows},missed
    if url == YEARBOOK:
        from pypdf import PdfReader
        pages = PdfReader(BytesIO(raw)).pages
    else:
        text = _plain(re.sub(r'(?is)<(style|script).*?</\1>', ' ', raw.decode('utf8', errors='replace')))
    rows = defaultdict(list)
    missing = 0
    for code, items in cached.items():
        for p in items:
            town = towns[code]
            if pages is not None:
                # The county prints two townships per page.
                page = pages[int(p['url'].split('#page=')[1])-1].extract_text()
                text = _key(page).partition(_key(town)+'township')[2].partition('meetings')[0]
                if text.count('04032029') != 1:
                    raise ValueError('unexpected yearbook edition')
                text = town + ' ' + text
            if _confirmed(text, town, p):
                rows[code].append(dict(p, checked=day))
            else:
                # A changed page requires review. Never extend a stale name.
                missing += 1
                rows[code].append(p)
    return rows, missing


from feeds.http_client import issue

def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    previous = _migrate(previous or {},day)
    if previous.get('checked') == day and not previous.get('warnings'):
        return previous
    index = _index()
    towns = {next(iter(codes)): name for (_, name), codes in index.items() if len(codes) == 1}
    by_url = defaultdict(lambda: defaultdict(list))
    for code, items in previous.get('rows', {}).items():
        for p in items:
            if p.get('reviewBy', p.get('end', '')) >= day:
                by_url[p['url'].split('#')[0]][code].append(p)
    sources = sorted(set(by_url) | set(RETURNS))
    def update(url):
        cached = by_url.get(url, {})
        digest = previous.get('digests', {}).get(url)
        if digest and already_read(previous, day, url, 'IL '+url+' (', cached):
            return cached, digest, ''
        try:
            raw = reader(url)
            digest = sha256(raw).hexdigest()
            if url in RETURNS:
                if cached and digest == previous.get('digests', {}).get(url):
                    return cached, digest, ''
                return _contests(raw, url, day, index), digest, ''
            rows, missing = _monitor(url, raw, cached, towns, day)
            return rows, digest, f'{missing} offices need review' if missing else ''
        except Exception as error:
            return cached, None, issue(error)
    result, warnings, digests = defaultdict(list), [], {}
    with ThreadPoolExecutor(4) as pool:
        for url, (rows, digest, warning) in zip(sources, pool.map(update, sources)):
            if digest:
                digests[url] = digest
            if warning:
                warnings.append(f'IL {url} ({warning})')
            for code, items in rows.items():
                result[code].extend(items)
    if not result:
        if not previous.get('rows'):
            raise ValueError('empty township evidence')
        return dict(_package({}, day, warnings, digests), sources=sources, expired=True)
    return dict(_package(result, day, warnings, digests), sources=sources)
