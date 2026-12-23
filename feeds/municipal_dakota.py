"""North Dakota League of Cities. Retain public office data only."""
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from threading import local,Event
from urllib.parse import urljoin, urlsplit
import requests
from .municipal_lakes import _Page,_valid_name
from .municipal_mayor import Directory,_plain,_clean,_key,_package

ROOT='https://widgets.ndlc.org'
INDEX=ROOT+'/feeds/directory/directory/action/Alpha/value/All/cid/1179/id/1401/listingType/O'
MORE='ucDirectory$ucResults$btnLoadMore'
PROFILE=r'/feeds/directory/directory/action/Listing/value/(\d+)/(?:searchID/\d+/)?cid/1179/id/1401/([A-Za-z0-9._~%\'()-]+)'
LOCAL=local()

def _request(url,stop,form=None):
    if stop.is_set():raise ValueError('directory paused')
    if urlsplit(url)[:2]!=urlsplit(ROOT)[:2]:raise ValueError('invalid directory host')
    if not hasattr(LOCAL,'client'):LOCAL.client=requests.Session()
    time.sleep(.65)
    with LOCAL.client.request('POST' if form else 'GET',url,data=form,timeout=(8,22)) as r:
        if r.status_code in (403,429):stop.set()
        r.raise_for_status()
        if len(r.content)>10_000_000 or urlsplit(r.url).hostname!='widgets.ndlc.org':raise ValueError('directory changed')
        return r.content.decode('utf-8-sig')

def _index(stop):
    listing={}
    html=_request(INDEX,stop)
    started=time.monotonic()
    for i in range(48):
        if time.monotonic()-started>300:raise ValueError('slow directory index')
        previous=len(listing)
        for path,label in re.findall(r'<a\s[^>]*href="([^"]+/action/Listing/[^"]+)"[^>]*>(.*?)</a>',html,re.I|re.S):
            found=re.fullmatch(PROFILE,unescape(path))
            if not found:continue
            name=_plain(label)
            if not name:continue
            url=ROOT+re.sub('/searchID/[0-9]+/','/',path)
            listing[url]=name
        if len(listing)<=previous:raise ValueError('listing stalled '+str(len(listing)))
        if 'name="'+MORE+'"' not in html:break
        page=_Page(html)
        html=_request(urljoin(INDEX,page.action),stop,{**page.form,MORE:'Load More'})
    else:raise ValueError('pagination exceeded bound')
    if not 300<=len(listing)<=450:raise ValueError('incomplete listing '+str(len(listing)))
    return listing

def _profile(url,name,stop):
    page=_request(url,stop)
    if _key(name) not in {_key(_plain(v)) for v in re.findall('<h1[^>]*>(.*?)</h1>',page,re.S|re.I)}:
        raise ValueError('city mismatch')
    people=[]
    for m in re.finditer(r'<a [^>]*id="(ucDirectory_ucListing_rptContacts_ctl\d+)_hlContactName"[^>]*>(.*?)</a>',page,re.S):
        title=re.search(r'<div [^>]*id="'+m[1]+r'_pnlTitle"[^>]*>(.*?)</div>',page[m.end():m.end()+740],re.S)
        if not title:continue
        people.append((_plain(m[2]),_plain(title[1])))
    return people


CAVALIER='https://cavaliercounty.us/wp-content/uploads/2026/10/Township-Officers-2026.pdf'
HARVEY='https://www.hvcoksvote.gov/townships'
SHEET='https://docs.google.com/spreadsheets/d/1z4TDijqOzf0LGrnHWuFKYai68zdKviQADXGAUbFZPWk/export?format=csv'
OFFICES={CAVALIER:37,HARVEY:15}
ROLES={
    'chairman':'chair','supervisor':'board','board of supervisors':'board',
    'clerk':'clerk','treasurer':'treasurer','clerk/treasurer':'clerk_treasurer',
    'clerk-treasurer':'clerk_treasurer','trustee':'board','assessor':'assessor',
    'mayor':'mayor','council member':'council','alderman':'council','councilmember':'council',
    'city council':'council','commissioner':'board','commission president':'chair',
    'president of commission':'chair','president of board of city commission':'chair',
    'president - city commission':'chair','president of the commission':'chair',
    'auditor':'auditor','city auditor':'auditor','municipal judge':'judge',
    'fire chief':'fire_chief','police chief':'police_chief','public works superintendent':'works',
    'public works director':'works','city assessor':'assessor','city manager':'manager',
    'auditor/finance director':'auditor','auditor/finance dir':'auditor'
}
def person(name):
    return _valid_name(name) and not re.search(r'\b(?:contract|auditor|city|engineering|sheriff|tax|assessor|no|police|agency|services|park|position|vacant|fire|authority|co\.|vacant|open|vacancy|LLC|law|interim position|board|TBD|vacated|department|temp|please|highway)\b',name,re.I)

def _places(d,listing):
    # Official local names differ from the Census labels in these two cities.
    aliases={'Hensel':('Canton City (Hensel)','Pembina'),'Michigan':('Michigan City','Nelson')}
    matched={}
    for url,label in listing.items():
        name,county=aliases.get(label,(label,None))
        code=d.match('ND',name,'city',county)
        if code:matched[url]=(label,code)
    return matched

