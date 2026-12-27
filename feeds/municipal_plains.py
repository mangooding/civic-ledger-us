"""County township rosters in Kansas and the Dakotas.

County, state and township must all agree. Ignore address and contact fields.
Use years only as years. Stop showing an officer before an uncertain turnover.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from datetime import date
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import Directory, _clean, _key, _plain, _package, _read
from .municipal_dakota import person


SOURCES = {
    'Steele': 'https://steelecountynd.gov/vertical/sites/%7B93414A68-3247-45DB-8049-1DF8C9456135%7D/uploads/2026_TOWNSHIP_OFFICERS.xlsx',
    'Ransom': 'https://ransomcountynd.net/township-officers/',
    'Stutsman': 'https://www.stutsmancounty.gov/files/township-officers.pdf',
    'Pembina': 'https://www.pembinacountynd.gov/county/boards/802/',
    'Charles Mix': 'https://charlesmixcounty.gov/township/',
    'Dickinson': 'https://www.dkcoks.gov/media/Document%20Center/County%20Clerk/Township%20Officers.pdf'
}
STATES = {'ND': ('Stutsman','Pembina','Steele','Ransom'), 'SD': ('Charles Mix',), 'KS': ('Dickinson',)}
POSITIONS = {
    'chairman': ('chair', 'Township Board Chairman'),
    'supervisor': ('board', 'Township Supervisor'),
    'trustee': ('board', 'Township Trustee'),
    'clerk': ('clerk', 'Township Clerk'),
    'treasurer': ('treasurer', 'Township Treasurer'),
    'clerk/treasurer': ('clerk_treasurer', 'Township Clerk/Treasurer'),
}
MINIMUM = {'Ransom':21,'Steele':18,'Stutsman':50,'Pembina':20,'Charles Mix':21,'Dickinson':22}


def _add(d, county, label, position, name, pg=None, **meta):
    state=next(st for st, names in STATES.items() if county in names)
    found=POSITIONS.get(position.lower())
    name=_clean(name)
    if not found or not label or not person(name) or len(name)>55:
        return
    if re.search(r'\b(?:garage|company|phone|home|street|ave|town|chairman|north|south|road|board|box|chair|address|telephone|office|fax|coordinator|unknown|appointee)\b',name,re.I):
        return
    # County usage is plural; the sole matching Census township is singular.
    if county=='Stutsman' and label=='Valley Springs':label='Valley Spring'
    code=d.match(state,label,'township',county)
    if not code or meta.get('reviewBy','9999')<d.day:
        return
    role,title=found
    old=next((p for p in d.rows[code] if _key(p['name'])==_key(name)),None)
    if old:
        if {role,old['role']}=={'clerk','treasurer'}:
            old['role'],old['title']=POSITIONS['clerk/treasurer']
        return
    source=SOURCES[county]+('#page='+str(pg) if pg else '')
    row=d.add(code,name,role,title,source)
    if row:row.update(meta)


def _tables(text):
    for body in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.S|re.I):
        yield [_plain(v) for v in re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',body,re.S|re.I)]


def _pembina(d,html):
    label=None
    for cols in _tables(html):
        if len(cols)<3:continue
        name,office,term=cols[:3]
        if name and not office and not term:
            label=name
            continue
        if not re.fullmatch(r'03-20\d\d',term):continue
        year=term[-4:]
        if office.lower().replace(' ','')=='supervisor,chm':office='chairman'
        if office=='Clerk/Treas':office='Clerk/Treasurer'
        _add(d,'Pembina',label,office,name,termMonth=year+'-03',endYear=int(year),reviewBy=year+'-02-28')


def _charles(d,html):
    if 'Supervisors Contact Information' not in _plain(html):
        raise ValueError('Charles Mix board heading')
    for block in re.findall(r'<p\b[^>]*>(.*?)</p>',html,re.I|re.S):
        line=_plain(block)
        match=re.fullmatch(r'([A-Za-z ]+) Township [–-] (.+)',line)
        if not match or 'Dissolved' in line:continue
        for part in match[2].split(' & '):
            _add(d,'Charles Mix',match[1],'supervisor',part.split('(')[0].strip())


def _stutsman(d,pages):
    edition=re.search(r'Township Officers\s+(20\d\d)\s*[-–]\s*(20\d\d)',pages[0],re.I)
    if not edition or int(edition[1])<2026 or int(edition[2])!=int(edition[1])+1 or edition[1]>d.day[:4]:
        raise ValueError('Stutsman edition missing')
    for pg,page in enumerate(pages,1):
        for line in page.splitlines():
            _stutsman_line(d,pg,_clean(line),edition[1])


def _stutsman_line(d,pg,line,year):
    # Homer has no term dates in this edition. Preserve the county's
    # attribution without fabricating a term or counting it as confirmed.
    if year=='2026' and line.startswith('Homer Township '):
        m=re.match(r"^Homer Township ([A-Za-zÀ-ž’'. -]+?),\s*(Chairman|Supervisor|Clerk/Treasurer)\b",line)
        if m:
            _add(d,'Stutsman','Homer',m[2],m[1],pg,evidence='directory',reviewBy='2026-12-31')
        return
    m=re.search(r"^(.+?) Township ([A-Za-zÀ-ž’'. -]+?),\s*(Chairman|Supervisor|Clerk/Treasurer|Clerk|Treasurer)\b.*?\b(20\d\d)\s*[-–]\s*(20\d\d)\b",line)
    if not m:return
    label,name,role,start,end=m.groups()
    # No exact day supplied. Do not turn a year range into an exact term.
    if start>d.day[:4] or end<=d.day[:4] or int(end)-int(start)>4:return
    _add(d,'Stutsman',label,role,name,pg,startYear=int(start),endYear=int(end),reviewBy=f'{int(end)-1}-12-31')


def _dickinson(d,pages):
    """Read each township's three rows, including unfilled offices.

    The county sometimes prints the office and year in a single cell. The
    township name is vertically centered on the middle line and Fragrant
    Hill may be split across two rows. An empty office must not shift the
    remaining names to a different role or drop the entire township.
    """
    pattern=re.compile(r'\b(TRUSTEE|TREASURER|CLERK)\s*\(\s*(20\d\d)\s*\)',re.I)
    order=('TRUSTEE','TREASURER','CLERK')
    for pg,page in enumerate(pages,1):
        if 'dickinsoncountytownshipofficers' not in _key(page):
            raise ValueError('Dickinson heading')
        blocks=[]
        block=[]
        for line in page.splitlines():
            match=pattern.search(line)
            if not match:continue
            role=match[1].upper()
            if role!=order[len(block)]:raise ValueError('Dickinson office sequence')
            label=_clean(line[:match.start()])
            if _key(label)=='maincontact':label=''
            # Phone, street and PO box columns are never part of a name.
            value=line[match.end():].strip()
            name=re.split(r'\s{2,}|\s*(?=\d)|\s+\bP\.?\s*O\.?\s+BOX\b',value,maxsplit=1,flags=re.I)[0].strip()
            name=re.sub(r',\s*(Jr\.?|Sr\.?)$',r', \1',name)
            block.append((label,role,name,int(match[2])))
            if role=='CLERK':
                blocks.append(block)
                block=[]
        if block:raise ValueError('Dickinson incomplete block')
        blank=sum(not any(p[0]for p in group) for group in blocks)
        for group in blocks:
            labels=list(dict.fromkeys(p[0]for p in group if p[0]))
            # Some PDF writers put the one multi-line label in the footer.
            if not labels and blank==1 and re.search(r'(?i)\bFRAGRANT\s+HILL\b',page):
                labels=['Fragrant Hill']
            label=' '.join(labels)
            if _key(label) in ('fragrant','hill') and re.search(r'(?i)\bFRAGRANT\b',page) and re.search(r'(?i)\bHILL\b',page):
                label='Fragrant Hill'
            if not label:raise ValueError('Dickinson missing township')
            for _,office,name,end in group:
                if name and not re.match(r'(?i)^(?:vacant|vacancy|open|TBD)$',name):
                    _add(d,'Dickinson',label,office,name,pg,endYear=end,reviewBy=f'{end}-12-31')


def _ransom(d,html):
    table=list(_tables(html))
    if table[0][:3]!=['Township','First','Last'] or table[0][-1]!='Office':
        raise ValueError('Ransom columns')
    roles={'Sup Chr':'chairman','Sup':'supervisor','Tr, Cl':'clerk/treasurer',
           'Cl,Tr':'clerk/treasurer','Cl, Tr':'clerk/treasurer','Tr':'treasurer','Cl':'clerk'}
    for cols in table[1:]:
        if len(cols)!=8:continue
        title=roles.get(cols[-1].split(' (')[0])
        if title:_add(d,'Ransom',cols[0],title,cols[1]+' '+cols[2])


def _steele(d,blob):
    from zipfile import ZipFile
    from xml.etree import ElementTree as ET
    with ZipFile(BytesIO(blob)) as book:
        if sum(s.file_size for s in book.infolist())>8_000_000:
            raise ValueError('Steele workbook size')
        strings=[''.join(n.itertext()) for n in ET.fromstring(book.read('xl/sharedStrings.xml')).findall('.//{*}si')]
        sheet=ET.fromstring(book.read('xl/worksheets/sheet1.xml'))
    for i,row in enumerate(sheet.findall('.//{*}row')):
        # A–D are township, position, surname, given name. Ignore the other fields.
        cols={cell.get('r')[0]:strings[int(cell.findtext('{*}v'))].strip()
              for cell in row.findall('{*}c') if cell.get('t')=='s' and re.fullmatch(r'[ABCD][0-9]+',cell.get('r'))}
        if i==0:
            if [cols.get(k) for k in 'BCD']!=['Position held','Last Name','First Name']:
                raise ValueError('Steele columns')
        elif all(cols.get(k) for k in 'ABCD'):
            _add(d,'Steele',cols['A'],cols['B'],cols['D']+' '+cols['C'],reviewBy='2027-02-28')


HTML={'Ransom':_ransom,'Pembina':_pembina,'Charles Mix':_charles}
PDF={'Stutsman':_stutsman,'Dickinson':_dickinson}


def _parse(base,county,blob):
    d=copy(base)
    d.rows=defaultdict(list)
    if county=='Steele':
        _steele(d,blob)
    elif county in HTML:
        HTML[county](d,blob.decode('utf8','replace'))
    else:
        from pypdf import PdfReader
        pdf=PdfReader(BytesIO(blob))
        pages=[p.extract_text(extraction_mode='layout') for p in pdf.pages]
        if county=='Dickinson':
            # A cell with a wrapped value is sometimes displaced in layout
            # mode. Retry the text stream, still checking all 24 townships.
            for mode in ('layout','plain'):
                d.rows=defaultdict(list)
                try:
                    _dickinson(d,pages)
                    if len(d.rows)!=24:raise ValueError('Dickinson township coverage')
                    _check(county,d.rows)
                    break
                except ValueError:
                    if mode=='plain':raise
                    pages=[p.extract_text() for p in pdf.pages]
        else:PDF[county](d,pages)
    _check(county,d.rows)
    return d.rows


def _check(county,rows):
    if len(rows)<MINIMUM[county]:
        raise ValueError('too few townships')
    for group in rows.values():
        counts=Counter(p['role'] for p in group)
        if counts['chair']+counts['board']>5 or any(v>1 for k,v in counts.items() if k!='board'):
            raise ValueError('office mismatch')


from feeds.http_client import issue

def refresh(previous,day,reader=_read):
    day=date.fromisoformat(day).isoformat()
    d=Directory(day)
    prior=previous or {}
    if (prior.get('checked')==day and not prior.get('warnings') and
        prior.get('sources')==list(SOURCES.values()) and prior.get('rows')):return prior
    warnings=[]
    digests={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        downloads={county:pool.submit(reader,url) for county,url in SOURCES.items()}
        for county,job in downloads.items():
            url=SOURCES[county]
            saved={k:[p for p in group if p['url'].split('#')[0]==url and p.get('reviewBy','9999')>=day]
                   for k,group in prior.get('rows',{}).items()}
            saved={k:v for k,v in saved.items() if v}
            try:
                blob=job.result()
                digest=sha256(blob).hexdigest()
                if saved and digest==prior.get('digests',{}).get(county):
                    rows=saved
                else:
                    rows=_parse(d,county,blob)
                    if len(rows)<len(saved)*.90 or sum(map(len,rows.values()))<sum(map(len,saved.values()))*.82:
                        raise ValueError('roster incomplete')
                digests[county]=digest
                d.rows.update(rows)
            except Exception as exc:
                warnings.append(f'{county} ({issue(exc)})')
                d.rows.update(saved)
    return dict(_package(d.rows,day,warnings,digests),sources=list(SOURCES.values()))
