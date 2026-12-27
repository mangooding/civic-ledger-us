"""Indiana township executives and Ohio township boards from public directories.

Only names, offices, seat dates and public roster references are retained.
The same English title has different legal roles in the two states.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from io import BytesIO
from time import sleep
from unicodedata import normalize
import re
import requests
import json
import threading
from pathlib import Path

from .municipal_mayor import Directory, _clean, _fresh, _key, _name, _package, _plain, _read

ITA = 'https://www.ita-in.org/site_page.cfm?pk_association_webpage_menu=10936&pk_association_webpage=29098'
MUSKINGUM = 'https://www.muskingumcountyoh.gov/Contacts/Townships/'
BELMONT = 'https://belmontcountyengineer.com/townships/'
WESTCHESTER='https://westchestertrustee.org/contact/'
FRENCH='https://www.townoffrenchlick.com/town-council'
HUDSON='https://www.hudsontown.org/index.php/government/clerk-treasurer'
HAMMOND='https://www.gohammond.com/departments/city-clerk/'
ORANGE='https://www.orange-county-indiana-township-trustees.org/'
SPENCER='https://www.in.gov/counties/spencer/government/township-trustees'
LAPORTE='https://laporteco.in.gov/Elections/ElectionResults/2022General/INLAPG22_ElecSummary.pdf#page=5'
HUDSON_ROSTER='https://spectrumvote.com/in/laporte-county/officials/hudson-township'
LOCAL={
    SPENCER: ('s1814731018','Jane Lynam','executive','Township Trustee'),
    WESTCHESTER: ('s1812782484','Suzanne Philbrick','executive','Township Trustee'),
    HUDSON: ('p1835086','Lindsay Ebert','clerk_treasurer','Clerk Treasurer'),
    HAMMOND: ('p1831000','Robert J. Golec','clerk','City Clerk'),
}
LAKE='https://legacy.lakecountyin.org/dA/8ee74908-61bf-46b8-8c34-a648d6d3ed59/pdfFile/PUBLIC%20OFFICIALS%20DIRECTORY.pdf?language_id=1'
# The county publication explicitly dates these seats through December 2026.
# Apply as an expiring overlay, leaving the daily association checks separate.
LAKE_BOARD={
    'Calumet':(16,'Jacqueline (Jackie) Holmes','Larry E. Tillman II','Michael L. Protho'),
    'Cedar Creek':(16,'Dan L. Blankenship','Dorothy E. Eich','Randall Wietbrock'),
    'Center':(17,'William E. Babjak','Anthony D. Pampalone','Kate Webster'),
    'Eagle Creek':(17,'Erik Hildebrandt','John R. Jurs','Bruce McNeill'),
    'Hanover':(18,'Marilyn Kaper','Richard H. Niemeyer','Charles (Charlie) Kortokrax'),
    'Hobart':(18,'Joe Clemmons','Michael (Mike) Ellis','Susan (Sue) Pelfrey'),
    'North':(19,'Peter Katic','Richard J. Novak','Lisa Salinas-Matonovich'),
    'Ross':(19,'Steven A. Minchuk','Ronald Dudley','Curtis (CP) Pearson'),
    'St. John':(20,'Michael P. Quigley','Lisa Elder','Eric J. Stanich'),
    'West Creek':(20,'Jody Hurr','Michael R. McIntire','William F. Peterson'),
    'Winfield':(21,'Tom Snowden','Jason Gikas','Sherry Gasparovic'),
}
SOURCES = [ITA, MUSKINGUM, BELMONT, ORANGE, FRENCH, *LOCAL]


def _trustee_page(page):
    # Public "Find My Township & Trustee" search, no login. Its mobile and
    # desktop result tables contain the same entries.
    form = dict(this_pk_association_member_directory='347', process='search',
                order_by='', page=str(page), keyword='', CustomField17091='', CustomField14099='')
    sleep(.75)
    with requests.post(ITA, data=form, timeout=(10, 32)) as result:
        result.raise_for_status()
        if not 50000 < len(result.content) < 2000000:
            raise ValueError('unexpected township directory size')
        body = result.content.decode('utf8')
    if '>Trustee</a>' not in body:
        raise ValueError('trustee column not found')
    pairs = re.findall(r'<span class="md-data_A1">\s*([^<>]+)\s*</span>\s*<br />\s*'
                       r'<span class="md-data_A2">\s*([^<>]+)\s*</span>', body)
    if not pairs:
        raise ValueError('no township names')
    pages = re.findall(r"directory_form.page.value='(\d+)'", body)
    return {(_clean(unescape(a)), _clean(unescape(b))) for a,b in pairs}, max(map(int,pages))


def _indiana(directory, pairs):
    for label, name in sorted(set(pairs)):
        match = re.fullmatch(r'(.+?) Township, (.+?) County', label)
        if not match or not _name(name) or not re.fullmatch(r"""[\w ,.()'’"-]+""", name):
            continue
        code = directory.match('IN', match[1], 'township', match[2])
        if not code:
            continue  # Consolidated units cannot be split by a partial name.
        if code=='s1808919306' and name=='Rosemarie Morrow Morrow':
            # Also named in the Lake County directory, p.17.
            name='Rosemarie Morrow'
        # Prefer the elected unit's directory for these townships.
        if match[2]=='Orange' and match[1]!='Paoli' or code=='s1812782484':
            continue
        directory.add(code, name, 'executive', 'Township Trustee', ITA)
    if not 550 <= len(directory.rows) <= 1010 or any(len(v)!=1 for v in directory.rows.values()):
        raise ValueError('Indiana trustee identities or total require review')


def _ita(directory):
    first, pages = _trustee_page(1)
    if not 20 <= pages <= 45:
        raise ValueError('Indiana pagination changed')
    pairs = set(first)
    with ThreadPoolExecutor(2) as pool:
        for group, _ in pool.map(_trustee_page,range(2,pages+1)):
            if len(group)>25 or group & pairs:
                raise ValueError('Indiana duplicated directory page')
            pairs.update(group)
    if len(pairs) <= 25 * (pages-1):
        raise ValueError('Indiana missing directory page')
    _indiana(directory,pairs)


def _ohio(directory, county, label, name, title, url, expires=None):
    code = directory.match('OH', label, 'township', county)
    role = 'board' if title=='Trustee' else 'fiscal'
    if not code or not _name(name) or title not in ('Trustee','Fiscal Officer'):
        raise ValueError('unresolved Ohio record')
    person = directory.add(code, name, role, 'Township '+title, url)
    if expires:
        person['endYear'] = int(expires)
        if expires < directory.day[:4]:
            raise ValueError('Ohio term ended')


def _check_boards(rows, count):
    if len(rows)!=count:
        raise ValueError('missing Ohio township')
    for members in rows.values():
        if (Counter(p['role'] for p in members) != {'board':3,'fiscal':1}
                or len({_key(p['name']) for p in members})!=4):
            raise ValueError('township seats changed')


def _muskingum(directory):
    raw = _read(MUSKINGUM).decode('utf8')
    blocks = re.split(r'<h4 class="text-primary">([^<>]+) Township</h4>', raw)
    for label, block in zip(blocks[1::2], blocks[2::2]):
        for row in re.split(r'<h5\b[^>]*>', block)[1:]:
            holder = re.match(r'([^<>]+?)\s*<small[^>]*>\((Trustee|Fiscal Officer)\)</small>',row)
            term = re.search(r'Term Expires:\s*[^<\d]*(20\d\d)',row)
            if holder and term:
                _ohio(directory,'Muskingum',label.removesuffix(' (ZONED)'),_plain(holder[1]),holder[2],MUSKINGUM,term[1])
    _check_boards(directory.rows,25)


def _belmont(directory):
    from pypdf import PdfReader
    raw = _read(BELMONT).decode('utf8')
    link = re.search(r'href="(https://belmontcountyengineer\.com/wp-content/uploads/[\w./-]+'
                     r'Township-Directory[\w.-]*\.pdf)"',raw,re.I)
    if not link:
        raise ValueError('Belmont directory moved')
    page = PdfReader(BytesIO(_read(link[1]))).pages[1]
    # The PDF is a two-panel table with eight columns per panel. Verify
    # the physical column order of all office labels before using the names.
    anchors=[]
    def locate(text,cm,tm,font,size):
        if normalize('NFKC',text).strip() in ('Trustee','Fiscal Officer'):
            anchors.append((tm[4],tm[5]))
    body = normalize('NFKC',page.extract_text(visitor_text=locate))
    units = re.findall(r'(?m)^([A-Z]+)\s+TOWNSHIP',body)
    rows = re.findall(r'(?m)^(Fiscal Officer|Trustee)\s*\n([^\n]+)',body)
    if len(units)!=16 or len(rows)!=64 or len(anchors)!=64:
        raise ValueError('Belmont layout changed')
    for i,(title,name) in enumerate(rows):
        x,y=anchors[i]
        if (int(x//99)!=i%8 or (y>250)!=(i<32)
                or title!=('Fiscal Officer' if i%32<8 else 'Trustee')):
            raise ValueError('Belmont column alignment changed')
        _ohio(directory,'Belmont',units[(i//32)*8+i%8],_clean(name),title,link[1]+'#page=2')
    _check_boards(directory.rows,16)


# Supplement the three seats already held in the association directory.
# Clay changed between county editions and is deliberately left with that feed.
SPENCER_TOWNS={'Carter':'Angie Schmidt','Grass':'Jeanne Thomas',
               'Hammond':'Jane Lynam','Harrison':'Tracey Gelarden','Huff':'Richard Woznicki',
               'Jackson':'Julie Walls'}


def _spencer(directory,text):
    if not re.search(r'\bTrustees\b',text):
        raise ValueError('Spencer County trustee heading missing')
    rows=[]
    for town,name in SPENCER_TOWNS.items():
        code=directory.match('IN',town,'township','Spencer')
        pat=r'\b'+re.escape(name)+r'\s*[-–—]\s*'+re.escape(town)+r'\b'
        if not code or len(re.findall(pat,text,re.I))!=1:
            raise ValueError('Spencer County trustee section changed')
        rows.append((code,name))
    for code,name in rows:
        directory.add(code,name,'executive','Township Trustee',SPENCER)


def _local(directory,source):
    text=_plain(re.sub(r'(?is)<(script|style).*?</\1>','',_read(source).decode('utf8')))
    if source==SPENCER:
        _spencer(directory,text)
    elif source==ORANGE:
        body=text.split('Orange County Townships ',1)[1]
        labels=['French Lick','Greenfield','Jackson','Northeast','Orleans','Southeast','Stampers Creek']
        for label in labels:
            code=directory.match('IN',label,'township','Orange')
            block=body.split(label+' Township ',1)[1]
            for pos in range(4):
                title='Trustee' if pos==0 else 'Township Board'
                name,block=block.split(', '+title,1)
                if len(name)>55 or not _name(name):raise ValueError('Orange roster changed')
                directory.add(code,_clean(name),'executive' if pos==0 else 'board',
                              'Township Trustee' if pos==0 else 'Township Board Member',source)
        if len(directory.rows)!=7 or any(len(r)!=4 for r in directory.rows.values()):
            raise ValueError('Orange seats')
    elif source==FRENCH:
        names=re.findall(r'([A-Za-z.]+ [A-Za-z.]+) (President|Council Member) Comments or Concerns',text)
        if len(names)!=5 or 'Mindy Pendley Clerk Treasurer' not in text:raise ValueError('French Lick changed')
        for name,title in names:
            directory.add('p1825972',name,'chair' if title=='President' else 'council',
                          'Town Council President' if title=='President' else 'Town Council Member',source)
        directory.add('p1825972','Mindy Pendley','clerk_treasurer','Clerk Treasurer',source)
    else:
        code,name,role,title=LOCAL[source]
        if name not in text or title not in text:raise ValueError('Local office changed')
        end='2028-12-31' if source==HUDSON and 'Term Expires 12/31/2028' in text else None
        directory.add(code,name,role,title,source,end=end)


MI='https://mvic.sos.state.mi.us/Voter/Index/#yourclerk'
MI_QUERY='https://mvic.sos.state.mi.us/Voter/LocalClerk'


def _mi_name(html,unit):
    # Keep only the name under the municipal clerk heading, never the rest
    # of the office contact card. Some counties include no suffix.
    heading=_plain(html)[:115]
    stem=unit['stem'].replace('Village of Grosse Pointe Shores','Grosse Pointe Shores')
    if _key(stem) not in _key(heading):return None
    match=re.search(r'Clerk\s*</h2>\s*</div>\s*<div class="card-body">\s*([^<>\r\n]{3,100})\s*<br\s*/?>',html)
    if not match:return None
    raw=_clean(unescape(match[1]))
    name,_,suffix=raw.partition(',')
    # Keep the state's credential in the existing public display name.
    if _key(suffix)in ('mipmc','mipmcclerk','mipmctownshipclerk','mipmccityclerk'):
        name,suffix=name+', Mipmc',''
    if suffix and _key(suffix) not in ('cityclerk','clerk','townshipclerk','deputyclerk','deputytownshipclerk','deputycityclerk'):
        return None
    name=_name(name)
    if not name or not re.fullmatch(r"""[\w .'"’()\-]+(?:, Mipmc)?""",name,re.I) or re.search(r'vacant|pending|administrator|department|not available|office of',name,re.I):return None
    return name,'deputy_clerk' if 'deputy' in suffix.lower() else 'clerk'


def _michigan(directory,index,old,warnings):
    # Jurisdiction codes come from Michigan's public county clerk search.
    # They are checked against both the Census place and its parent county.
    cache=threading.local()
    stop=threading.Event()
    errors=[]
    directory.rows=defaultdict(list)
    def lookup(pair):
        code,params=pair
        if old.get(code) and all(p.get('checked')==directory.day for p in old[code]):
            return code,'already-checked'
        if stop.is_set():return code,''
        unit=directory.geo[code]
        if (unit['state']!='MI' or params['jurisdictionCode']!=code[-5:] or
                '26'+str(2*int(params['countyID'])-1).zfill(3) not in unit['counties']):
            raise ValueError('Michigan county mismatch')
        if not hasattr(cache,'session'):cache.session=requests.Session()
        sleep(.5)
        try:
            with cache.session.post(MI_QUERY,data=params,timeout=(9,22)) as r:
                if r.status_code in (403,429):stop.set()
                r.raise_for_status()
                if len(r.content)>500000:return code,''
                return code,_mi_name(r.content.decode('utf8'),unit)
        except (requests.RequestException,UnicodeError):
            return code,''
    with ThreadPoolExecutor(4) as pool:
        for code,name in pool.map(lookup,index.items()):
            if name=='already-checked':
                directory.rows[code]=old[code]
            elif name:
                name,role=name
                title='City Clerk' if directory.geo[code]['kind']=='city' else 'Township Clerk'
                if role=='deputy_clerk':title='Deputy '+title
                directory.add(code,name,role,title,MI)
            else:
                errors.append(code)
                if old.get(code):directory.rows[code]=old[code]
                if len(errors)>=20 and len(directory.rows)<30:stop.set()
    if errors:warnings.append('Michigan 部分书记官未核对，保留原记录 '+str(len(errors)))
    return directory.rows,not errors


def refresh(previous,day):
    previous=previous or {}
    checks=dict(previous.get('checks',{}))
    index=previous.get('miIndex') or json.loads((Path(__file__).resolve().parents[1]/'data/municipal_midwest.json').read_bytes()).get('miIndex',{})
    prior={url:defaultdict(list) for url in SOURCES+[MI]}
    for code,group in previous.get('rows',{}).items():
        for p in group:
            source=BELMONT if p['url'].startswith('https://belmontcountyengineer.com/') else p['url']
            if source in prior and _fresh(p,day):
                prior[source][code].append(p)
    warnings=[]
    directory=Directory(day)
    result={}
    for source in SOURCES:
        if checks.get(source)==day and prior[source] and (source!=SPENCER or len(prior[source])==len(SPENCER_TOWNS)):
            result.update(prior[source])
            continue
        directory.rows=defaultdict(list)
        try:
            read={ITA:_ita,MUSKINGUM:_muskingum,BELMONT:_belmont}.get(source)
            if read:read(directory)
            else:_local(directory,source)
            if len(directory.rows)<.95*len(prior[source]):
                raise ValueError('directory incomplete')
            result.update(directory.rows)
            checks[source]=day
        except Exception as exc:
            warnings.append('市镇名录读取失败，保留原记录 '+source+' ('+type(exc).__name__+')')
            result.update(prior[source])
    if index:
        # Imported clerk data apply to precisely one state code, county,
        # source and day. Retry all other units normally.
        seed=json.loads((Path(__file__).resolve().parents[1]/'data/municipal_midwest.json').read_bytes())
        for code,params in index.items():
            if seed.get('miIndex',{}).get(code)!=params:continue
            group=seed['rows'].get(code,[])
            if len(group)==1 and group[0].get('url')==MI and group[0]['checked']==day:
                prior[MI][code]=[dict(group[0])]
        if checks.get(MI)==day:
            result.update(prior[MI])
        else:
            rows,ok=_michigan(directory,index,prior[MI],warnings)
            result.update(rows)
            if ok:checks[MI]=day
    if day not in checks.values() or not result:
        raise ValueError('Midwest directories unavailable')
    if day<='2026-12-31':
        directory.rows=defaultdict(list)
        # LaPorte County's 2022 general-election return p.5 records the
        # Hudson board vote. These two seats also match the local roster.
        # Leave the trustee and third seat out while the two rosters differ.
        hudson='s1809135068'
        for member in ('Roger Teska','David Paul (Racket) Wilson'):
            directory.add(hudson,member,'board','Township Board Member',LAPORTE,
                          end='2026-12-31',asOf='2022-11-08',checked='2026-12-23')
        result.setdefault(hudson,[]).extend(directory.rows[hudson])
        for label,(page,*board) in LAKE_BOARD.items():
            code=directory.match('IN',label,'township','Lake')
            if not code:raise ValueError('Lake County subdivision changed')
            url=LAKE+'#page='+str(page)
            incumbent={'Hobart':'Fred Williams','Ross':'Eric A. Blackmon Sr.'}.get(label)
            if incumbent:
                result.pop(code,None)
                directory.add(code,incumbent,'executive','Township Trustee',url,
                              end='2026-12-31',checked='2026-12-23')
            for name in board:
                directory.add(code,name,'board','Township Board Member',url,
                              end='2026-12-31',checked='2026-12-23')
            result.setdefault(code,[]).extend(directory.rows[code])
    return dict(_package(result,day,warnings),checks=checks,
                miIndex=index,sources=SOURCES+([MI] if index else [])+([LAKE,LAPORTE,HUDSON_ROSTER] if day<='2026-12-31' else []))
