"""Township rosters from Nebraska and Missouri county governments.

Use local government identifiers and title cells. Edition years are a review
limit, not individual term dates. No inferences from pending election results.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from hashlib import sha256
from io import BytesIO
import re

from .municipal_buckeye import _html
from .municipal_mayor import Directory, _clean, _key, _package, _read


SOURCES = {
    'Gage': 'https://gagecountyne.gov/roads-and-bridges/township-board-members/',
    'Knox': 'https://knoxcountyne.gov/wp-content/uploads/sites/37/2025/08/township_officers.pdf',
    'Platte': 'https://plattecounty.ne.gov/wp-content/uploads/2024/07/2023-2027-TOWNSHIP-OFFICERS.pdf',
    'Bates': 'https://www.batescounty.net/wp-content/uploads/2026/03/TOWNSHIP-OFFICIALS.pdf',
    'Daviess': 'https://daviesscountymo.gov/officials/',
}
ROLES = {
    'chair':'Township Board Chairman',
    'clerk':'Township Clerk',
    'treasurer':'Township Treasurer',
    'board':'Township Board Member',
}
MINIMUM={'Knox':28,'Gage':22,'Platte':15,'Daviess':14,'Bates':23}


def _web(county,blob,add,day):
    lines=_html(blob)
    town=None
    if county=='Gage':
        edition=next((m for line in lines if (m:=re.fullmatch(r'(20\d\d) [–-] (20\d\d) Township Officials',line))),None)
        if not edition or not edition[1]<=day[:4]<edition[2] or int(edition[2])-int(edition[1])!=4:
            raise ValueError('Gage edition')
        for i,line in enumerate(lines[:-1]):
            if re.fullmatch(r'[A-Z ‐-]{3,32}',line):
                town=line
            role={'Chairman –':'chair','Clerk –':'clerk','Treasurer –':'treasurer'}.get(line)
            if role and town:
                name=re.split(r'\s+(?:\(|\d)',lines[i+1])[0]
                add(town,name,role,review=str(int(edition[2])-1)+'-12-31')
    elif county=='Daviess':
        for i,line in enumerate(lines[:-1]):
            if line.endswith(' Township'):town=line[:-9]
            if town and line in ('Trustee','Director'):
                name=re.split(r', (?:cell|home|office|work)| – ',lines[i+1].lstrip('– '),flags=re.I)[0]
                if name=='JohnBohannon':name='John Bohannon'
                add(town,name,'board',title='Township '+line)


def _pdf(county,blob,add,day):
    from pypdf import PdfReader
    for pg,page in enumerate(PdfReader(BytesIO(blob)).pages,1):
        lines=page.extract_text(extraction_mode='layout').splitlines()
        if pg==1:
            heading=' '.join(' '.join(lines[:10]).split())
            if county=='Knox':
                issued=re.search(r'KNOX COUNTY TOWNSHIP OFFICERS AS OF ([A-Z]+ \d+, 20\d\d)',heading)
                if not issued:raise ValueError('Knox edition')
                publication=datetime.strptime(issued[1],'%B %d, %Y').date()
                if publication.isoformat()>day:raise ValueError('future edition')
                # Only the county roster date is known. Require another check
                # after the next township election cycle, without guessing terms.
                review=str(publication.year+(2-publication.year)%4)+'-12-31'
            else:
                edition=re.search(r'\b(20\d\d)-(20\d\d)\b',heading)
                if not edition or int(edition[2])-int(edition[1])!=(2 if county=='Bates' else 4):
                    raise ValueError('unknown edition')
                review=edition[2]+'-03-31' if county=='Bates' else str(int(edition[2])-1)+'-12-31'
                if day[:4]<edition[1]:raise ValueError('future edition')
            if review<day:raise ValueError('expired edition')
        if county=='Knox':
            # The two longest names wrap onto a second line with address fields.
            for line in lines:
                cells=re.split(r'\s{2,}',line.strip())
                if len(cells)!=4 or not re.fullmatch('[A-Z]+',cells[0]) or cells[1][:1].isdigit():
                    continue
                town={'NORTH':'North Frankfort','WALNUT':'Walnut Grove'}.get(cells[0],cells[0])
                for role,value in zip(('chair','clerk','treasurer'),cells[1:]):
                    name=re.split(r'\s+(?:appt|appointed|reassigned)',value,flags=re.I)[0]
                    add(town,name,role,page=pg,asOf=publication.isoformat(),review=review)
        elif county=='Platte':
            town=None
            for line in lines:
                unit=line[:22].strip()
                if unit and not re.search(r'\d|Meet|Township|Prairie|Polish|Platte Center',unit,re.I):
                    town='Grand Prairie' if unit=='Grand' else unit
                m=re.fullmatch(r'(.+?),\s*(Chair|Clerk|Treas)\.?',line[25:60].strip())
                if m and town:
                    add(town,m[1],{'Chair':'chair','Clerk':'clerk','Treas':'treasurer'}[m[2]],page=pg,review=review)
        elif county=='Bates':
            for line in lines:
                m=re.match(r'^\s*([A-Z ]+?)\s+(?:N/S|N|S)\s+(TRUSTEE|CLERK|BOARD MEMBER)(\(PRESIDENT\))?\s*([^0-9]+?)(?:\s{2,}|\s(?:P\.?O\.? BOX|\d)|$)',line)
                if not m:continue
                town='Mount Pleasant' if m[1]=='MT PLEASANT' else m[1]
                role='chair' if m[3] else 'clerk' if m[2]=='CLERK' else 'board'
                title='Township Board President' if m[3] else 'Township Trustee' if m[2]=='TRUSTEE' else ROLES[role]
                add(town,m[4],role,page=pg,title=title,review=review)


def _parse(d,county,blob):
    d.rows.clear()
    state='MO' if county in ('Daviess','Bates') else 'NE'
    def add(town,raw,role,page=None,title=None,asOf=None,review=None):
        code=d.match(state,town,'township',county)
        name=_clean(raw)
        if not code or not re.fullmatch(r"[A-Za-zÀ-ÿ.',‘’“”\- ]{4,55}",name) or not 2<=len(name.split())<=6:return
        if re.search(r'\b(?:treasurer|chairman|clerk|county|township|director|trustee|board|term|cell|work|home|road|vacant|no one|unknown|open|pending|appointed|position|address|phone|mail|office|street|NE|MO|Box)\b',name,re.I):return
        link=SOURCES[county]+(f'#page={page}' if page else '')
        p=d.add(code,name,role,title or ROLES[role],link,asOf=asOf)
        if p and review:p['reviewBy']=review

    if county in ('Gage','Daviess'):_web(county,blob,add,d.day)
    else:_pdf(county,blob,add,d.day)
    for people in d.rows.values():
        counts=Counter(p['role'] for p in people)
        if counts['chair']+counts['board']>3 or max(counts['chair'],counts['clerk'],counts['treasurer'])>1:
            raise ValueError('unexpected township size')
        if len({_key(p['name']) for p in people})!=len(people):raise ValueError('duplicate officeholder')
    if len(d.rows)<MINIMUM[county]:raise ValueError('incomplete directory')
    return dict(d.rows)


def refresh(previous,day,reader=_read):
    day=date.fromisoformat(str(day)).isoformat()
    previous=previous or {}
    if previous.get('checked')==day and not previous.get('warnings') and previous.get('sources')==list(SOURCES.values()):
        return previous
    d=Directory(day)
    rows,digests,warnings={}, {}, []
    with ThreadPoolExecutor(3) as pool:
        jobs={name:pool.submit(reader,url) for name,url in SOURCES.items()}
        for county,url in SOURCES.items():
            cached={code:[p for p in group if p['url'].split('#')[0]==url and p.get('reviewBy',day)>=day]
                    for code,group in previous.get('rows',{}).items()}
            cached={k:v for k,v in cached.items() if v}
            try:
                blob=jobs[county].result()
                digest=sha256(blob).hexdigest()
                fresh=cached if cached and digest==previous.get('digests',{}).get(county) else _parse(d,county,blob)
                if sum(map(len,fresh.values()))<.90*sum(map(len,cached.values())):raise ValueError('lost seats')
                digests[county]=digest
                rows.update(fresh)
            except Exception:
                rows.update(cached)
                warnings.append(county+' County 名录需复核，仅保留未过期记录')
    if not digests:raise ValueError('no current county response')
    return dict(_package(rows,day,warnings,digests),sources=list(SOURCES.values()))
