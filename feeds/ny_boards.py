"""Public town, city and village boards in two NY county directories."""
from collections import Counter, defaultdict
from pathlib import Path
import json,re
from .municipal_mayor import _key, _clean, _name

SOURCES={
    'Oswego':'https://cms3.revize.com/revize/repository/oswegocountyny/County%20Legislature/2026%20Government%20Directory.pdf',
    'Sullivan':'https://www.sullivanny.gov/sites/default/files/departments/BOL/Directory/2026%20county%20directory_a.pdf',
}
FIPS={'Oswego':'36075','Sullivan':'36105'}
ROOT=Path(__file__).resolve().parents[1]


def _person(line):
    # Never accept a postal address, phone, email or a fragment of one.
    line=re.sub(r"[\w.+%'-]+@.*",'',line)
    line=re.split(r'(?:…|\.{2,}|\.\d{3}-\d{4}|\(\d{3}\)|\bfax\b|\bext\.?\s+\d)',line,flags=re.I)[0]
    line=re.sub(r'(?: - Councilman \d|, (?:Supervisor|Deputy Mayor|Deputy Supervisor))$', '',_clean(line))
    line=_name(line.rstrip(' .'))
    if not line or len(line)>55 or line.isupper():return
    if not re.fullmatch(r"[A-Za-zÀ-ž.’' \-(),“”]+",line):return
    if re.search(r'\b(?:NY|Rd|Road|address|email|fax|box|PO|street|office|phone|hall|town|city|village|mayor|deputy|supervisor|secretary|vacant|vacancy|clerk|court|justice|trustee|planning|department|chairman|chair|board|attorney|meetings|building|authority|Monday|Monday|Route|Ave|Co|Highway|Chief|Township)\b',line,re.I):return
    return line


def parse(county,pages,day):
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    units={(g['kind'],_key(g['stem'])):k for k,g in geo.items() if FIPS[county] in g['counties']}
    def locate(kind,name):
        return units.get((kind.lower(),_key(name)))
    groups=defaultdict(dict)
    key=None
    def add(line,role,title,pg,district=None):
        if not key:return
        name=_person(line)
        if not name:return
        row=dict(name=name,role=role,title=title,checked=day,url=SOURCES[county]+'#page='+str(pg+1))
        if district:row['district']=str(district)
        groups[key].setdefault(_key(name),row)
    if county=='Oswego':
        for start,stop,role,title in ((25,27,'supervisor','Town Supervisor'),(27,30,'clerk','Town Clerk'),
                                     (30,33,'judge','Town Justice'),(33,39,'council','Town Council Member')):
            key=None
            for i in range(start,stop):
                for line in pages[i].splitlines():
                    line=_clean(line)
                    if line.isupper() and re.fullmatch(r'[A-Z ]+',line):
                        key=locate('town',line.removesuffix(' TOWN'))
                    elif 'Deputy Supervisor' not in line:add(line,role,title,i)
        for i,place in ((57,'Oswego'),(60,'Fulton')):
            key=locate('city',place)
            lines=[_clean(x) for x in pages[i].splitlines() if x.strip()]
            if 'CITY OF '+place.upper()+' OFFICIALS' not in lines:raise ValueError('city directory moved')
            district=0
            for j,x in enumerate(lines[:-1]):
                if x=='MAYOR':add(lines[j+1],'mayor','Mayor',i)
                elif re.match(r'^[A-Z]+ WARD\b',x):
                    district+=1
                    add(lines[j+1],'council','Common Council Member',i,district)
        offices={'MAYOR':('mayor','Mayor'),'TRUSTEES':('board','Village Trustee'),
                 'CLERK/TREASURER':('clerk_treasurer','Village Clerk/Treasurer'),
                 'CLERK':('clerk','Village Clerk'),'TREASURER':('treasurer','Village Treasurer'),
                 'JUSTICES':('judge','Village Justice'),'JUSTICE':('judge','Village Justice'),
                 'POLICE CHIEF':('police_chief','Police Chief')}
        current=key=None
        for i in range(63,72):
            for line in pages[i].splitlines():
                line=_clean(line)
                if line.startswith('VILLAGE OF ') and line.isupper():
                    key=locate('village',line[11:])
                    current=None
                elif line.isupper() and not re.search(r'[\d@]',line):current=offices.get(line)
                elif current:add(line,*current,i)
    else:
        current=None
        for i in range(28,63):
            for line in pages[i].splitlines():
                line=_clean(line)
                if not line:continue
                heading=re.fullmatch(r'(TOWN|VILLAGE) OF ([A-Z ]+)',line)
                if heading:
                    key=locate(*heading.groups())
                    current=None
                elif line in ('Deputy Supervisor','Bookkeeper/Confidential Asst. to the Supervisor:'):
                    current=None
                elif line.startswith('Deputy Town Clerk,'):
                    add(line.split(',',1)[1],'deputy_clerk','Deputy Town Clerk',i)
                    current=None
                elif line.split(':')[0].isupper() and re.match('[A-Z]{2}',line):
                    label=line.split(':')[0]
                    current=None
                    if label in ('SUPERVISOR','TOWN SUPERVISOR'):current=('supervisor','Town Supervisor')
                    elif label=='MAYOR':current=('mayor','Mayor')
                    elif re.fullmatch(r'(?:TOWN )?COUNCIL(?: MEMBERS|PERSONS|MAN|MEN|WOMAN)',label):current=('council','Town Council Member')
                    elif label.startswith('VILLAGE TRUSTEE'):current=('board','Village Trustee')
                    elif label.startswith(('TOWN CLERK','VILLAGE CLERK')):
                        current=('clerk_treasurer' if 'TREASURER' in label else 'clerk',label.title())
                    elif label=='VILLAGE TREASURER':current=('treasurer','Village Treasurer')
                    elif label=='VILLAGE MANAGER':current=('manager','Village Manager')
                    elif label in ('VILLAGE JUSTICE','JUSTICE','JUSTICES'):current=('judge',label.title())
                elif current and (line.endswith(':') or (':' in line and not re.search(r'[…@]|\.{2}',line))):
                    current=None
                elif current:add(line,*current,i)
    rows={code:list(group.values()) for code,group in groups.items()}
    if len(rows)!=(33 if county=='Oswego' else 21):raise ValueError('NY local directory changed')
    for code,people in rows.items():
        counts=Counter(p['role'] for p in people)
        if (counts['supervisor']+counts['mayor']+counts['manager']!=1
                or not 2<=counts['council']+counts['board']<=7 or counts['judge']>2
                or counts['clerk']+counts['clerk_treasurer']>1):
            raise ValueError('NY seats changed '+code)
    return rows
