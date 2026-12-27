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

from .http_client import issue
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


def _riley(d, pages, cached):
    """Rows may continue onto another page. Match office, township and expiry."""
    if not cached:raise ValueError('expired')
    text=_key(' '.join(pages))
    for c,group in cached.items():
        stem=_key(d.geo[c]['stem'])
        for p in group:
            office=_key(p['title'].removeprefix('Township '))
            anchor=stem+office+_key(p['name'])
            if text.count(anchor)!=1:raise ValueError('Riley row changed')
            following=text.split(anchor,1)[1][:220]
            # The first January term after this exact row must be its own.
            end=re.search(r'january(20[0-9]{2})',following)
            if not end or int(end[1])!=int(p['endYear']):
                raise ValueError('Riley term changed')
            if re.search(r'(trustee|clerk|treasurer)',following[:end.start()]):
                raise ValueError('Riley incomplete row')
    return cached


def _thomas(d, blob, cached, day):
    """Validate every township and role. CivicPlus page chrome varies per fetch."""
    html=re.sub(r'(?is)<(style|script)\b.*?</\1>', ' ',blob.decode('utf-8'))
    if not cached or not re.search(r'(?i)Township\s+Officers',html):
        raise ValueError('Thomas roster absent')
    headings=list(re.finditer(r'(?is)<(h[2-6])\b[^>]*>(.*?)</\1>',html))
    sections=defaultdict(list)
    for i,m in enumerate(headings):
        end=headings[i+1].start() if i+1<len(headings) else len(html)
        sections[_key(_plain(m[2]))].append(html[m.end():end])
    rows={}
    deadline=(date.fromisoformat(day)+timedelta(days=30)).isoformat()
    canonical=[]
    for code,people in sorted(cached.items()):
        blocks=sections[_key(d.geo[code]['stem'])]
        if len(blocks)!=1 or len(people)!=3:
            raise ValueError('Thomas township changed')
        actual=[]
        for item in re.findall(r'(?is)<li\b[^>]*>(.*?)</li>',blocks[0]):
            match=re.match(r"^([\w.'’ -]+?),\s*(Trustee|Treasurer|Clerk)\b",_plain(item),re.I)
            if match:
                actual.append((_key(match[1]),_key(match[2])))
        expected=[(_key(p['name']),_key(p['title'].removeprefix('Township '))) for p in people]
        if sorted(actual)!=sorted(expected) or {title for _,title in actual}!={'trustee','treasurer','clerk'}:
            raise ValueError('Thomas officers changed')
        canonical.append((code,sorted(actual)))
        rows[code]=[dict(p,checked=day,indexedRoll=False,reviewBy=deadline) for p in people]
    return rows,sha256(repr(canonical).encode('ascii')).hexdigest()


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
            elif county=='Thomas':
                group,digest=_thomas(d,blob,cached,day)
            else:
                group=_riley(d,_text(blob),cached) if county=='Riley' else _check_edition(d,blob,cached)
                if previous.get('digests',{}).get(county) not in (None,digest):
                    raise ValueError('edition changed')
            return group,digest,None
        except Exception as exc:
            return cached,None,f'{county} ({issue(exc)})'
    warnings=[];digests={}
    with ThreadPoolExecutor(3) as pool:
        for county,(rows,digest,warning) in zip(SOURCES,pool.map(load,SOURCES.items())):
            d.rows.update(rows)
            if warning:warnings.append(warning)
            if digest:digests[county]=digest
    result=dict(_package(d.rows,day,warnings,digests),sources=list(SOURCES.values()))
    if not result['rows']:result['expired']=True
    return result
