"""Ohio township boards identified by county and township, with term-aware updates.

Township trustees are board members. A township fiscal officer is a separate
office. Preserve a town's own public roster URL or the exact county PDF page.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
import re
import time
from urllib.parse import urlsplit

from .municipal_mayor import Directory, _clean, _fresh, _key, _package, _read
from .municipal_buckeye import _html


COUNTIES = {
    'Union': 'https://www.unioncountyohio.gov/media/Officials/Engineer/home/TownshipDirectory.pdf',
    'Scioto': 'https://www.sciotocountyengineer.org/scetownships.html',
    'Paulding': 'https://pauldingcountyengineer.com/townships/',
    'Jackson': 'https://www.jacksoncountyohio.us/wp-content/uploads/2026/09/Revised-Township-Official-list-08-2026.pdf',
    'Highland': 'https://highlandcountyeng.org/images/PDFs2026/Township_Trustee_List_2026.pdf',
    'Clinton': 'https://www.clintoncountyengineer.org/_files/ugd/3bfeb7_10a0f69d15be4b01a2a56b8b5152fd28.pdf',
    'Athens': 'https://athenscountyengineer.org/wp-content/uploads/2024/04/ATHENS-CO.-TOWNSHIP-TRUSTEES-2024-1.pdf',
    'Brown': 'https://www.browncountyengineer.org/township-info.html',
    'Hardin': 'https://hardincountyohio.gov/wp-content/uploads/2026/04/township_officials.pdf',
    'Richland': 'https://rcengineer.com/wp-content/uploads/2026/03/OFFICIAL-DIRECTORY-2026-current-3-3-26.pdf',
}
AUGLAIZE = 'https://www2.auglaizecounty.org/county-info/township-trustees/'
WOOD = 'https://www.woodcountytownships.com/'
LOCAL = {
    'Auglaize': ('Clay', 'Duchouquet', 'German', 'Goshen', 'Jackson', 'Logan', 'Moulton',
                 'Noble', 'Pusheta', 'Salem', 'St. Marys', 'Union', 'Washington', 'Wayne'),
    'Wood': ('Bloom', 'Center', 'Freedom', 'Grand Rapids', 'Henry', 'Jackson', 'Lake',
             'Liberty', 'Middleton', 'Milton', 'Montgomery', 'Perry', 'Plain', 'Portage',
             'Perrysburg', 'Troy', 'Washington', 'Webster', 'Weston'),
}
SOURCES = {url:(county,None) for county,url in COUNTIES.items()}
for county,towns in LOCAL.items():
    for town in towns:
        slug = town.lower().replace('.', '').replace(' ', '-')
        uri = AUGLAIZE + slug + '-township-trustees' if county == 'Auglaize' else WOOD + slug
        SOURCES[uri] = (county,town)


def _person(value):
    name = _clean(value)
    if not re.fullmatch(r"[A-Za-zÀ-ÿ.,'’ -]{4,58}", name) or not 2<=len(name.split())<=6:
        return
    if re.search(r'\b(?:trustees?|fiscal|officer|clerk|president|county|village|road|garage|box|street|office|phone|chairman|contact|township|tax|official|town|email|vacant|zoning|tbd|inspector|ohio|oh|zip|fax|twp)\b', name, re.I):
        return
    return name


def _web(county,town,blob,add):
    lines = _html(blob)
    if town:
        if not _key(lines[0]).startswith(_key(town+' Township')) or county not in lines[0]:
            raise ValueError('township heading')
        for line in dict.fromkeys(lines):
            # Skip photo captions and meeting notices. Only named office rows.
            m = re.fullmatch(r"(.+?)\s*"+('-' if county=='Auglaize' else ',')+r"\s*(Trustee|Fiscal Officer)",line)
            if m:add(town,m[1],m[2]=='Fiscal Officer')
    elif county=='Scioto':
        for i,line in enumerate(lines):
            m = re.fullmatch('([A-Za-z ]+) Township (Trustees|Fiscal Officer)',line)
            if not m:continue
            fiscal=m[2]=='Fiscal Officer'
            for name in lines[i+1:i+(2 if fiscal else 4)]:add(m[1],name,fiscal)
    elif county=='Paulding':
        unit=None
        for i,line in enumerate(lines):
            if re.fullmatch('[A-Za-z ]+ Township',line):
                unit=line[:-9]
            if not unit:continue
            if line=='Trustees:':
                for name in lines[i+1:i+11]:
                    if name.endswith(':'):break
                    add(unit,name,False)
            elif line=='Fiscal Officer:':
                add(unit,lines[i+1],True)
                unit=None
    elif county=='Brown':
        edition=next((s[-4:] for s in lines if re.fullmatch(r'Township Officials 20\d\d',s)),None)
        if not edition:raise ValueError('Brown directory edition')
        for i,line in enumerate(lines):
            if line!='Trustees' or not i:continue
            unit=lines[i-1]
            for n in range(i+1,min(i+14,len(lines))):
                end=re.fullmatch(r'\(Exp:\s*(\d\d-\d\d-\d\d)\)',lines[n])
                if end:add(unit,lines[n-1],False,end=datetime.strptime(end[1],'%m-%d-%y').date().isoformat())
                if lines[n]=='Fiscal Officer (Clerk)':
                    for name in lines[n+1:n+3]:
                        if _person(name):
                            add(unit,name,True,edition=edition)
                            break
                    break


def _richland(reader,add):
    # PDF text order interleaves adjacent columns and two pairs of headings.
    # Read only the checked row/column layout. No offices from the villages
    # underneath Weller and Worthington on the first sheet.
    sections = (
        (('Weller','Worthington'),),
        (('Blooming Grove','Butler','Monroe','Perry'),
         ('Cass','Franklin','Plymouth','Sandusky'),
         ('Jackson','Jefferson','Sharon','Springfield'),
         ('Madison','Mifflin','Troy','Washington')),
    )
    if len(reader.pages)!=2 or not re.search(r'(?m)^2026\s*$',reader.pages[0].extract_text()):
        raise ValueError('Richland sheets')
    for pg,section in enumerate(sections,1):
        origins=(24,412) if pg==1 else (35,430,846,1238)
        offsets=(140,) if pg==1 else (111,361,610,859)
        def visit(text,cm,tm,font,size):
            m=re.match(r"^([A-Za-z.,’' -]+?),\s*(Trustee|Fiscal Officer)\b",text.strip())
            if not m:return
            for col,x in enumerate(origins):
                if abs(tm[4]-x)>5:continue
                for row,y in enumerate(offsets):
                    if y-5<=tm[5]<=y+90:
                        add(section[row][col],m[1],m[2]=='Fiscal Officer',page=pg)
        body=reader.pages[pg-1].extract_text(visitor_text=visit)
        if not all(_key(t) in _key(body) for row in section for t in row):
            raise ValueError('Richland headings')


def _pdf(county,blob,add):
    from pypdf import PdfReader
    reader=PdfReader(BytesIO(blob))
    if county=='Richland':
        _richland(reader,add)
        return
    for pg,page in enumerate(reader.pages,1):
        lines=[_clean(line) for line in page.extract_text().splitlines() if line.strip()]
        unit=None
        if county=='Union':
            revision=re.fullmatch(r'(\d+/\d+/20\d\d)\s*Last Revised',lines[2])
            if not revision:raise ValueError('Union revision date')
            updated=datetime.strptime(revision[1],'%m/%d/%Y').date().isoformat()
        if pg==1 and county=='Hardin' and lines[1]!='April, 15 2026':
            raise ValueError('Hardin edition changed')
        if pg==1 and county=='Athens' and lines[0]!='Athens County Township Officials 1-1-2024':
            raise ValueError('Athens edition changed')
        for i,line in enumerate(lines):
            if county=='Jackson':
                if re.fullmatch(r'[A-Z][a-z]+',line):
                    unit=line
                    continue
                m=re.match(r'^(Trustee|Fiscal Officer) (.+?) (\d+/\d+/\d{4}) (\d+/\d+/\d{4})',line)
                if m and unit:
                    start,end=[datetime.strptime(t,'%m/%d/%Y').date().isoformat() for t in m.group(3,4)]
                    add(unit,m[2],m[1]=='Fiscal Officer',page=pg,start=start,end=end)
            elif county=='Union':
                heading=re.match(r'^([A-Za-z]+) (?:\d(?:st|nd|rd|th)|Last)\b',line)
                if heading:
                    unit=heading[1]
                    continue
                m=re.search(r'(Fiscal Officer|Trustee)\b',line)
                if m and unit:
                    name=re.split(r' (?:\d|P\.?O\.? Box)',line)[0]
                    add(unit,name,m[1]=='Fiscal Officer',page=pg,asOf=updated,edition=updated[:4])
            elif county=='Highland':
                if re.fullmatch('[A-Z ]+',line):unit=line
                m=re.match(r'^(\(FO\) )?([a-zA-Z.’,\' -]+?) (?:\d|\(\d|P\.?O\.?)',line)
                if unit and m:add(unit,m[2],bool(m[1]),page=pg)
            elif county=='Hardin':
                if line.endswith(' TOWNSHIP') and line.isupper():unit=line[:-9]
                # The Dudley page uses a two-column header, with the first
                # trustee label printed above the fiscal officer column.
                if unit=='DUDLEY' and line=='Charlie McCullough' and 'Trustee' in lines[:i]:
                    add(unit,line,False,page=pg,asOf='2026-04-15')
                if unit and line in ('Fiscal Officer','Trustee') and i+1<len(lines):
                    add(unit,lines[i+1],line=='Fiscal Officer',page=pg,asOf='2026-04-15')
            elif county=='Clinton':
                m=re.match(r'^([A-Za-z]+) Township\b',line)
                if m and i+4<len(lines) and 'Fiscal Officer' in lines[i+4]:
                    for j in range(i+1,i+5):
                        name=re.split(r', (?:Fiscal Officer|President|Vice President)| \d',lines[j])[0]
                        add(m[1],name,j==i+4,page=pg)
            elif county=='Athens':
                # Old directory includes both expired and unexpired terms.
                m=re.match(r'^([A-Za-z]+) (Trustee|Fiscal Officer) (\d+/\d+/\d{4}) (.+?) (?:\d|P\.?O\.?)',line)
                if m:
                    end=datetime.strptime(m[3],'%m/%d/%Y').date().isoformat()
                    add(m[1],m[4],m[2]=='Fiscal Officer',page=pg,end=end,asOf='2024-01-01')


def _parse(directory,url,blob):
    county,town=SOURCES[url]
    directory.rows.clear()
    day=directory.day
    def add(unit,name,fiscal,page=None,edition='2026',**dates):
        name=_person(name)
        if not name:return
        code=directory.match('OH',unit,'township',county)
        annual=county in ('Highland','Union','Clinton','Hardin','Brown','Richland') and 'end' not in dates
        if dates.get('asOf',day)>day or (annual and day[:4]!=edition):return
        row=directory.add(code,name,'fiscal' if fiscal else 'board',
                          'Township Fiscal Officer' if fiscal else 'Township Trustee',
                          url+(f'#page={page}' if page else ''),**dates)
        if row and annual:row['reviewBy']=edition+'-12-31'
    if county in ('Union','Clinton','Highland','Hardin','Athens','Jackson','Richland'):
        _pdf(county,blob,add)
    else:
        _web(county,town,blob,add)
    for group in directory.rows.values():
        counts=Counter(p['role'] for p in group)
        if counts['board']>3 or counts['fiscal']>1 or len({_key(p['name']) for p in group})!=len(group):
            raise ValueError('ambiguous township seats')
    if len(directory.rows)<(1 if town else 8):raise ValueError('incomplete directory')
    return dict(directory.rows)


def refresh(previous,day,reader=_read):
    """Check all publisher rosters daily, retaining only unexpired data per source."""
    day=date.fromisoformat(str(day)).isoformat()
    previous=previous or {}
    if previous.get('checked')==day and not previous.get('warnings') and previous.get('sources')==list(SOURCES):
        return previous
    prior=defaultdict(lambda:defaultdict(list))
    for code,group in previous.get('rows',{}).items():
        for p in group:
            if _fresh(p,day) and p.get('reviewBy',day)>=day and p.get('since',day)<=day:
                prior[p['url'].split('#')[0]][code].append(p)
    directory=Directory(day)
    result,checksums,warnings={}, {}, []
    by_host=defaultdict(list)
    for url in SOURCES:by_host[urlsplit(url).hostname].append(url)

    def download(urls):
        collected={}
        for i,url in enumerate(urls):
            if i and reader is _read:time.sleep(.6)
            try:
                collected[url]=reader(url)
            except Exception as exc:
                # An individual removed roster need not stop the rest of the county.
                if getattr(getattr(exc,'response',None),'status_code',None) not in (404,410):
                    break
        return collected

    with ThreadPoolExecutor(max_workers=4) as pool:
        batches={host:pool.submit(download,urls) for host,urls in by_host.items()}
        for url,(county,town) in SOURCES.items():
            cached=prior[url]
            try:
                blob=batches[urlsplit(url).hostname].result()[url]
                digest=sha256(blob).hexdigest()
                if digest==previous.get('digests',{}).get(url) and cached:
                    rows=cached
                else:
                    rows=_parse(directory,url,blob)
                    if len(rows)<len(cached)*.90 or sum(map(len,rows.values()))<sum(map(len,cached.values()))*.85:
                        raise ValueError('incomplete township list')
                checksums[url]=digest
            except Exception:
                rows=cached
                warnings.append(f'{county} County {town or ""} 名录需复核，仅保留未到期记录')
            if result.keys() & rows.keys():raise ValueError('overlapping township assignments')
            result.update(rows)
    if not checksums:raise ValueError('no current Ohio township response')
    return dict(_package(result,day,warnings,checksums),sources=list(SOURCES))
