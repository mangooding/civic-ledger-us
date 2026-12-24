"""Minnesota and Iowa township registers.

County + Census unit + office are mandatory. For reviewed editions from county
indexes keep the original date and an explicit review horizon. Only the live
readers can refresh a date or add a newly listed person.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import json
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import _key,_plain,_name,_read,_package
from .municipal_gopher import TITLES
from .municipal_prairie import _town

URL={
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
FIPS={'Wilkin':'27167','Fremont':'19071','Hubbard':'27057','Sibley':'27143',
      'Mower':'27099','Martin':'27091','Lee':'19111','Todd':'27153','Roseau':'27135'}
LIVE={'Wilkin','Fremont','Hubbard'}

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
            p['reviewBy']='2026-12-31'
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

def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    old=previous or {}
    if old.get('checked')==day:return old
    idx=_index()
    parsers={'Wilkin':_wilkin,'Fremont':_fremont,'Hubbard':_hubbard}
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
                if county in LIVE:
                    fresh=_rows(county,parsers[county](raw),day,idx)
                    if not fresh or len(fresh)<.8*len(prior):raise ValueError('changed format or expired')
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
                warnings.append(county+' ('+type(err).__name__+')')
                if county in old.get('digests',{}):digests[county]=old['digests'][county]
            out.update(group)
    result=dict(_package(out,day,warnings,digests),sources=list(URL.values()))
    if not result['rows']:result['expired']=True
    return result
