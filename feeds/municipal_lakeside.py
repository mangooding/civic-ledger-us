"""Reviewed county township registers in the Midwest.

County + Census unit + office are mandatory. For reviewed editions from county
indexes keep the original date and an explicit review horizon. Only the live
readers can refresh a date or add a newly listed person.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import json
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import _key,_plain,_name,_read,_package
from .http_client import issue
from .municipal_gopher import TITLES
from .municipal_prairie import _town

URL={
    'Eddy': 'https://www.eddycountynd.org/boards/township-boards/',
    'Roseau': 'https://cms1files.revize.com/roseaucounty/our_cities/townships/docs/2025.TOWNSHIPS.pdf',
    'Wilkin': 'https://wilkincounty.gov/vertical/sites/%7B6E7AB7CB-4769-4357-B6C8-90E546FFE488%7D/uploads/2026_Township_and_City_Officials.pdf',
    'Fremont': 'https://fremontcountyia.gov/vnews/display.v/SEC/County%7CCounty%20Boards%3E%3ETownship%20Officers',
    'Hubbard': 'https://www.co.hubbard.mn.us/uploads/dm/47321/2025_Township_City_Officers_110325.pdf',
    'Sibley': 'https://www.sibleycounty.gov/DocumentCenter/View/268/County-Resource-Directory---Contacts?bidId=',
    'Mower': 'https://www.co.mower.mn.us/DocumentCenter/View/4434/Township-Officials-2026?bidId=',
    'Martin': 'https://cms9files.revize.com/martincounty25/Government/Election/Public%20Officials%20Guide%202026.pdf',
    'Lee': 'https://leecountyia.municipalone.com/files/documents/LeeCountyTownshipClerksTrustees1485045316061126PM.pdf',
    'Todd': 'https://www.co.todd.mn.us/wp-content/uploads/2025/04/2025CityAndTownshipOfficerListing.pdf',
}
FIPS={'Eddy':'38027','Wilkin':'27167','Fremont':'19071','Hubbard':'27057','Sibley':'27143',
      'Mower':'27099','Martin':'27091','Lee':'19111','Todd':'27153','Roseau':'27135'}
EXTRA={"Knox":"https://knoxcounty.in.gov/township-trustees","Lawrence":"https://www.lawrencecounty.in.gov/204/Township-Trustees","Noble":"https://www.in.gov/counties/noble/boards/township-trustees/","Shelby":"https://www.in.gov/counties/shelby/township-trustees/","Graham":"https://www.grahamcountyks.com/information/pages/township-officials","Linn":"https://linncomo.com/township-officials/"}
URL.update(EXTRA)
FIPS.update({"Knox":"18083","Lawrence":"18093","Noble":"18113","Shelby":"18145","Graham":"20065","Linn":"29115"})
LIVE={'Eddy','Wilkin','Fremont','Hubbard'}

def _wilkin(raw):
    from pypdf import PdfReader
    offices={'Chairman':'chair','Supervisor':'board','Clerk':'clerk',
             'Treasurer':'treasurer','Clerk/Treasurer':'clerk_treasurer'}
    for pg,page in enumerate(PdfReader(BytesIO(raw)).pages,1):
        text=page.extract_text()
        if 'Township Office Name Phone' not in text:raise ValueError('headers')
        for line in text.splitlines():
            if line.startswith('City of '):return
            hit=re.match(r'^(.+?) (Chairman|Supervisor|Clerk/Treasurer|Clerk|Treasurer) (.+?)(?= \(?\d|$)',line)
            if hit:yield hit[1],hit[3],offices[hit[2]],None,pg

def _hubbard(raw):
    from pypdf import PdfReader
    for pg,page in enumerate(PdfReader(BytesIO(raw)).pages,1):
        text=page.extract_text(extraction_mode='layout')
        if 'As of June 26, 2026' not in text:continue
        lines=text.splitlines()
        for i,line in enumerate(lines[:-1]):
            cells=re.split(' {3,}',line.rstrip())
            if len(cells)<3 or not re.fullmatch(r'[A-Z ]+(?: \(\d+/\d+\))?',cells[0]):continue
            if not re.search('Township Clerk +Township Treasurer',lines[i+1]):continue
            for role,name in zip(('clerk','treasurer'),cells[1:3]):
                yield cells[0].split(' (')[0],name,role,None,pg

def _fremont(raw):
    text=raw.decode('utf8','replace')
    if 'Fremont County' not in text or 'Township Officers' not in text:raise ValueError('wrong county')
    town=None
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.I|re.S):
        cells=[_plain(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S|re.I)]
        if not cells:continue
        if cells[0].endswith(' Township'):
            town=cells[0].removesuffix(' Township')
            continue
        if not town or not re.fullmatch(r'December 20\d\d',cells[-1]):continue
        title='clerk' if re.search(r'\bClerk\b',cells[0]) else 'town_officer'
        # No individual trustee labels in this county table.
        name=re.split(r'(?:,\s*Clerk\b|\s+(?:- |[0-9]|Clerk\b|\(W\)))',cells[0])[0].rstrip(',')
        yield town,name,title,int(cells[-1][-4:]),None

def _eddy(raw):
    # One heading per township. Skip addresses, phone numbers and blank slots.
    text=raw.decode('utf-8','replace')
    lines=[_plain(s).strip()for s in re.split(r'(?i)<br\b[^>]*>|</(?:h[1-6]|p|li|div|tr|strong)>|\n',text)]
    town=''
    roles={'clerk':'clerk','treasurer':'treasurer','clk/treas':'clerk_treasurer',
           'clerk/treasurer':'clerk_treasurer'}
    groups=defaultdict(list)
    for line in lines:
        title=re.fullmatch(r"([A-Za-z ]{2,40}) Township",line,re.I)
        if title:
            town=title[1]
            continue
        if not town:continue
        parts=re.fullmatch(r"([A-Za-z][A-Za-z .,'’-]+),\s*(Supervisor(?:\s*-\s*\w+)?|Clerk/Treasurer|Clk/Treas|Clerk|Treasurer)",line,re.I)
        if not parts:continue
        name,office=parts.groups()
        if not _name(name) or len(name.split())<2:continue
        office=office.lower()
        role=roles.get(office,'board' if '-' not in office else 'chair')
        groups[town].append((name,role))
    if len(groups)!=18:raise ValueError('Eddy township headings')
    for town,people in groups.items():
        # One township labels two supervisors as chair. Only the common
        # supervisor role is supported until the title can be reconciled.
        chairs=sum(role=='chair' for _,role in people)
        if not 2<=sum(r in ('chair','board')for _,r in people)<=3 or len(people)>5:
            raise ValueError('Eddy board changed')
        for name,role in people:
            if role=='chair' and chairs!=1:role='board'
            yield town,name,role,None,None

def _rows(county,cards,day,index):
    rows=defaultdict(list)
    for town,name,role,year,pg in cards:
        ids=index.get((FIPS[county],_town(town)),())
        if len(ids)!=1:continue
        name=_name(name)
        if not name or not re.fullmatch(r"[A-Za-z][A-Za-z ,.'’\-]{2,62}",name):continue
        if re.search(r'\b(?:vacant|vacancy|pending|tba|tbd|clerk|appointed|township|box|office|address|road|open)\b',name,re.I):continue
        title=TITLES.get(role,'Township Officer')
        if county in ('Fremont','Lee') and role=='board':title='Township Trustee'
        p=dict(name=name,role=role,title=title,checked=day,url=URL[county]+(f'#page={pg}' if pg else ''))
        if role=='town_officer':p['groupedOffice']=True
        if year:
            if not int(day[:4])<=year<=int(day[:4])+5:continue
            p.update(endYear=year,reviewBy=f'{year}-12-31')
        else:
            p['reviewBy']=(date.fromisoformat(day)+timedelta(days=90)).isoformat() if county=='Eddy' else '2026-12-31'
        if p['reviewBy']<day:continue
        code=next(iter(ids))
        if code=='s2716722220' or (county=='Hubbard' and code not in
             {'s2705714140','s2705720942','s2705727386','s2705734460','s2705763076'}):
            p.update(currentOffice=True,corroborationOnly=True)
        if p.get('currentOffice') and role=='chair':p['role']='board'
        if p not in rows[code]:rows[code].append(p)
    return dict(rows)

def _index():
    geo=json.loads((Path(__file__).resolve().parents[1]/'data/municipal_geo.json').read_bytes())['rows']
    idx=defaultdict(set)
    for code,g in geo.items():
        if g['kind']!='township' or len(g['counties'])!=1 or g['counties'][0] not in FIPS.values():continue
        for label in [g['stem'],*g.get('aliases',[])]:
            idx[g['counties'][0],_town(label)].add(code)
    return idx

def _check_offices(county,raw,prior,labels):
    body=_key(_plain(raw.decode('utf8','replace')))
    if county=='Linn' and 'trusteeboardmemberboardmemberclerk' not in body:
        raise ValueError('Linn office columns')
    if county!='Graham' and 'trustee' not in body:raise ValueError('trustee heading')
    for code,group in prior.items():
        town=_key(labels[code])
        people=[_key(p['name']) for p in group]
        if county=='Linn':
            trustee,=[_key(p['name']) for p in group if p['title']=='Township Trustee']
            clerk,=[_key(p['name']) for p in group if p['role']=='clerk']
            a,b=[_key(p['name']) for p in group if p['title']=='Township Board Member']
            pattern=re.escape(town)+r'[12]'+trustee+'(?:'+a+b+'|'+b+a+')'+clerk
        elif county=='Graham':
            pattern=re.escape(town)+'township(?:(?!township).){0,320}clerk'+people[0]+'january2023january2027'
        else:
            pattern=re.escape(town)+r'(?:township)?(?:trustee)?'+people[0]
        if not re.search(pattern,body):raise ValueError('township office changed')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    old=previous or {}
    if set(URL.values())-set(old.get('sources',[])):
        seed=json.loads((Path(__file__).resolve().parents[1]/'data/municipal_lakeside.json').read_bytes())
        extra={k:v for k,v in seed['rows'].items() if v[0]['url'] not in old.get('sources',[]) and v[0]['reviewBy']>=day}
        old=dict(old,rows={**extra,**old.get('rows',{})},sources=list(URL.values()))
    if old.get('checked')==day:return old
    idx=_index()
    labels={next(iter(ids)):town for (f,town),ids in idx.items()
            if f in {FIPS[n] for n in EXTRA} and len(ids)==1}
    parsers={'Eddy':_eddy,'Wilkin':_wilkin,'Fremont':_fremont,'Hubbard':_hubbard}
    warnings=[];out={};digests={}
    with ThreadPoolExecutor(4)as pool:
        jobs={k:pool.submit(reader,u)for k,u in URL.items()}
        for county,job in jobs.items():
            prior={c:[p for p in items if p['reviewBy']>=day]for c,items in old.get('rows',{}).items() if c.startswith('s'+FIPS[county])}
            prior={c:p for c,p in prior.items()if p}
            group=prior
            try:
                raw=job.result()
                digest=sha256(raw).hexdigest()
                if county in EXTRA:
                    # Require an exact township and role context. Preserve the
                    # review date on transcribed editions even on a full match.
                    if not prior:raise ValueError('new term required')
                    _check_offices(county,raw,prior,labels)
                elif county in LIVE:
                    fresh=_rows(county,parsers[county](raw),day,idx)
                    if not fresh or len(fresh)<.8*len(prior) or (county=='Eddy' and len(fresh)!=18):raise ValueError('changed format or expired')
                    group=fresh
                else:
                    if not raw.startswith(b'%PDF') or not prior:raise ValueError('edition due')
                    if digest!=old.get('digests',{}).get(county):
                        from pypdf import PdfReader
                        body=_key(' '.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages))
                        for items in prior.values():
                            for p in items:
                                if _key(p['name']) not in body:raise ValueError('changed edition')
                        if old.get('digests',{}).get(county):raise ValueError('review new edition')
                    # Index matches alone must not change a person's checked date.
                digests[county]=digest
            except Exception as err:
                warnings.append(county+' ('+issue(err)+')')
                if county in old.get('digests',{}):digests[county]=old['digests'][county]
            out.update(group)
    result=dict(_package(out,day,warnings,digests),sources=list(URL.values()))
    if not result['rows']:result['expired']=True
    return result
