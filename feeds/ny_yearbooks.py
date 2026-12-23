"""Selected offices in three New York county yearbooks and two municipal rosters."""
from collections import Counter
import re
import unicodedata
from .municipal_mayor import _key, _name, _plain

URL = {
    'Allegany':'https://www.alleganyco.gov/wp-content/uploads/Assessor-List-2026-Updated-2.pdf',
    'Saratoga': 'https://www.saratogacountyny.gov/wp/wp-content/uploads/2026/02/2026-County-Directory.pdf',
    'Warren': 'https://www.warrencountyny.gov/sites/default/files/gov/directory.pdf',
    'Broome': 'https://broomecountyny.gov/wp-content/uploads/dept/legis/2026%20Directory%20Final.pdf',
    'Kirkwood': 'https://townofkirkwood.gov/town-board.php',
    'GlensFalls': 'https://www.cityofglensfallsny.gov/28/Elected-Officials',
}
TITLES = {'council':'Town Council Member', 'board':'Village Trustee', 'mayor':'Mayor',
          'supervisor':'Town Supervisor', 'clerk':'Town Clerk', 'highways':'Highway Superintendent'}
YEARBOOKS = {'Broome', 'Warren', 'Saratoga', 'Allegany'}


def _lines(page):
    for row in unicodedata.normalize('NFKC',page).splitlines():
        line = ' '.join(row.split())
        if line:
            yield line


def _person(text):
    name = re.split(r'\.{2,}|(?:^|\s)\S+@|, ext\.|\s+(?:Cell:|Phone:|\(Garage\)|\(?\d{3}[-)])',text,1)[0].strip()
    if name.endswith('.') and not re.search(r'(?:Jr|Sr)\.$',name):name=name[:-1]
    if not re.fullmatch(r"[a-zA-ZÀ-ž.,’' \-]{4,55}",name):return ''
    if re.search(r'\b(?:and|officer|assessor|monthly|work|session|meetings?|attorney|county|court|town|trustees?|chair|director|council|administrator|regular|superintendent|mayor|clerk|code|supervisor|building|village|office|school|board|report|box|road|street|justice|township|email|treasurer|highway|NY|fax|city|zoning|water|deputy|tax|planning|hall|vacant|public|supervisors|none)\b',name,re.I):return ''
    return _name(name)


