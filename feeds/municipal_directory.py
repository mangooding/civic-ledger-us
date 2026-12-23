"""Public, static position directories (not an official government source).
Only public names, offices, and links are used. Ambiguous locations and
multiple incompatible occupants of a mayoral seat are excluded.
"""
import json, re, unicodedata, html, time
from pathlib import Path
from collections import defaultdict, Counter
from itertools import combinations
from concurrent.futures import ThreadPoolExecutor
from .http_client import get

ROOT=Path(__file__).resolve().parents[1]
BASE='https://www.municipaldirectory.org/'
POSTS='mayor councilmember alderman trustee commissioner city-council-member councilor council-president select-board city-councilmember supervisor mayor-pro-tem vice-mayor council-member alderwoman city-council alderperson vice-mayor-mayor-pro-tempore councilman councilwoman town-council city-commissioner council-vice-president first-selectman deputy-mayor selectperson alderman-at-large alderwoman-at-large selectman city-councilor'.split()
KINDS={'mayor':'mayor','first-selectman':'supervisor','council-president':'chair',
       'vice-mayor':'deputy','mayor-pro-tem':'deputy','vice-mayor-mayor-pro-tempore':'deputy','deputy-mayor':'deputy'}
ROW=re.compile(r'<td><a href=(/officials/[^"<> ]+/)>([^<]+)</a></td><td><a href=/cities/([^ >]+)/>([^<]+)</a></td><td><a href=/states/[^ >]+/>([A-Z]{2})</a>',re.I)
PREFIX=re.compile(r'^(?:the )?(City|Town|Township|Village|Borough|Municipality|Plantation) of (.+)$',re.I)
DROP=re.compile(r'\b(?:unknown|council|city|town|manager|mayor|alderman|clerk|closed|deceased|member|open|tbd|vacant|vacancy|choose|select|board|director|commissioner|trustee|interim|none|elected|administrator|councilmember|appointed|unfilled|office|acting|secretary|position|pending|acting|place|councilman|n/a|election|unavailable|pending|unincorporated|resigned|nominated|null|tempore)\b',re.I)
NON_PERSON=re.compile(
    r'^(?:ward (?:[ivx]+|one|two|three|four|five|six|seven|eight|nine|ten|designated)|war iv|'
    r'(?:east|west|south|north|first|second|third|fourth|fifth|sixth|seventh|eighth) ward|'
    r'first name|last name|seq no|club prior|new frame|new mexico|new fozia|third street|'
    r'proximity park|came into|green acres minor diversion|holiday celebration|date back|'
    r'citizen notification|current appointments|current rec|fall leaf vacuum|join battle creek|'
    r'language translate|mobile app|past windsor|.+ yes|'
    r'end date|street admin|lino lakes charter|watch live|ward designated)$|'
    r'\b(?:p\.?o\.? box|transfer station|advisory|request|service|terms?|visit|signs|'
    r'public|announces?|recognizes|liaison|image|portrait|facebook|project|recap|meeting[s]?|'
    r'former|expired|honorary|previous|voting|candidate|how (?:do|to|we|many)|minutes|'
    r'frequently|notices?|reports?|resident[s]?|high school|safety|maps|details|access|'
    r'schedule|forum|extra details|greeting|community|call to order|i want to|see more|'
    r'jump to|back to|share this|things to do|work order|do not show|resource|results|'
    r'support|disability unit|utility bill|database|policy|petition|veterans?|civic center|'
    r'coronavirus|multimedia|unless otherwise noted|typically|conflict|memorial arena)\b',re.I)

# The secondary directory sometimes copies a city's entire slate to a
# same-stem civil township. Keep only identifiable town board seats in the
# affected feeds. NJ townships and PA home-rule councils are distinct.
def compatible(code,g,p):
    if NON_PERSON.search(p['name']):return False
    if g['kind']=='township':
        if g['state']=='PA' and p['role']=='mayor':
            # Bensalem is the one mayoral slate corroborated by two matching
            # council members in the state's local-officials workbook.
            return code=='s4201705616'
        if g['state'] in {'MI','IN','KS','MN','ND','NE','MO','SD'}:
            return p['title'] in {'Supervisor','Trustee'}
    if g['state']=='WI' and g['kind']=='town':
        return p['title']=='Supervisor'
    return True

