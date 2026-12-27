"""NY municipal public-office directory and county and city publications.

The state portal's SWIS numbers are not Census GEOIDs. Resolve each through
the official county, municipality name and municipal type. Discard contact
details at ingestion. Never treat a municipality's mailing city as its name.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import re
from threading import Event, local
import time

import requests

from feeds.directory_checks import already_read
from . import ny_boards,ny_local
from .municipal_mayor import Directory, _clean, _key, _name, _read

INFO='https://www.tax.ny.gov/pit/property/munidataportal.htm'
PORTAL='https://pad.tax.ny.gov/index'
API='https://pad.tax.ny.gov/api/nimu-pad-dashboards/STATESEARCHUC/fetchContacts'
ROCKLAND='https://www.rocklandcountyny.gov/home/showpublisheddocument/348/639039802889470000'
CITY='https://comptroller.nyc.gov/wp-content/uploads/documents/ACFR-2026.pdf'
BOROUGHS={
    's3600508510':'The Bronx','s3604710022':'Brooklyn','s3606144919':'Manhattan',
    's3608160323':'Queens','s3608570915':'Staten Island'}
LOCAL=local()


def _public(payload,stop):
    if stop.is_set():raise ValueError('contact service paused')
    if not hasattr(LOCAL,'client'):LOCAL.client=requests.Session()
    with LOCAL.client.post(API,json={'data':payload},timeout=(8,24)) as r:
        if r.status_code in (403,429):stop.set()
        r.raise_for_status()
        if len(r.content)>3_000_000:raise ValueError('response size')
        return r.json()['app']['data']


def crosswalk(d,models):
    result={}
    for unit in models['muniRefOl']:
        kind=unit['muniType'].lower()
        if kind not in ('town','village'):continue
        swis=unit['muniCd']
        name=unit['name']
        if not re.fullmatch(r'\d{6}',swis):raise ValueError('invalid SWIS')
        if name=='Bloomingburgh' and unit['countyName']=='Sullivan':name='Bloomingburg'
        code=d.match('NY',name,kind,unit['countyName'])
        if not code:continue
        if result.setdefault(swis,code)!=code:raise ValueError('ambiguous SWIS')
    if len(set(result.values()))<1400:raise ValueError('incomplete municipal index')
    return result


def _role(title,kind):
    title=title.casefold()
    if title in ('mayor','acting mayor') and kind=='village':return 'mayor'
    if title in ('supervisor','town supervisor','acting supervisor') and kind=='town':return 'supervisor'
    if 'attorney' in title and not re.search('assistant|deputy',title):return 'attorney'
    if 'assessor' in title and not re.search('deputy|assistant',title):return 'assessor'
    if 'clerk' in title or 'clk.' in title:
        if re.search('deputy|asst|assistant',title):return 'deputy_clerk'
        if 'trea' in title:return 'clerk_treasurer'
        return 'clerk'
    if title in ('treasurer','village treasurer','town treasurer'):return 'treasurer'
    if re.search('tax (?:collector|receiver)|(?:collector|receiver|rcvr.) of taxes',title) and 'deputy' not in title:return 'tax_collector'
    if title=='chief financial officer':return 'finance'
    if title in ('administrator','village administrator','town administrator'):return 'manager'


def normalize(records,swis,kind,day):
    items={}
    for p in records:
        if p['swisCd']!=swis:continue
        title=_clean(p['title'])
        role=_role(title,kind)
        if not role:continue
        given,middle,last,suffix=(_clean(p.get(k)) for k in ('firstName','midName','lastName','suffixName'))
        if not given or not last or _key(given)==_key(last):continue
        if len(middle)==1:middle+='.'
        if suffix.lower().replace('.','')=='esq':suffix=''
        if suffix and _key(last).endswith(_key(suffix)) and _key(last.split()[-1])==_key(suffix):suffix=''
        name=_name(_clean(' '.join([given,middle,last,suffix])))
        if not re.fullmatch(r"[A-Za-zÀ-ž .,'’\-]{4,84}",name):continue
        if re.search(r'\b(?:of|office|vacant|none|clerk|manager|attorney|attorneys|law firm|town|village|administrator|unknown|tbd|assessor|tax|mayor|legal|PC|LPP|LLP|Inc|LLC|Corp|PLLC|services|department|pending|and|partners|associates)\b',name,re.I):continue
        r=dict(name=name,title=title,role=role,url=PORTAL,swis=swis,checked=day,evidence='directory')
        if re.search(r'\bP\.C\.?$',name,re.I):continue
        name=re.sub(r',?\s+(?:DDS|RMC(?:, CMC)?|IAO|Esq\.?)$','',name,flags=re.I)
        if not _name(name):continue
        r['name']=name
        key=_key(name)
        priority=['supervisor','mayor','manager','clerk_treasurer','clerk','treasurer','tax_collector','assessor','finance','attorney','deputy_clerk']
        if key not in items or priority.index(role)<priority.index(items[key]['role']):items[key]=r
    return list(items.values())


def _names(s):
    return {_key(p['name']) for p in s}


def _boards(url,raw,day):
    from pypdf import PdfReader
    if url==CITY:
        text=PdfReader(BytesIO(raw)).pages[33].extract_text()
        if 'Principal Officials' not in text:raise ValueError('NYC report layout')
        out={}
        for code,label in BOROUGHS.items():
            hit=re.search(r'(?m)^[ \t]*'+label+r'[ \t]+([A-Za-z .,\-’]+)$',text)
            if not hit or not _name(hit[1]):raise ValueError('missing NYC borough')
            out[code]=[dict(name=_name(hit[1]),role='executive',title='Borough President',asOf='2026-06-30',
                            checked=day,url=CITY+'#page=34')]
        return out
    for county,link in ny_boards.SOURCES.items():
        if url==link:
            pages=[p.extract_text() for p in PdfReader(BytesIO(raw)).pages]
            return ny_boards.parse(county,pages,day)
    if url in ny_local.SOURCES.values():
        code=next(c for c,u in ny_local.SOURCES.items() if u==url)
        return {code:ny_local.parse(code,raw,day)}
    from . import ny_villages
    code=next(c for c,u in ny_villages.SOURCES.items() if u==url)
    people=ny_villages.parse(code,raw,day)
    if not people:raise ValueError('missing village directory')
    return {code:people}


def combine(d,by_swis,by_document,mapping,day,warnings,digests):
    units=defaultdict(list)
    for swis,group in sorted(by_swis.items()):
        if swis in mapping:units[mapping[swis]].extend(group)
    for url,group in by_document.items():
        for code,items in group.items():
            if code not in d.geo or d.geo[code]['state']!='NY':raise ValueError('NY geography')
            units[code].extend(p for p in items if p.get('end',day)>=day)
    rows={}
    for code,ps in sorted(units.items()):
        # A directly published town/county directory takes precedence over
        # state contact listings. Withhold ambiguous single-seat roles.
        if code in ny_local.SOURCES:
            # The municipality publishes different officials. Keep only
            # its own roster while the state index catches up.
            ps=[p for p in ps if not p.get('swis')]
        by_role=defaultdict(list)
        for p in ps:by_role[p['role']].append(p)
        keep={}
        for role,people in by_role.items():
            primary=[p for p in people if p['url']!=PORTAL]
            selected=primary or people
            if role in ('mayor','executive','supervisor','manager','clerk','clerk_treasurer','treasurer') and len(_names(selected))>1:
                continue
            for p in selected:
                key=_key(p['name'])
                if key not in keep or (p['url']!=PORTAL and keep[key]['url']==PORTAL):
                    keep[key]=p
        if keep:rows[code]=list(keep.values())
    return dict(checked=day,rows=rows,sources=[INFO,PORTAL,*by_document],warnings=warnings,
                checksums=digests,codes=mapping,empty=sorted(k for k,v in by_swis.items() if not v))


from feeds.http_client import issue

def refresh(previous,day):
    from . import ny_villages
    docs=[CITY,ROCKLAND,*ny_boards.SOURCES.values(),*ny_villages.SOURCES.values(),*ny_local.SOURCES.values()]
    if previous.get('checked')==day and not previous.get('warnings') and set(docs)<=set(previous['sources']):return previous
    d=Directory(day)
    prior=defaultdict(list)
    old_docs=defaultdict(lambda:defaultdict(list))
    for code,group in previous['rows'].items():
        for p in group:
            if p.get('swis'):prior[p['swis']].append(p)
            else:
                u=p['url'].split('#')[0]
                if u==ny_villages.NASSAU_MAYOR:u=ny_villages.SOURCES[code]
                old_docs[u][code].append(p)
    warnings=[]
    documentation={}
    hashes={}
    for url in docs:
        digest=previous.get('checksums',{}).get(url)
        if digest and already_read(previous, day, url, url+' ', old_docs[url]):
            hashes[url]=digest
            documentation[url]=old_docs[url]
            continue
        try:
            raw=_read(url,limit=24_000_000)
            digest=sha256(raw).hexdigest()
            if digest==previous.get('checksums',{}).get(url) and old_docs[url]:
                records={c:[dict(p,checked=day) for p in ps] for c,ps in old_docs[url].items()}
            elif url==ROCKLAND:
                # Check the reviewed edition and every cited page. A later
                # edition must be reconciled before its seats can replace it.
                from pypdf import PdfReader
                pdf=PdfReader(BytesIO(raw))
                pages={i:_key(p.extract_text()) for i,p in enumerate(pdf.pages,1)}
                if 'january12026' not in ''.join(pages.values()):
                    raise ValueError('Rockland edition')
                for people in old_docs[url].values():
                    for person in people:
                        page=int(person['url'].split('#page=')[1])
                        if _key(person['name']) not in pages[page]:raise ValueError('Rockland entry')
                records={c:[dict(p,checked=day) for p in ps] for c,ps in old_docs[url].items()}
            else:records=_boards(url,raw,day)
            if not records or sum(map(len,records.values()))<.85*sum(map(len,old_docs[url].values())):
                raise ValueError('incomplete NY government directory')
            hashes[url]=digest
            documentation[url]=records
        except Exception as exc:
            documentation[url]=old_docs[url]
            warnings.append(url+' 读取失败，保留原记录 ('+issue(exc)+')')
    mapping=previous['codes']
    stop=Event()
    try:
        models=_public(dict(muniCd='999999',srchLevel='STATE',officialType='00',firstLoad=True),stop)['models']
        fresh=crosswalk(d,models)
        if not all(fresh.get(s)==k for s,k in mapping.items()):raise ValueError('SWIS changed')
        mapping=fresh
    except Exception:
        warnings.append('NY 地方代码表读取失败，保留原记录')
        stop.set()
    deadline=time.monotonic()+1300
    def collect(swis):
        # Avoid re-querying confirmed units while an unrelated county or
        # village source is being retried on the same day.
        if prior.get(swis) and all(p.get('checked')==day for p in prior[swis]):
            return prior[swis]
        if time.monotonic()>deadline:stop.set()
        if stop.is_set():return None
        try:
            time.sleep(.5)
            result=_public(dict(muniCd=swis,srchLevel='MUNI',officialType='00',name=''),stop)
            records=result['stateContactInfo']['data']
            if not isinstance(records,list) or len(records)>=90:raise ValueError('NY contacts')
            rows=normalize(records,swis,d.geo[mapping[swis]]['kind'],day)
            if len(rows)<.5*len(prior[swis]):return None
            return rows
        except (requests.RequestException,ValueError,TypeError,KeyError,AttributeError):
            return None
    output={}
    failed=0
    with ThreadPoolExecutor(4) as pool:
        for swis,items in zip(mapping,pool.map(collect,mapping)):
            if items is None:
                failed+=1
                items=prior[swis]
            output[swis]=items
            if failed>30 and failed*3>len(output):stop.set()
    if failed:warnings.append('NY '+str(failed)+' 个地区读取失败，保留原记录')
    if not hashes and failed==len(mapping):raise ValueError('NY directory checks unavailable')
    return combine(d,output,documentation,mapping,day,warnings,hashes)