def parse(d, county, pages):
    if '2026' not in pages[0] or '2027' in pages[0]:
        raise ValueError('new county edition needs review')
    if d.day>'2026-12-31':
        raise ValueError('annual roster needs renewal')

    def put(code,raw,role,pg,district=None,title=None):
        name=_person(raw)
        if not name or not code:return
        if any(_key(p['name'])==_key(name) for p in d.rows[code]):return
        p=d.add(code,name,role,title or TITLES[role],URL[county]+'#page='+str(pg),district=district)
        if p:p['reviewBy']='2026-12-31'

    if county=='Allegany':
        for pg,page in enumerate(pages,1):
            if 'ALLEGANY COUNTY ASSESSORS 2026' not in _plain(page):raise ValueError('wrong county edition')
            for line in page.splitlines():
                fields=re.split(r'\s{2,}',line.strip(),2)
                if len(fields)<2 or not re.fullmatch('[A-Z ]+',fields[0]):continue
                # Multi-assessor towns may list a chair. Preserve that designation.
                code=d.match('NY',fields[0],'town',county)
                name=fields[1].removesuffix(', Chairperson')
                put(code,name,'assessor',pg,title='Town Assessor' if name==fields[1] else 'Chair, Board of Assessors')
        if len(d.rows)!=29 or any(len(group)!=1 for group in d.rows.values()):
            raise ValueError('review new assessment directory')
        return
    for pg,page in enumerate(pages,1):
        lines=list(_lines(page))
        if not lines:continue
        if county=='Saratoga':
            unit=None
            for line in lines:
                m=re.fullmatch(r'(Town|Village|City) of ([A-Za-z ]+)',line)
                if m:
                    unit=d.match('NY',m[2],m[1].lower(),county)
                    continue
                # The county list predates the Round Lake mayoral transition.
                if not unit or unit=='p3663957':continue
                for title,role in [('Town Supervisor','supervisor'),('Board Member','council'),
                                   ('Town Clerk','clerk'),('Highway Superintendent','highways'),('Mayor','mayor')]:
                    if line.startswith((title+' ',title+':')):
                        raw=line[len(title):].lstrip(' :')
                        # A few wrapped e-mail addresses leave a word in the name cell.
                        raw=re.sub(r' (?:councilman|highway|town|None)(?: |$).*','',raw)
                        put(unit,raw,role,pg)
                        break
            continue
        if county=='Broome' and any(t.startswith('BINGHAMTON CITY OFFICIALS') for t in lines[:3]):
            unit=d.match('NY','Binghamton','city',county)
            for i,line in enumerate(lines[:-1]):
                if line=='Mayor':put(unit,lines[i+1],'mayor',pg)
                if 'CITY COUNCIL' in lines[1]:
                    m=re.match(r'^([1-7]) (.+)$',line)
                    if m:put(unit,m[2],'council',pg,m[1],'City Council Member')
            continue
        match=next((m for line in lines[:3] if (m:=re.fullmatch(
            r'(TOWN|VILLAGE) OF ([A-Z ]+?)(?: \(continued\))?',line))),None)
        if not match:continue
        unit=d.match('NY',match[2],match[1].lower(),county)
        if not unit:continue
        for i,line in enumerate(lines[:-1]):
            role={'Town Supervisor':'supervisor','Supervisor':'supervisor','Town Clerk':'clerk',
                  'Highway Superintendent':'highways','Superintendent of Highways':'highways',
                  'Mayor':'mayor','President, Board of Trustees (Mayor)':'mayor'}.get(line)
            if county=='Warren' and (line.startswith(('Town Clerk/', 'Town Clerk & ', 'Town Clerk and ', 'Town Clerk – ')) or line=='Village Clerk'):
                put(unit,lines[i+1].removesuffix(', RMO'),'clerk',pg,title=line)
                continue
            if role:
                put(unit,lines[i+1],role,pg)
                continue
            if not re.fullmatch(r'(?:Council Members(?: Phone:.*)?|Town Council|(?:Village )?Trustees)',line):continue
            if county=='Broome' and match[2]=='KIRKWOOD':continue
            size=4
            if county=='Warren' and match[1]=='VILLAGE':size=3
            if county=='Broome' and match[1]=='VILLAGE' and match[2]=='LISLE':size=2
            seat='board' if match[1]=='VILLAGE' else 'council'
            for entry in lines[i+1:]:
                if re.match(r'^(?:[\d(]|Phone|Home|Office|FAX|E-?mail|P\.?O\.?|,|Cell|www\.)',entry,re.I):continue
                if re.search(r'@\S+|,\s*NY\b',entry.split('..')[0]):continue
                if re.match(r'^(?:Regular|Assessor|Town |Village |Monthly|Work Session|Attorney|Tax |Building|Comptroller|Superintendent|Planning|Zoning)',entry):break
                ward=re.match(r'(.+), ([1-4])(?:st|nd|rd|th) Ward',entry)
                put(unit,ward[1] if ward else entry,seat,pg,ward[2] if ward else None)
                if sum(p['role']==seat for p in d.rows.get(unit,[]))>=size:break

    for code,group in d.rows.items():
        counts=Counter(p['role'] for p in group)
        if any(counts[key]>1 for key in ['mayor','supervisor','clerk','highways']):
            raise ValueError('duplicate office')
    if len(d.rows)<{'Broome':23,'Warren':12,'Saratoga':29}[county]:
        raise ValueError('annual roster lost municipalities')


def local(d,site,html):
    # These cities publish corrections to the annual county lists.
    text=_key(_plain(re.sub(r'(?is)<(style|script|noscript).*?</\1>', ' ',html)))
    if site=='Kirkwood':
        code=d.match('NY','Kirkwood','town','Broome')
        if 'townofkirkwoodboard' not in text:raise ValueError('missing town board')
        for name in ('Marc Latini','Katie Legg','Sandy Wasson'):
            if _key(name) not in text:raise ValueError('Kirkwood board changed')
            d.add(code,name,'council','Town Council Member',URL[site])
    else:
        code=d.match('NY','Glens Falls','city','Warren')
        for name,ward,label in GLENS_FALLS:
            if _key(name+label) not in text:raise ValueError('Glens Falls roster changed')
            d.add(code,name,'mayor' if label=='Mayor' else 'council',label,URL[site],district=ward)


GLENS_FALLS = [
    ('Diana Palmer',None,'Mayor'),
    ('Dan Donohue','1','First Ward Councilman'), ('Bob Landry','2','Second Ward Councilman'),
    ('Daniel Rice','3','Third Ward Councilman'), ('Ben Lapham','4','Fourth Ward Councilman'),
    ('Sean Palladino','5','Fifth Ward Councilman'), ('Mary Gooden',None,'Councilwoman-At-Large'),
]
