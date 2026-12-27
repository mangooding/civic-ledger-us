"""Illinois township officers and trustees from current office pages.

Reviewed records expire independently. The daily monitor cannot turn a filing,
a name elsewhere on the page, or an election into a confirmed officeholder.
Only the public roster components and exact four-seat templates are parsed.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urljoin

from feeds.directory_checks import already_read
from .municipal_mayor import Directory, _key, _name, _package, _plain, _read
from .municipal_sangamon import TITLES, REVIEWED as COUNTY_EDITIONS

OLIO = COUNTY_EDITIONS['17203']+'#page=37'
REVIEWED = (
    OLIO,
    'https://www.mchenrycountyil.gov/county-government/county-yearbook/township-offices',
    'https://greenwoodtownshipil.gov/supervisor/trustees/',
    'https://www.mchenrytownship.com/supervisor/',
    'https://greenwoodtownshipil.gov/supervisor/',
    'https://senecatownship.com/contact-us/',
    'https://www.richmondtownship.org/',
    'https://www.coraltownship.com/officials/',
    'https://dunhamtownship.com/township-officials/',
    'https://www.algonquintownship.com/contact/',
    'https://burtontwp.com/elected-officials-2/',
    'https://dorrtownship.com/supervisor/',
    'https://www.nundasupervisor.com/elected-officials/',
    'https://graftontownship.us/dnn/Contact.aspx',
    'https://rileytwp.com/board-of-trustees/',
    'https://www.mchenrytownship.com/clerk-board/',
    'https://www.richmondtownship.org/trustees',
    'https://www.algonquintownship.com/board-of-trustees/',
    'https://dorrtownship.com/clerk/',
    'https://hartlandtownshipil.org/officials/',
    'https://www.hebrontownship.org/officials',
    'https://graftontownship.us/dnn/Supervisor/BoardofTrustees.aspx',
)
WIDGETS = {
    'https://www.marengotownship.org/electedofficials': 'Marengo',
    'https://www.chemungtownshipil.gov/electedofficials': 'Chemung',
}
PAIRED = {
    'https://hartlandtownshipil.org/officials/',
    'https://www.hebrontownship.org/officials',
    'https://burtontwp.com/elected-officials-2/',
    'https://dorrtownship.com/supervisor/',
    'https://greenwoodtownshipil.gov/supervisor/trustees/',
}
POSITIONS = {
    'supervisor':'supervisor', 'township supervisor':'supervisor',
    'assessor':'assessor', 'township assessor':'assessor',
    'clerk/foia officer':'clerk', 'township clerk':'clerk',
    'senior trustee':'board', 'trustee':'board',
    # The highway commissioner already has a dedicated county source.
    'highway department':'', 'highway commissioner':'',
}
SOURCES = list(REVIEWED)+list(WIDGETS)

def _text(raw):
    return re.sub(r'(?is)<(style|script|noscript)\b.*?</\1>', ' ', raw.decode('utf8','replace'))

def _widgets(url,raw,reader):
    """Read embedded public people cards as JSON, never execute remote code."""
    text=raw.decode('utf8')
    modules=re.findall(r"import\('(/api/public/mwjsPeople\?[^'\s]+)'",text)
    if len(modules)!=(2 if WIDGETS[url]=='Chemung' else 1):
        raise ValueError('unexpected people blocks')
    records=[]
    for idx,path in enumerate(modules):
        if idx and 'Township Board of Trustees' not in _plain(text.split(modules[0],1)[1].split(path,1)[0]):
            raise ValueError('board heading changed')
        source=reader(urljoin(url,path)).decode('utf8')
        people=json.JSONDecoder().raw_decode(source.split('"people":',1)[1].lstrip())[0]
        for person in people:
            categories={c['ItemText'].lower().strip() for c in person['cats']}
            if idx and categories in (set(),{''}):
                role='board'
            else:
                if len(categories)!=1:raise ValueError('ambiguous role')
                role=POSITIONS[categories.pop()]
            if role:records.append((person['personName'],role))
    if Counter(r for _,r in records)!=Counter(board=4,supervisor=1,assessor=1,clerk=1):
        raise ValueError('unexpected office count')
    return records

def _paired(text):
    parts=[_plain(s) for s in re.split(r'<[^>]*>',text) if _plain(s)]
    items=[]
    for i,t in enumerate(parts):
        if i and t.casefold()=='trustee':
            value=parts[i-1]
            if not re.fullmatch(r"[A-Za-z.'-]+(?: [A-Za-z.'-]+){1,3}",value):
                raise ValueError('unexpected trustee card')
            items.append((value.title() if value.islower() else value,'board'))
    if len(items)!=4:raise ValueError('unexpected board size')
    return items

def _confirmed(text,p):
    body=_key(re.sub(r'\S+@\S+', ' ', _plain(text)))
    role='trustee' if p['role']=='board' else p['role']
    return any(role in body[max(0,m.start()-115):m.end()+64]
               for m in re.finditer(re.escape(_key(p['name'])),body))

def _olio(raw):
    # The township heading and named supervisor cross a page break.
    from pypdf import PdfReader
    pdf=PdfReader(BytesIO(raw))
    body=_key(' '.join(pdf.pages[i].extract_text() for i in (36,37)))
    section=body.split('oliotownship',1)[1].split('clerk',1)[0]
    if 'supervisorronaldlhartter' not in section:raise ValueError('yearbook changed')

from feeds.http_client import issue

def refresh(previous,day,reader=_read):
    if not previous:
        previous=json.loads((Path(__file__).resolve().parents[1]/'data'/'municipal_trustees.json').read_bytes())
    if previous.get('checked')==day and previous.get('sources')==SOURCES and not previous.get('warnings'):
        return previous
    index=Directory(day)
    prior=defaultdict(list)
    for code,people in previous.get('rows',{}).items():
        for p in people:
            prior[p['url']].append((code,p))
    deadline=(date.fromisoformat(day)+timedelta(days=90)).isoformat()
    def load(url):
        cached=[(c,p) for c,p in prior[url] if p['reviewBy']>=day]
        digest=previous.get('digests',{}).get(url)
        if digest and already_read(previous, day, url, 'IL '+url+' (', cached):
            return cached,digest,None
        county='Woodford' if url==OLIO else 'McHenry'
        try:
            if url==OLIO and not cached:raise ValueError('expired county edition')
            raw=reader(url.split('#')[0])
            if url==OLIO:
                _olio(raw)
                cards=[]
                keep=cached
            elif url in WIDGETS:
                code=index.match('IL',WIDGETS[url],'township','McHenry')
                cards=_widgets(url,raw,reader)
                keep=[]
            else:
                text=_text(raw)
                if not prior[url]:raise ValueError('unreviewed page')
                code=prior[url][0][0]
                cards=_paired(text) if url in PAIRED else []
                keep=[(c,p) for c,p in cached if not cards or p['role']!='board']
                if any(not _confirmed(text,p) for c,p in keep):
                    raise ValueError('officeholder or layout changed')
            rows=list(keep)
            for name,role in cards:
                name=_name(name)
                if not code or not name:raise ValueError('invalid card')
                rows.append((code,dict(name=name,role=role,title=TITLES[role],url=url,
                                       checked=day,reviewBy=deadline)))
            if not rows or len({(c,_key(p['name'])) for c,p in rows})!=len(rows):
                raise ValueError('missing or repeated name')
            warning='review due' if len(rows)<len(prior[url]) else None
            digest=sha256(json.dumps(sorted((c,p['name'],p['role']) for c,p in rows)).encode()).hexdigest()
            return rows,digest,warning
        except Exception as e:
            return cached,None,county+' '+issue(e)
    rows=defaultdict(list)
    warnings=[]
    digests={}
    with ThreadPoolExecutor(3) as pool:
        for url,(items,digest,warning) in zip(SOURCES,pool.map(load,SOURCES)):
            for code,person in items:rows[code].append(person)
            if digest:digests[url]=digest
            if warning:warnings.append(f'IL {url} ({warning})')
    result=dict(_package(rows,day,warnings,digests),sources=SOURCES)
    if not result['rows']:result['expired']=True
    return result
