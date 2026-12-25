"""NY current office directories, independent of state tax contacts."""
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from io import BytesIO
from pathlib import Path
import json
from . import ny_yearbooks
from hashlib import sha256

from .municipal_mayor import Directory,_clean,_key,_plain,_name,_package,_read

SOURCES={
    **ny_yearbooks.URL,
    'GlensFalls':'https://www.warrencountyny.gov/sites/default/files/boe/election/2026/ELECTED%20OFFICIALS%20WARREN%20COUNTY%202026%20UPDATE%203.pdf',
    'EastOtto':'https://www.townofeastotto.gov/officials.html',
    'Oneida':'https://oneidacountynyvotes.gov/wp-content/uploads/2026/01/1.23.26_UltimateUltimateOfficeHolderReport.pdf',
    'Cattaraugus':'https://www.cattco.gov/sites/default/files/downloads/county-directory-20260303.pdf',
    'Genesee':'https://www.geneseeny.gov/Department-Content/Board-of-Elections/Elected-Officials',
    'Onondaga':'https://centerstateceo.com/sites/default/files/2026-03/2026%20lobbying%20directory_WEB.pdf',
}
TITLES={'TOWN SUPERVISOR':'supervisor','TOWN CLERK':'clerk','HIGHWAY SUPERINTENDENT':'highways',
        'TOWN JUSTICE':'judge','TOWN COUNCILPERSON':'council','TAX COLLECTOR':'tax_collector',
        'TOWN ASSESSOR':'assessor','ASSESSOR':'assessor','VILLAGE TRUSTEE':'board',
        'VILLAGE MAYOR':'mayor','VILLAGE CLERK':'clerk','VILLAGE JUSTICE':'judge'}
def _name_ok(s):
    return _name(s) and re.fullmatch(r"""[a-zA-ZÀ-ž.,’'"\- ]{4,68}""",s) and not re.search(
        r'\b(town|mayor|council|board|court|trustees?|clerk|vacancy|collector|highway|hours|village|county|justice|officer|assessor|office|assessors|hall|department|appointed|general|term|elected|business)\b',s,re.I)

def _east_otto(d,doc):
    text=_key(_plain(re.sub(r'(?is)<(style|script|noscript).*?</\1>', ' ', doc)))
    board=text.partition('townboard')[2].partition('planningboardmembers')[0]
    for name in ('David Forster','Shannon Jones','Brian Westfall','Sidney Barber'):
        if _key(name) not in board:raise ValueError('East Otto board changed')
        d.add('s3600922678',name,'council','Town Council Member',SOURCES['EastOtto'])
    for name,role,title in (('Ann Rugg','supervisor','Supervisor'),('Thomas Benz','highways','Highway Superintendent'),
                            ('Deanna Bowen','clerk','Clerk/Tax Collector/Registrar')):
        if _key(title+name) not in text:raise ValueError('East Otto office changed')
        d.add('s3600922678',name,role,title,SOURCES['EastOtto'])

def _oneida(d,docs):
    pattern=r'Name:\s*\n([^\n]+)\n([^\n]+)\n(.{1,154}?)\n(\d+/\d+/\d+)\s*End:\s*(\d+/\d+/\d+)'
    for i,text in enumerate(docs,1):
        for raw,_,post,start,end in re.findall(pattern,text,re.S):
            title=_clean(post.split(',')[0])
            for label in TITLES:
                if not title.endswith(' '+label):continue
                place=title[:-len(label)].strip()
                kind='village' if label.startswith('VILLAGE') else 'town'
                code=d.match('NY',place,kind,'Oneida')
                if not code:continue
                if ',' not in raw:continue
                last,given=raw.split(',',1)
                given=re.sub(r'\s+"[^"]+"','',given.strip())
                suffix=re.search(r'\s+(JR|III|II|IV|SR)\.?$',given)
                if suffix:given=given[:suffix.start()]
                name=_clean(given+' '+last).title()
                name=re.sub(r'\bMc([a-z])',lambda m:'Mc'+m[1].upper(),name)
                if suffix:name+=' '+{'JR':'Jr.','SR':'Sr.'}.get(suffix[1],suffix[1])
                if not _name_ok(name):continue
                dates=[datetime.strptime(v,'%m/%d/%Y').date().isoformat() for v in (start,end)]
                d.add(code,name,TITLES[label],label.title(),SOURCES['Oneida']+'#page='+str(i),
                      start=dates[0],end=dates[1],asOf='2026-01-23')
                break

