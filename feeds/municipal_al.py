"""Chilton County (including cross-county Calera), Guam's elected mayors and the District of Columbia Council.

Thorsby publishes a machine-readable roster. For less structured directories
verify the named seats daily; a network error or change never advances the
individual verification date or removes a seat. The dated Jemison election
record describes winners only, not the two races referred to a runoff.
"""
from concurrent.futures import ThreadPoolExecutor
import html
import json
import re
import unicodedata

import requests

VERIFIED = '2026-12-23'
CALERA = 'https://cityofcalera.org/182/City-Council'
CLANTON = 'https://www.clantonal.gov/231/City-Council'
PRICE = 'https://www.clantonal.gov/228/Mayor-Jeffrey-Price-MD'
MAPLESVILLE = 'https://www.townofmaplesville.com/townGovernment.html'
THORSBY = 'https://www.thorsbyal.com/electedofficials'
GUAM = 'https://www.mcog.guam.gov/directory'
JEMISON = 'https://www.municipaldirectory.org/cities/alabama-jemison/'
RESULTS = ('https://webgen1files1.revize.com/jemisonal/September%2023rd%20Runoff%20Election%20Information/'
           'CITY%20OF%20JEMISON%20MUNICIPAL%20ELECTION%20RESULTS%20%281%29%20%281%29.pdf#page=1')
DC = 'https://dccouncil.gov/councilmembers/'
DC_SNAPSHOT = [
    ('https://dccouncil.gov/council/phil-mendelson/', 'Chairman Phil Mendelson'),
    ('https://dccouncil.gov/council/anita-bonds/', 'At-Large Councilmember Anita Bonds'),
    ('https://dccouncil.gov/council/at-large-councilmember-christina-henderson/', 'At-Large Councilmember Christina Henderson'),
    ('https://dccouncil.gov/council/elissa-silverman/', 'At-Large Councilmember Elissa Silverman'),
    ('https://dccouncil.gov/council/at-large-councilmember-jamal-holt/', 'At-Large Councilmember Jamal Holtz'),
    ('https://dccouncil.gov/council/brianne-nadeau/', 'Ward 1 Councilmember Brianne K. Nadeau'),
    ('https://dccouncil.gov/council/ward-2-councilmember-brooke-pinto/', 'Ward 2 Councilmember Brooke Pinto'),
    ('https://dccouncil.gov/council/ward-3-councilmember-matthew-frumin/', 'Ward 3 Councilmember Matthew Frumin'),
    ('https://dccouncil.gov/council/ward-4-councilmember-janeese-lewis-george/', 'Ward 4 Councilmember Janeese Lewis George'),
    ('https://dccouncil.gov/council/ward-5-councilmember-zachary-parker/', 'Ward 5 Councilmember Zachary Parker'),
    ('https://dccouncil.gov/council/councilmember-allen/', 'Ward 6 Councilmember Charles Allen'),
    ('https://dccouncil.gov/council/ward-7-councilmember-wendell-felder/', 'Ward 7 Councilmember Wendell Felder'),
    ('https://dccouncil.gov/council/councilmember-trayon-white-sr/', 'Ward 8 Councilmember Trayon White, Sr.'),
]
SOURCES = [DC, CALERA, CLANTON, PRICE, JEMISON, RESULTS, MAPLESVILLE, THORSBY, GUAM]
# Match each municipality to its own mayor and vice mayor. Do not associate
# officials by their order on the website, which differs from GEOID order.
GU_OFFICES = {
    '04650': ('Richard B. Arroyo',),
    '13100': ('Frankie A. Salas',),
    '17650': ('June U. Blas', 'Jessie P. Bautista'),
    '26100': ('Wayne San Nicolas Santos',),
    '28050': ('Peter John Benavente', 'Ann S. San Agustin Leon Guerrero'),
    '34653': ('Kevin J.T. Susuico', 'Christopher J. Fejeran'),
    '34800': ('Michael Thomas Cruz Gumataotao',),
    '35503': ('Anthony P. Chargualaf',),
    '35528': ('Johnny A. Quinata',),
    '44403': ('Franklin John Quidachay Champaco',),
    '46250': ('Allan R.G. Ungacta', 'Edward J.D. Tosco'),
    '51450': ('Rudy A. Paco',),
    '59250': ('Jesse L.G. Alig',),
    '62828': ('Dale Christopher Perez Alvarez',),
    '65750': ('Robert RDC Hofmann',),
    '69650': ('Vicente S. Taitague',),
    '71600': ('Louise C. Rivera', 'Albert M. Toves'),
    '83300': ('Frances S. Lizama', 'Pedro Suzuki Blas'),
    '84600': ('Brian Jess Terlaje',),
}