def clean_rows(rows,geo,*,exact=False):
    groups=defaultdict(set)
    cleaned={}
    for code,items in rows.items():
        valid=[p for p in items if (not NON_PERSON.search(p['name']) if exact else compatible(code,geo[code],p))]
        if valid:cleaned[code]=valid
        for p in valid:groups[key(p['name'])].add(code)
    # A shared name alone is insufficient evidence of a bad match. When
    # two or more positions are duplicated, withhold just the shared names
    # on both sides. Independent government feeds remain untouched.
    # Avoid quadratic pair growth if a source starts returning boilerplate.
    if any(len(ids)>50 for ids in groups.values()):
        raise ValueError('市镇汇总名录出现异常重复姓名')
    pairs=Counter(pair for ids in groups.values() for pair in combinations(sorted(ids),2))
    disputed=defaultdict(set)
    for person,ids in groups.items():
        for pair in combinations(sorted(ids),2):
            if pairs[pair]>=2:disputed[person].update(pair)
    return {code:valid for code,items in cleaned.items()
            if (valid:=[p for p in items if code not in disputed.get(key(p['name']),())])}

def key(s):
    s=re.sub(r'\bsaint\b','st',s.casefold())
    return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s))

def lookup_index(rows):
    idx=defaultdict(set)
    for code,c in rows.items():
        if c.get('subordinate'):continue
        for name in [c['stem'],c['name'],*c.get('aliases',[])]:
            idx[(c['state'],key(name))].add(code)
    return idx

def parse(files,day,geo,*,classify=None,idx=None):
    if idx is None:idx=lookup_index(geo)
    out=defaultdict(dict)
    for slug,body in files:
        if len(body)>15_000_000:raise ValueError('职位目录响应过大')
        page=body.decode('utf8')
        title=re.search('<h1[^>]*>([^<]+)</h1>',page)
        if not title:raise ValueError('目录标题未找到 '+slug)
        title=html.unescape(title[1]).strip()
        parsed=0
        for path,name,place,municipality,state in ROW.findall(page):
            parsed+=1
            name=' '.join(html.unescape(name).split()).strip(' .,-')
            if (not 3<=len(name)<=95 or not re.fullmatch(r"[\w À-ž,.'()’\-“”]+",name) or
                any(x.isdigit() for x in name) or len(key(name))<4 or len(name.split())<2 or DROP.search(name)):continue
            municipality=html.unescape(municipality).strip()
            prefix=PREFIX.match(municipality)
            stem=prefix[2] if prefix else municipality
            candidates=idx.get((state,key(stem)),set())
            if prefix:
                kind=prefix[1].lower()
                exact=[code for code in candidates if geo[code]['kind']==kind]
                if exact:candidates=exact
                elif kind not in ('municipality','town'):continue
            if len(candidates)!=1:continue
            code=next(iter(candidates))
            role=KINDS.get(slug,'council')
            if slug in ('trustee','commissioner','supervisor'):
                if slug=='supervisor' and geo[code]['kind'] not in ('township','town'):continue
                role='board'
            if slug in ('select-board','selectman','selectperson'):role='board'
            if slug=='council-vice-president':role='vicechair'
            if classify:
                role=classify(slug,name,municipality,geo[code])
                if not role:continue
            url=BASE.rstrip('/')+path
            if re.search(r'[\s\\"<>]',url):continue
            p={'name':name,'title':title,'role':role,'url':url,'checked':day}
            if classify and 'District ' in title:
                district=re.search(r'\bDistrict (\d{1,2})\b',title)
                if district:p['district']=district[1]
            old=out[code].get(key(name))
            if not old or role in ('deputy','chair','vicechair','supervisor') and old['role'] in ('board','council'):
                out[code][key(name)]=p
        if parsed<8:raise ValueError('职位目录结构异常 '+slug)
    rows={}
    for code,group in sorted(out.items()):
        mayors=sum(p['role']=='mayor' for p in group.values())
        items=[p for p in group.values() if p['role']!='mayor' or mayors==1]
        if items:rows[code]=items
    if classify:return rows
    rows=clean_rows(rows,geo)
    if len(rows)<7500 or sum(map(len,rows.values()))<33000:
        raise ValueError('市镇汇总名录出现大面积缺失')
    return dict(rows=rows,sources=[BASE+'about/',BASE+'positions/'],checked=day)

def refresh(previous,day):
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    if previous and previous.get('checked')==day:
        return dict(previous,rows=clean_rows(previous['rows'],geo))
    def fetch(slug):
        time.sleep(.6)
        r=get(BASE+'positions/'+slug+'/',timeout=(10,70))
        r.raise_for_status()
        return slug,r.content
    with ThreadPoolExecutor(2) as pool:
        return parse(pool.map(fetch,POSTS),day,geo)
