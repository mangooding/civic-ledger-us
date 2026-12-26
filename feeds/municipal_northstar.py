"""MN office terms from Goodhue County's public map and county rosters.

The ArcGIS layer is the data source linked by the county township pages.
Query names, years and township only. For year-only terms we stop before
the expiration year. Reviewed PDF editions never renew by inference.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import re

from .municipal_mayor import Directory, _key, _package, _read
from .http_client import issue
from .municipal_gopher import TITLES

INDEX='https://goodhuecountymn.gov/about/townships/'
URL=('https://services5.arcgis.com/zCDVc272xQCnwjzc/arcgis/rest/services/'
     'Township_Election_Management/FeatureServer/0/query?where=1%3D1&outFields=TOWNSHIP,'
     'chairperson_name,chairperson_term_expires,supervisor_1_name,supervisor_1_term_expires,'
     'supervisor_2_name,supervisor_2_term_expires,treasurer_name,treasurer_term_expires,'
     'Clerk_Name,clerk_term_expires&returnGeometry=false&f=json')
PDF={'Cass':'https://www.casscountymn.gov/DocumentCenter/View/567/All-Cass-County-Officials-PDF',
     'Polk':'https://www.polkcountymn.gov/DocumentCenter/View/3546/Township-Officers-2025',
     'Fillmore':'https://cms9files.revize.com/fillmoremn/TOWNSHIP%20OFFICERS%202025.pdf'}
FIELDS={'chairperson':'chair','supervisor_1':'board','supervisor_2':'board',
        'treasurer':'treasurer','clerk':'clerk'}

def goodhue(d,raw):
    data=json.loads(raw)
    if data.get('exceededTransferLimit') or len(data['features'])<21:
        raise ValueError('incomplete township map')
    seen=set()
    for feature in data['features']:
        row={k.lower():v for k,v in feature['attributes'].items()}
        town=row['township']
        if town=='Red Wing':continue
        code=d.match('MN',town,'township','Goodhue')
        if not code or code in seen:raise ValueError('unresolved township')
        seen.add(code)
        offices=defaultdict(list)
        for field,role in FIELDS.items():
            term=str(row[field+'_term_expires'] or '')
            name=(row[field+'_name'] or '').strip()
            if not re.fullmatch(r'20\d\d',term) or not int(d.day[:4])<int(term)<=int(d.day[:4])+6:continue
            if not re.fullmatch(r"[a-zA-Z .’'-]{4,64}",name):continue
            offices[_key(name)].append((role,name,int(term)))
        for group in offices.values():
            role,name,year=group[0]
            if len(group)>1:
                if {v[0]for v in group}!={'treasurer','clerk'} or len({v[2]for v in group})!=1:continue
                role='clerk_treasurer'
            url=INDEX+town.lower().replace(' ','_')+'/'
            p=d.add(code,name,role,TITLES[role],url)
            if p:
                p.update(endYear=year,reviewBy=f'{year-1}-12-31')
                if town in ('Holden','Cherry Grove'):p.update(corroborationOnly=True,currentOffice=True)
    return dict(d.rows)

def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    old=previous or {}
    if old.get('checked')==day and not old.get('warnings'):return old
    d=Directory(day)
    cache=defaultdict(lambda:defaultdict(list))
    for c,ps in old.get('rows',{}).items():
        for p in ps:
            if p['reviewBy']<day:continue
            u=p['url'].split('#')[0]
            cache[URL if u.startswith(INDEX) else u][c].append(p)
    rows={};warnings=[];digests={}
    sites={'Goodhue':URL,**PDF}
    with ThreadPoolExecutor(3) as pool:
        jobs={k:pool.submit(reader,u)for k,u in sites.items()}
        for k,job in jobs.items():
            url=sites[k]
            prior=cache[url]
            try:
                raw=job.result()
                digest=sha256(raw).hexdigest()
                if k=='Goodhue':
                    group=goodhue(d,raw)
                    if sum(map(len,group.values()))<.85*sum(map(len,prior.values())):
                        raise ValueError('map changed')
                else:
                    if not prior:raise ValueError('review due')
                    # Edition monitor only. Keep the original review dates.
                    if old.get('digests',{}).get(k)!=digest:
                        from pypdf import PdfReader
                        pages=[_key(p.extract_text()) for p in PdfReader(BytesIO(raw)).pages]
                        for c,items in prior.items():
                            for p in items:
                                page=pages[int(p['url'].split('#page=')[-1])-1]
                                if _key(p['name']) not in page or str(p['endYear']) not in page:
                                    raise ValueError('edition changed')
                    group=prior
                digests[k]=digest
            except Exception as exc:
                warnings.append('MN '+k+' ('+issue(exc)+')')
                group=prior
            rows.update(group)
    result=dict(_package(rows,day,warnings,digests),sources=list(sites.values()))
    if not result['rows'] and old.get('rows'):result['expired']=True
    return result
