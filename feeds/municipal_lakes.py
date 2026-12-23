"""State directories. Check the public table layouts before accepting records."""
import csv
import io
import time
from html.parser import HTMLParser
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import urljoin, urlsplit

import requests
from .municipal_mayor import _plain, _key, _clean, _name, Directory, _package

IL='https://www.illinoiscomptroller.gov/constituent-services/local-government/contact-information-for-local-govts/'
WI='https://mds.wi.gov/View/Clerks'
PAGE='?ctl00_MainContent_RadGrid1ChangePage='
FIELDS=('UnitName','County','Description','Code','CEOFName','CEOLName','CEOTitle','CFOFName','CFOLName','CFOTitle')

def _fetch(url):
    if urlsplit(url).scheme!='https' or urlsplit(url).hostname not in (
        'www.illinoiscomptroller.gov','illinoiscomptroller.gov','files.illinoiscomptroller.gov',
        'depts.illinoiscomptroller.gov','mds.wi.gov'):
        raise ValueError('Unexpected directory host')
    r=requests.get(url,timeout=(7,20),allow_redirects=False)
    if r.status_code in (301,302,307,308):
        raise ValueError('redirect '+urlsplit(urljoin(url,r.headers['Location'])).path[:110])
    r.raise_for_status()
    if len(r.content)>28_000_000:raise ValueError('unexpected size')
    try:return r.content.decode('utf-8-sig')
    except UnicodeDecodeError:return r.content.decode('cp1252',errors='replace')

def _illinois():
    html=_fetch(IL)
    links=[urljoin(IL,unescape(url)) for url,body in re.findall(
        r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',html,re.S|re.I)
           if 'for all local governments' in _plain(body).lower() or '.csv' in url.lower()]
    if not links:raise ValueError('no public CSV link')
    if len(set(links))!=1:raise ValueError('CSV links ambiguous')
    records=csv.DictReader(io.StringIO(_fetch(links[0]),newline=''))
    header={_key(k):k for k in records.fieldnames if k}
    missing=[k for k in FIELDS if _key(k) not in header]
    if missing:raise ValueError('missing columns '+str(missing))
    return [{k:(row[header[_key(k)]] or '').strip() for k in FIELDS} for row in records]

def _clerks(html):
    rows=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',html,re.I|re.S):
        cells=[_plain(td) for td in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.I|re.S)]
        if len(cells)<5:continue
        for i,code in enumerate(cells[:2]):
            if re.fullmatch(r'\d{5}',code) and len(cells)>=i+4:
                rows.append(tuple(cells[i:i+4]))
                break
    return rows


def _valid_name(name):
    if not re.fullmatch(r"[a-zA-ZÀ-ž .,'’\-]{4,80}",name):return False
    if not _name(name) or re.search(r'\b(?:n a|tba|tbd|unavailable|none|na|llp|inc|firm|city|county|township|village|treasurer|administrator|mayor|government|association|officer|president|interim vacant|board|supervisor|clerk|resigned|deceased|secretary|trustee|accounting|district|vacancy|open|pending|director|unassigned|appointed|contact|no one)\b',name,re.I):return False
    return len(_key(name))>3


IL_TITLES={
    'supervisor':('supervisor','Township Supervisor'),
    'super./treas.':('supervisor','Township Supervisor / Treasurer'),
    'trustee':('board','Township Trustee'),
    'road commissioner':('highways','Road Commissioner'),
    'clerk':('clerk','Clerk'),
    'treasurer':('treasurer','Treasurer'),
    'clerk/treas.':('clerk_treasurer','Clerk / Treasurer'),
    'fin. officer':('finance','Finance Officer'),
    'c.f.o.':('finance','Chief Financial Officer'),
    'fin. officer/treas.':('treasurer','Finance Officer / Treasurer')
}


def _townships(day,records):
    d=Directory(day)
    # The first component of an Illinois unit code is not the FIPS
    # ordinal. Require an unambiguous crosswalk in the actual filings.
    units=[r for r in records if r['Description']=='Township']
    if len(units)<1400:raise ValueError('missing township filings')
    prefixes=defaultdict(set)
    counties=defaultdict(set)
    seen=set()
    local_codes=set()
    for item in units:
        if not re.fullmatch(r'\d{3}/\d{3}/01',item['Code']):continue
        prefix=item['Code'][:3]
        county=_key(item['County'])
        if not county:continue
        if item['Code'] in local_codes:raise ValueError('duplicate filing code')
        local_codes.add(item['Code'])
        prefixes[prefix].add(county)
        counties[county].add(prefix)
    if len(local_codes)<1400:raise ValueError('incomplete filing codes '+str(len(local_codes)))
    for item in units:
        # Keep only general-purpose township governments, never road,
        # school, assessment districts or same-named towns and cities.
        if item['Code'] not in local_codes:continue
        prefix=item['Code'][:3]
        county=_key(item['County'])
        if prefixes[prefix]!={county} or counties[county]!={prefix}:continue
        unit=re.sub(r' (?:Township|Twp\.?)$','',item['UnitName'],flags=re.I)
        if not item['County'] or not unit:continue
        code=d.match('IL',unit,'township',item['County'])
        if not code:continue
        if code in seen:raise ValueError('duplicate local unit')
        seen.add(code)
        if _key(d.counties[code[1:6]]['name'].removesuffix(' County'))!=county:continue
        group={}
        supervisors=set()
        for office in ('CEO','CFO'):
            job=IL_TITLES.get(item[office+'Title'].lower())
            if not job:continue
            role,title=job
            given=_clean(item[office+'FName'])
            last=_clean(item[office+'LName'])
            name=_clean(given+' '+last)
            if not given or not last or not _valid_name(name) or _key(given)==_key(last):continue
            if role=='supervisor':supervisors.add(_key(name))
            if _key(name) not in group or role=='supervisor':group[_key(name)]=(name,role,title)
        for name,role,title in group.values():
            if role=='supervisor' and len(supervisors)>1:continue
            p=d.add(code,name,role,title,IL)
            if p:p.update(evidence='filing',unitCode=item['Code'])
    print('IL filings, unique codes, matched places, rosters',len(units),len(local_codes),len(seen),len(d.rows),flush=True)
    if not 1200<=len(d.rows)<=1450:raise ValueError('incomplete township filing list '+str(len(d.rows)))
    return d.rows


