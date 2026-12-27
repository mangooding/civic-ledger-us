"""NY county and municipal evidence, never importing the address column."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from hashlib import sha256
from io import BytesIO
from .http_client import issue as directory_issue
import json
import re

from .municipal_mayor import Directory, _key, _plain, _package, _read, ROOT
from .municipal_hudson import _name_ok
from .municipal_direct import page as read_local

URL={
 'Otsego':'https://otsegocountyny.gov/departments/n-r/planning_department/municipal_information.php',
 'Monroe':'https://www.monroecounty.gov/files/leg/2026%20Directory.pdf',
 'Genesee':'https://www.geneseeny.gov/Department-Content/County-Clerk/Municipal-Clerks',
 'Ulster':'https://www.ulstercountyny.gov/Our-County/Local-Directory/Municipalities/Assessors',
 'Chenango':'https://www.chenangocountyny.gov/DocumentCenter/View/1495/County-Directory-PDF',
}
TITLE={'clerk':'Clerk','clerk_treasurer':'Clerk / Treasurer','assessor':'Assessor','mayor':'Mayor',
       'treasurer':'Treasurer','attorney':'Municipal Attorney','tax_collector':'Tax Collector',
       'supervisor':'Town Supervisor','deputy_clerk':'Deputy Clerk','manager':'Manager'}
LABELS={'mayor':'mayor','supervisor':'supervisor','clerk':'clerk','attorney':'attorney','assessor':'assessor',
        'clerk/treasurer':'clerk_treasurer','clerk-treasurer':'clerk_treasurer','tax collector':'tax_collector',
        'treasurer':'treasurer','receiver of taxes':'tax_collector','deputy clerk':'deputy_clerk'}
SEATS={'Councilperson':('council','Town Council Member'),'Councilmember':('council','Town Council Member'),
       'Deputy Supervisor/Councilperson':('council','Deputy Supervisor / Council Member'),
       'Deputy Mayor/Trustee':('board','Deputy Mayor / Trustee'),'Trustee':('board','Village Trustee'),
       'Town Justice':('judge','Town Justice'),'Justice':('judge','Justice'),'Judge':('judge','Judge'),
       'Highway Superintendent':('highways','Highway Superintendent'),'Deputy Mayor':('deputy','Deputy Mayor'),
       'Superintendent of Highways':('highways','Highway Superintendent')}
MONROE={**{k.title():v for k,v in LABELS.items()},'Mayor/Supervisor':'mayor','Attorney to the Town':'attorney',
        'Town Attorney':'attorney','Town Clerk':'clerk','Village Clerk':'clerk','Town Clerk/Receiver of Taxes':'clerk',
        'Clerk/Receiver of Taxes':'clerk','Deputy Town Clerk':'deputy_clerk','Deputy Supervisor/Town Clerk':'clerk',
        'Clerk/Tax Collector':'clerk','Village Manager/Clerk':'clerk','Receiver of Taxes':'tax_collector'}

def clean(value):
    v=re.split(r'\s*\||\s*\[|\s*\(|\b\d|\s+\S+@|,\s*NY\b|\bP\.?O\.? Box|\.{2,}',value)[0].strip()
    v=re.sub(r',?\s+Esq\.?$','',v,flags=re.I).replace(', Jr.',' Jr.').replace(', Sr.',' Sr.').strip(', ')
    if v=='Jacqueline Main':return v
    if v=='David “DJ” Kyle':v='David "DJ" Kyle'
    if _name_ok(v) and not re.search(r'\b(?:Esq|City|Street|NY|Main|Road|Fax|Phone|Vacant|LLP|LLC|PLLC|Interim|Vacancy|Box|Email|Address|Tax)\b',v,re.I):
        return v

def approve(d,targets,code,role,raw,url,expiry=None):
    from municipal import same_office
    if code not in targets or role not in TITLE:return
    name=clean(raw)
    if not name:return
    if sum(same_office(p,dict(name=name,role=role)) for p in targets[code])!=1:return
    p=d.add(code,name,role,TITLE[role],url)
    if p:
        p.update(currentOffice=True,corroborationOnly=True)
        if expiry:p['reviewBy']=expiry

def html_table(table):
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',table,re.I|re.S):
        cells=re.findall(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,re.I|re.S)
        if len(cells)<2:continue
        # Only the first visible line of the name cell may hold the officeholder.
        v=_plain(re.split(r'<br\b|</p>|</li>',cells[1],flags=re.I)[0])
        yield _plain(cells[0]),v

def html_roster(d,targets,county,doc):
    url=URL[county]
    if county=='Otsego':
        for table in re.findall(r'<table\b[^>]*>.*?</table>',doc,re.I|re.S):
            rows=list(html_table(table))
            if not rows:continue
            m=re.fullmatch(r'(Town|Village|City) of (.+)',rows[0][0],re.I)
            if not m:continue
            code=d.match('NY',m[2],m[1].lower(),county)
            for title,value in rows[1:]:
                if title.lower().startswith(('village ','town ','city ')) and not title.lower().startswith(m[1].lower()+' '):continue
                label=re.sub('^(town|village|city) ','',title.lower()).replace(' / ','/')
                approve(d,targets,code,LABELS.get(label),value,url)
    if county=='Ulster':
        for table in re.findall(r'<table\b[^>]*>.*?</table>',doc,re.I|re.S):
            if 'County Assessors' not in doc or 'name and address' not in _plain(table).lower():continue
            for title,value in html_table(table):
                approve(d,targets,d.match('NY',title,'town',county),'assessor',value,url)
    if county=='Genesee':
        for label,data in re.findall(r'<h3>((?:Town|Village) of [^<]+)</h3>(.*?)(?=<h3|</section|$)',doc,re.I|re.S):
            kind,place=label.split(' of ',1)
            code=d.match('NY',place,kind.lower(),county)
            name,sep,role=_plain(data).partition(',')
            if not sep:continue
            if re.match(r'\s*(Village |Town )?Clerk[-/]Treasurer\b',role,re.I):r='clerk_treasurer'
            elif re.match(r'\s*(Town |Village )?Clerk\b',role,re.I):r='clerk'
            else:continue
            approve(d,targets,code,r,name,url)

def monroe(d,targets,pages):
    if '2026' not in pages[1] or 'VILLAGE OFFICIALS' not in pages[19] or 'TOWN OFFICIALS' not in pages[23]:
        raise ValueError('directory edition changed')
    labels=sorted(set(MONROE)|set(SEATS),key=len,reverse=True)
    code=None
    for pg in range(20,34):
        if pg in (20,24):code=None
        url=URL['Monroe']+'#page='+str(pg)
        kind='village' if pg<24 else 'town'
        for row in pages[pg-1].splitlines():
            s=' '.join(row.split())
            if not s:continue
            if s=='TOWN/VILLAGE OF EAST ROCHESTER':
                code=d.match('NY','EAST ROCHESTER','village','Monroe')
                continue
            if re.fullmatch(r'[A-Z ]+(?: \(CONTINUED\))?',s):
                if s in ('PLLC','CMC'):continue
                code=d.match('NY',s.removesuffix(' (CONTINUED)'),kind,'Monroe')
                continue
            if not code:continue
            if s.startswith('CouncilpersonKathy DeLorme'):s='Councilperson Kathy DeLorme'
            label=next((x for x in labels if s.startswith(x+' ')),None)
            if not label:continue
            person=clean(s[len(label)+1:])
            if not person:continue
            if label in SEATS:
                role,title=SEATS[label]
                if role=='board' and kind!='village' or role=='council' and kind!='town':raise ValueError('incorrect heading')
                q=d.add(code,person,role,title,url)
                if q:q['reviewBy']='2026-12-31'
            else:
                approve(d,targets,code,MONROE[label],person,url,'2026-12-31')

def chenango(d,targets,items):
    for label,role,name,pg in items:
        kind,unit=label.split(' OF ',1)
        code=d.match('NY',unit,kind.lower(),'Chenango')
        approve(d,targets,code,role,name,URL['Chenango']+'#page='+str(pg),'2026-12-31')

LOCAL={
    's3600934946':('https://www.townofhinsdaleny.gov/officials.html','Ann Carr','clerk','Clerk Ann Carr'),
    's3602903199':('https://www.townofaurorany.gov/departments/assessor/','Stephen R. Pigeon','assessor','Stephen R. Pigeon Assessor'),
    's3602907894':('https://brantny.gov/departments/assessors-office/','Joseph DeCarlo','assessor','Joseph DeCarlo Assessor'),
    's3602923415':('https://edenny.gov/assessors/','Michael Rados','assessor','Michael Rados NYS Certified Assessor'),
    's3604556209':('https://www.townofpamelia.gov/assessor.html','Danielle Cummings','assessor','Assessor Danielle Cummings'),
    's3604578619':('https://townofwatertownny.gov/departments/town-clerks-office/','Pamela Desormo','clerk','Pamela Desormo Clerk and Tax Collector'),
}

URL.update({code:parts[0] for code,parts in LOCAL.items()})

def indexed_boards(day):
    # This edition was read through the official PDF's text index. The
    # directory is a single source, even when accessed via another reader.
    doc=json.loads((ROOT/'data/chenango_councils.json').read_bytes())
    if not doc['checked']<=day<=doc['reviewBy']:return {}
    return {c:[dict(name=n,role='council' if c.startswith('s') else 'board',
                    title='Town Council Member' if c.startswith('s') else 'Village Trustee',
                    url=URL['Chenango'],checked=doc['checked'],reviewBy=doc['reviewBy'],
                    indexedRoll=True) for n in members] for c,members in doc['groups'].items()}


def check_chenango(d,targets,pages):
    # The first review used the indexed June edition. A PDF can update
    # the check only if each office and name is in the same township.
    sections=[]
    for i,page in enumerate(pages,1):
        for line in page.splitlines():
            v=' '.join(line.split())
            if not v:continue
            if re.fullmatch(r'(?:TOWN|VILLAGE) OF [A-Z ]+',v) and not v.endswith(' COURT'):
                sections.append([v,[]])
            elif sections:sections[-1][1].append((i,v))
    labels={'supervisor':'supervisor','mayor':'mayor','attorney':'attorney','townattorney':'attorney',
            'villageattorney':'attorney','assessor':'assessor','soleassessor':'assessor','assessors':'assessor',
            'appointedassessor':'assessor','townclerk':'clerk','villageclerk':'clerk','clerk':'clerk',
            'taxcollector':'tax_collector','clerktreasurer':'clerk_treasurer','treasurer':'treasurer'}
    rows=[]
    boards=indexed_boards(d.day)
    for label,lines in sections:
        kind,unit=label.split(' OF ',1)
        code=d.match('NY',unit,kind.lower(),'Chenango')
        for pos,(_,v) in enumerate(lines[:-1]):
            if code in boards and v in ('TOWN COUNCIL','TRUSTEES','VILLAGE TRUSTEES'):
                # Never confirm from a surname elsewhere on the same page.
                for pg,value in lines[pos+1:pos+17]:
                    if value.isupper() and re.search('BOARD|MEETS|COURT|ASSESSOR|ATTORNEY',value):break
                    name=clean(value)
                    if not name:continue
                    for seat in boards[code]:
                        if _key(name)==_key(seat['name']):
                            d.rows.setdefault(code,[]).append(dict(seat,checked=d.day,indexedRoll=False,
                                url=URL['Chenango']+'#page='+str(pg)))
                continue
            role=labels.get(_key(v))
            if v.startswith(('TOWN CLERK/', 'TOWN CLERK,','TAX COLLECTOR, TOWN CLERK')):role='clerk'
            if v.startswith(('VILLAGE CLERK/TREASURER','CLERK/TREASURER')):role='clerk_treasurer'
            if not role:continue
            pg,val=lines[pos+1]
            if val.startswith(('REGISTRAR','STATISTICS','TAX COLLECTOR')) and pos+2<len(lines):pg,val=lines[pos+2]
            rows.append((label,role,val,pg))
    chenango(d,targets,rows)

EDEN = 's3602923415'
EDEN_STAFF = 'https://edenny.gov/staff-directory/'


def eden_document(read):
    # Never replace a real vacancy or conflicting name with an alternate.
    # The department sometimes returns an interstitial as HTTP 200.
    try:
        raw=read(URL[EDEN])
        if not re.search(rb'<title[^>]*>\s*(one moment|just a moment|please wait|access denied)', raw, re.I):
            return raw,URL[EDEN]
    except (OSError,ValueError):
        pass
    raw=read(EDEN_STAFF)
    if not re.search(rb'<title[^>]*>\s*Staff Directory\s*\|\s*Town of Eden',raw,re.I):
        raise ValueError('staff directory unavailable')
    return raw,EDEN_STAFF


def parse(d,targets,source,raw):
    if source in LOCAL:
        url,name,role,pattern=LOCAL[source]
        doc=re.sub(r'(?is)<(script|style|nav|header|footer|noscript|iframe|form|svg)\b.*?</\1>|<!--.*?-->',' ',raw.decode('utf-8','replace'))
        body=_key(_plain(doc))
        if _key(pattern) in body or (source=='s3602923415' and 'nyscertifiedassessormichaelrados' in body):
            approve(d,targets,source,role,name,url)
    elif source in ('Chenango','Monroe'):
        from pypdf import PdfReader
        pages=[p.extract_text(extraction_mode='layout') for p in PdfReader(BytesIO(raw)).pages]
        if source=='Monroe':monroe(d,targets,pages)
        else:check_chenango(d,targets,pages)
    else:
        html_roster(d,targets,source,raw.decode('utf-8','replace'))

def refresh(previous,day,reader=None):
    seed=json.loads((ROOT/'data/municipal_adirondack.json').read_bytes())
    old=previous or seed
    boards=indexed_boards(day)
    if old.get('checked')==day and not old.get('warnings') and not boards:return old
    warnings=[];rows=defaultdict(list);digests={}
    keep=(date.fromisoformat(day)-timedelta(days=35)).isoformat()
    def fetch(source):
        read=reader or (read_local if source in LOCAL else _read)
        if source==EDEN:return eden_document(read)
        return read(URL[source]),URL[source]
    available=[s for s in URL if s not in ('Monroe','Chenango') or day<='2026-12-31']
    # This day's staff roster was independently parsed from the
    # town site. All subsequent days require a fresh read or a dated cache.
    eden=EDEN
    verified = next((feed for feed in (old,seed) if feed.get('rows',{}).get(eden)
                     and feed['rows'][eden][0]['checked']==day
                     and feed.get('digests',{}).get(eden)),None)
    if reader is None and verified:
        available.remove(eden)
        rows[eden].extend(verified['rows'][eden])
        digests[eden]=verified['digests'][eden]
    with ThreadPoolExecutor(4) as pool:
        jobs={source:pool.submit(fetch,source)for source in available}
        for source in available:
            url=URL[source]
            allowed=(url,EDEN_STAFF) if source==EDEN else (url,)
            cached={c:[p for p in ps if p['url'].split('#')[0] in allowed and p.get('reviewBy',day)>=day
                       and (p.get('reviewBy') or p['checked']>=keep)]for c,ps in old['rows'].items()}
            cached={c:ps for c,ps in cached.items()if ps}
            if source=='Chenango' and old.get('checked','')<='2026-12-25':
                for c,seats in boards.items():
                    present={p['name'] for p in cached.get(c,[])}
                    cached.setdefault(c,[]).extend(p for p in seats if p['name'] not in present)
            try:
                raw,actual=jobs[source].result()
                digest=sha256(raw).hexdigest()
                if source!=EDEN and cached and digest==old.get('digests',{}).get(source) and not any(p.get('indexedRoll') for ps in cached.values() for p in ps):
                    group={c:[dict(p,checked=day)for p in ps]for c,ps in cached.items()}
                else:
                    d=Directory(day)
                    parse(d,seed['rows'],source,raw)
                    group=d.rows
                    if source==EDEN:
                        for person in group.get(EDEN,[]):person['url']=actual
                        if not group and not cached:warnings.append(EDEN+' changed')
                    if not group and source not in LOCAL:raise ValueError('source format')
                    if sum(map(len,group.values()))<sum(map(len,cached.values())):warnings.append(source+' changed')
                digests[source]=digest
            except Exception as exc:
                warnings.append(source+' ('+directory_issue(exc)+')')
                group=cached
            for c,ps in group.items():rows[c].extend(ps)
    result=dict(_package(rows,day,warnings,digests),sources=[*URL.values(),EDEN_STAFF])
    if not rows:result['expired']=True
    return result
