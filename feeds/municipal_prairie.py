"""Township offices published by county election authorities and clerks.
Iowa township offices are subordinate to counties. Match on both county
GEOID and township name, and never infer the officers from the county board.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re

from .municipal_mayor import _clean, _fresh, _key, _name, _package, _plain, _read

ROOT=Path(__file__).resolve().parents[1]
SITES={
    '17121': ('Marion', 'https://marioncountyil.gov/township-officials/'),
    '17179': ('Tazewell', 'https://tazewell-il.gov/wp-content/uploads/2026/05/FULL-YEARBOOK.pdf'),
    '19001': ('Adair', 'https://adaircounty.iowa.gov/about/elected_officials/township/'),
    '19003': ('Adams', 'https://adamscounty.iowa.gov/about/elected_officials/township/'),
    '19005': ('Allamakee', 'https://allamakeecountyelections.iowa.gov/elected_officials/township/'),
    '19013': ('Black Hawk', 'https://blackhawkcountyelections.iowa.gov/elected_officials/township/'),
    '19015': ('Boone', 'https://boonecounty.iowa.gov/about/elected_officials/township/'),
    '19017': ('Bremer', 'https://bremercountyelections.iowa.gov/elected_officials/township/'),
    '19021': ('Buena Vista', 'https://bvcountyelections.iowa.gov/elected_officials/township/'),
    '19031': ('Cedar', 'https://elections.cedarcounty.iowa.gov/elected_officials/township/'),
    '19033': ('Cerro Gordo', 'https://cerrogordo.gov/about/elected_officials/township/'),
    '19037': ('Chickasaw', 'https://chickasawcountyelections.iowa.gov/elected_officials/township/'),
    '19043': ('Clayton', 'https://elections.claytoncountyia.gov/elected_officials/township/'),
    '19047': ('Crawford', 'https://www.crawfordcounty.iowa.gov/about/elected_officials/township/'),
    '19051': ('Davis', 'https://www.daviscountyiowa.gov/township-officials/'),
    '19057': ('Des Moines', 'https://dmcountyelections.iowa.gov/elected_officials/township/'),
    '19069': ('Franklin', 'https://elections.franklincountyia.gov/elected_officials/township/'),
    '19081': ('Hancock', 'https://elections.hancockcountyia.gov/elected_officials/township/'),
    '19095': ('Iowa', 'https://www.iowacounty.iowa.gov/about/elected_officials/township/'),
    '19097': ('Jackson', 'https://jacksoncounty.iowa.gov/about/elected_officials/township/'),
    '19099': ('Jasper', 'https://jaspercountyelections.iowa.gov/elected_officials/township/'),
    '19101': ('Jefferson', 'https://jeffersoncounty.iowa.gov/wp-content/uploads/filr/249729/Township_Officers.pdf'),
    '19105': ('Jones', 'https://www.jonescountyiowaelections.gov/elected_officials/township/'),
    '19107': ('Keokuk', 'https://www.keokukcounty.iowa.gov/about/elected_officials/township/'),
    '19115': ('Louisa', 'https://elections.louisacountyia.gov/elected_officials/township/'),
    '19117': ('Lucas', 'https://lucascountyelections.iowa.gov/elected_officials/township/'),
    '19119': ('Lyon', 'https://lyoncounty.iowa.gov/about/elected_officials/township/'),
    '19123': ('Mahaska', 'https://elections.mahaskacountyia.gov/elected_officials/township/'),
    '19125': ('Marion', 'https://www.marioncountyiowa.gov/about/elected_officials/township/'),
    '19127': ('Marshall', 'https://elections.marshallcountyia.gov/elected_officials/township/'),
    '19131': ('Mitchell', 'https://mitchellcountyelections.iowa.gov/elected_officials/township/'),
    '19139': ('Muscatine', 'https://www.muscatinecountyiowa.gov/about/elected_officials/township/'),
    '19155': ('Pottawattamie', 'https://www.pottcounty-ia.gov/about/elected_officials/township/'),
    '19157': ('Poweshiek', 'https://poweshiekcounty.iowa.gov/elected_officials/township/'),
    '19159': ('Ringgold', 'https://ringgoldcountyelections.iowa.gov/elected_officials/township/'),
    '19165': ('Shelby', 'https://shelbycounty.iowa.gov/about/elected_officials/township/'),
    '19171': ('Tama', 'https://www.tamacounty.iowa.gov/about/township_information/'),
    '19179': ('Wapello', 'https://www.wapellocounty.iowa.gov/elected_officials/township/'),
    '19185': ('Wayne', 'https://waynecountyelections.iowa.gov/elected_officials/township/'),
    '19195': ('Worth', 'https://elections.worthcountyiowa.gov/elected_officials/township/'),
}
ROLES={'Trustee':'board','Clerk':'clerk','Supervisor':'supervisor'}


def _town(s):
    s=re.sub(r'\s+(?:township|\(?(?:appointed|elected)\)?)$', '', _clean(s),flags=re.I)
    s=re.sub(r'^Mt\.?\s+', 'Mount ',s,flags=re.I)
    s=re.sub(r'^St\.?\s+', 'Saint ',s,flags=re.I)
    return _key(s)


def _index():
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    index=defaultdict(set)
    for code,g in geo.items():
        if g['state'] not in ('IL','IA') or g['kind']!='township' or len(g['counties'])!=1:continue
        for label in [g['stem'],*g.get('aliases',[])]:
            index[g['counties'][0],_town(label)].add(code)
    return index


def _iowa(text,county):
    title=re.search(r'<title>(.*?)</title>',text,re.S)
    if not title or county+' County' not in _plain(title[1]):raise ValueError('county heading changed')
    for head,section in re.findall(r'<h2>(.*?)</h2>(.*?)(?=<h2>|$)',text,re.S):
        place=_plain(head)
        for block in re.split(r'<div class="(?:offRow(?: townshipRow| offRowLast)*|officialColumn(?: officialDivider)?)">',section)[1:]:
            first=block.split('offContact">',1)[0].split('offContact collapse',1)[0]
            match=re.search(r'<b>([^<>]*)</b>.*?<br\s*/?>\s*(Clerk|Trustee)\s*<',first,re.S)
            if not match:continue
            year=re.search(r'Term Ends:\s*(20\d\d)\b',block)
            yield place,_plain(match[1]),match[2],year[1] if year else None


def _davis(text):
    for title,group in re.findall(r'<summary\b[^>]*>(.*?)</summary>(.*?)(?=<summary\b|$)',text,re.S):
        body=re.search(r'<div class="dc-details-body">\s*<p>(.*?)</p>',group,re.S)
        if not body:continue
        office=None
        for line in re.split(r'<br\s*/?>',body[1]):
            line=_plain(line)
            m=re.match(r'(?:(CLERK|TRUSTEES):\s*)?([^,(]+).*?term expires Dec 31, (20\d\d)',line)
            if not m:continue
            if m[1]:office='Clerk' if m[1]=='CLERK' else 'Trustee'
            if office:yield _plain(title),m[2],office,m[3]


def _jefferson(raw):
    from pypdf import PdfReader
    page=PdfReader(BytesIO(raw)).pages[0].extract_text()
    if 'Jefferson County Township Clerks' not in page:raise ValueError('wrong Jefferson directory')
    place=None
    for line in page.splitlines():
        if line.strip().endswith(' TOWNSHIP'):
            place=line.strip()
            continue
        match=re.match(r'\s*\*?(.+?)\s+(Clerk|Trustee)\s*[-–]\s*term ends 12/31/(\d\d)\b',line)
        if place and match:yield place,match[1].strip('* '),match[2],'20'+match[3]


def _marion(text):
    place=None
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',text,re.S):
        fields=re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)
        if len(fields)<2:continue
        title,name=map(_plain,fields[:2])
        if '<strong>' in fields[0]:
            place=title if re.fullmatch(r'[A-Z ]+ TOWNSHIP',title) else None
        elif place and title.title() in ROLES and ',' in name:
            surname,given=name.split(',',1)
            yield place,_clean(given+' '+surname).title(),title.title(),None


def _tazewell(raw):
    from pypdf import PdfReader
    pdf=PdfReader(BytesIO(raw))
    if 'YEARBOOK 2026' not in pdf.pages[0].extract_text():raise ValueError('wrong Tazewell directory')
    for i in range(89,93):
        place=None
        for ln in pdf.pages[i].extract_text(extraction_mode='layout').splitlines():
            line=_clean(ln)
            if re.match(r'^[A-Z]{3}',line):
                place=re.split(r'\s+(?:Office:|P\.O\.|\d)',line)[0]
            m=re.match(r'(?:Town )?(Supervisor|Trustee|Clerk) ([^,\d]+?)(?:,| (?=\d))',line)
            if m and place:yield place,m[2],m[1],None


def _rows(code,site,raw,index,day):
    county,url=site
    if code=='17179':records=_tazewell(raw)
    elif code=='19101':records=_jefferson(raw)
    else:
        text=raw.decode('utf8')
        if code=='17121':records=_marion(text)
        elif code=='19051':records=_davis(text)
        else:records=_iowa(text,county)
    groups=defaultdict(dict)
    for place,name,office,year in records:
        ids=index.get((code,_town(place)),())
        if len(ids)!=1:continue
        if year and not int(day[:4])<=int(year)<=int(day[:4])+6:continue
        name=_name(name)
        if (not name or len(name)>75 or not re.fullmatch(r"[\wÀ-ž ,.'’()\-\"]+",name) or
              re.search(r'\b(?:address|unexpired|vacancy|trustee|clerk|appointed|elect|supervisor|term|county|tba)\b',name,re.I)):
            continue
        pid=next(iter(ids))
        p=dict(name=name,role=ROLES[office],title='Township '+office,checked=day,url=url)
        if year:p['endYear']=int(year)
        key=_key(name)
        old=groups[pid].get(key)
        if old and {old['role'],p['role']}=={'clerk','board'}:
            p.update(role='board',title='Township Trustee / Township Clerk')
            groups[pid][key]=p
        else:groups[pid].setdefault(key,p)
    rows={}
    for pid,group in groups.items():
        counts=Counter(p['role'] for p in group.values())
        # Iowa Code §359.17 allows three or five trustees. If a directory
        # exceeds the legal board size withhold that whole class of seats.
        limits={'board':5 if code.startswith('19') else 4,'clerk':1,'supervisor':1}
        usable=[p for p in group.values() if counts[p['role']]<=limits[p['role']]]
        if usable:rows[pid]=usable
    if not rows:raise ValueError('no verified township offices')
    return rows


from feeds.http_client import issue

def refresh(previous,day):
    previous=previous or {}
    sources=[u for _,u in SITES.values()]
    if (previous.get('checked')==day and previous.get('sources')==sources and
            previous.get('rows') and not previous.get('warnings')):return previous
    index=_index()
    prior=defaultdict(dict)
    for pid,rows in previous.get('rows',{}).items():
        prior[pid[1:6]][pid]=rows
    def load(fips):
        old={pid:[p for p in group if _fresh(p,day)] for pid,group in prior[fips].items()}
        old={pid:group for pid,group in old.items() if group}
        try:
            raw=_read(SITES[fips][1],limit=38_000_000 if fips=='17179' else 5_000_000)
            digest=sha256(raw).hexdigest()
            if old and previous.get('digests',{}).get(fips)==digest:
                rows={pid:[dict(p,checked=day) for p in group if _fresh(p,day)] for pid,group in old.items()}
            else:rows=_rows(fips,SITES[fips],raw,index,day)
            rows={pid:g for pid,g in rows.items() if g}
            if (not rows or len(rows)<len(old)*.80 or
                sum(map(len,rows.values()))<sum(map(len,old.values()))*.7):
                raise ValueError('incomplete township list')
            return rows,digest,None
        except Exception as exc:
            return old,'',fips+' 读取失败，保留原记录 ('+issue(exc)+')'
    rows,warnings,digests={},[],{}
    with ThreadPoolExecutor(4) as pool:
        for fips,(group,digest,problem) in zip(SITES,pool.map(load,SITES)):
            if problem:warnings.append(problem)
            else:digests[fips]=digest
            rows.update(group)
    if not digests:raise ValueError('no county directory refreshed')
    return dict(_package(rows,day,warnings,digests),sources=sources)