def _cattaraugus(d,pages):
    code=None
    for page,block in enumerate(pages,1):
        if page<25 or page>106:continue
        lines=[s.strip() for s in block.splitlines() if s.strip()]
        for i,line in enumerate(lines):
            area=re.fullmatch(r'(TOWN|VILLAGE) OF (.+)',line)
            if area:
                kind=area[1].lower()
                code=d.match('NY',area[2],kind,'Cattaraugus')
                continue
            if not code or code=='s3600922678':continue
            if line not in ('Town Council','Trustees','Supervisor','Mayor','Highway Superintendent'):continue
            if (kind=='town')!=(line in ('Town Council','Supervisor','Highway Superintendent')):continue
            role={'Town Council':'council','Trustees':'board','Supervisor':'supervisor',
                  'Mayor':'mayor','Highway Superintendent':'highways'}[line]
            many=role in ('board','council')
            for raw in lines[i+1:i+(22 if many else 2)]:
                if re.search(r'^(?:Assessor|Town Justice|Constable|Clerk|Registrar|Town Historian|Historian|Tax Collector|Court |Dog |Building |Police |Attorney|Superintendent|Highway|Clerk|Code |Animal |Village |Town of|TOWN OF|VILLAGE OF)',raw,re.I):break
                if '@' in raw or re.fullmatch(r'[^,]+,\s*(?:NY|New York),?\s*\d{5}(?:-\d{4})?',raw):continue
                name=_clean(raw.split(',')[0])
                if not _name_ok(name):continue
                d.add(code,name,role,'Town Council Member' if role=='council' else 'Village Trustee' if role=='board' else line,
                      SOURCES['Cattaraugus']+'#page='+str(page),asOf='2026-03-03')

def _genesee(d,text):
    titlemap={'Town Council':'council','Town Supervisor':'supervisor','Supervisor':'supervisor',
              'Town Justice':'judge','Highway Superintendent':'highways','Town Clerk':'clerk','Council':'council'}
    for section in re.split(r'<h3[^>]*>',text)[1:]:
        label,_,body=section.partition('</h3>')
        m=re.fullmatch('Town of (.+)',_plain(label))
        if not m:continue
        code=d.match('NY',m[1],'town','Genesee')
        lines=[_plain(t) for t in re.split(r'<(?:li|br|ul)\b[^>]*>',body) if _plain(t)]
        current=''
        for i,line in enumerate(lines):
            if line in titlemap:
                current=line
                continue
            if not current:continue
            name=_clean(re.sub(r'\s*\([^()]*\)$','',line))
            if not _name_ok(name):continue
            for term in lines[i+1:i+7]:
                if term in titlemap or re.search(r'^(?:Appointed|Elected .*unexpired)',term,re.I):break
                span=re.search(r'Elected (\d{4})\s*[-–]\s*([1-6])\s*[- ]?\s*year',term,re.I)
                if not span:continue
                year=int(span[1])
                d.add(code,name,titlemap[current],current,SOURCES['Genesee'],
                      start=str(year+1)+'-01-01',end=str(year+int(span[2]))+'-12-31')
                break

def _onondaga(d,docs):
    # Supplementary directory only. Publish solely as a second source
    # for a matching local official from an independent government record.
    lines=[s.strip() for s in docs[3].splitlines() if s.strip()]
    for i,s in enumerate(lines[:-1]):
        if i<lines.index('CITY MAYORS') and s.isupper():
            place,kind,role,title=s,'town','supervisor','Town Supervisor'
        elif s.startswith('VILLAGE OF '):
            place,kind,role,title=s[11:],'village','mayor','Mayor'
        else:continue
        name=lines[i+1].removeprefix('Mayor ')
        code=d.match('NY',place,kind,'Onondaga')
        if _name_ok(name):
            p=d.add(code,name,role,title,SOURCES['Onondaga']+'#page=4')
            if p:p['corroborationOnly']=True

