"""Illinois public township rosters. Never use assessor exams or vote totals.

Keep only a named office in a specific county and township. Different county
pages can supply different offices. A review deadline is not a term date.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import re

from .municipal_mayor import _clean, _key, _name, _plain, _read, _package
from .municipal_prairie import _index, _town

TITLES = {'assessor':'Township Assessor', 'supervisor':'Township Supervisor',
          'clerk':'Township Clerk', 'highways':'Township Highway Commissioner',
          'board':'Township Trustee'}
ADAMS = {'assessor':'Assessors', 'supervisor':'Supervisors', 'clerk':'Clerks',
         'board':'Trustees', 'highways':'Highway Commissioners'}
# These public county editions required manual review. Compare them daily
# without extending verification dates or substituting stale election names.
REVIEWED = {
    '17053':'https://fordcounty.illinois.gov/countywide-directory/multi-twp-township-officials/',
    '17149':'https://www.pikecountyil.org/wp-content/uploads/2025/06/Road-Commissioners-by-Township-2025-2029-updated-06.04.2025.pdf',
    '17203':'https://woodfordcountyil.gov/DocumentCenter/View/10989/Woodford-Co-Yearbook-2025-2026',
    '17197':'https://willcounty.gov/County-Offices/Economic-Development/Division-of-Transportation/Township-Highway-Commissioners',
    '17037':'https://dekalbcounty.org/departments/highway-department/township-highway-commissioners/',
    '17143':'https://www.peoriacounty.gov/440/Townships',
    '17077':'https://www.jacksoncounty-il.gov/238/Township-Highway-Commissioners',
}
SITES = [
    ('17165','assessor','https://salinecounty.illinois.gov/assessor/township-assessors/'),
    ('17001','supervisor','https://www.adamscountyil.gov/government/townships/supervisors'),
    ('17001','assessor','https://www.adamscountyil.gov/government/townships/assessors/'),
    ('17001','clerk','https://www.adamscountyil.gov/government/townships/clerks/'),
    ('17001','highways','https://www.adamscountyil.gov/government/townships/highway-commissioners/'),
    ('17001','board','https://www.adamscountyil.gov/government/townships/trustees/'),
    ('17159','highways','https://richlandcounty.illinois.gov/wp-content/uploads/2025/07/Road-District-Commissioner-List-2026.pdf'),
    ('17061','highways','https://greenecountyil.org/highway-department/'),
    ('17099','highways','https://lasallecountyhighway.org/township-map-and-commissioners/'),
    ('17019','highways','https://www.champaigncountyil.gov/highway/PDFS/Roadcommissioners.pdf'),
    ('17057','highways','https://fultoncountyil.gov/wp-content/uploads/2025/06/Fulton-County-Road-Commissioners-1.pdf'),
    ('17075','highways','https://iroquoiscountyil.gov/wp-content/uploads/2025/06/2025-Commissioners-Phone-No_.pdf'),
    ('17111','highways','https://dorrtownship.com/highway/highway-commissioner-links/'),
    ('17067','all','https://hancockcounty-il.gov/township-officials/'),
]

def _table(raw):
    for body in re.findall(r'<table\b.*?</table>',raw,re.S|re.I):
        yield [[_plain(s) for s in re.findall(r'<t[dh]\b.*?>(.*?)</t[dh]>',tr,re.S|re.I)]
               for tr in re.findall(r'<tr\b.*?</tr>',body,re.S|re.I)]


def _html(county,role,html):
    if county=='17001':
        if not re.search(r'<h1\b[^>]*>'+ADAMS[role]+'</h1>',html):raise ValueError('office title changed')
        for table in _table(html):
            if not table or table[0]!=['Township','Name','Address','Phone','Term Ends']:continue
            for row in table[1:]:
                if len(row)==5 and row[4]=='2029':
                    name=row[1].title()
                    name=re.sub(r'\bIi\b','II',name)
                    yield row[0],name,role
    if county in ('17165','17061'):
        header=['Township','Assessor'] if county=='17165' else ['Township','Commissioner','Phone','Map']
        for table in _table(html):
            if not table or table[0]!=header:continue
            for row in table[1:]:
                if len(row)!=len(header):continue
                for place in row[0].split('/'):
                    yield place,row[1],role
    if county in ('17099','17111'):
        expected='Township Commissioners' if county=='17099' else 'Highway Commissioners in McHenry County'
        if expected not in _plain(html):raise ValueError('commissioner header changed')
        for p in re.findall(r'<p\b[^>]*>(.*?)</p>',html,re.S|re.I):
            if '<strong' not in p:continue
            lines=[s for s in re.split(r'<br\b[^>]*>',p,flags=re.I) if _plain(s)]
            if len(lines)<2:continue
            label=_plain(lines[0]).split(' – Parcels')[0]
            yield label,_plain(lines[1]),role
    if county=='17067':
        parts=[_plain(v) for v in re.findall(r'et_pb_text_inner[^>]*>(.*?)</div>',html,re.S)]
        for i in range(1,len(parts)-7):
            if parts[i:i+8:2]!=['Clerk','Supervisor','Road Commissioner','Assessor']:continue
            for j,r in enumerate(['clerk','supervisor','highways','assessor']):
                name=re.split(r'\(\d{3}\)|\d{3}[- .]',parts[i+2*j+1])[0]
                yield parts[i-1],_clean(name),r


def _pdf(county,raw):
    from pypdf import PdfReader
    reader=PdfReader(BytesIO(raw))
    text=reader.pages[0].extract_text().replace('\xa0',' ')
    if county=='17075':
        if '2025 IROQUOIS COUNTY HIGHWAY COMMISSIONERS' not in text:
            raise ValueError('new Iroquois directory needs verification')
        lines=text.splitlines()
        for first,second in zip(lines,lines[1:]):
            places=re.split(r'\s{3,}',first.strip())
            names=re.split(r'\s{3,}',second.strip())
            if places[:2]==['Crescent','Milford'] and 'Iroquois County' in first:
                places=places[:2]
                first=' '.join(places)
            if len(places)==len(names)>=2 and not re.search(r'[^a-zA-Z .]',first+second):
                for place,name in zip(places,names):yield place,name,'highways'
        return
    header={'17019':'Champaign County Road Commissioners','17057':'FULTON COUNTY ROAD COMMISSIONERS',
            '17159':'Township Commissioner Address'}[county]
    if header not in text:raise ValueError('township list changed')
    for line in text.splitlines():
        # Stop before the postal column. Township and name sometimes touch.
        prefix=re.split(r'\d|\bP\.?\s*O\.? BOX\b',line,1,flags=re.I)[0].strip()
        if county=='17057':
            found=re.fullmatch(r'([A-Z ]+) (.+)',prefix)
        elif county=='17019':
            found=re.fullmatch(r'(East Bend|S\. Homer|St\. Joseph|Champaign|[A-Za-z]+)\s*([A-Z].+)',prefix)
        else:
            found=re.fullmatch(r'([A-Za-z]+) (.+)',prefix)
        if found:
            yield found[1],found[2],'highways'


def _parse(fips,role,raw,url,index,day):
    pdf=raw.startswith(b'%PDF')
    data=_pdf(fips,raw) if pdf else _html(fips,role,raw.decode('utf-8',errors='replace'))
    out=defaultdict(dict)
    aliases={('17001','ellingotn'):'ellington',('17067','saintmarys'):'saintmary',
             ('17019','shomer'):'southhomer'}
    for place,person,office in data:
        label=_town(place)
        ids=index.get((fips,aliases.get((fips,label),label)),())
        if len(ids)!=1:continue
        name=_name(person)
        if not name or not re.fullmatch(r"""[A-Za-zÀ-ž .,’'"\-]{4,58}""",name):continue
        if re.search(r'\b(?:vacant|open|vacancy|vacancies|none|position|address|trustee|clerk|township|commissioner|commissioners|commission|supervisor|assessor|district|office|highway|phone|box|road|county|zip|IL|route|street|avenue)\b',name,re.I):continue
        record=dict(name=name,title=TITLES[office],role=office,url=url+('#page=1' if pdf else ''),checked=day)
        if fips=='17001':
            record['endYear']=2029
            record['reviewBy']='2029-05-20'
        elif pdf:
            record['reviewBy']='2027-05-18'
        else:
            record['reviewBy']='2029-05-20'
        out[next(iter(ids))][_key(name),office]=record
    for code,group in out.items():
        counts=Counter(x['role'] for x in group.values())
        if any(n>(4 if k=='board' else 1) for k,n in counts.items()):
            raise ValueError('too many officers in '+code)
    return {c:list(v.values()) for c,v in out.items()}


from feeds.http_client import issue

def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    previous=previous or {}
    urls=[url for fips,role,url in SITES]+list(REVIEWED.values())
    if previous.get('checked')==day and previous.get('sources')==urls and not previous.get('warnings'):
        return previous
    index=_index()
    old=defaultdict(lambda:defaultdict(list))
    for code,rows in previous.get('rows',{}).items():
        for p in rows:
            if p.get('reviewBy','')>=day:old[p['url'].split('#')[0]][code].append(p)
    warnings=[]
    digests={}
    def load(site):
        fips,role,url=site
        cached=old.get(url,{})
        digest=previous.get('digests',{}).get(url)
        from .directory_checks import already_read
        if digest and already_read(previous,day,url,'IL '+fips+' ',cached):
            return cached,digest,None
        try:
            raw=reader(url)
            digest=sha256(raw).hexdigest()
            if cached and previous.get('digests',{}).get(url)==digest:
                return cached,digest,None
            rows=_parse(fips,role,raw,url,index,day)
            if len(rows)<max(5,.90*len(cached)) or sum(map(len,rows.values()))<.90*sum(map(len,cached.values())):
                raise ValueError('incomplete township directory')
            if any(p['reviewBy']<day for v in rows.values() for p in v):
                raise ValueError('source must be renewed')
            return rows,digest,None
        except Exception as e:
            return cached,None,f'IL {fips} {role} ({issue(e)})'
    def monitor(item):
        fips,url=item
        cached=old.get(url,{})
        digest=previous.get('digests',{}).get(url)
        from .directory_checks import already_read
        if digest and already_read(previous,day,url,'IL '+fips+' ',cached):
            return cached,digest,None
        if not cached:return cached,None,f'IL {fips} edition needs renewal'
        try:
            raw=reader(url)
            digest=sha256(raw).hexdigest()
            if digest!=previous.get('digests',{}).get(url):
                if fips in ('17203','17149'):
                    from pypdf import PdfReader
                    pages=PdfReader(BytesIO(raw)).pages
                    text=' '.join(pages[i].extract_text() for i in (range(32,40) if fips=='17203' else (0,)))
                else:
                    text=_plain(re.sub(r'(?is)<(style|script).*?</\1>',' ',raw.decode('utf8')))
                names=_key(text)
                if not all(_key(p['name']) in names for people in cached.values() for p in people):
                    raise ValueError('government directory changed')
            return cached,digest,None
        except Exception as e:
            return cached,None,f'IL {fips} reviewed edition ({issue(e)})'
    rows=defaultdict(list)
    with ThreadPoolExecutor(3) as pool:
        results=list(pool.map(load,SITES))+list(pool.map(monitor,REVIEWED.items()))
        for url,(group,digest,warning) in zip(urls,results):
            if digest:digests[url]=digest
            if warning:warnings.append(warning)
            for code,items in group.items():rows[code].extend(items)
    if not rows and not previous.get('rows'):raise ValueError('no township directory available')
    return dict(_package(rows,day,warnings,digests),sources=urls)
