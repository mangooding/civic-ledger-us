"""State-published municipal directories. No phone, home address or email is exported."""
from __future__ import annotations
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import date, datetime
from hashlib import sha256
from html import unescape
from io import BytesIO, StringIO
import json, sys
from pathlib import Path
import re
import unicodedata

from .http_client import get

ROOT=Path(__file__).resolve().parents[1]
LIB=ROOT/'var/municipal_mayor_lib'
if LIB.is_dir() and str(LIB) not in sys.path:sys.path.append(str(LIB))
PA='https://apps.dced.pa.gov/munstats-public/ReportToPdf.aspx?report=LocalOfficial_Excel&type=excel'
PA_SOURCE='https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=LocalOfficial_Excel'
NYC='https://portal.311.nyc.gov/article/?kanumber=KA-01226'
CHI='https://www.chicago.gov/city/en/depts/mayor.html'
NJ='https://data.nj.gov/resource/gkt3-i954.json?%24limit=1000'
NJ_SOURCE='https://data.nj.gov/Government-Finance/NJ-Mayors-Directory/gkt3-i954'
TN='https://www.mtas.tennessee.edu/mtas_api/v1/csv/official'
TN_SOURCE='https://www.mtas.tennessee.edu/directories/municipal-staff-and-officials'
CT='https://portal.ct.gov/-/media/opm/igpp/municipal-directories/chief-executive-officer-listing.pdf'
LA='https://voterportal.sos.la.gov/ElectedOfficials/Parish/Offices?parishId='
LA_SOURCE='https://voterportal.sos.la.gov/ElectedOfficials?parishId='
SOURCES=[NJ_SOURCE,TN_SOURCE,CT,LA_SOURCE+'2',PA_SOURCE,NYC,CHI]

class DirectoryAccessError(Exception):
    """The host returned an access screen instead of a public directory."""


def _access_screen(body):
    head=body[:24000].lower()
    return ((b'/.well-known/sgcaptcha/' in head and b'http-equiv="refresh"' in head)
            or (b'/.within.website/x/cmd/anubis/' in head and b'<title>just a moment' in head)
            or (b'/cdn-cgi/challenge-platform/' in head and b'<title>just a moment' in head))


def _read(url,limit=6_000_000):
    response=get(url,timeout=(10,105 if url==PA else 35))
    response.raise_for_status()
    if response.status_code==202 or _access_screen(response.content):
        raise DirectoryAccessError()
    if not 400<len(response.content)<=limit:
        raise ValueError('invalid public directory size')
    return response.content

def _key(s):
    return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',s.lower()))

def _clean(s):
    return ' '.join(str(s or '').split()).strip(' \t,-')

def _plain(raw):
    return _clean(unescape(re.sub(r'<[^>]+>',' ',raw)))

def _name(s):
    s=_clean(s)
    if re.search(r'\b(?:to be appointed|consultants?|consulting|llc|not filled|TBA)\b',s,re.I):return ''
    if not s or len(s)>130 or re.search(r'[@<>\d]|(?:vacan[ct]|position open|unfilled|unknown|retired|tbd|seeking|no mayor|not elected|assistant|^office of|no longer|^not )',s,re.I):return ''
    if len(s.split())<2:return ''
    return s

