"""County and regional directories with township-level identity and term checks."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from feeds.directory_checks import already_read
from .http_client import issue as directory_issue
import re
import time

from .municipal_mayor import Directory, _plain, _key, _read, _package
from .municipal_sangamon import TITLES

REGION='https://bistateonline.org/documents/administration/5149-public-officials-directory-april-2026/file'
CASS='https://co.cass.il.us/application/files/9517/9260/3840/CassCo_Directory_update.pdf'
EFFINGHAM='https://effinghamcountyil.gov/wp-content/uploads/2025/08/2025-Website-Reference-Book-1.pdf'
MERCER='https://www.mercercountyoh.gov/bskpdf/trustee-and-zoning-pamphlet/'
MORROW='https://mcta.info/townships-2/'
TOWNS='bennington canaan cardington chester congress franklin gilead harmony lincoln north-bloomfield peru perry south-bloomfield troy westfield'.split()
MCTA={town:MORROW+town+'-township'+('-2' if town=='franklin' else '')+'/' for town in TOWNS}
SOURCES={'Bi-State':REGION,'Cass':CASS,'Effingham':EFFINGHAM,'Mercer':MERCER,**MCTA}

def add(d,code,role,name,url,review,**attrs):
    if not code or d.day>review:return
    name=re.sub(r'\s*\((?:A|Appt|C|H)\)$','',' '.join(name.split())).strip(' ,')
    if not re.fullmatch(r"""[A-Za-z][A-Za-z. '\-’“,”"()]{2,56}""",name):return
    if re.search(r'\b(vacancy|vacant|vacancies|office|acting|empty|none|term|twp|road|contact|phone|tba|township|officer|email|clerk|trustees?|assessor|district|fax)\b',name,re.I):return
    title={'fiscal':'Township Fiscal Officer','town_officer':'Township Trustee or Fiscal Officer'}.get(role) or TITLES[role]
    p=d.add(code,name,role,title,url,**attrs)
    if p:p['reviewBy']=review
    return p

def regional(d,pages):
    if 'April 2026' not in pages[0] or 'Bi-State Region' not in pages[0]:raise ValueError('edition')
    roles={'Supervisor':'supervisor','Clerk':'clerk','Assessor':'assessor','Road Commissioner':'highways'}
    county=None;code=None
    for pg,page in enumerate(pages[108:116],109):
        for line in page.splitlines():
            value=line.strip()
            if value.endswith(' County Townships'):
                county=value.removesuffix(' County Townships')
                if county not in ('Rock Island','Mercer','Henry'):raise ValueError('county')
                code=None
            elif re.match(r'^[A-Za-z ]+(?:\s+Phone:.*)?$',value) and county:
                place=value.split('Phone:')[0].strip()
                code=d.match('IL',place,'township',county)
            elif code and '...' in line:
                parts=re.split(r'\.{3,}',line)
                role=roles.get(parts[0].split('(')[0].strip())
                if role and len(parts)>=2:add(d,code,role,parts[1],REGION+'#page='+str(pg),'2027-04-30')

def effingham(d,pages):
    code=role=None
    for pg,page in enumerate(pages[21:25],22):
        for line in page.splitlines():
            s=line.strip()
            m=re.match(r'^([A-Z. ]+) TOWNSHIP\b',s)
            if m:
                code=d.match('IL',m[1],'township','Effingham')
                if not code:raise ValueError(m[1])
                role=None
            elif s.startswith('Supervisor'):role='supervisor'
            elif s.startswith('Highway Commissioner'):role='highways'
            elif re.match(r'^(?:Banner )?Township Clerk',s):role='clerk'
            elif s.startswith('Township Trustees'):role='board'
            elif s.startswith('Assessor'):role='assessor'
            elif role and s.startswith('2029 '):
                name=re.sub(r'^2029\s+(?:\([A-Z]\)\s+)?','',s)
                name=re.split(r'\s{2,}|\s+(?=\d|P\.?O\.? Box)',name)[0]
                p=add(d,code,role,name,EFFINGHAM+'#page='+str(pg),'2028-12-31')
                if p:p['endYear']=2029

def cass(d,pages):
    if 'October 2026' not in pages[0] or 'CASS COUNTY DIRECTORY' not in pages[0]:raise ValueError('edition')
    for pg,role in enumerate(['supervisor','clerk','highways','board','board'],19):
        code=None
        for line in pages[pg-1].splitlines():
            s=line.strip()
            if s.startswith(('ASSESSOR/','CITY & VILLAGE')):break
            parts=re.split(r'\s{2,}',s)
            if role=='board':
                if s.isupper():
                    code=d.match('IL',s,'township','Cass')
                    continue
                name=parts[0]
            elif len(parts)>=2:
                code=d.match('IL',parts[0],'township','Cass')
                name=parts[1].replace('(Appt)','')
            else:continue
            if code:add(d,code,role,name,CASS+'#page='+str(pg),'2027-04-30')

def morrow(d,label,html):
    code=d.match('OH',label.replace('-',' '),'township','Morrow')
    section=re.split('Township Trustees',html,flags=re.I)
    if not code or len(section)!=2:raise ValueError('township section')
    groups=re.split('Fiscal Officer',section[1],flags=re.I)
    if len(groups)!=2:raise ValueError('fiscal officer')
    for role,group in zip(('board','fiscal'),groups):
        lines=[_plain(x) for x in re.split(r'<br[^>]*>|</(?:p|h\d)>',group,flags=re.I)]
        name=None
        for x in lines:
            if re.search(r'^(?:Zoning|Cemetery|Local Attributes|Road Superintendent|Fire District|School)',x,re.I):break
            m=re.search(r'(\d\d?/\d\d?/\d{2,4})\s*[-–]\s*(\d\d?/\d\d?/\d{2,4})',x)
            if m and name:
                start,end=[datetime.strptime(s,'%m/%d/%Y' if len(s.split('/')[-1])==4 else '%m/%d/%y').date().isoformat() for s in m.groups()]
                if start<end:add(d,code,role,name,MCTA[label],end,start=start,end=end)
                name=None
            elif re.fullmatch(r"[A-Z][A-Za-z.'’\-]+(?:,? [A-Za-z.'’\-]+){1,4}",x) and not re.search(r'Contact|Click|Term|Mail|County|Cemetery|Meeting|Mobile|Office|Address|Street|Road',x):
                name=x

def mercer(d,layout):
    # The county publishes two lists side-by-side with a shared heading.
    # The rows don't label which of the four officers handles fiscal duties.
    if 'MERCER COUNTY TOWNSHIP TRUSTEES AND FISCAL OFFICERS' not in layout:raise ValueError('heading')
    codes=[]
    for line in layout.splitlines():
        pair=re.findall(r'([A-Z]{4,}) Township',line)
        if pair:
            codes=[d.match('OH',town,'township','Mercer')for town in pair]
            if len(codes)!=2 or not all(codes):raise ValueError('township headings')
        elif codes and re.match(r'^\s*20\d\d\s',line):
            people=re.findall(r'\b(202[79])\s{3,}([A-Za-z.()\-]+(?: [A-Za-z.\-]+)?)\s{3,}([A-Za-z.\-]+)(?=\s{2,})',line)
            # Skip a row without a printed year in the right-hand column.
            if len(people)!=2 and not(len(people)==1 and 'Dale' in line and 'Brunswick' in line and 'Brookhart' in line):
                raise ValueError('unclear column boundary')
            for code,(year,first,last) in zip(codes,people):
                p=add(d,code,'town_officer',first+' '+last,MERCER+'#page=2','2027-01-31')
                if p:p.update(endYear=int(year),groupedOffice=True)

def parse(d,key,raw):
    if key in MCTA:morrow(d,key,raw.decode('utf-8'))
    else:
        from pypdf import PdfReader
        pages=PdfReader(BytesIO(raw.lstrip())).pages
        if key=='Mercer':mercer(d,pages[1].extract_text(extraction_mode='layout'))
        else:
            indices={'Cass':[0,*range(18,23)],'Effingham':range(21,25),'Bi-State':[0,*range(108,116)]}[key]
            text={i:pages[i].extract_text() for i in indices}
            {'Cass':cass,'Effingham':effingham,'Bi-State':regional}[key](d,[text.get(i,'')for i in range(len(pages))])
    for ps in d.rows.values():
        for role,n in Counter(p['role']for p in ps).items():
            if n>(4 if role in ('board','town_officer') else 1):raise ValueError('ambiguous '+role)
    if len(d.rows)<{'Bi-State':55,'Cass':11,'Effingham':15,'Mercer':14}.get(key,1):raise ValueError('directory incomplete '+key)
    return dict(d.rows)

def refresh(previous,day,reader=_read):
    old=previous or {}
    if old.get('checked')==day and not old.get('warnings') and old.get('sources')==list(SOURCES.values()):return old
    prior=defaultdict(lambda:defaultdict(list))
    for c,ps in old.get('rows',{}).items():
        for p in ps:
            if p.get('reviewBy','')>=day:prior[p['url'].split('#')[0]][c].append(p)
    d=Directory(day)
    digests={};warnings=[];result={}
    def get(key):
        if key in MCTA and reader is _read:time.sleep(.8)
        return reader(SOURCES[key])
    done={k for k,url in SOURCES.items() if old.get('digests',{}).get(k)
          and already_read(old,day,url,k+' (',prior[url])}
    with ThreadPoolExecutor(3) as counties,ThreadPoolExecutor(1) as townships:
        jobs={k:(townships if k in MCTA else counties).submit(get,k) for k in SOURCES if k not in done}
        for key in SOURCES:
            if key in done:
                digests[key]=old['digests'][key]
                result.update(prior[SOURCES[key]])
                continue
            job=jobs[key]
            saved=prior[SOURCES[key]]
            try:
                raw=job.result()
                digest=sha256(raw).hexdigest()
                d.rows=defaultdict(list)
                rows=parse(d,key,raw)
                if sum(map(len,rows.values()))<sum(map(len,saved.values()))*.87:raise ValueError('partial roster')
                digests[key]=digest
            except Exception as exc:
                rows=saved
                warnings.append(key+' ('+directory_issue(exc)+')')
            result.update(rows)
    part=dict(_package(result,day,warnings,digests),sources=list(SOURCES.values()))
    if not result and old.get('rows'):part['expired']=True
    return part
