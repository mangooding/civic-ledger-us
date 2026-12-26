"""County township officer lists for Kansas and North Dakota.

Prior-edition PDF rosters are research leads only. Re-reading an old PDF
never proves continuing service. The Cass County staff pages can confirm an
individual office when a single row on that township's live page matches.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from .http_client import issue as directory_issue
import json
import re
from time import monotonic, sleep
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _key, _plain, _package, _read


def _cass(text, township, person):
    """Check one name and title in one staff row, not web navigation."""
    title = re.search(r'(?is)<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>', text)
    if not title or not _key(_plain(title[1])).startswith(_key(township)+'township'):
        return False
    name = person['name'].split()
    offices = {
        'chair': ('chair', 'chairman'),
        'clerk': ('clerk', 'clerkzoningadministrator'),
        'treasurer': ('treasurer',),
        'clerk_treasurer': ('clerktreasurer', 'clerktreasurerzoningadministrator'),
        'board': ('supervisor',),
        'assessor': ('assessor',),
        'deputy_clerk': ('deputyclerk',),
    }
    variants = {_key(person['name'])}
    for i in range(1, len(name)):
        variants.add(_key(' '.join(name[i:]+name[:i])))
    for row in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>', text):
        cells = [_key(_plain(s)) for s in re.findall(r'(?is)<td\b[^>]*>(.*?)</td>', row)]
        if len(cells) >= 2 and cells[0] in variants and cells[1] in offices.get(person['role'], ()):
            return True
    # Some pages use list cards instead of a tabular directory. Require
    # adjacent visible lines in the same card, not a site-wide name match.
    for card in re.findall(r'(?is)<li\b[^>]*>(.*?)</li>',text):
        labels = [_key(_plain(v)) for v in re.split(r'<[^>]+>',card) if _key(_plain(v))]
        if len(labels)>=2 and labels[0] in variants and labels[1] in offices.get(person['role'],()):
            return True
    return False


def _first_read(blob, entries):
    """For indexed PDFs initially unavailable over HTTP, verify each office
    holder's surname and given name on the documented page before pinning."""
    from io import BytesIO
    from pypdf import PdfReader
    pdf = PdfReader(BytesIO(blob))
    pages = [_key(p.extract_text()) for p in pdf.pages]
    for code, person in entries:
        number = person['url'].partition('#page=')[2]
        body = pages[int(number)-1] if number else ''.join(pages)
        words = person['name'].split()
        if not all(_key(w) in body for w in (words[0],words[-1])):
            raise ValueError('page changed')


def refresh(previous, day, reader=_read):
    seed = json.loads((ROOT/'data/municipal_prairiesky.json').read_bytes())
    previous = previous or seed
    if previous.get('checked') == day and not previous.get('warnings'):
        return previous
    today = date.fromisoformat(day)
    saved = {(code, p['name'], p['role']): p
             for code, group in previous['rows'].items() for p in group}
    groups = defaultdict(list)
    for code, people in seed['rows'].items():
        for p in people:
            groups[p['url'].partition('#')[0]].append((code, p))
    rows = defaultdict(list)
    warnings = []
    digests = {**seed['digests'], **previous.get('digests',{})}
    pdfs = [u for u in groups if urlsplit(u).hostname != 'www.casscountynd.gov']
    with ThreadPoolExecutor(3) as pool:
        tasks = {url: pool.submit(reader, url) for url in pdfs}
        for url, task in tasks.items():
            try:
                blob = task.result()
                digest = sha256(blob).hexdigest()
                if not blob.startswith(b'%PDF-') or (url in digests and digest != digests[url]):
                    raise ValueError('edition needs review')
                if url not in digests:
                    _first_read(blob,groups[url])
                    digests[url] = digest
                checked = True
            except Exception as err:
                checked = False
                warnings.append(f'{urlsplit(url).hostname} ({directory_issue(err)})')
            for code, p in groups[url]:
                old = saved.get((code,p['name'],p['role']), p)
                rows[code].append(dict(p, checked=day if checked else old['checked']))
    # A separate shared request budget keeps one slow host from blocking
    # unrelated county checks. Rotate the first township across days.
    sites = sorted(set(groups)-set(pdfs))
    start = (today.toordinal()*7) % len(sites)
    stop = monotonic()+70
    failed = 0
    unresolved = 0
    for url in sites[start:]+sites[:start]:
        text = ''
        if failed < 2 and monotonic() < stop:
            try:
                if reader is _read:
                    sleep(.55)
                text = reader(url).decode('utf-8', 'replace')
                if not re.search(r'<(?:tr|li)\b',text,re.I):
                    raise ValueError('no staff table')
                failed = 0
            except Exception:
                failed += 1
        township = url.rstrip('/').split('/')[-1].removesuffix('-township')
        for code,p in groups[url]:
            if text and _cass(text, township, p):
                current = dict(p, checked=day)
                current.pop('evidence',None)
            else:
                unresolved += 1
                old = saved.get((code,p['name'],p['role']), p)
                if not text and date.fromisoformat(old['checked']) >= today-timedelta(days=21):
                    current = dict(old)
                else:
                    current = dict(p)
            rows[code].append(current)
    if unresolved:
        warnings.append(f'Cass County indexed records awaiting direct office confirmation ({unresolved})')
    return dict(_package(rows,day,warnings,digests), sources=seed['sources'])