class Directory:
    def __init__(self,day):
        self.day=day
        self.rows=defaultdict(list)
        self.index=defaultdict(set)
        self.counties=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
        self.geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
        for key,p in self.geo.items():
            if p.get('subordinate'):continue
            for label in [p['name'],p['stem']]+p.get('aliases',[]):
                self.index[p['state'],_key(label)].add(key)

    def match(self,state,label,kind=None,county=None):
        found=self.index.get((state,_key(label)),set())
        if county:
            found={key for key in found if any(_key(re.sub(' (County|Parish)$','',self.counties[c]['name']))==_key(county) for c in self.geo[key]['counties'])}
        if kind:found={k for k in found if self.geo[k]['kind']==kind}
        if len(found)==1:return next(iter(found))

    def add(self,key,name,role,title,url,*,end=None,start=None,district=None,asOf=None,checked=None):
        name=_name(name)
        if not key or not name:return
        if (end and end<self.day) or (start and start>self.day):return
        row=dict(name=name,role=role,title=title,url=url,checked=checked or self.day)
        if end:row['end']=end
        if start:row['since']=start
        if district:row['district']=district
        if asOf:row['asOf']=asOf
        if row not in self.rows[key]:self.rows[key].append(row)
        return row

    def nj(self,blob):
        records=json.loads(blob)
        if len(records)<550:raise ValueError('NJ mayors directory incomplete')
        for rec in records:
            label=rec['muni_name']
            key=self.match('NJ',label,county=rec['county'])
            if not key:
                stem,_,kind=label.rpartition(' ')
                key=self.match('NJ',stem,kind.lower(),rec['county'])
            start=rec.get('term_start','')[:10]
            end=rec.get('term_end','')[:10]
            if start:
                try:date.fromisoformat(start)
                except ValueError:start=''  # Occasional malformed start; preserve the stated end.
            if end:date.fromisoformat(end)
            raw=rec.get('mayor_name')
            name={'AnthonyFanucci':'Anthony Fanucci','ChristopherTamburro':'Christopher Tamburro','FrankMinor':'Frank Minor'}.get(raw,raw)
            self.add(key,name,'mayor','Mayor',NJ_SOURCE,end=end,start=start)

    def city(self,code,blob):
        if code=='NY':
            captures=re.search(r'([^.<>\n]{3,70}) is the Mayor of New York City\.',blob.decode('utf8'))
            url,key=NYC,'p3651000'
        else:
            captures=re.search(r'Office of the Mayor (.{3,65})$',_plain(re.search(r'<h1\b[^>]*>(.*?)</h1>',blob.decode('utf8'),re.S)[1]))
            url,key=CHI,'p1714000'
        if captures:self.add(key,captures[1],'mayor','Mayor',url)

    def pa(self,blob):
        import xlrd
        # Pennsylvania publishes BIFF spreadsheets, including other positions
        # and mailing details. Only public municipal offices are projected.
        roles={'Mayor / Executive':'executive','President / Chairperson':'chair',
               'Supervisor':'council','Commissioner':'council','Council Member':'council',
               'Manager / Chief Administrator':'manager'}
        wb=xlrd.open_workbook(file_contents=blob,logfile=StringIO(),on_demand=True)
        sheet=wb.sheet_by_index(0)
        if sheet.row_values(0)[:7]!=['COUNTY_NAME','MUNICIPALITY_ID','MUNICIPALITY_NAME','MUNICIPALITY CLASS','OFFICIAL_CODE','TITLE','NAME'] or sheet.cell_value(0,21)!='YTE':
            raise ValueError('Pennsylvania directory columns changed')
        keys={}
        for i in range(1,sheet.nrows):
            county,code,place,typ,_,title,name=sheet.row_values(i,0,7)
            if typ=='Counties' or title not in roles:continue
            if code not in keys:
                stem,_,unit=place.rpartition(' ')
                kind={'BORO':'borough','TWP':'township'}.get(unit,unit.lower())
                stem=re.sub(r'\bMT\.? ','MOUNT ',stem)
                keys[code]=self.match('PA',stem,kind,county) or self.match('PA',stem,None,county)
            key=keys[code]
            if not key:continue
            end=sheet.cell_value(i,21)
            if isinstance(end,float) and end and end<int(self.day[:4]):continue
            update=sheet.cell_value(i,23)
            asof=xlrd.xldate_as_datetime(update,wb.datemode).date().isoformat() if sheet.cell_type(i,23)==3 else None
            if asof and asof>self.day:continue
            if not end and (not asof or int(self.day[:4])-int(asof[:4])>1):continue
            interim=bool(re.search(r'\b(?:interim|acting)\b',name,re.I))
            name=re.sub(r'^(?:(?:interim|acting|mayor|vice[ -]?(?:president|chairman))\b[\s/\-,]*)+','',name,flags=re.I)
            name=re.sub(r'[\s,/(–-]+(?:interim|acting|mayor|(?:borough )?manager|(?:council )?(?:vice[ -]?)?(?:chair(?:person|man|woman)?|president)|member|commissioner|secretary/treas|supervisor)\b.*$','',name,flags=re.I)
            name=re.sub(r'[\s,/()-]+(?:(?:borough )?secretary|treasurer|roadmaster|elected|vice(?: pres\.)?|non working|cao pension plans)\b.*$','',name,flags=re.I)
            row=self.add(key,name,roles[title],title,PA_SOURCE,asOf=asof)
            if row and interim:row['interim']=True
            if row and isinstance(end,float) and 2000<end<2100:row['endYear']=int(end)
        wb.release_resources()

    def tn(self,blob):
        roles={'Mayor':'mayor','Vice Mayor':'deputy','Mayor Pro Tem':'deputy','Commissioner':'council',
               'Councilmember':'council','Alderman':'council','Alderwoman':'council','Metro Councilmember':'council',
               'City Manager':'manager','Town Manager':'manager','City Administrator':'manager','Town Administrator':'manager'}
        for r in csv.DictReader(StringIO(blob.decode('utf-8-sig'))):
            title=r['Title'].split(',')[0].strip()
            if title not in roles:continue
            city=_clean(r['Organization'])
            key=self.match('TN',{'Mt. Juliet':'Mount Juliet'}.get(city,city))
            name=r['Preferred Name'] or ' '.join(r[k] for k in ('First','Middle','Last','Generational'))
            self.add(key,name,roles[title],title,TN_SOURCE)
        # A city may list both current and outgoing mayors during a transition.
        for key,rows in self.rows.items():
            if self.geo[key]['state']=='TN' and sum(r['role']=='mayor' for r in rows)>1:
                self.rows[key]=[r for r in rows if r['role']!='mayor']

    def ct(self,blob):
        from pypdf import PdfReader
        document=PdfReader(BytesIO(blob))
        labels=sorted({v['stem'] for v in self.geo.values() if v['state']=='CT'},key=len,reverse=True)
        roles={'Mayor':'mayor','First Selectman':'supervisor','First Selectwoman':'supervisor','First Selectperson':'supervisor',
               'President':'chair','Warden':'supervisor','Chairman':'chair','Chairperson':'chair','Chairman Town Council':'chair',
               'Chairperson Town Council':'chair','Chairwoman Town Council':'chair','Chairman of the Board of Selectmen':'chair',
               'Town Manager':'manager','City Manager':'manager','Town Administrator':'manager','Chief Administrative Officer':'manager'}
        for i,page in enumerate(document.pages):
            text=page.extract_text()
            asof=re.search(r'OPM-IGPP\s*(\d+/\d+/\d{4})',text)
            asof=datetime.strptime(asof[1],'%m/%d/%Y').date().isoformat() if asof else None
            for line in text.splitlines():
                s=_clean(line.split('(')[0])
                title=next((t for t in roles if s.casefold().endswith(' '+t.casefold())),None)
                if s.startswith('City of Groton '):s=s.replace('City of Groton ','Groton City ',1)
                label=next((l for l in labels if s.casefold().startswith(l.casefold()+' ')),None)
                if not title or not label:continue
                name=_clean(s[len(label):-len(title)])
                kind=None
                for val in ['Borough','Town','City']:
                    if name.startswith(val+' '):
                        kind=val.lower()
                        name=name[len(val)+1:]
                        break
                key=self.match('CT',label,kind)
                if not key and kind is None:key=self.match('CT',label,'town')
                incumbent=re.sub(r' (?:Acting|Interim)$','',name,flags=re.I)
                row=self.add(key,incumbent,roles[title],title,CT+'#page='+str(i+1),asOf=asof)
                if row and name!=incumbent:row['interim']=True

    def la(self,i,offices):
        for heading,items in offices.items():
            office=heading.lstrip('> ')
            match=re.fullmatch(r'(.+?)\s+-\s+(?:(.*?),\s*)?(City|Village|Town) of (.+)',office,re.I)
            if not match:continue
            title,district,kind,stem=match.groups()
            role='mayor' if title in ('Mayor','Mayor-President') else 'council' if re.search('Alderm|Council|Trustee',title,re.I) else ''
            if not role:continue
            key=self.match('LA',stem,kind.lower()) or self.match('LA',stem)
            for name,expiry in items:
                if not re.fullmatch(r'\d{1,2}/\d{1,2}/\d{4}',expiry):continue
                end=datetime.strptime(expiry,'%m/%d/%Y').date().isoformat()
                self.add(key,name,role,title,LA_SOURCE+str(i),end=end,district=district)

