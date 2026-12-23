"""Township and city lists with separate county, government type and term checks."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from hashlib import sha256
from io import BytesIO
import re
from time import sleep

from .municipal_mayor import Directory, _read, _name, _key, _plain, _package, _fresh
from .municipal_prairie import _index, _rows, _town

WOODBURY='https://elections.woodburycountyiowa.gov/elected_officials/township/'
BELTRAMI='https://www.beltramicountymn.gov/media/e4vfs1jr/town-officers.pdf'
MONONA='https://www.mononacountyiowa.gov/townships/'
TOWNS='ashton belvidere center cooper fairview franklin grant jordan kennebec lake lincoln maple sherman sioux soldier spring_valley st_clair west_fork willow'.split()
SITES=[BELTRAMI,WOODBURY]+[MONONA+t+'/' for t in TOWNS]
OFFICES={'Supervisor':'board','Clerk':'clerk','Treasurer':'treasurer','Council Member':'council',
         'Mayor':'mayor','City Manager':'manager','City Administrator':'manager','Finance Director':'finance'}


def _person(s):
    name=_name(s)
    if not re.fullmatch(r"[a-zA-ZÀ-ž.'’ \-]{4,62}",name):return ''
    if re.search(r'\b(?:box|PO|vacant|township|TBD|office|clerk|treasurer|mayor|member|unfilled|appoint|unknown|trustee|supervisor|street|road|IA|MN)\b',name,re.I):return ''
    return name


def _beltrami(d,doc):
    from pypdf import PdfReader
    for pg,page in enumerate(PdfReader(BytesIO(doc)).pages,1):
        text=page.extract_text(extraction_mode='layout')
        stamp=re.search(r'Updated as of:\s*(\d{2}/\d{2}/20\d{2})',text)
        if not stamp:raise ValueError('edition missing')
        edition=datetime.strptime(stamp[1],'%m/%d/%Y').date()
        review=(edition+timedelta(days=120)).isoformat()
        if not edition.isoformat()<=d.day<=review:raise ValueError('edition out of range')
        code=None
        for line in text.splitlines():
            town=re.match(r"^([A-Z' .\-]+?)\s+TOWNSHIP\b",line.strip())
            city=re.match(r"^CITY OF ([A-Z' .\-]+?)(?:\s{2}|_|$)",line.strip())
            if town or city:
                code=d.match('MN',(town or city)[1].strip(),'township' if town else 'city','Beltrami')
                continue
            if not code or not line.strip():continue
            # Read only office, given name and surname from the fixed columns.
            fields=re.split(r' {2,}',line.strip(),maxsplit=3)
            if len(fields)!=4 or fields[0] not in OFFICES:continue
            title,first,last=fields[:3]
            role=OFFICES[title]
            if (role=='board' and d.geo[code]['kind']!='township') or (role in ('council','mayor') and d.geo[code]['kind']!='city'):
                raise ValueError('unexpected local government type')
            name=_person(first+' '+last)
            if not name:continue
            if title=='Supervisor':title='Township Supervisor'
            person=d.add(code,name,role,title,BELTRAMI+'#page='+str(pg),asOf=edition.isoformat())
            if person:person['reviewBy']=review
    if len(d.rows)<40:raise ValueError('incomplete county directory')
    for group in d.rows.values():
        counts=Counter(p['role'] for p in group)
        if counts['board']>5 or counts['council']>9 or max(counts['mayor'],counts['clerk'],counts['treasurer'])>1:
            raise ValueError('office totals')
        for p in group:
            if p['role']=='clerk' and any(q['role']=='treasurer' and _key(q['name'])==_key(p['name']) for q in group):
                group[:]=[q for q in group if q['role']!='treasurer']
                p.update(role='clerk_treasurer',title='Clerk / Treasurer')
                break


def _monona(d,url,text,index):
    head=re.search(r'<title>(.*?) Township - Monona County',text)
    if not head or _key(head[1])!=_key(url.split('/')[-2]):raise ValueError('wrong township')
    # Iowa township records are subordinate to counties. Check both keys.
    units=index.get(('19133',_town(head[1])),())
    if len(units)!=1:raise ValueError('invalid township code')
    code=next(iter(units))
    found=0
    for block in text.split('offContactName">')[1:]:
        name=re.search(r'<b>([^<]+)</b>\s*<br\s*/?>\s*(Clerk|Trustee)\s*<',block)
        exp=re.search(r'Expires:\s*(\d+/\d+/\d{2,4})\b',block)
        if not name or not exp:continue
        day=exp[1]
        end=datetime.strptime(day,'%m/%d/%y' if len(day.split('/')[-1])==2 else '%m/%d/%Y').date().isoformat()
        if not _person(name[1]):continue
        if end[:4]>str(int(d.day[:4])+6):raise ValueError('implausible term')
        found+=1
        d.add(code,name[1],'board' if name[2]=='Trustee' else 'clerk','Township '+name[2],url,end=end)
    if not 3<=found<=6:raise ValueError('missing or extra offices')


def refresh(previous,day,reader=_read):
    previous=previous or {}
    if previous.get('checked')==day and previous.get('sources')==SITES and not previous.get('warnings'):return previous
    active=defaultdict(lambda:defaultdict(list))
    for code,rows in previous.get('rows',{}).items():
        for p in rows:
            if _fresh(p,day) and p.get('reviewBy',day)>=day:
                active[p['url'].split('#')[0]][code].append(p)
    d=Directory(day)
    index=_index()
    rows={};digests={};warnings=[]
    for url in SITES:
        prior=active[url]
        try:
            if reader is _read and url.startswith(MONONA):sleep(.55)
            blob=reader(url)
            checksum=sha256(blob).hexdigest()
            if prior and previous.get('digests',{}).get(url)==checksum:
                result=prior if url in (BELTRAMI,WOODBURY) else {k:[dict(p,checked=day) for p in v]for k,v in prior.items()}
            elif url==WOODBURY:
                result=_rows('19193',('Woodbury',url),blob,index,day)
                # Undated names from an old election cycle cannot roll over
                # silently. Require an updated dated seat in that township.
                for code,group in result.items():
                    ends=[p['endYear'] for p in group if p.get('endYear')]
                    for p in group:
                        if not p.get('endYear'):
                            p['reviewBy']=str(min(ends,default=2026))+'-12-31'
                    result[code]=[p for p in group if p.get('reviewBy',day)>=day]
                result={k:v for k,v in result.items() if v}
            else:
                d.rows=defaultdict(list)
                if url==BELTRAMI:_beltrami(d,blob)
                else:_monona(d,url,blob.decode('utf8'),index)
                result=d.rows
            if len(result)<.85*len(prior) or sum(map(len,result.values()))<.8*sum(map(len,prior.values())):
                raise ValueError('county roster shrinkage')
            rows.update(result)
            digests[url]=checksum
        except Exception as exc:
            rows.update(prior)
            warnings.append(url+' '+type(exc).__name__)
    if not digests:raise ValueError('no live local government directories')
    return dict(_package(rows,day,warnings,digests),sources=SITES)
