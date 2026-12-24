"""Current town and village directories, independent of NY tax-office contacts."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timedelta
from hashlib import sha256
from io import BytesIO
import re
from urllib.parse import urljoin,urlsplit,unquote

from .municipal_mayor import Directory,_read,_package,_key,_plain
from .municipal_hudson import _name_ok

INDEX='https://chautauquacountyny.gov/board-elections/directory-municipal-officials'
ERIE='https://www.elections.erie.gov/PDFs/2026%20ApportionmentBook%203-3-26.pdf'
NASSAU='https://lwveastnassau.org/wp-content/uploads/2026/08/TRY-2026-corrected.pdf'
COUNTIES={'Chautauqua':'chautauquacountyny.gov','Erie':'www.elections.erie.gov','Nassau':'lwveastnassau.org'}
OFFICES={
    'SUPERVISOR':('supervisor','Town Supervisor'),
    'MAYOR':('mayor','Mayor'),
    'CLERK':('clerk','Clerk'),
    'COUNCILMEMBER':('council','Council Member'),
    'TRUSTEE':('board','Village Trustee'),
    'JUSTICE':('judge','Justice'),
    'COURT JUDGE':('judge','Court Judge'),
    'SUPERINTENDENT':('highways','Highway Superintendent'),
    'ASSESSOR':('assessor','Assessor'),
    'TREASURER':('treasurer','Treasurer'),
}

def current_url(reader):
    html=reader(INDEX).decode('utf8')
    urls=set()
    for href in re.findall(r'''href=["']([^"']+\.pdf)["']''',html,re.I):
        u=urlsplit(urljoin(INDEX,href))
        if u.scheme=='https' and u.netloc=='chautauquacountyny.gov' and '/sites/default/files/' in u.path:
            if 'municipal directory' in unquote(u.path).lower():
                urls.add(u.geturl())
    if len(urls)!=1:raise ValueError('ambiguous municipal directory')
    return urls.pop()

def _add(d,code,name,office,url,pg,date_of,expiry,ward=None):
    if not code or not _name_ok(name):return
    if re.search(r'\b(road|plaza|street|drive|ave|box|main|zoning|code|highway|superintendent|deputy|unfilled|vacant|vacancy|department|appointed|court|clerk|library|building)\b',name,re.I):return
    role,title=OFFICES[office]
    kind=d.geo[code]['kind']
    if role in ('clerk','council','judge','assessor','treasurer'):title=kind.title()+' '+title
    p=d.add(code,name,role,title,url+'#page='+str(pg),asOf=date_of,district=ward)
    if p:p['reviewBy']=expiry

def chautauqua(d,pages,url):
    stamp=re.search(r'Last Updated\s+(\d{1,2}/\d{1,2}/20\d{2})',pages[0],re.I)
    if not stamp or 'CHAUTAUQUA' not in pages[0].upper():raise ValueError('directory edition')
    day=datetime.strptime(stamp[1],'%m/%d/%Y').date()
    expiry=(day+timedelta(days=120)).isoformat()
    if not day.isoformat()<=d.day<=expiry:raise ValueError('directory date')
    for pg,page in enumerate(pages,1):
        lines=[s.strip()for s in page.splitlines()if s.strip()]
        for line,nxt in zip(lines,lines[1:]+['']):
            # Office and name are the first two fields. Ignore all right-hand
            # columns and the following address and contact lines.
            fields=re.split(r'\s{2,}',line)
            if len(fields)<2:continue
            head,name=fields[:2]
            compact=re.fullmatch(r'([A-Z ]+ CITY COUNCILMEMBER) - (.+)',head)
            if compact:head,name=compact.groups()
            match=re.fullmatch(r"([A-Z][A-Z .'-]+?) (CITY|VILLAGE|TOWN|HIGHWAY)(?: (.+))?",head)
            if not match:continue
            label,kind,position=match.groups()
            suffix=re.split(r'\s{2,}',nxt)[0]
            if kind=='HIGHWAY':kind='TOWN'
            if not position:position=suffix
            if position=='HIGHWAY' and suffix=='SUPERINTENDENT':position=suffix
            district=None
            if position.startswith('COUNCILMEMBER'):
                ward=re.search(r'\bWARD (\d+)\b',position+' '+suffix)
                if ward:district=ward[1]
                position='COUNCILMEMBER'
            if position not in OFFICES:continue
            code=d.match('NY',label,kind.lower(),'Chautauqua')
            _add(d,code,name,position,url,pg,day.isoformat(),expiry,district)

def erie(d,pages,url):
    if d.day[:4]!='2026' or '2026' not in pages[0] or 'Apportionment' not in pages[0]:
        raise ValueError('annual edition')
    headings={'Supervisor':'SUPERVISOR','Councilmembers':'COUNCILMEMBER','Town Clerk':'CLERK',
              'Town Justices':'JUSTICE','Town Justice':'JUSTICE','Town Superintendent of Highways':'SUPERINTENDENT'}
    for pg in range(67,79):
        lines=pages[pg-1].splitlines()
        labels=re.findall(r'TOWN OF ([A-Z ]+?)(?=  |\n|$)',pages[pg-1],re.M)
        codes=[d.match('NY',s,'town','Erie')for s in labels]
        if not all(codes) or len(codes)!=(3 if pg==77 else 2):raise ValueError('town layout')
        if pg==77 and labels!=['ORCHARD PARK','SARDINIA','TONAWANDA']:raise ValueError('third town')
        # The first town on p.77 occupies three columns. Tonawanda begins
        # below Orchard Park, while Sardinia continues in the fourth column.
        left=codes[0];active={}
        for line in lines:
            if 'TOWN OF TONAWANDA' in line:left=codes[2];active={x:y for x,y in active.items() if x>=130}
            for m in re.finditer(r'(?<!\S)\S.*?(?=\s{2,}|$)',line):
                x=m.start();text=m.group().strip()
                code=left if x<(130 if pg==77 else 80) else codes[1]
                if text in ('Trustee Public Library','VACANT'):
                    active.pop(x,None)
                    continue
                if text in headings:
                    active[x]=headings[text]
                    continue
                office=active.get(x)
                if not office:continue
                candidate=re.fullmatch(r"([A-Z][a-zA-Z.'’ ,\-]+?)\s*\([DRCIWB]+\)",text)
                # Three entries lack a parenthetical suffix in this edition.
                if candidate:person=candidate[1].strip()
                elif (pg,office,text) in ((68,'COUNCILMEMBER','Joseph M. McCann'),
                    (73,'CLERK','Patricia A. Frentzel'),(77,'SUPERINTENDENT','Christopher W. Dabolt')):
                    person=text
                else:continue
                _add(d,code,person,office,url,pg,None,'2026-12-31')
                if office not in ('JUSTICE','COUNCILMEMBER'):active.pop(x)

# Several village names in this annual PDF have overlapping text. Limit the
# reader to the reviewed entries and require a fresh same-office match in
# an independent state record. Never use these as stand-alone officeholders.
NASSAU_REVIEWED=frozenset('''
p3604803 p3605034 p3605639 p3610132 p3618597 p3625384 p3627485 p3630213 p3637847
p3639309 p3640937 p3641432 p3643874 p3644787 p3647405 p3647636 p3653022 p3654705
p3658497 p3663264 p3663770 p3665035 p3666047 p3671267 p3673605 p3676705
'''.split())

def nassau(d,pages,url):
    if d.day[:4]!='2026' or '2026' not in pages[0]:raise ValueError('expired edition')
    for pg in (17,18):
        page=pages[pg-1]
        if 'MAYOR' not in page:raise ValueError('unknown heading')
        for line in page.splitlines():
            fields=re.split(r'\s{2,}',line.lstrip(' +*'))
            if len(fields)<2:continue
            label,name=fields[0],fields[1].lstrip('#')
            code=d.match('NY',label,'village','Nassau')
            if code not in NASSAU_REVIEWED or not _name_ok(name):continue
            p=d.add(code,name,'mayor','Village Mayor',url+'#page='+str(pg))
            if p:p.update(corroborationOnly=True,reviewBy='2026-12-31')
    if set(d.rows)!=NASSAU_REVIEWED:raise ValueError('incomplete village list')

def parse(name,raw,url,day):
    from pypdf import PdfReader
    d=Directory(day)
    pages=[p.extract_text(extraction_mode='layout')for p in PdfReader(BytesIO(raw)).pages]
    {'Chautauqua':chautauqua,'Erie':erie,'Nassau':nassau}[name](d,pages,url)
    return dict(d.rows)

def refresh(previous,day,reader=_read):
    old=previous or {}
    if old.get('checked')==day and not old.get('warnings') and set(old.get('digests',{}))==set(COUNTIES):return old
    results={};warnings=[];digests={};sources=[INDEX]
    def fetch(name):
        url=current_url(reader) if name=='Chautauqua' else NASSAU if name=='Nassau' else ERIE
        return url,reader(url)
    with ThreadPoolExecutor(2) as pool:
        jobs={name:pool.submit(fetch,name)for name in COUNTIES}
        for name,host in COUNTIES.items():
            prior={c:[p for p in ps if p['reviewBy']>=day]for c,ps in old.get('rows',{}).items()
                   if ps and urlsplit(ps[0]['url']).hostname==host}
            prior={c:ps for c,ps in prior.items()if ps}
            try:
                url,raw=jobs[name].result()
                digest=sha256(raw).hexdigest()
                if prior and digest==old.get('digests',{}).get(name) and url in old.get('sources',[]):
                    rows={c:[dict(p,checked=day)for p in ps]for c,ps in prior.items()}
                else:rows=parse(name,raw,url,day)
                if len(rows)<max({'Chautauqua':42,'Erie':25,'Nassau':26}[name],.95*len(prior)) or sum(map(len,rows.values()))<.9*sum(map(len,prior.values())):
                    raise ValueError('missing government')
                for group in rows.values():
                    for role,max_seats in [('supervisor',1),('clerk',1),('mayor',1),('highways',1),('judge',3),('council',9),('board',5)]:
                        if sum(p['role']==role for p in group)>max_seats:raise ValueError('ambiguous office')
                    if sum(p['role'] in ('supervisor','mayor') for p in group)!=1:raise ValueError('missing executive')
                digests[name]=digest;sources.append(url)
            except Exception:
                rows=prior
                sources.extend(sorted({p['url'].split('#')[0]for ps in prior.values()for p in ps}))
                warnings.append(name+' 名录需复核，保留未到期记录')
            results.update(rows)
    result=dict(_package(results,day,warnings,digests),sources=sources)
    if not result['rows']:result['expired']=True
    return result