def _cities(d,matched,found):
    # Multiple directory IDs can belong to one city, e.g. one profile
    # for municipal officers and another for an external contractor.
    groups=defaultdict(dict)
    for url,people in found.items():
        code=matched[url][1]
        for name,title in people:
            role=ROLES.get(title.lower())
            if role and person(name):
                groups[code].setdefault((_key(name),role),(name,role,title,url))
    for code,rows in groups.items():
        mayors=sum(s[1]=='mayor' for s in rows.values())
        for name,role,title,url in rows.values():
            if role=='mayor' and mayors!=1:continue
            d.add(code,name,role,title,url)
    # The cities list these seats directly. Never transfer a corrected
    # title to a different occupant on a later league refresh.
    for code,name,title,role,url in (
            ('p3819620','Joe Ridl','Commissioner','board','https://www.dickinsongov.com/city-commission'),
            ('p3819620','Jason Fridrich','City Commission Vice President','vicechair','https://www.dickinsongov.com/city-commission'),
            ('p3882660','Jay Julson','At-Large Councilmember','council','https://www.wahpeton.com/index.asp?SEC=%7B2AA424D9-080C-49DD-A2EF-F42D48977EDD%7D&Type=B_BASIC')):
        for p in d.rows.get(code,[]):
            if p['name']==name and p['role'] in ('board','council') and p['title']!=title:
                p.update(role=role,title=title,leagueProfile=p['url'],url=url,checked='2026-12-23')
    if len(d.rows)<325:raise ValueError('incomplete league roster '+str(len(d.rows)))

def _county(d,source,raw):
    from pypdf import PdfReader
    from io import BytesIO,StringIO
    import csv
    county={CAVALIER:'Cavalier',HARVEY:'Harvey'}[source]
    def put(place,position,name,page=None):
        code=d.match('KS' if source==HARVEY else 'ND',place,'township',county) if place else None
        role=ROLES.get(position.lower())
        if not code or not role or not person(name):return
        url=source+('#page='+str(page) if page else '')
        if role=='board':position='Township '+('Trustee' if source==HARVEY else 'Supervisor')
        if role=='chair':position='Township Board Chairman'
        if role in ('clerk','treasurer'):
            for existing in d.rows.get(code,[]):
                if _key(existing['name'])==_key(name) and existing['role'] in ('clerk','treasurer') and existing['role']!=role:
                    existing.update(role='clerk_treasurer',title='Clerk/Treasurer')
                    return
        d.add(code,name,role,position,url)
    if source==HARVEY:
        for r in csv.DictReader(StringIO(raw.decode('utf-8-sig'))):
            if r.get('Position') not in ('Trustee','Clerk','Treasurer'):continue
            put(r['TWP 3'],r['Position'],_clean(' '.join([r['First Name'],r['MI'],r['Last Name']])))
    else:
        for i,page in enumerate(PdfReader(BytesIO(raw)).pages,1):
            for line in page.extract_text().splitlines():
                line=_clean(line)
                m=re.fullmatch(r'(.+?) TWP (Chairman|Board of Supervisors|Clerk/Treasurer|Treasurer|Clerk) (.+)',line)
                if m:put(m[1],m[2],re.split(r'[0-9@(]',m[3])[0].strip(),i)
    if len(d.rows)<OFFICES[source]:raise ValueError('incomplete county '+county+' '+str(len(d.rows)))
    return dict(d.rows)

def package(day,listing,rows,warnings):
    return dict(_package(rows,day,warnings),sources=[INDEX,*OFFICES],listing=listing)

def refresh(previous,day):
    from .municipal_mayor import _read
    d=Directory(day)
    previous=previous or {}
    if previous.get('checked')==day and not previous.get('warnings'):return previous
    stop=Event()
    warnings=[]
    prior=defaultdict(lambda:defaultdict(list))
    for code,group in previous.get('rows',{}).items():
        for p in group:prior[p.get('leagueProfile',p['url']).split('#')[0]][code].append(p)
    try:
        listing=_index(stop)
    except Exception:
        listing=previous.get('listing',{})
        warnings.append('ND 城市索引未能更新')
    matched=_places(d,listing)
    deadline=time.monotonic()+900
    def collect(url):
        if time.monotonic()>deadline:stop.set()
        try:
            people=_profile(url,matched[url][0],stop)
            if not people and url in prior:return None
            return people
        except Exception:return None
    found={}
    with ThreadPoolExecutor(3) as pool:
        for url,group in zip(matched,pool.map(collect,matched)):
            if group is not None:found[url]=group
            elif not found and stop.is_set():break
    if len(found)<.85*len(matched):raise ValueError('ND directory did not refresh')
    _cities(d,matched,found)
    for url in sorted(set(matched)-set(found)):
        for code,ps in prior[url].items():d.rows[code].extend(ps)
    if len(found)<len(matched):warnings.append('ND 保留 '+str(len(matched)-len(found))+' 个未读到的名录')
    for url in OFFICES:
        try:
            if url==HARVEY and SHEET.split('/export')[0] not in _read(url).decode('utf8'):raise ValueError('spreadsheet link changed')
            rows=_county(Directory(day),url,_read(SHEET if url==HARVEY else url))
            if len(rows)<len(prior[url])*.9:raise ValueError('reduced county coverage')
            d.rows.update(rows)
        except Exception:
            warnings.append(url+' 目录未能更新')
            d.rows.update(prior[url])
    return package(day,listing,d.rows,warnings)
