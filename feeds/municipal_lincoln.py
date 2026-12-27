"""Illinois county office directories and official winner flags.

Regular terms start the third Monday of May under 60 ILCS 1/50 and
605 ILCS 5/6. Hold only within that cycle, never promote a candidate
by raw vote totals, and distinguish election evidence from current rosters.
"""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from html import unescape
from io import BytesIO
import re
from urllib.parse import urlsplit

from feeds.directory_checks import already_read
from .municipal_mayor import _fresh, _key, _name, _package, _plain, _read
from .municipal_prairie import _index, _town

ARCHIVES={
    '17067':('Hancock','electionstats.hancockcounty-il.gov'),
    '17117':('Macoupin','pastresults.macoupinvotes.gov'),
    '17119':('Madison','electionhistory.madisoncountyil.gov'),
    '17143':('Peoria','electionarchive.peoriaelections.gov'),
}
DIRECTORIES={
    '17035':'https://cumberlandcoil.gov/pdf/2025%20Cumberland%20County%20Yearbook.pdf',
    '17101':'https://lawrencecounty.illinois.gov/townships',
    '17105':'https://cms3.revize.com/revize/livingstocountyil/Documents/Government/Yearbook%20updated%2006-2026.pdf',
    '17123':'https://marshallcountyillinois.gov/wp-content/uploads/2025/05/Township-Elected-Officials-2025-2029-1.pdf',
    '17079':'https://jaspercountyillinois.gov/county-clerk-recorder/government-bodies/',
    '17189':'https://washingtonco.illinois.gov/township-officials/',
    '17167':'https://sangamonil.gov/departments/a-c/county-clerk/elected-officials/local-officials/township',
}
ROLES={'Supervisor':'supervisor','Clerk':'clerk','Trustee':'board',
       'Highway Commissioner':'highways','Road Commissioner':'highways'}


def _monday(year):
    first=date(year,5,1)
    return first+timedelta(days=14+(-first.weekday())%7)


def _election(year):
    first=date(year,4,1)
    return first+timedelta(days=(1-first.weekday())%7)


def _winners(raw,county,year,url):
    text=raw.decode('utf8')
    election=_election(year)
    heading=f'Contest Results for April {election.day}, {year}'
    if not re.search(r'<title>'+county+r' County (?:Clerk )?Elections Database [^<]*'+heading,text):
        raise ValueError('wrong county or election')
    missing=[]
    for block in text.split('<tr id="contest-id-')[1:]:
        cid=block.partition('"')[0]
        if not cid.isdigit() or f'data-sort="{election:%Y%m%d}"' not in block:continue
        if 'class="office-modifier"' in block or 'class="division-type-name">Township</span>' not in block:continue
        role=re.search(r'class="office"[^>]*>Township ([A-Za-z ]+)</td>',block)
        place=re.search(r'class="division-name">([^<>]+)</span>',block)
        if not role or not place:continue
        office=role[1].removesuffix('s')
        if office not in ROLES:continue
        candidates={}
        for ident,attrs,row in re.findall(r'<tr class="\s*candidate-id-(\d+)([^"]*)"[^>]*>(.*?)</tr>',block,re.S):
            name=re.search(r'<div class="name">(.+?)</div>',row,re.S)
            if not name:continue
            candidates[ident]=_plain(name[1])
            if 'is_winner' in attrs.split() and 'alt="winner"' in row:
                yield _plain(place[1]),office,candidates[ident],url+'#contest-id-'+cid
        if candidates and 'is_winner' not in block:
            missing.append((cid,_plain(place[1]),role[1],candidates))

    # Some offices only expose the county's winner flag on contest pages.
    def details(info):
        cid,place,role,candidates=info
        link='https://'+urlsplit(url).netloc+'/eng/contests/view/'+cid
        page=_read(link).decode('utf8')
        title=_plain(re.search(r'<title>(.*?)</title>',page)[1])
        if (not title.startswith(county+' County ') or f'{year} Apr {election.day} ::' not in title or
                not title.endswith(':: Township '+role+' :: '+place+' Township') or
                '"is_official":"1"' not in page or '"is_special":false' not in page or '"is_vacancy":false' not in page):
            raise ValueError('wrong contest')
        # Precinct-level winners can differ from the overall winners.
        totals=re.findall(r'<tr [^>]*class="total division-depth-0 [^"]*"[^>]*>(.*?)</tr>',page,re.S)
        if not totals:raise ValueError('missing contest total')
        ids=set(re.findall(r'class="ccd candidate-id-(\d+) [^"]*\bwinner n_votes\b',''.join(totals)))
        if len(ids)>(4 if role.startswith('Trustee') else 1):raise ValueError('ambiguous winner')
        return [(place,role.removesuffix('s'),candidates[w],link) for w in sorted(ids) if w in candidates]
    with ThreadPoolExecutor(3) as pool:
        for group in pool.map(details,missing):yield from group