def _parish(i):
    text=_read(LA+str(i)).decode('utf-8-sig')
    offices={}
    for block in text.split('class="office-title"')[1:]:
        title=_plain(block.split('</span>',1)[0]).lstrip('> ')
        if not re.search('Alderm|Council|Mayor|Trustee',title,re.I):continue
        names=[]
        for item in block.split('candidate-top-row">')[1:]:
            cols=item.split('</div>')[:2]
            if len(cols)==2:names.append((_plain(cols[0].split('</span>')[-1]),_plain(cols[1])))
        if names:offices[title]=names
    if 'candidate-top-row' not in text:raise ValueError('Louisiana directory missing')
    return offices

def _fresh(row,day):
    return (not row.get('end') or row['end']>=day) and (not row.get('endYear') or row['endYear']>=int(day[:4]))

def _package(rows,day,warnings=(),digests=None):
    output={}
    for k,items in sorted(rows.items()):
        unique={}
        for r in items:
            if _fresh(r,day):
                identity=(_key(r['name']),r['role'],r['title'],r.get('district',''))
                if identity not in unique or r['checked']>unique[identity]['checked']:
                    unique[identity]=r
        if unique:output[k]=sorted(unique.values(),key=lambda v:(v['role'],v['name']))
    return dict(rows=output,checked=day,sources=SOURCES,warnings=list(warnings),digests=digests or {})