def glens_roll(d,pages):
    """Validate the mayor and six seats against the BOE, excluding county supervisors."""
    code=d.match('NY','Glens Falls','city','Warren')
    # Keep the city's public display names and stable IDs. The county
    # publishes fuller given names. No fuzzy alias or surname matching.
    legal={'Diana Palmer':'DIANA M PALMER','Dan Donohue':'DANIEL E DONOHUE',
           'Bob Landry':'ROBERT LANDRY','Daniel Rice':'DANIEL A RICE',
           'Ben Lapham':'BENJAMIN LAPHAM','Sean Palladino':'SEAN P PALLADINO',
           'Mary Gooden':'MARY B GOODEN'}
    for name,ward,label in ny_yearbooks.GLENS_FALLS:
        office=('WARD '+ward+' WARD COUNCIL MEMBER' if ward else
                'CITY MAYOR' if label=='Mayor' else 'CITY COUNCIL MEMBER AT LARGE')
        pattern=(r'GLENS FALLS '+office+r' 4 [A-Z0-9]+ '+legal[name]+
                 r' 1/1/2026 12/31/2029(?: |$)')
        hit=[i for i,page in enumerate(pages,1) for line in page.splitlines()
             if re.match(pattern,' '.join(line.split()))]
        if len(hit)!=1:raise ValueError('City election roster changed')
        d.add(code,name,'mayor' if label=='Mayor' else 'council',label,
              SOURCES['GlensFalls']+'#page='+str(hit[0]),district=ward,
              start='2026-01-01',end='2029-12-31')


def parse(name,parts,day):
    d=Directory(day)
    if name=='GlensFalls':
        glens_roll(d,parts)
    elif name in ny_yearbooks.YEARBOOKS:
        ny_yearbooks.parse(d,name,parts)
    elif name in ny_yearbooks.URL:
        ny_yearbooks.local(d,name,parts)
    else:
        {'EastOtto':_east_otto,'Oneida':_oneida,'Cattaraugus':_cattaraugus,'Genesee':_genesee,'Onondaga':_onondaga}[name](d,parts)
    for c,ps in d.rows.items():
        counts=Counter(p['role'] for p in ps)
        if counts['supervisor']+counts['mayor']>1 or counts['board']+counts['council']>8:
            raise ValueError('inconsistent office totals '+c)
    return dict(d.rows)

from feeds.http_client import issue

def refresh(previous,day):
    from pypdf import PdfReader
    old=previous or {}
    if old.get('checked')==day and not old.get('warnings') and old.get('sources')==list(SOURCES.values()):return old
    result={};warnings=[];digests={}
    seed=json.loads((Path(__file__).resolve().parents[1]/'data/municipal_hudson.json').read_bytes())
    def retain(rows):
        for code,people in rows.items():
            result.setdefault(code,[]).extend(people)
    with ThreadPoolExecutor(3) as pool:
        jobs={name:pool.submit(_read,url) for name,url in SOURCES.items()}
        for name,job in jobs.items():
            url=SOURCES[name]
            # The town board and other town officers may have separate publishers.
            saved=old if url in old.get('sources',[]) else seed
            prior={c:[p for p in group if p['url'].split('#')[0]==url and
                      p.get('end',day)>=day and p.get('reviewBy',day)>=day]
                   for c,group in saved.get('rows',{}).items()}
            prior={c:ps for c,ps in prior.items() if ps}
            try:
                raw=job.result()
                digest=sha256(raw).hexdigest()
                if prior and digest==saved.get('digests',{}).get(name):
                    rows=prior if name in ny_yearbooks.YEARBOOKS else {
                        c:[dict(p,checked=day) for p in group] for c,group in prior.items()}
                else:
                    doc=raw.decode('utf8') if name in ('Genesee','EastOtto','Kirkwood') else [
                        p.extract_text(extraction_mode='layout' if name=='Allegany' else 'plain')
                        for p in PdfReader(BytesIO(raw)).pages]
                    rows=parse(name,doc,day)
                if len(rows)<.90*len(prior) or sum(map(len,rows.values()))<.86*sum(map(len,prior.values())):
                    raise ValueError('incomplete government directory')
                retain(rows);digests[name]=digest
            except Exception as exc:
                retain(prior)
                warnings.append(name+' 名录读取异常，保留未到期记录 ('+issue(exc)+')')
    if not digests:raise ValueError('no current local directory available')
    return dict(_package(result,day,warnings,digests),sources=list(SOURCES.values()))
