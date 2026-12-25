"""New York town and village officeholders. Never use the residence column."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import re
from urllib.parse import urljoin, urlsplit

from .municipal_mayor import Directory, _package, _plain, _read

CLERK='https://www.alleganyco.gov/government/clerk-of-the-board/'
BOOK='https://www.alleganyco.gov/wp-content/uploads/2026-County-Directory.pdf'
LIST='https://www.jeffersoncountyny.gov/elected-officials'
OFFICES={
    'SUPERVISOR':('supervisor','Town Supervisor'),
    'TOWN CLERK/TAX COLLECTOR':('clerk','Town Clerk / Tax Collector'),
    'TOWN CLERK':('clerk','Town Clerk'),
    'TAX COLLECTOR':('tax_collector','Tax Collector'),
    'COUNCILMEN':('council','Town Council Member'),
    'TOWN JUSTICE':('judge','Town Justice'),
    'TOWN ATTORNEY':('attorney','Town Attorney'),
    'SUPERINTENDENT OF HIGHWAYS':('highways','Highway Superintendent'),
    'VILLAGE TRUSTEE':('board','Village Trustee'),
    'VILLAGE MAYOR':('mayor','Village Mayor'),
    'MAYOR':('mayor','Mayor'),
    'JUDGE':('judge','City Judge'),
}
OFFICES.update({'COUNCILPERSON':OFFICES['COUNCILMEN'],'HIGHWAY SUPERINTENDENT':OFFICES['SUPERINTENDENT OF HIGHWAYS']})

def allegany(d,raw,url):
    from pypdf import PdfReader
    pages=PdfReader(BytesIO(raw)).pages
    year=d.day[:4]
    if not re.search(r'Directory of County, Town, and\s+Village Contacts\s+'+year+r'\b',pages[0].extract_text()):
        raise ValueError('wrong directory year')
    seen=set()
    for n,page in enumerate(pages,1):
        if not re.search(r'(?m)^\s*TOWN OF ',page.extract_text()):continue
        lines=[re.split(r'\s{2,}',s.strip())[0] for s in page.extract_text(extraction_mode='layout').splitlines() if s.strip()]
        if 'COUNCILMEN' not in lines or not lines[0].startswith('TOWN OF '):continue
        code=d.match('NY',lines[0].removeprefix('TOWN OF '),'town','Allegany')
        if not code or code in seen:raise ValueError('town heading')
        seen.add(code)
        office=None
        for line in lines[1:]:
            if line.isupper():
                office=OFFICES.get(line.replace('/ ','/').replace('(S)',''))
                continue
            if not office:continue
            role,title=office
            if role not in ('judge','council'):office=None
            name=re.sub(r',?\s*Esq\.?$','',line).strip(' ,')
            if not re.fullmatch(r"[A-Z][A-Za-z.'’() -]{3,60}(?:, Jr\.)?",name):continue
            if re.search(r'\b(?:Office|Law|Firm|Address|Box|Road|Street|Court|Phone|Town|Justice|Fax|Hours)\b',name):continue
            p=d.add(code,name,role,title,url+'#page='+str(n))
            if p:p['reviewBy']=year+'-12-31'
        roles=[p['role'] for p in d.rows[code]]
        if roles.count('supervisor')!=1 or roles.count('clerk')!=1 or not 2<=roles.count('council')<=4:
            raise ValueError('check directory layout '+code)
    if len(seen)!=29:raise ValueError('incomplete book')

def jefferson(d,raw,url):
    doc=raw.decode('utf8')
    table=[[_plain(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',row,re.S|re.I)]
           for row in re.findall(r'<tr[^>]*>(.*?)</tr>',doc,re.I|re.S)]
    if not table or table[0][5:7]!=['Term Begins','Term Expires'] or table[0][8]!='Office Description':
        raise ValueError('term columns')
    if len(table)<100:raise ValueError('incomplete table')
    for row in table[1:]:
        if len(row)!=10:raise ValueError('column change')
        office=re.split(r'\s*-\s*',row[8],maxsplit=1)
        if len(office)!=2 or office[0].startswith('JEFFERSON COUNTY'):continue
        label,position=office
        position=re.sub(r'\s*\(\d YR VACANCY\)$','',re.sub(r'/+\s*','/',position))
        if position not in OFFICES:raise ValueError('unexpected office')
        role,title=OFFICES[position]
        kind='village' if position.startswith('VILLAGE ') else 'city' if label.startswith('CITY OF ') else 'town'
        if kind=='city' and role=='council':title='City Council Member'
        code=d.match('NY',label.removeprefix('CITY OF '),kind,'Jefferson')
        if not code:raise ValueError('unknown place '+label)
        start,end=[datetime.strptime(s,'%m/%d/%Y').date().isoformat() for s in row[5:7]]
        if end<start:raise ValueError('term dates')
        d.add(code,' '.join(x for x in row[:4] if x),role,title,url,start=start,end=end)

def directory_url(day,reader):
    if day[:4]=='2026':return BOOK
    html=reader(CLERK).decode('utf8')
    for link in re.findall(r'''href=["']([^"']+\.pdf)["']''',html,re.I):
        u=urlsplit(urljoin(CLERK,link))
        if u.scheme=='https' and u.netloc=='www.alleganyco.gov' and day[:4] in u.path and 'directory' in u.path.lower():
            return u.geturl()
    raise ValueError('new edition not yet listed')

def refresh(previous,day,reader=_read):
    old=previous or {}
    if old.get('checked')==day and not old.get('warnings'):return old
    d=Directory(day)
    warnings=[];digests={};sources=[];result={}
    def get(key):
        url=directory_url(day,reader) if key=='Allegany' else LIST
        return url,reader(url)
    with ThreadPoolExecutor(2) as pool:
        jobs={key:pool.submit(get,key) for key in ('Allegany','Jefferson')}
        for key,job in jobs.items():
            county='36003' if key=='Allegany' else '36045'
            prior={c:[p for p in ps if p.get('end',day)>=day and p.get('reviewBy',day)>=day]
                   for c,ps in old.get('rows',{}).items() if county in d.geo[c]['counties']}
            d.rows.clear()
            try:
                url,raw=job.result()
                digest=sha256(raw).hexdigest()
                if digest==old.get('digests',{}).get(key) and url in old.get('sources',[]) and key=='Allegany' and any(prior.values()):
                    rows={c:[dict(p,checked=day) for p in ps] for c,ps in prior.items()}
                else:
                    (allegany if key=='Allegany' else jefferson)(d,raw,url)
                    rows=dict(d.rows)
                if sum(map(len,rows.values()))<.9*sum(map(len,prior.values())):raise ValueError('truncated')
                digests[key]=digest
                sources.append(url)
            except Exception as exc:
                from .http_client import issue
                warnings.append(key+' 名录读取异常，保留未过期记录 ('+issue(exc)+')')
                rows=prior
                sources.extend(sorted({p['url'].split('#')[0] for ps in prior.values() for p in ps}))
            result.update(rows)
    if not digests:raise ValueError('no current county source')
    return dict(_package(result,day,warnings,digests),sources=sources)
