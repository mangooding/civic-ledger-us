"""Ohio Boards of Elections and county township directories.

The public county precinct listings contain all levels of office. Only
sitting township trustees and fiscal officers in the reviewed township are
eligible. A changed office or term requires review. Do not advance a date
based on an upcoming election or a name elsewhere in a precinct listing.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
import json
import re
from time import sleep

from .municipal_mayor import ROOT, _read, _plain, _key, _package
from .http_client import issue

BOE = 'https://lookup.boe.ohio.gov/vtrapp/'
BATCH = 12


def _us(iso):
    day = date.fromisoformat(iso)
    return f'{day.month}/{day.day}/{day.year}'


def _office(title):
    title = re.sub(r'\s+', ' ', title).strip()
    if re.search(r'\b(?:village|city|park|school|library|cemetery|county)\b', title, re.I):
        return '', ''
    if re.search(r'\btrustees?\b', title, re.I):
        role = 'board'
    elif re.search(r'\bfiscal officer\b', title, re.I):
        role = 'fiscal'
    else:
        return '', ''
    stem = re.sub(r'(?i)\b(?:township|twp|trustees?|fiscal|officers?|office|of|for|term|seat|appointed|unexpired)\b|\d+', ' ', title)
    return role, _key(stem)


def _check_elected(raw, entries, geo):
    text = raw.decode('utf-8', 'replace')
    found = set()
    # Limit matching to one office and one officeholder. Skip office phone,
    # address and contact details, which never enter the exported dataset.
    headings = list(re.finditer(r'(?is)<h([1-6])\b[^>]*>(.*?)</h\1\s*>', text))
    for j, heading in enumerate(headings):
        title = _plain(heading[2]).split('(4 Year')[0]
        role, town = _office(title)
        if not role or not town:
            continue
        until = headings[j+1].start() if j+1 < len(headings) else len(text)
        block = _plain(text[heading.end():until])
        for part in re.split(r'(?i)Next Election\s*:', block):
            pair = re.search(r'(?i)Commences\s*:\s*(\d+/\d+/20\d\d)\s*Expires\s*:\s*(\d+/\d+/20\d\d)', part)
            if not pair or part.lower().count('commences') != 1:
                continue
            before = part[:pair.start()]
            if re.search(r'(?i)\b(?:resigned|former|vacant|deceased)\b', before):
                continue
            for i, (code, p) in enumerate(entries):
                if p['role'] != role or town != _key(geo[code]['stem']):
                    continue
                if (_us(p['since']), _us(p['end'])) != pair.groups():
                    continue
                name = r'\s+'.join(re.escape(w) for w in p['name'].split())
                if re.search(r'(?i)(?<![\w-])'+name+r'(?![\w-])', before):
                    found.add(i)
    if len(found) != len(entries):
        raise ValueError('precinct listing changed')


def _check_document(raw, entries, geo):
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF-'):
        raise ValueError('county document')
    body = _key(' '.join(p.extract_text(extraction_mode='layout') for p in PdfReader(BytesIO(raw)).pages))
    if 'township' not in body or 'fiscalofficer' not in body or 'trustee' not in body:
        raise ValueError('county directory heading')
    for code, p in entries:
        label = _key(geo[code]['stem']) + 'township'
        name = _key(p['name'])
        if not any(name in body[m.end():m.end()+710] for m in re.finditer(re.escape(label), body)):
            raise ValueError('township listing changed')
    # Document checks only flag changes. Do not renew the reviewed edition.


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    prev = previous or json.loads((ROOT/'data/municipal_ohboards.json').read_bytes())
    if prev.get('checked') == day:
        return prev
    geo = json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    rows = defaultdict(list)
    groups = defaultdict(list)
    for code, group in prev['rows'].items():
        for person in group:
            if person['reviewBy'] < day or person.get('end', day) < day:
                continue
            p = dict(person)
            rows[code].append(p)
            groups[p['url']].append((code, p))
    warnings = []
    def check(url):
        try:
            raw = reader(url, limit=24_000_000) if reader is _read else reader(url)
            if url.startswith(BOE):
                _check_elected(raw, groups[url], geo)
                for _, p in groups[url]:
                    p['checked'] = day
            else:
                _check_document(raw, groups[url], geo)
        except Exception as exc:
            return 'OH '+groups[url][0][0][1:6]+' ('+issue(exc)+')'
        return ''
    docs = sorted(u for u in groups if not u.startswith(BOE))
    with ThreadPoolExecutor(3) as pool:
        warnings.extend(r for r in pool.map(check, docs) if r)
    precincts = sorted(set(groups) - set(docs))
    if precincts:
        # Shared county host. Rotate daily, pause after successive failures
        # and immediately respect a denial or rate limit.
        offset = (today.toordinal()*BATCH) % len(precincts)
        failed = 0
        for url in (precincts[offset:]+precincts[:offset])[:BATCH]:
            reason = check(url)
            if reason:
                warnings.append(reason)
                failed += 1
                if failed >= 2 or re.search(r'HTTP (?:401|403|429)', reason):
                    break
            else:
                failed = 0
            if reader is _read:
                sleep(.65)
    result = dict(_package(rows, day, warnings), sources=prev['sources'])
    if not rows:
        result['expired'] = True
    return result