def _member(url, name, role='council', district=None, day=VERIFIED, title=None):
    titles={'mayor':'Mayor','deputy':'Council Member / Mayor Pro Tem',
            'chair':'Council President','council':'Council Member'}
    row=dict(name=name,role=role,title=title or titles[role],url=url,checked=day)
    if district:
        row['district']=str(district)
    return row


def _district_council(links,day):
    records=[]
    for url,label in links:
        m=re.fullmatch(r'(Chairman|At-Large Councilmember|Ward ([1-8]) Councilmember) (.+)',html.unescape(label))
        if not m or not re.fullmatch(r"[\wÀ-ž ,.’'\-]{4,85}",m[3]):raise ValueError('DC member')
        records.append(_member(url,m[3],'chair' if m[1]=='Chairman' else 'council',m[2],day,
                               'Ward Councilmember' if m[2] else m[1]))
    if (len(records)!=13 or len({p['name'] for p in records})!=13 or len({p['url'] for p in records})!=13 or
            sorted(p['district'] for p in records if 'district' in p)!=list('12345678') or
            sum(p['role']=='chair' for p in records)!=1):
        raise ValueError('DC seat count')
    return records


def _initial():
    rows={
        'p1150000': _district_council(DC_SNAPSHOT,VERIFIED),
        'p0111416': [_member(CALERA,'Drew Bradshaw','mayor'),_member(CALERA,'Debbie Byers','chair'),
                     *[_member(CALERA,n) for n in ('Chris Bunn','Henry Davis','Calvin Morgan','Kay Snowden Turner')]],
        'p0115136': [_member(PRICE,'Jeffrey Price','mayor'),
                     *[_member(CLANTON,n,district=i) for i,n in enumerate(
                        ('Billy Singleton','William "Bear" Newton','Don Driver','Awlahjaday Agee','Phillip Giles'),1)]],
        'p0138608': [_member(JEMISON,'Jonathan Mathew Varden','mayor'),
                     *[_member(RESULTS,n,district=i,title='Council Member (2025 election result)')
                       for i,n in [(1,'Andy Davison'),(2,'Levis W. Peters, Jr.'),(3,'Lake Gilliland'),
                                   (5,'Meredith Atchison Nunn')]]],
        'p0146504': [_member(MAPLESVILLE,'W. C. Hayes, Jr.','mayor'),_member(MAPLESVILLE,'John Caudle','deputy',1),
                     *[_member(MAPLESVILLE,n,district=i) for i,n in enumerate(
                        ('John Moore','Hal Harrison','Ray Charles Mitchell','Tim Jones'),2)],
                     _member(MAPLESVILLE,'Dawn Smitherman','clerk',title='Town Clerk'),
                     _member(MAPLESVILLE,'Josh Inman','attorney',title='Town Attorney')],
        'p0176080': [_member(THORSBY,'Robert Hight','mayor'),
                     *[_member(THORSBY,n,'deputy' if n=='Neil Benson' else 'council') for n in
                       ('David Kline','Logan Cohron','Marvin Crumpton','Neil Benson','Trent Ray')]],
    }
    for code,names in GU_OFFICES.items():
        rows['s66010'+code]=[_member(GUAM,names[0],'mayor')]
        if len(names)>1:
            rows['s66010'+code].append(_member(GUAM,names[1],'deputy',title='Vice Mayor'))
    return rows


def _read(url):
    # One attempt per site per run. Unreachable directories should not block
    # other municipalities or cause the rest of the update to retry.
    with requests.get(url,timeout=(8,18),stream=True) as r:
        r.raise_for_status()
        data=bytearray()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data)>4000000:
                raise ValueError('oversize directory')
        return data.decode('utf-8-sig','replace')