class _Page(HTMLParser):
    """Follow the public Next control on the state's paginated table."""
    def __init__(self,html):
        super().__init__()
        self.form={}
        self.next=None
        self.action=''
        self.feed(html)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.action=a.get('action','')
        if tag=='input' and a.get('type')=='hidden' and a.get('name'):
            self.form[a['name']]=a.get('value','')
        if 'rgPageNext' not in a.get('class','').split() and a.get('title','').lower()!='next page':return
        if 'disabled' in a:return
        if tag=='input' and a.get('name') and a.get('type') in ('submit','image'):
            key=a['name']
            self.next=({key+'.x':'2',key+'.y':'2'} if a['type']=='image' else {key:a.get('value','')})
        else:
            match=re.search(r"__doPostBack\('([A-Za-z$0-9_]+)','([A-Za-z0-9$]*)'\)",a.get('href','')+a.get('onclick',''))
            if match:self.next={'__EVENTTARGET':match[1],'__EVENTARGUMENT':match[2]}
            elif tag=='button' and a.get('name'):self.next={a['name']:a.get('value','')}


def _wi_table():
    start=time.monotonic()
    with requests.Session() as client:
        def fetch(url,data=None):
            if urlsplit(url)[:2]!=urlsplit(WI)[:2]:raise ValueError('invalid state link')
            r=client.request('POST' if data else 'GET',url,data=data,timeout=(8,24),allow_redirects=False)
            r.raise_for_status()
            if r.status_code!=200 or len(r.content)>1_500_000:raise ValueError('invalid page')
            return r.content.decode('utf-8-sig')
        html=fetch(WI)
        total=re.search(r'(\d+)\s+items',_plain(html),re.I)
        if not total or not 1800<=int(total[1])<=2400:raise ValueError('unexpected directory size')
        expected=int(total[1])
        records=_clerks(html)
        if not 10<=len(records)<=100:raise ValueError('unexpected first page')
        size=len(records)
        method=None
        while len(records)<expected:
            if time.monotonic()-start>460:raise ValueError('slow directory')
            time.sleep(.55)
            index=len(records)//size
            page=_Page(html)
            for mode in ([method] if method else ['next','offset','page']):
                if mode=='next':
                    if not page.next:continue
                    block=fetch(urljoin(WI,page.action),{**page.form,**page.next})
                else:
                    start_index=len(records) if mode=='offset' else index
                    block=fetch(WI+PAGE+str(start_index)+'_'+str(size))
                batch=_clerks(block)
                if not batch or batch[0][0]==records[0][0]:continue
                if index==1 and batch[0][0]!='003'+str(size+1).zfill(2):continue
                if len(batch)!=min(size,expected-len(records)):raise ValueError('truncated records')
                html=block
                method=mode
                records.extend(batch)
                if index==1:print('WI pagination',mode,size,expected,flush=True)
                break
            else:raise ValueError('public next page not found '+str(bool(page.next))+' page '+str(index))
        if len(set(r[0] for r in records))!=expected:raise ValueError('duplicate DOA codes')
        return records


def _wisconsin(day,records):
    d=Directory(day)
    groups=defaultdict(dict)
    for noa,place,county,name in records:
        parts=re.fullmatch(r'([TCV])\s+(.+)',place)
        if not parts or not county or not _valid_name(name):continue
        kind={'T':'town','C':'city','V':'village'}[parts[1]]
        code=d.match('WI',parts[2],kind,county)
        if not code:continue
        groups[code][_key(name)]=(name,noa)
    for code,people in groups.items():
        if len(people)!=1:continue
        name,noa=next(iter(people.values()))
        p=d.add(code,name,'clerk','Municipal Clerk',WI)
        if p:p.update(unitCode=noa)
    if not 1560<=len(d.rows)<=1900:raise ValueError('incomplete state clerk list '+str(len(d.rows)))
    return d.rows


def refresh(previous,day):
    old=previous.get('rows',{})
    if old and previous['checked']==day and not previous.get('warnings'):return previous
    result={}
    warnings=[]
    with ThreadPoolExecutor(2) as pool:
        pulls={}
        for url,reader in ((IL,_illinois),(WI,_wi_table)):
            prior={c:rows for c,rows in old.items() if rows[0]['url']==url}
            if prior and all(p['checked']==day for rows in prior.values() for p in rows):
                result.update(prior)
            else:pulls[url]=(pool.submit(reader),prior)
        for url,(job,prior) in pulls.items():
            try:
                rows=(_townships if url==IL else _wisconsin)(day,job.result())
                if len(rows)<.96*len(prior):raise ValueError('coverage drop')
                print('IL' if url==IL else 'WI','matched units',len(rows),flush=True)
                result.update(rows)
            except Exception as exc:
                result.update(prior)
                detail=str(exc) if type(exc) is ValueError else type(exc).__name__
                print('IL' if url==IL else 'WI','directory retained',detail[:100],flush=True)
                warnings.append(url+' 读取失败，保留原记录')
    if not result:raise ValueError('No available state directories')
    return dict(_package(result,day,warnings),sources=[IL,WI])