def _jasper(raw,year,url,day):
    text=raw.decode('utf8')
    if 'Jasper County, IL' not in text:raise ValueError('wrong county')
    for place,table in re.findall(r'<strong>([^<>]+) Township\s*</strong></p>\s*<table\b(.*?)</table>',text,re.S):
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',table,re.S):
            cells=[_plain(x) for x in re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S)]
            if len(cells)!=5 or cells[3:]!=['4',str(year+4)] or cells[0] not in ROLES:continue
            appointment=re.fullmatch(r'Appointed (\d{4})',cells[2])
            if cells[2]==str(year) or (appointment and year<=int(appointment[1])<=int(day[:4])):
                yield place,cells[0],cells[1],url


def _sangamon(raw,year,url):
    # The county rotates signed links. Resolve them from the county page
    # at runtime and publish only the stable public directory address.
    from pypdf import PdfReader
    links=[(unescape(u),_plain(label)) for u,label in re.findall(
        r'href="([^"]+)"[^>]*>([^<>]+) Township Officials</a>',raw.decode('utf8'),re.I)]
    if len(links)!=26:raise ValueError('township directory changed')
    def fetch(pair):
        link,label=pair
        parsed=urlsplit(link)
        if (parsed.scheme!='https' or parsed.netloc!='sangamondepartments.blob.core.windows.net'
            or not parsed.path.startswith('/dnnfiles/Clerk/Elected-Officials/') or not parsed.path.lower().endswith('.pdf')):
            raise ValueError('unexpected township directory link')
        reader=PdfReader(BytesIO(_read(link,limit=2_000_000)))
        text=reader.pages[0].extract_text()
        heading=label+' Township Officials'
        if not text.strip().startswith(heading):raise ValueError('township heading mismatch')
        group=[]
        for line in text.splitlines():
            line=line.strip().removeprefix(label+' Township ').strip()
            m=re.match(r'(Supervisor|Clerk|Highway Commissioner|Trustee) (.+?) (?=\d|P\.?\s*O\.?\b)',line)
            if not m or not re.search(rf'\b{year}\*? {year+4}\b',line):continue
            if re.search(r'\bBox\b',m[2],re.I):continue
            if re.search(r'vacat|vacan|resign|contractual|deceased',line,re.I):continue
            group.append((label,m[1],m[2],url))
        return group
    with ThreadPoolExecutor(3) as pool:
        for group in pool.map(fetch,links):yield from group


def _lawrence(raw,url):
    text=raw.decode('utf8')
    if 'Lawrence County, Illinois' not in text:raise ValueError('wrong county')
    for block in text.split('<a href="/townships/')[1:]:
        title=re.search(r'data-fuzzy-search-property="title">([^<]+)</a>',block)
        name=re.search(r'data-fuzzy-search-property="townshipRoadCommissionerName">([^<]+)</span>',block)
        if title and name and 'data-fuzzy-search-property="townshipRoadCommissionerTitle">Road Commissioner</span>' in block:
            yield _plain(title[1]),'Road Commissioner',_plain(name[1]),url


def _washington(raw,url):
    text=raw.decode('utf8')
    if 'Washington County, Illinois' not in text:raise ValueError('wrong directory')
    offices={'SUPERVISORS':'Supervisor','CLERK':'Clerk','TRUSTEES':'Trustee','COMMISSIONERS':'Road Commissioner'}
    for section in text.split('<h2>')[1:]:
        heading=_plain(section.partition('</h2>')[0])
        if not heading.startswith('TOWNSHIP '):continue
        office=offices.get(heading.split()[-1])
        if not office:continue
        for group in section.split('<strong>')[1:]:
            label,_,body=group.partition('</strong>')
            place=_plain(label)
            if place=='Hoyelton':place='Hoyleton'
            for p in body.split('</p>'):
                lines=[_plain(v) for v in re.split(r'<br[^>]*>',p) if _plain(v)]
                if not lines:continue
                name=re.split(r'\s+(?=\d)',lines[0])[0]
                yield place,office,name,url
                if office!='Trustee':break


