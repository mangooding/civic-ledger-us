"""Great Plains and Wisconsin county directories and Minnesota November election records.

MN rows are election evidence. They are not a claim of current service.
Use the official results, ballot candidate key, municipality and county.
The statutory term window is a conservative display limit. Do not infer
successors from special elections, write-ins, ranked choices or tied seats.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import re

from .municipal_mayor import Directory, _clean, _key, _name, _package, _plain, _read

MN = 'https://electionresultsfiles.sos.mn.gov/'
WAUKESHA = 'https://www.waukeshacounty.gov/county-clerks-office/municipal-clerks-list/'
DODGE = 'https://www.co.dodge.wi.gov/government/county-clerk/municipal-clerks'
LAW = ['https://www.revisor.mn.gov/statutes/cite/367.03',
       'https://www.revisor.mn.gov/statutes/cite/412.02']
OFFICE = re.compile(r'^(Town Supervisor(?: Seat [A-E1-5]| [Aa]t Large)?|(?:Town|City) (?:Clerk(?: - Treasurer)?|Treasurer)|Mayor|Council Member(?: [Aa]t Large| (?:Ward|Precinct|District|Seat) [A-Z0-9]+)?) \((.+?)\)(?: \(Elect ([1-9])\))?$')
ROLES = {'Clerk':'clerk', 'Clerk - Treasurer':'clerk_treasurer', 'Treasurer':'treasurer',
         'Mayor':'mayor'}


def _monday(year,month=1):
    first=date(year,month,1)
    return first+timedelta(days=(-first.weekday())%7)


def _election(year):
    return _monday(year,11)+timedelta(days=1)


def _urls(day):
    now=date.fromisoformat(day)
    # The newly elected term starts the following January. A short interval
    # around New Year can require the previous four-year cohort as well.
    active=now.year-1-int(now<_monday(now.year))
    last=now.year if now>=_election(now.year)+timedelta(days=30) else now.year-1
    first=max(2022,active-3)
    years=range(first,last+1)
    out={y:{f:MN+_election(y).strftime('%Y%m%d')+'/'+f+'.txt'
               for f in (('local','LocalCandTbl','mcdtbl') if y%2==0 else ('local','LocalCandTbl'))}
         for y in years}
    for y in range(max(2020,first-4),first):
        if y%2==0:out[y]={'local':MN+_election(y).strftime('%Y%m%d')+'/local.txt'}
    return out


def _lines(data,columns):
    try:text=data.decode('utf-8-sig')
    except UnicodeDecodeError:text=data.decode('cp1252')
    for line in text.splitlines():
        if not line.strip():continue
        cells=line.split(';')
        if len(cells)!=columns:raise ValueError('MN record shape')
        yield cells


def _seat(title):
    if title.startswith('Town Supervisor'):return 'board'
    if title.startswith('Council Member'):return 'council'
    return ROLES[re.sub(r'^(City|Town) ','',title)]


def _winners(g,n,candidates,counties):
    """A write-in aggregate cannot displace any published winner."""
    votes=sorted(g,key=lambda x:-int(x[13]))
    if len(votes)<=n or not all(r[11]==r[12] and int(r[12])>0 for r in votes):return []
    if len({v[6] for v in votes})!=len(votes) or len({v[15] for v in votes})!=1:return []
    if sum(int(v[13]) for v in votes)!=int(votes[0][15]):return []
    if int(votes[n-1][13])<=int(votes[n][13]) or sum(v[10]=='WI' for v in votes)!=1:return []
    for r in votes[:n]:
        c=candidates.get(r[5]+r[3]+r[6])
        if r[10]!='NP' or not c or not _name(r[7]) or c[1:4]!=[r[7],r[3],r[4]]:return []
        if c[5]!=r[5] or c[4] not in counties:return []
    return [r[7] for r in votes[:n]]


def _mn(d,files,urls):
    places={}
    for code,p in d.geo.items():
        if p['state']!='MN' or p.get('subordinate'):continue
        short=code[-5:]
        if short in places:raise ValueError('MN ambiguous place code')
        places[short]=code
    admitted=defaultdict(dict)
    eligible=defaultdict(set)
    # Odd-year special elections have no municipality table. Require an
    # independently identified jurisdiction from a general election.
    mayor_years=defaultdict(set)
    for year,source in urls.items():
        for r in _lines(files[source['local']],16):
            if r[4].startswith('Mayor ('):mayor_years[r[5]].add(year)
        if 'mcdtbl' not in source:continue
        for county,county_name,number,place in _lines(files[source['mcdtbl']],4):
            if number not in places:continue
            p=d.geo[places[number]]
            canonical=re.sub('^City of ','',place,flags=re.I)
            if _key(canonical) not in {_key(p['name']),_key(p['stem'])}:continue
            if any(_key(d.counties[f]['name'].removesuffix(' County'))==_key(county_name) for f in p['counties']):
                eligible[number].add(county)
    for year in sorted(urls):
        source=urls[year]
        if 'LocalCandTbl' not in source:continue
        candidates={c[0]:c for c in _lines(files[source['LocalCandTbl']],7)}
        groups=defaultdict(list)
        for r in _lines(files[source['local']],16):
            if r[0]!='MN':raise ValueError('MN state code')
            if r[5] in places:groups[(r[5],r[3],r[4])].append(r)
        if year%2==0:
            if len(groups)<3000 or len(candidates)<5000:raise ValueError('MN incomplete general election')
        start=_monday(year+1)
        for (number,_,label),rows in groups.items():
            code=places[number]
            p=d.geo[code]
            old=admitted[code]
            if label.startswith('Special Election for '):
                m=OFFICE.fullmatch(label.removeprefix('Special Election for '))
                if m:
                    title=m[1]
                    for k,item in list(old.items()):
                        if item['title']==title or (_seat(title)=='council' and item['role']=='council'):
                            old.pop(k)
                continue
            m=OFFICE.fullmatch(label)
            if not m or start.isoformat()>d.day:continue
            title,place,number_elected=m.groups()
            role=_seat(title)
            if (p['kind']=='township')!=title.startswith('Town '):continue
            if _key(place) not in {_key(p['stem']),_key(p['name'])}:continue
            n=int(number_elected or 1)
            if n>1 and role not in ('board','council'):continue
            # Replace the prior record even if the newer result is ambiguous.
            for k,item in list(old.items()):
                if {role,item['role']} in ({'clerk_treasurer','clerk'},{'clerk_treasurer','treasurer'}):
                    old.pop(k)
                elif item['title']==title and role not in ('board','council'):old.pop(k)
                elif item['title']==title and ' Seat ' in title:old.pop(k)
            winners=_winners(rows,n,candidates,eligible[number])
            duration=4
            # Statutory city mayors have two- or four-year terms. Require
            # positive evidence of a four-year cycle before extending.
            if role=='mayor':
                years=mayor_years[number]
                if (year+4 not in years and year-4 not in years) or any(abs(y-year)==2 for y in years):
                    duration=2
            end=(_monday(start.year+duration)-timedelta(days=1)).isoformat()
            if end<d.day:continue
            for name in winners:
                row=dict(name=_name(name),role=role,title=title,url=source['local'],checked=d.day,
                         evidence='election',asOf=_election(year).isoformat(),since=start.isoformat(),end=end)
                district=re.search(r'(?:Ward|District|Precinct) (\w+)$',title)
                if district:row['district']=district[1]
                old[_key(name)]=row
    for code,records in admitted.items():
        if sum(p['role']=='mayor' for p in records.values())>1:raise ValueError('MN mayoral conflict')
        if records:d.rows[code]=list(records.values())
    if len(d.rows)<1200:raise ValueError('MN coverage')


def _wi(d,url,raw):
    s=raw.decode('utf8')
    if url==WAUKESHA:
        county='Waukesha'
        rows=[[_plain(x) for x in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)]
              for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',s,re.S)]
        items=[r[:2] for r in rows if len(r)>=2]
    else:
        county='Dodge'
        items=[(_plain(k),_plain(v)) for k,v in re.findall(
            r'<h3 class="fsElementTitle"[^>]*>([^<]+)</h3>.*?<h3>(.*?)<br',s,re.S)]
    n=0
    for unit,name in items:
        if url==WAUKESHA:name=name.split(', Clerk',1)[0]
        m=re.fullmatch(r'(Town|Village|City) of (.+?)(?: \(\d+\))?',unit,re.I)
        if not m or not re.fullmatch(r"[\w ,.'’\-]{4,68}",name) or re.search(r'\d|secretary|vacant|deputy|clerk',name,re.I):continue
        code=d.match('WI',m[2],m[1].lower(),county)
        if d.add(code,name,'clerk','Municipal Clerk',url):n+=1
    if n<(30 if url==WAUKESHA else 35):raise ValueError('WI incomplete county list')



TOWNER = 'https://www.tccounty.com/township-officers'
BARNES = 'https://www.barnescounty.us/wp-content/uploads/2025/04/TownshipOfficersWebReport.pdf'
LAMOURE = 'https://lamourecountynd.com/pdf/townships/Township-Contact-List-2026.pdf'
ND={TOWNER:'Towner',BARNES:'Barnes',LAMOURE:'LaMoure'}


def _nd(d,url,raw):
    roles={'Chairman':'chair','Supervisor':'board','Clerk':'clerk','Treasurer':'treasurer',
           'Clerk/Treasurer':'clerk_treasurer'}
    city_roles={'Mayor':'mayor','Alderperso':'council','Commissio':'board','Attorney':'attorney','Auditor':'fiscal'}
    roles.update(city_roles)
    groups=defaultdict(lambda:defaultdict(dict))
    asof=None
    def put(unit,title,name):
        city=unit.startswith('City Of ')
        if city!=(title in city_roles):return
        code=d.match('ND',unit.removeprefix('City Of '),'city' if city else 'township',ND[url])
        name=_name(name)
        if code and title in roles and re.fullmatch(r"[\w ,.'’\-]{4,58}",name) and not re.search(
                r'\d|\b(?:box|phone|po|road|office|nd|open|supervisor|email|clerk|chairman|assessor|treasurer)\b',name,re.I):
            groups[code][_key(name)][title]=name
    if url==TOWNER:
        chunks=re.split(r'aria-label="([^"]{2,30}) Township"',raw.decode('utf8'))[1:]
        for place,body in zip(chunks[::2],chunks[1::2]):
            fields=[_plain(x) for x in re.findall('(?s)<p[^>]*>(.*?)</p>',body) if _plain(x)]
            for k,v in zip(fields,fields[1:]):
                if k.rstrip(':') in roles:put(place,k.rstrip(':'),v)
    else:
        from io import BytesIO
        from pypdf import PdfReader
        unit=''
        for page in PdfReader(BytesIO(raw)).pages:
            text=page.extract_text(extraction_mode='layout' if url==BARNES else 'plain')
            if url==BARNES and 'December 16, 2026' in text:asof='2026-12-16'
            if url==LAMOURE and '2/26/2026' in text:asof='2026-02-26'
            for line in text.splitlines():
                if url==BARNES:
                    if line.strip().startswith('Text37:'):
                        unit=_clean(line.split(':',1)[1]).removesuffix(' Township')
                    fields=re.split(r'\s{3,}',line.strip())
                    if len(fields)>1 and fields[0] in roles:put(unit,fields[0],fields[1])
                else:
                    m=re.match(r"^([A-Za-z ']+?)?(Chairman|Supervisor|Clerk|Treasurer) (.+?) (?:\d|PO Box|P.O. Box)",line)
                    if m:
                        if m[1]:unit=_clean(m[1])
                        put(unit,m[2],m[3])
    for code,g in groups.items():
        for person in g.values():
            title=next(t for t in roles if t in person)
            name=person[title]
            if 'Treasurer' in person and title=='Clerk':title='Clerk/Treasurer'
            label={'Alderperso':'Alderperson','Commissio':'Commissioner'}.get(title,title)
            if title not in city_roles:label='Township '+title
            d.add(code,name,roles[title],label,url,asOf=asof)
        if sum(p['role']=='mayor' for p in d.rows[code])>1:raise ValueError('ND mayoral conflict')
    if len(d.rows)<{TOWNER:20,BARNES:40,LAMOURE:10}[url]:raise ValueError('ND incomplete directory '+ND[url])



MINER='https://miner.sdcounty.gov/otherinformation/townshipofficers/'
HAMLIN='https://hamlinco.us/townships/'
SUMNER='https://webgen1files1.revize.com/sumnercountryks/Twnshp%20Ofcs%20Elctd%202024%20Updated%208.13.25.pdf'
STAFFORD='https://www.staffordcounty.org/uploads/1/3/3/6/133660997/2027_township_board.pdf'
ADAMS='https://webgen1files1.revize.com/adamscountynd/twp.pdf'
PLAINS={MINER:('SD','Miner',13),HAMLIN:('SD','Hamlin',3),
        SUMNER:('KS','Sumner',24),STAFFORD:('KS','Stafford',15),ADAMS:('ND','Adams',14)}


def _plains(d,url,raw):
    """Read named township officers. Discard contact columns and unfilled seats."""
    state,county,floor=PLAINS[url]
    roles={'Chairman':'chair','Supervisor':'board','Trustee':'board','Clerk/Treas':'clerk_treasurer',
           'Treasurer':'treasurer','Clerk':'clerk'}
    unit=''
    def put(title,value):
        if _clean(title)=='Treasurer/Clerk':title='Clerk/Treas'
        title=_clean(title).title() if title!='Clerk/Treas' else title
        name=_name(value.strip(' *,.'))
        if title not in roles or not re.fullmatch(r"[A-Za-z À-ž.'’\-]{4,62}",name):return
        if re.search(r'\b(?:vacancy|open|chairman|nd|ks|sd|unorganized|treasurer|unspecified|clerk|office|supervisor|po box|unknown)\b',name,re.I):return
        code=d.match(state,unit,'township',county)
        end=None
        if state=='KS':
            # K.S.A. 25-1601 and 25-313. Clerk elections follow the trustee
            # and treasurer elections by two years.
            end='2027-01-10' if title=='Clerk' else '2029-01-07'
        elif url==ADAMS:end='2026-12-31'
        label='Clerk/Treasurer' if title=='Clerk/Treas' else title
        d.add(code,name,roles[title],'Township '+label,url,end=end,
              asOf='2025-08-15' if url==SUMNER else None)
    if url==MINER:
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw.decode('utf8'),re.S):
            cells=re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)
            if not cells:continue
            text=_plain(cells[0])
            if text.endswith(' TOWNSHIP'):unit=text.removesuffix(' TOWNSHIP')
            elif '-' in text:
                name,title=text.rsplit('-',1)
                put(title,name)
    elif url==HAMLIN:
        for unit,table in re.findall(r'<h2>([^<]+) Township</h2>\s*<table[^>]*>(.*?)</table>',raw.decode('utf8'),re.S):
            for name,title in re.findall(r'<td>([^<>]*)</td><td>([^<>]*)</td>',table):put(title,name)
    else:
        from io import BytesIO
        from pypdf import PdfReader
        if url==ADAMS and d.day>'2026-12-31':return
        if state=='KS' and d.day>'2029-01-07':return
        for page in PdfReader(BytesIO(raw)).pages:
            for line in page.extract_text(extraction_mode='layout').splitlines():
                fields=re.split(r'\s{3,}',line.strip())
                if url==STAFFORD:
                    if not re.fullmatch('[A-Z. ]+',fields[0]):continue
                    if not (len(fields)==4 or (len(fields)==3 and fields[0]=='CLEAR CREEK')):continue
                    unit=fields[0]
                    for k,v in zip(('Trustee','Treasurer','Clerk'),fields[1:]):put(k,v)
                elif url==SUMNER:
                    if len(fields)<3 or fields[1] not in ('TRUSTEE','CLERK','TREASURER'):continue
                    unit=fields[0]
                    put(fields[1],fields[2])
                elif fields[0].endswith(' TOWNSHIP'):
                    unit=fields[0].removesuffix(' TOWNSHIP')
                elif len(fields)>=2:
                    if fields[0]=='Supervisors:':
                        chair=fields[1].endswith('Chairman')
                        put('Chairman' if chair else 'Supervisor',re.sub(r',?\s*Chairman$','',fields[1]))
                    elif fields[0].endswith(':') or fields[0]=='Clerk/Treas':put(fields[0].rstrip(':'),fields[1])
                    elif unit and not fields[0].isupper():put('Supervisor',fields[0])
    if len(d.rows)<floor:raise ValueError('Township directory incomplete '+county)


from feeds.http_client import issue

def refresh(previous,day,reader=_read):
    previous=previous or {}
    urls=_urls(day)
    sources=[url for group in urls.values() for url in group.values()]+LAW+[WAUKESHA,DODGE,*ND,*PLAINS]
    if previous.get('checked')==day and not previous.get('warnings') and previous.get('sources')==sources:
        # Re-read only this county on upgrading an older same-day snapshot.
        if day<'2027-01-11' and 's2018562300' not in previous.get('rows',{}):
            d=Directory(day)
            _plains(d,STAFFORD,reader(STAFFORD))
            previous['rows'].update(d.rows)
        return previous
    with ThreadPoolExecutor(3) as pool:
        jobs={u:pool.submit(reader,u) for u in sources if u not in LAW
              and not (u==ADAMS and day>'2026-12-31') and not (u in (SUMNER,STAFFORD) and day>'2029-01-07')}
        rows={}
        warnings=[]
        for region in ('MN',WAUKESHA,DODGE,*ND,*PLAINS):
            d=Directory(day)
            try:
                if (region==ADAMS and day>'2026-12-31') or (region in (SUMNER,STAFFORD) and day>'2029-01-07'):continue
                if region=='MN':
                    _mn(d,{u:j.result() for u,j in jobs.items() if u.startswith(MN)},urls)
                elif region in PLAINS:_plains(d,region,jobs[region].result())
                elif region in ND:_nd(d,region,jobs[region].result())
                else:_wi(d,region,jobs[region].result())
                rows.update(d.rows)
            except Exception as exc:
                if not previous:raise
                for code,group in previous['rows'].items():
                    if group[0]['url'].startswith(MN if region=='MN' else region):rows[code]=group
                warnings.append(region+' 读取失败，保留原记录 · '+issue(exc))
    return dict(_package(rows,day,warnings),sources=sources)