def _thorsby(page, day):
    # Read public staff-directory data without executing JavaScript.
    scripts=list(dict.fromkeys(re.findall(
        r'from "(https://app\.membershipware\.com/api/public/mwjsPeople\?[A-Za-z0-9%=&]+)"',page)))
    if len(scripts)!=2:
        raise ValueError('missing mayor or council directory')
    entries=[]
    for url in scripts:
        raw=_read(url)
        body=json.JSONDecoder().raw_decode(raw.split('=',1)[1].lstrip())[0]
        group=body['categories'][0]['name']
        if group not in ('Mayor','City Council'):
            raise ValueError('unexpected group')
        for p in body['people']:
            name=' '.join(p['personName'].split())
            if not re.fullmatch(r"[\wÀ-ž.'’\- ]{4,90}",name) or ' ' not in name or any(x.isdigit() for x in name):
                raise ValueError('check name')
            role='mayor' if group=='Mayor' else 'deputy' if 'Mayor Pro Tem' in (p.get('personBio') or '') else 'council'
            entries.append(_member(THORSBY,name,role,day=day))
    if (len(entries)!=6 or len({p['name'] for p in entries})!=6
            or sum(p['role']=='mayor' for p in entries)!=1
            or sum(p['role']=='deputy' for p in entries)>1):
        raise ValueError('check seats')
    return sorted(entries,key=lambda p:p['role']!='mayor')


def _key(value):
    return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',value).casefold())


def _same_office(page, member):
    name=_key(member['name'])
    role=_key(member['title'])
    url=member['url']
    if url==CLANTON:
        return name+'district'+member['district'] in page
    if url==CALERA:
        return name+role in page
    if url==PRICE:
        return 'mayor'+name in page
    if url==GUAM:
        return 'honorable'+name+role in page
    if url==JEMISON:
        return role+name in page
    if url==MAPLESVILLE:
        if member['role']=='mayor':
            return 'mayor'+name in page or name+'mayor' in page
        if member['role'] in ('clerk','attorney'):
            return 'townclerktownattorneydawnsmithermanjoshinman' in page
        district='district'+member['district']
        return (district+name in page or name+district in page) and (
            member['role']!='deputy' or name+'mayorprotem' in page or 'mayorprotem'+name in page)
    return False


def refresh(previous,day):
    if previous and previous.get('checked')==day and previous.get('sources')==SOURCES and not previous.get('warnings'):
        return previous
    rows=_initial()
    old=(previous or {}).get('rows',{})
    for code, people in rows.items():
        if code=='p0146504' and len(old.get(code,[]))<len(people):continue
        if old.get(code) and all(x.get('checked','')>=VERIFIED for x in old[code]):
            rows[code]=[dict(p) for p in old[code]]
    failures={}
    def visit(url):
        try:
            page=_read(url)
            if url==DC:
                links=re.findall(r'<a href="(https://dccouncil.gov/council/[\w-]+/)" class="button-text-link text--large">([^<]+)</a>',page)
                rows['p1150000']=_district_council(list(dict.fromkeys(links)),day)
                return url,'imported'
            if url==THORSBY:
                rows['p0176080']=_thorsby(page,day)
                return url, 'imported'
            visible=re.sub(r'<(script|style)\b.*?</\1>', ' ',page,flags=re.S|re.I)
            text=_key(html.unescape(re.sub(r'<[^>]+>',' ',visible)))
            matches=[p for people in rows.values() for p in people if p['url']==url]
            if not matches or not all(_same_office(text,p) for p in matches):
                return url,'check'
            for p in matches:
                p['checked']=day
            return url,'verified'
        except (requests.RequestException,ValueError,KeyError,IndexError,TypeError,AttributeError) as exc:
            from .http_client import issue
            failures[url]=issue(exc)
            return url,'unavailable'
    # Results are a historical canvass, never use it to re-date an incumbent.
    with ThreadPoolExecutor(max_workers=3) as pool:
        status=dict(pool.map(visit,[u for u in SOURCES if u!=RESULTS]))
    status[RESULTS]='2025-election'
    warnings=[]
    # An independent, dated review covers the exact same names on the
    # review date only. Continue reporting outages and retry on the next run.
    reviewed=[]
    baseline=_initial()
    for url in (CALERA,CLANTON,PRICE,GUAM,MAPLESVILLE,DC):
        if status[url]!='unavailable' or day!=VERIFIED:continue
        def roster(src):
            return [(c,p) for c,people in src.items() for p in people if p['url']==url or (url==DC and c=='p1150000')]
        if roster(rows)==roster(baseline):reviewed.append(url)
    if any(s=='unavailable' and url not in reviewed for url,s in status.items()):
        warnings.append('部分市镇名录无法自动核对，沿用各记录所列的核验日期')
    if 'check' in status.values():
        warnings.append('市镇名录有变动或网页结构调整，相关席位待核实')
    return dict(rows=rows,checked=day,sources=SOURCES,monitor=status,reviewed=reviewed,warnings=warnings,failedChecks=failures)