def _livingston(pages,url):
    if 'Livingston County' not in pages[0] or 'Updated (06/2026)' not in pages[0]:
        raise ValueError('unrecognized Livingston yearbook')
    # Entries occasionally continue on the next printed page.
    place=None
    for n in range(25,32):
        lines=[s.strip() for s in pages[n-1].splitlines() if s.strip()]
        if lines[-1]!=str(n):raise ValueError('page layout changed')
        for i,line in enumerate(lines[:-1]):
            page=url+'#page='+str(n)
            if re.fullmatch(r'[A-Z .-]+ TOWNSHIP',line):
                place=line.removesuffix(' TOWNSHIP')
            if not place:continue
            m=re.fullmatch(r'(Supervisor|Clerk|Highway Commissioner)\s*\.{3,}\s*(.+)',line)
            if m:yield place,m[1],m[2],page
            if line in ('Trustee','Trustees'):
                for name in lines[i+1].split(','):yield place,'Trustee',name.strip(),page


def _cumberland(pages,url):
    if 'CUMBERLAND' not in pages[0].upper() or '2025' not in pages[0]:raise ValueError('wrong directory')
    officers={'TOWNSHIP SUPERVISORS':'Supervisor','TOWNSHIP CLERKS':'Clerk',
              'TOWNSHIP ROAD COMMISSIONERS':'Road Commissioner'}
    for heading,office in officers.items():
        section=pages[8].split(heading)[1].split('All up for election in 2029')
        if len(section)<2:raise ValueError('unexpected term')
        for line in section[0].splitlines():
            m=re.match(r'([A-Za-z ]+?)\s{2,}([^,]+(?:, Jr)?),',line.strip())
            if m:
                place='Crooked Creek' if m[1]=='Cr Creek' else m[1]
                yield place,office,m[2].replace(' -','-').replace(' ,',','),url+'#page=9'
    section=pages[9].split('TOWNSHIP TRUSTEES')[1].split('Page 19')[0]
    if 'All up for election in 2029' not in section:raise ValueError('unexpected term')
    place=None
    for line in section.splitlines():
        line=line.strip()
        if re.fullmatch(r'[A-Za-z ]+',line):place=line
        elif place and ',' in line:yield place,'Trustee',line.split(',')[0],url+'#page=10'


def _marshall(pages,url):
    if 'MARSHALL COUNTY' not in pages[0] or '4 YEAR TERM - EXPIRES 2029' not in pages[0]:
        raise ValueError('wrong county or term')
    places=re.findall(r'^\s*([A-Z ]+?) *$',('\n'.join(pages[1:])).split('TOWNSHIP TRUSTEES')[1].split('TOWNSHIP ASSESSORS')[0],re.M)
    places=[s.strip() for s in places if s.strip()]
    if len(places)!=12:raise ValueError('township list changed')
    heads={'TOWNSHIP SUPERVISORS':'Supervisor','TOWNSHIP CLERKS':'Clerk',
           'HIGHWAY COMMISSIONERS':'Highway Commissioner','TOWNSHIP TRUSTEES':'Trustee'}
    office=place=None
    for n,text in enumerate(pages,1):
        for row in text.splitlines():
            line=' '.join(row.split())
            if line=='TOWNSHIP ASSESSORS':return
            if line in heads:
                office=heads[line]
                continue
            if not office or not line or line.isdigit():continue
            if line in places:
                place=line
                continue
            if office!='Trustee':
                place=next((s for s in places if line.upper().startswith(s+' ')),None)
                if not place:continue
                line=line[len(place):].strip()
            line=re.sub(r'^\d+/\d+/\d+ Appointed ','',line)
            name=re.split(r'\s*\((?:Dem|Ind|Rep)\)| (?=\d|P\.?O\.?\b)',line)[0]
            if re.search(r'\s+App\.?$',name.strip()):continue
            if place:yield place,office,name,url+'#page='+str(n)


