"""Officeholder directories from eight Kansas counties and Minnehaha, SD.

Initial editions were read from the counties' indexed HTML and PDF pages.
A failed recheck cannot extend a date. Election candidates and expired seats
are excluded. Do not assign an ambiguous township by name alone.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import Directory, _key, _plain, _read, _package
from .municipal_plains import POSITIONS
from .municipal_dakota import person


SOURCES = {
    'Riley': 'https://www.rileycountyks.gov/DocumentCenter/View/1602/Township-Officers--pdf?bidId=',
    'Butler': 'https://www.bucoks.gov/DocumentCenter/View/266/2026-Township-list?bidId=',
    'Clark': 'https://www.clarkcountyks.com/county-commissioners/page/township-board-members',
    'Thomas': 'https://www.thomascountyks.gov/1231/Township-Officers',
    'Franklin': 'https://www.franklincoks.org/799/Township-Boards',
    'Minnehaha': 'https://www.minnehahacounty.gov/residents/townships/townships.php',
    'Rice': 'https://cms9files1.revize.com/ricecountyks/Document%20Center/Clerk/Township%20Officers.pdf',
    'McPherson': 'https://mcphersoncountyks.us/DocumentCenter/View/2949/Township-Officials?bidId=',
    'Miami': 'https://www.miamicountyks.gov/DocumentCenter/View/310/County-Boards?bidId=',
}


def _text(blob):
    if blob.startswith(b'%PDF'):
        from pypdf import PdfReader
        return [p.extract_text() for p in PdfReader(BytesIO(blob)).pages]
    return [_plain(re.sub(r'(?is)<(style|script).*?</\1>', ' ', blob.decode('utf-8')))]


def _minnehaha(d, blob, day):
    """A full roster of three supervisors, clerk and treasurer per township."""
    url=SOURCES['Minnehaha']
    if b'TOWNSHIP BOARD MEMBER' not in blob.upper():
        raise ValueError('board header missing')
    code=None
    result=defaultdict(list)
    for match in re.finditer(r'<tr\b[^>]*>(.*?)</tr>',blob.decode('utf-8'),re.I|re.S):
        cells=[_plain(x) for x in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',match[1],re.S|re.I)]
        cells=[x for x in cells if x]
        if not cells:continue
        if 'TOWNSHIP #' in cells[0].upper():
            place=cells[0].upper().partition(' TOWNSHIP #')[0]
            code=d.match('SD',place,'township','Minnehaha')
            continue
        if not code or len(cells)<2:continue
        office=cells[0].lower()
        if office not in ('clerk','treasurer','supervisor','chairman'):continue
        name=cells[1]
        if not person(name) or re.search(r'[\d@]|office|contact|road|street|township',name,re.I):
            raise ValueError('officer column changed')
        role,title=POSITIONS[office]
        review=(date.fromisoformat(day)+timedelta(days=90)).isoformat()
        result[code].append(dict(name=name,role=role,title=title,url=url,checked=day,reviewBy=review))
    if len(result)<22:raise ValueError('missing townships')
    for people in result.values():
        counts=Counter(p['role'] for p in people)
        if (counts['clerk']!=1 or counts['treasurer']!=1 or counts['chair']>1
                or counts['chair']+counts['board']!=3 or len({_key(p['name']) for p in people})!=5):
            raise ValueError('board changed')
    return result


def _check_edition(d, blob, cached):
    # An archived yearbook remains valid only until its recorded review
    # cutoff. A match is a publication check, never a new term.
    pages=[_key(x) for x in _text(blob)]
    if not cached:raise ValueError('edition expired')
    for code,people in cached.items():
        place=_key(d.geo[code]['stem'])
        for p in people:
            idx=int(p['url'].partition('#page=')[2] or 1)-1
            txt=pages[idx]
            office=p['title'].split()[-1].lower()
            if place not in txt or _key(p['name']) not in txt or office not in txt:
                raise ValueError('new edition requires review')
    return cached


def refresh(previous, day, reader=_read):
    previous=previous or {}
    day=date.fromisoformat(day).isoformat()
    if previous.get('checked')==day and not previous.get('warnings') and previous.get('sources')==list(SOURCES.values()):
        return previous
    saved=defaultdict(lambda:defaultdict(list))
    for code,people in previous.get('rows',{}).items():
        for p in people:
            if day<=p['reviewBy']:
                saved[p['url'].split('#')[0]][code].append(p)
    d=Directory(day)
    def load(item):
        county,url=item
        cached=saved[url]
        try:
            blob=reader(url)
            digest=sha256(blob).hexdigest()
            if county=='Minnehaha':
                group=_minnehaha(d,blob,day)
            else:
                group=_check_edition(d,blob,cached)
                if previous.get('digests',{}).get(county) not in (None,digest):
                    raise ValueError('edition changed')
            return group,digest,None
        except Exception as exc:
            return cached,None,f'{county} ({type(exc).__name__})'
    warnings=[];digests={}
    with ThreadPoolExecutor(3) as pool:
        for county,(rows,digest,warning) in zip(SOURCES,pool.map(load,SOURCES.items())):
            d.rows.update(rows)
            if warning:warnings.append(warning)
            if digest:digests[county]=digest
    result=dict(_package(d.rows,day,warnings,digests),sources=list(SOURCES.values()))
    if not result['rows']:result['expired']=True
    return result
