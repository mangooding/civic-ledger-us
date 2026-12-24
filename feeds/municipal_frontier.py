"""Public township rosters. Retain names and offices, never contact fields."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import Directory, _clean, _fresh, _key, _package, _read
from .municipal_dakota import person
from .municipal_plains import POSITIONS

SOURCES = {
    'Barton': 'https://www.bartoncounty.org/vimages/shared/vnews/stories/51717acbbc5d1/Townships%20Expiring%202027%20and%202029.doc',
    'Nemaha': 'https://irp.cdn-website.com/c09fd812/files/uploaded/TOWNSHIP-OFFICER-26-b3df6df6.pdf',
    'LaMoure': 'https://lamourecountynd.com/pdf/townships/Township-Contact-List-N-Z-2026.pdf',
}
COUNTIES = {'Barton': ('KS', 21), 'Nemaha': ('KS', 18), 'LaMoure': ('ND', 15)}


def _add(d, county, label, office, name, page=None, **meta):
    code = d.match(COUNTIES[county][0], label, 'township', county)
    name = _clean(name)
    if not code or not person(name) or len(name) > 55:
        return
    if re.search(r'\b(?:office|unknown|home|box|phone|contact|road|street|address|chairman|clerk|treasurer|trustee|supervisor)\b', name, re.I):
        return
    if meta.get('asOf', d.day) > d.day:
        raise ValueError('future source')
    if meta['reviewBy'] < d.day:
        return
    role, title = POSITIONS[office.lower()]
    for existing in d.rows[code]:
        if _key(existing['name']) == _key(name):
            if {role, existing['role']} == {'clerk', 'treasurer'}:
                existing['role'], existing['title'] = POSITIONS['clerk/treasurer']
            return
    url = SOURCES[county] + (f'#page={page}' if page else '')
    row = d.add(code, name, role, title, url)
    if row:
        row.update(meta)


def _pages(blob):
    from pypdf import PdfReader
    source = PdfReader(BytesIO(blob))
    for page, record in enumerate(source.pages, 1):
        yield page, record.extract_text(extraction_mode='layout')


def _barton(d, blob):
    # Legacy Word sheet. Read only contiguous plain text before the term legend.
    # Never run a converter, macro, embedded object or external reference.
    if not blob.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
        raise ValueError('unexpected Barton format')
    text = blob.decode('cp1252', 'replace')
    legend = re.search(r'CLERK\s+[–-] TERM 2023-2027\s+TREASURER\s+[–-] TERM 2025-2029\s+TRUSTEE\s+[–-] TERM 2025-2029', text)
    updated = re.search(r'Last update (\d+/\d+/\d{4})', text)
    if not legend or not updated:
        raise ValueError('Barton terms changed')
    stamp = datetime.strptime(updated[1], '%m/%d/%Y').date().isoformat()
    for label, office, name in re.findall(
            r'([A-Z ]{3,23}) (?:TOWNSHIP|TWP\.?) (CLERK|TREASURER|TREAS\.|TRUSTEE)\s+([^\r\n\d@\x00-\x1f]{1,45})(?=\r|\x07)',
            text[:legend.start()]):
        # The sheet puts an optional nickname between the given and family names.
        name = re.sub(r' \([A-Z]+\) ', ' ', name)
        if office == 'TREAS.':
            office = 'TREASURER'
        year = 2027 if office == 'CLERK' else 2029
        _add(d, 'Barton', label, office, name, endYear=year, asOf=stamp,
             reviewBy='2026-12-31' if year == 2027 else '2027-09-30')


def _nemaha(d, blob):
    sheets = list(_pages(blob))
    header = _clean(sheets[0][1][:210])
    if 'TOWNSHIP OFFICERS - NEMAHA COUNTY' not in header or not re.search(
            r'Trustee & Treasurer\.+ 2024 - 2028 Clerk \.+ 2022 - 2026', header):
        raise ValueError('Nemaha terms changed')
    for page, sheet in sheets:
        label = None
        for line in sheet.splitlines():
            parts = re.split(r'\s{2,}', line.strip())
            if len(parts) == 1 and parts[0]:
                label = parts[0]
            if label and len(parts) >= 3 and parts[0] in ('Clerk', 'Trustee', 'Treasurer'):
                year = 2026 if parts[0] == 'Clerk' else 2028
                _add(d, 'Nemaha', label, parts[0], parts[1], page, endYear=year,
                     reviewBy='2026-12-31' if year == 2026 else '2027-06-30')


def _lamoure(d, blob):
    sheets = list(_pages(blob))
    if 'LaMoure County Officials' not in sheets[0][1]:
        raise ValueError('wrong county')
    stamp = re.search(r'Last Updated:\s*(\d+/\d+/\d{4})', sheets[-1][1])
    updated = datetime.strptime(stamp[1], '%m/%d/%Y').date()
    limit = date(updated.year + 1, 2, 28).isoformat()
    for page, sheet in sheets:
        label = None
        for line in sheet.splitlines():
            parts = re.split(r'\s{2,}', line.strip())
            if len(parts) > 2 and parts[1] == 'Chairman':
                label = parts.pop(0)
            if label and len(parts) > 2 and parts[0] in ('Chairman', 'Supervisor', 'Clerk', 'Treasurer'):
                _add(d, 'LaMoure', label, parts[0], parts[1], page,
                     asOf=updated.isoformat(), reviewBy=limit)


PARSERS = {'Barton': _barton, 'Nemaha': _nemaha, 'LaMoure': _lamoure}


def _parse(directory, county, blob):
    d = copy(directory)
    d.rows = defaultdict(list)
    PARSERS[county](d, blob)
    if len(d.rows) < COUNTIES[county][1]:
        raise ValueError('insufficient townships')
    for group in d.rows.values():
        counts = Counter(p['role'] for p in group)
        if counts['board'] > (2 if county == 'LaMoure' else 1) or any(
                v > 1 for k, v in counts.items() if k != 'board'):
            raise ValueError('conflicting offices')
    return d.rows


def refresh(previous, day, reader=_read):
    day = date.fromisoformat(day).isoformat()
    d = Directory(day)
    prior = previous or {}
    warnings, digests = [], {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {county: pool.submit(reader, url) for county, url in SOURCES.items()}
        for county, job in jobs.items():
            saved = {k: [p for p in group if p['url'].split('#')[0] == SOURCES[county]
                         and _fresh(p, day) and p['reviewBy'] >= day]
                     for k, group in prior.get('rows', {}).items()}
            saved = {k: v for k, v in saved.items() if v}
            try:
                blob = job.result()
                digest = sha256(blob).hexdigest()
                if saved and digest == prior.get('digests', {}).get(county):
                    rows = saved
                else:
                    rows = _parse(d, county, blob)
                    if len(rows) < len(saved)*.90 or sum(map(len, rows.values())) < sum(map(len, saved.values()))*.85:
                        raise ValueError('incomplete directory')
                digests[county] = digest
                d.rows.update(rows)
            except Exception as exc:
                warnings.append(f'{county} ({type(exc).__name__})')
                d.rows.update(saved)
    result = dict(_package(d.rows, day, warnings, digests), sources=list(SOURCES.values()))
    if not result['rows'] and prior.get('rows'):
        result['expired'] = True
    return result