def _yearbook(fips,raw,url,year):
    from pypdf import PdfReader
    # These fixed publications cannot establish a later election cycle.
    if year!=2025:raise ValueError('county yearbook expired')
    pages=PdfReader(BytesIO(raw)).pages
    extract={'17105':_livingston,'17035':_cumberland,'17123':_marshall}[fips]
    if fips=='17105':
        text={i:pages[i].extract_text() for i in (0,*range(24,31))}
    elif fips=='17035':text={i:pages[i].extract_text() for i in (0,8,9)}
    else:text=[p.extract_text() for p in pages]
    yield from extract(text,url)


def _rows(records,fips,index,year,day):
    since=_monday(year).isoformat()
    end=(_monday(year+4)-timedelta(days=1)).isoformat()
    groups=defaultdict(dict)
    aliases={('17067','saintmarys'):'saintmary',('17117','hilyard'):'hillyard',
                 ('17143','peoria'):'peoriacity'}
    for place,office,value,url in records:
        ids=index.get((fips,aliases.get((fips,_town(place)),_town(place))),())
        if len(ids)!=1:continue
        name=_name(value)
        if (not name or len(name)>70 or not re.fullmatch(r"[\wÀ-ž ,.'’()\"“”\-]+",name)
            or re.search(r'\b(?:address|candidate|write.in|supervisor|unknown|trustee|clerk|vacancy|tba)\b',name,re.I)):
            continue
        code=next(iter(ids))
        p=dict(name=name,title='Township '+office,role=ROLES[office],url=url,checked=day,end=end)
        if fips in ('17105','17101','17189'):
            # A current directory does not establish a future term.
            if year!=2025:continue
            p.update(evidence='directory')
        if fips in ARCHIVES:p.update(evidence='election',asOf=_election(year).isoformat(),since=since)
        groups[code][(_key(name),p['role'])]=p
    rows={}
    for code,group in groups.items():
        counts=Counter(p['role'] for p in group.values())
        usable=[p for p in group.values() if counts[p['role']]<=(4 if p['role']=='board' else 1)]
        # A supervisor also serves on the board. Do not manufacture a
        # second person if the county repeats the name among trustees.
        leads={_key(p['name']) for p in usable if p['role']=='supervisor'}
        usable=[p for p in usable if p['role']!='board' or _key(p['name']) not in leads]
        if usable:rows[code]=usable
    return rows


def refresh(previous,day):
    previous=previous or {}
    now=date.fromisoformat(day)
    year=now.year-(now.year-2025)%4
    if now<_monday(year):year-=4
    if year<2025:raise ValueError('prior cycle not supported')
    sites={f:'https://'+host+'/eng/contests/search/date%3A'+_election(year).isoformat()
           for f,(_,host) in ARCHIVES.items()}
    sites.update(DIRECTORIES)
    sources=list(sites.values())
    if (previous.get('checked')==day and previous.get('sources')==sources and
            previous.get('rows') and not previous.get('warnings')):return previous
    index=_index()
    old=defaultdict(dict)
    for code,group in previous.get('rows',{}).items():
        fresh=[p for p in group if _fresh(p,day)]
        if fresh:old[code[1:6]][code]=fresh

    def load(fips):
        prior=old[fips]
        if already_read(previous, day, sites[fips], fips+' ', prior):
            return prior,None
        try:
            url=sites[fips]
            raw=_read(url)
            if fips in ARCHIVES:records=_winners(raw,ARCHIVES[fips][0],year,url)
            elif fips=='17079':records=_jasper(raw,year,url,day)
            elif fips=='17167':records=_sangamon(raw,year,url)
            elif fips=='17101':records=_lawrence(raw,url)
            elif fips=='17189':records=_washington(raw,url)
            else:records=_yearbook(fips,raw,url,year)
            rows=_rows(records,fips,index,year,day)
            minimum=8 if fips=='17101' else 25
            if (len(rows)<max(6,.8*len(prior)) or
                sum(map(len,rows.values()))<max(minimum,.75*sum(map(len,prior.values())))):
                raise ValueError('incomplete county roster')
            return rows,None
        except Exception as exc:
            return prior,fips+' 未通过任期或来源检查，仅保留未到期记录 ('+type(exc).__name__+')'
    rows,warnings={},[]
    with ThreadPoolExecutor(4) as pool:
        for group,problem in pool.map(load,sites):
            rows.update(group)
            if problem:warnings.append(problem)
    if not rows and not previous.get('rows'):raise ValueError('no current Illinois county records')
    return dict(_package(rows,day,warnings),sources=sources)