def refresh(previous,day):
    """Refresh six independent statewide/city files and rotate LA parishes.

    Pennsylvania's generated .xls response has no ETag or Last-Modified header.
    Fetch it daily, and use a local digest to avoid parsing unchanged workbooks.
    LA publishes separate directories by parish, each checked at least weekly.
    """
    day=date.fromisoformat(str(day)).isoformat()
    prior=previous or {}
    parish_checks=dict(prior.get('parishChecks',{}))
    if (prior.get('checked')==day and prior.get('rows') and not prior.get('warnings')
            and prior.get('sources')==SOURCES and all(str(i) in parish_checks for i in range(2,66))):
        return prior
    directory=Directory(day)
    old=defaultdict(lambda:defaultdict(list))
    warnings=[]
    keys={'PA':PA,'NJ':NJ,'CT':CT,'TN':TN,'NY':NYC,'IL':CHI}
    digests=dict(prior.get('digests',{}))
    for k,items in prior.get('rows',{}).items():
        if k not in directory.geo:continue
        for r in items:
            code=directory.geo[k]['state']
            if code=='LA':
                code=int(r['url'].split('parishId=')[-1])
                parish_checks.setdefault(str(code),r['checked'])
            if _fresh(r,day):old[code][k].append(r)
    # A weekly rotation balances all 64 public Louisiana parish directories.
    ordinal=date.fromisoformat(day).toordinal()
    revisit=[]
    for i in range(2,66):
        # City records in the national seed don't establish coverage of any parish.
        # Check unseen parishes immediately, including ones with no matching offices.
        last=parish_checks.get(str(i))
        if not last or (last!=day and ((ordinal+i)%7==0 or ordinal-date.fromisoformat(last).toordinal()>=7)):
            revisit.append(i)
        else:
            for k,items in old[i].items():directory.rows[k].extend(items)
    successes=0
    with ThreadPoolExecutor(3) as pool:
        jobs={pool.submit(_read,url,45_000_000 if code=='PA' else 6_000_000):code for code,url in keys.items()}
        jobs.update({pool.submit(_parish,i):i for i in revisit})
        for task in as_completed(jobs):
            code=jobs[task]
            chunk=defaultdict(list)
            collected=directory.rows
            directory.rows=chunk
            try:
                raw=task.result()
                if isinstance(code,int):
                    directory.la(code,raw)
                elif code in ('NY','IL'):
                    directory.city(code,raw)
                elif code in ('CT','PA'):
                    checksum=sha256(raw).hexdigest()
                    if checksum==digests.get(code) and old[code] and prior.get('checked','')[:4]==day[:4]:
                        for k,items in old[code].items():chunk[k].extend(dict(r,checked=day) for r in items)
                    else:
                        getattr(directory,code.lower())(raw)
                else:
                    getattr(directory,code.lower())(raw)
                n=sum(map(len,chunk.values()))
                prior_n=sum(map(len,old[code].values()))
                if n<max({'NJ':50,'IL':1,'NY':1,'PA':8500,'CT':140,'TN':1350}.get(code,0),.75*prior_n):
                    raise ValueError(f'名录异常减少，{prior_n} → {n}')
                if code in ('PA','CT'):digests[code]=checksum
                if isinstance(code,int):parish_checks[str(code)]=day
                successes+=1
            except Exception as exc:
                warnings.append(f'{code} 读取失败，保留原记录并排除已到期条目 ({type(exc).__name__})')
                chunk=old[code]
            finally:
                directory.rows=collected
            for k,items in chunk.items():directory.rows[k].extend(items)
    if not successes or not directory.rows:raise ValueError('市镇名录全部未刷新')
    return dict(_package(directory.rows,day,sorted(warnings),digests),parishChecks=parish_checks)
