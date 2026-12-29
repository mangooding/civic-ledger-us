"""Versioned municipal feeds. Evidence from meeting documents stays separate."""
from pathlib import Path
from collections import Counter
from importlib import import_module
import json,hashlib,secrets,re,unicodedata,datetime as dt
from copy import deepcopy
import portal as P
import localities

ROOT=Path(__file__).resolve().parent
LOCAL_REPORTS=('prairiecities','iowaverify','dakotaverify','kansasverify','citypanels','publicpanels','villageboards','localroutes','plainsoffices','dekalbmo','prairievillages','councilreview','jewell','harvey','meadowview','resilience','platteroll','hancock','sheridan','sunridge','heartlandia','dakotaridge','showme','suncreek','heartfield','dakotafield','sunland','heartwood','dakotaview','hoosier','civicroll','prairieview','blackhills','riverbend','sunrise','cornfield','meadow','carolina','deskroll','flintwest','tallgrass','prairiedog','seatcheck','wheat','harvest','badlands','wyoming','localroll','drift','oak','register','league','hills','piedmont','direct','registers','utica','maple','valley','range','grain','summit','bluffs','bison','wabash','flint','erie','glacier','canal','ohboards','cedar','countyroll','yearbooks','gopher','northstar','lakeside','sunflower','nycheck','adirondack','counsel','countycheck','scioto','catskill','crossroads','bluebook','trustees','illini','sangamon','lincoln','hudson','uplands','frontier','hawkeye','buckeye','heartland','dakota','plains','river','cornbelt','prairiesky')
REGIONAL=('midwest','north','prairie','empire','lakes','flintcities')+LOCAL_REPORTS
PARTS=('geo','names','directory','council','mayor','al','minutes','states','offices')+REGIONAL
SOURCES=('al','mayor','states','midwest','prairie',*LOCAL_REPORTS,'empire','council','directory','offices','north','lakes','flintcities')
LEAD={'mayor','executive','supervisor'}
BOARD={'council','board','deputy','chair','vicechair'}
STAFF=('recorder','clerk_recorder','clerk','treasurer','clerk_treasurer','fiscal','attorney','judge','finance','works','fire_chief','police_chief',
       'assistant_manager','deputy_clerk','court_clerk','court_admin','engineer','planning','hr','development','parks','library','planning_member','assessor','tax_collector','highways','auditor','town_officer','flood_admin','emergency_coord')
ROLES=LEAD|BOARD|{'manager',*STAFF}
DISTRICTS={'p3651000','p1714000','p0644000'}
PID=re.compile(r'(?:p\d{7}|s\d{10}|c\d{5})')
def key(s):
    return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s.casefold()))
def identity(code,p):
    name=key(p['name']) or p['name']
    return 'mu-'+code+'-'+hashlib.sha256(name.encode()).hexdigest()[:16]
def load_part(k):
    if k in ('directory','offices','lakes'):
        # This aggregate is a local acquisition only. No downloaded directory is shipped.
        return dict(pending=True,checked='',sources=[],rows={})
    return json.loads((ROOT/'data'/('municipal_'+k+'.json')).read_bytes())
def refresh(k,bundle,day):
    previous=bundle.get(k) or load_part(k)
    if k=='geo':
        from feeds import municipal_sites
        # The domain registry changes independently of the Census vintage.
        try:geo=import_module('feeds.municipal_geo').refresh(deepcopy(previous),day)
        except Exception:
            geo=dict(previous,warnings=['Census reference retained'])
        sites=municipal_sites.refresh(dict(geo,siteIndex=previous.get('siteIndex')),day)
        from feeds import township_portals
        portals=township_portals.refresh(dict(geo,townshipIndex=previous.get('townshipIndex')),day)
        return dict(geo,siteIndex=sites,townshipIndex=portals)
    return import_module('feeds.municipal_'+k).refresh(deepcopy(previous),day)

def check_person(p):
    P.clean(p['name'],140)
    P.clean(p['title'],320)
    P.require(p['role'] in ROLES,'市镇职务无效 '+str(p['role']))
    P.check_url(p['url'])
    P.check_date(p['checked'])
    if p.get('evidence')=='election' and p.get('resultOnly'):
        for label in ('asOf','reviewBy'):P.check_date(p[label])
        P.require(p['asOf']<=p['checked']<=p['reviewBy'],'Election date or review window mismatch')
        P.check_url(p['contest'])
    elif p.get('evidence')=='election':
        for label in ('asOf','since','end'):P.check_date(p[label])
        P.require(p['asOf']<=p['since']<=p['checked']<=p['end'],'选举日期或任期不匹配')
    if p.get('swis'):P.require(re.fullmatch(r'[0-9]{6}',p['swis']),'纽约州地方代码异常')
    for k in ('zh','district','asOf','termEnd','body','since','end','endYear'):
        if p.get(k):P.clean(str(p[k]),280)
def check_part(k,part,day,geo,county):
    if k in REGIONAL and part.get('expired') and not part['rows']:
        P.check_date(part['checked'])
        return
    if k in ('directory','offices','lakes') and part.get('pending') and part['rows']=={} and not part['checked']:return
    P.check_date(part['checked'])
    P.require(part['checked']<=day,'市镇核对日期超前')
    for url in part['sources']:P.check_url(url)
    rows=part['rows']
    P.require(len(rows)>0 and all(PID.fullmatch(c) for c in rows),'市镇编号不完整')
    if k=='geo':
        P.require(35000<len(rows)<43000 and len(part['projections'])>=51,'市镇地理覆盖异常')
        for code,c in rows.items():
            P.clean(c['name']);P.clean(c['stem'])
            P.require(c['kind'] in ('town','city','village','borough','township','plantation','municipality','county'),'市镇类型无效')
            P.require(c['counties'] and all(f in county and c['state']==county[f]['state'] for f in c['counties']),'县级归属异常 '+code)
            P.require(-180<=c['lon']<=180 and -90<=c['lat']<=90,'市镇位置异常')
    else:
        P.require(set(rows)<=set(geo),'市镇代码无法匹配 '+str(list(set(rows)-set(geo))[:3]))
        if k=='names':
            for item in rows.values():
                for v in item.values():P.clean(v)
        else:
            for items in rows.values():
                P.require(isinstance(items,list) and len(items)<=320,'市镇班子人数异常')
                for person in items:check_person(person)
def validate(data):
    b=data.get('municipal')
    if not b:return
    day=P.eastern()
    for k in PARTS:check_part(k,b[k] if k in b else load_part(k),day,b['geo']['rows'],data['counties']['geo']['rows'])
    for code,e in b.get('edits',{}).items():
        P.require(code in b['geo']['rows'],'市镇修订地点不符')
        if e.get('zh'):P.clean(e['zh'])
        for p in e.get('added',[]):check_person(p)

def county_leaders(data):
    """Shared municipalities and county equivalents use their existing profile IDs."""
    b=data.get('counties',{})
    entries={}
    for f in b.get('people',{}).get('rows',{}):
        if f[:2] not in ('69','72'):continue
        entries['c'+f]=[dict(p,role='mayor',existing=p.get('personId',p['id'])) for p in localities.records(b,f) if p['role']=='municipal_mayor']
    for p in data.get('governors',[]):
        if p['state']=='DC':
            entries['p1150000']=[dict(name=p['name'],title='Mayor',role='mayor',url=p['url'],existing=p['id'],checked=data['meta']['checked']['governors'])]
    return entries

# Only compare independently published names in the same government
# and office. No fuzzy name matching or inference from a shared surname.
def same_office(a,b):
    if a['role']!=b['role'] and not ('board' in {a['role'],b['role']} and
            {a['role'],b['role']}<={'board','chair','vicechair'}):return False
    if (a.get('district') or b.get('district')) and a.get('district')!=b.get('district'):return False
    def parts(name):
        return [key(x) for x in name.replace(',',' ').split() if key(x)]
    x,y=parts(a['name']),parts(b['name'])
    if min(len(x),len(y))<2 or min(len(x[0]),len(y[0]))<2:return False
    if x==y:return True
    if (x[0],x[-1])!=(y[0],y[-1]) or x[-1] in {'sr','jr','ii','iii','iv'}:return False
    return (min(len(x),len(y))==2 and max(len(x),len(y))==3 and len(max((x,y),key=len)[1])==1)

def supporting_record(b,c,p):
    tag=p['feed']
    peer={'prairiecities':'flintcities','councilreview':'north','hancock':'hoosier','blackhills':'countyroll','civicroll':{'27':'north','36':'empire','17':'lakes','37':'carolina'}.get(c[1:3]),'deskroll':{'27':'north','36':'empire','17':'lakes'}.get(c[1:3]),'seatcheck':'north' if c.startswith('p27') or c.startswith('s27') else 'empire','badlands':'countyroll','localroll':'north' if c.startswith('p27') else 'empire','hills':'empire','utica':'empire','bluffs':'north','grain':'north','maple':'erie','valley':'erie','summit':'erie','yearbooks':'empire','canal':'empire','glacier':'north','cedar':'north','counsel':'empire','countycheck':'lincoln','adirondack':'empire','lakeside':'north','bluebook':'lincoln','nycheck':'empire','crossroads':'lakes','catskill':'empire','northstar':'north','trustees':'lakes','illini':'lincoln' if p.get('currentOffice') else 'lakes',
          'uplands':'empire','lakes':'illini','hudson':'empire','empire':'hudson','gopher':'north','river':'north','lincoln':'lakes','sangamon':'lakes',
          'dakota':'directory'}.get(tag)
    if not peer:return
    group=b.get(peer,{}).get('rows',{}).get(c,[])
    if tag=='empire':
        group=[q for k in ('hudson','catskill') for q in b.get(k,{}).get('rows',{}).get(c,[]) if q.get('corroborationOnly')]
    if not group:return
    if tag=='prairiecities':group=[q for q in group if q['role']==p['role']]
    if tag=='lakes':group=[q for q in group if q.get('corroborationOnly') and not q.get('currentOffice')]
    if tag in ('hudson','uplands','catskill','nycheck','adirondack','counsel','yearbooks','canal','utica'):group=[q for q in group if q.get('swis')]
    matches=[q for q in group if same_office(p,q) and p['url'].split('/')[2]!=q['url'].split('/')[2]]
    if len(matches)!=1:return
    q=matches[0]
    if sum(same_office(r,q) for r in b[tag]['rows'][c])!=1:return
    if q.get('end','9999')<p.get('since','') or p.get('end','9999')<q.get('since',''):return
    p['support']={k:q[k] for k in ('url','title','name','checked','asOf','evidence','unitCode','swis') if k in q}
    if tag=='hancock' and q.get('contest'):p['support']['url']=q['contest']

def candidates(b,c,shared):
    groups={k:{} for k in ('lead','board','manager',*STAFF)}
    geo=b['geo']['rows'][c]
    for tag in ('linked',)+SOURCES:
        # A town/city and its surrounding Indiana township can share a
        # name. Require a township roster instead of the general directory.
        if tag in ('directory','offices') and geo['state']=='IN' and geo['kind']=='township':continue
        if tag in ('directory','offices') and c in ('s3106700275','s3114110145','s2013177575'):
            # These references are a regional label and a city clerk, not township incumbents.
            continue
        if tag=='lakes' and any(k not in ('lincoln','sangamon','trustees','illini','crossroads','bluebook') for pool in groups.values() for k in pool):continue
        src=shared.get(c,[]) if tag=='linked' else b.get(tag,{}).get('rows',{}).get(c,[])
        for raw in src:
            if raw.get('corroborationOnly'):continue
            # Navigation labels from the upstream directory are not officials.
            if tag=='directory' and c=='p3704640':
                # District headers in the municipal table, and a pro tem
                # role also listed in the county board's complete roster.
                if raw['name'] in ('East End','West End'):continue
                if raw['role']=='deputy' and any(q['name']==raw['name'] for q in b.get('civicroll',{}).get('rows',{}).get(c,[])):continue
            if tag=='directory' and key(raw['name']) in ('ccrscareers','vehiclemaintenance','staffmunicipalcourtmy'):continue
            if tag=='directory' and c=='p5452060' and key(raw['name'])=='kevinknowles' and raw['role']=='council':
                # City and league both list him as mayor, not a council seat.
                continue
            if tag=='offices' and c=='p1720890' and raw['role']=='clerk' and any(
                    r['role']=='deputy_clerk' for r in b.get('bluebook',{}).get('rows',{}).get(c,[])):
                # Du Bois county directory names a deputy only.
                continue
            if tag in ('directory','offices') and re.search(r'\bequipment operator\b',raw['name'],re.I):continue
            if tag=='uplands' and raw['role'] in LEAD|BOARD and any(
                not q.get('evidence') and q['role'] in (LEAD if raw['role'] in LEAD else BOARD)
                for q in b.get('empire',{}).get('rows',{}).get(c,[])):
                # A complete municipal board takes precedence over one election cycle.
                continue
            if tag=='empire' and raw.get('swis'):
                # Beekman's staff list identifies Goetz as Senior Clerk.
                # Do not reinstate the contradicted tax-directory title
                # when the town's own reviewed edition expires.
                if c=='s3602705452' and raw['role']=='clerk' and key(raw['name'])=='amygoetz':continue
                # The municipal office explicitly describes this former supervisor.
                if c=='s3611166597' and raw['role']=='supervisor' and key(raw['name'])=='peterdisclafani':continue
                roll=b.get('utica',{}).get('rows',{}).get(c,[])
                if roll:
                    # Explicit vacancies in the dated county list. Do not fill
                    # them from an older state contact file.
                    if (c,raw['role']) in {('s3606745029','supervisor'),('s3606715704','tax_collector')}:continue
                    if raw['role']=='tax_collector' and any('Tax Collector' in q['title'] for q in roll):continue
                ny=[q for k in ('uplands','catskill') for q in b.get(k,{}).get('rows',{}).get(c,[]) if not q.get('corroborationOnly')]
                if raw['role']=='tax_collector' and any('Tax Collector' in q['title'] for q in ny):continue
                if raw['role']=='attorney' and c.startswith('s36003') and ny:
                    # A firm or an empty cell is not evidence of a named incumbent.
                    continue
            # The county yearbook and state filing disagree on this seat.
            if tag=='lakes' and c=='s1712342093' and raw['role']=='supervisor':continue
            if c=='p3601286' and raw.get('swis') and raw['role']=='mayor' and b.get('hudson',{}).get('rows',{}).get(c):
                # County roster reports a vacancy. Do not infer a successor from a tax directory.
                continue
            if raw.get('evidence')=='election':
                if raw.get('resultOnly'):
                    if not raw['asOf']<=b[tag]['checked']<=raw['reviewBy']:continue
                elif not raw['since']<=b[tag]['checked']<=raw['end']:continue
            role=raw['role']
            if tag=='council' and role=='supervisor' and (geo['kind']=='city' or sum(x['role']=='supervisor' for x in src)>1):
                role='board'
            group='lead' if role in LEAD else 'board' if role in BOARD else role
            if group=='lead' and tag in ('directory','council') and geo['state']=='PA' and geo['kind']=='township' and c in b['mayor']['rows'] and geo['stem']!='Bensalem':
                continue
            p=dict(raw,id=raw.get('existing') or identity(c,raw),role=role,feed=tag)
            if tag=='scioto':
                p.pop('publisher',None)
                p.pop('townshipName',None)
            p.pop('townLabel',None)
            if tag=='direct':
                p.pop('match',None)
                p.pop('listOrder',None)
            # A township label and City Clerk title contradict one another.
            # Do not assign the clerk to a namesake city without a primary source.
            if tag=='offices' and geo['kind']=='township' and role=='clerk' and re.search(r'\bcity clerk\b',p['title'],re.I):
                p.update(evidence='directory',unitConflict=True)
            # County directory and municipal site disagree about this supervisor.
            if tag=='sangamon' and c=='s1714323711' and role=='supervisor' and key(p['name'])=='conniedavis':
                p['evidence']='directory'
            groups[group].setdefault(tag,[]).append(p)
    primary=[];other=[]
    for family,pools in groups.items():
        if not pools:continue
        if family=='board' and c in DISTRICTS:
            # A reported vacant ward is never filled from a lower-priority source.
            choice='council'
        elif family=='lead' and c=='p0644000':choice='council'
        else:choice=next(iter(pools))
        selected={p['id']:p for p in pools.get(choice,[])}
        # The county lists a complete board following the December appointment.
        replaced=choice=='valley' and c=='s3912981550' and family=='board' and len(selected)==3
        if choice in ('summit','valley','maple') and not replaced:
            # A new corroborating office does not resolve other elected seats.
            for p in pools.get('erie',[]):
                if p.get('evidence') and not any(same_office(p,q) for q in selected.values()):
                    selected.setdefault(p['id'],p)
        if family=='board' and choice=='localroutes' and geo['state']=='MN':
            # County directories may cover just one staggered seat.
            for p in pools.get('north',[]):
                if not any(same_office(p,q) for q in selected.values()):
                    selected.setdefault(p['id'],p)
        if family=='board' and choice=='bluebook' and geo['kind']=='township':
            for p in pools.get('lincoln',[]):
                if p.get('evidence') and not any(same_office(p,q) for q in selected.values()):
                    selected.setdefault(p['id'],p)
        # The Iowa minutes record staggered appointments. Preserve the other
        # unexpired board seats, including result-only records with their flags.
        if family=='board' and choice=='hancock' and geo['state']=='IN':
            # A later directory adds two at-large seats without displacing
            # district winners or treating a nickname as a direct match.
            for p in pools.get('hoosier',[]):
                if not any(same_office(p,q) for q in selected.values()):
                    selected.setdefault(p['id'],p)
        if family=='board' and choice=='heartfield' and geo['state']=='IA':
            for tag in ('riverbend','heartwood','harvest'):
                for p in pools.get(tag,[]):
                    if not any(same_office(p,q) for q in selected.values()):
                        selected.setdefault(p['id'],p)
        if family=='board' and choice=='gopher':
            for p in pools.get('northstar',[]):
                if p.get('supplement') and not any(same_office(p,q) for q in selected.values()):
                    selected.setdefault(p['id'],p)
        if family=='board' and choice=='directory':
            # Numbered place listings are another index of the same directory.
            for p in pools.get('offices',[]):
                selected.setdefault(p['id'],p)
        if family=='lead':
            if len(selected)>1:selected={}
            other.extend(p for tag,rows in pools.items() for p in rows if p['id'] not in selected)
        primary.extend(selected.values())
    # A local official can be corroborated individually even when the source
    # is not a complete board roster. Never replace the rest of that board.
    for source,prior in {'KS':(('prairiecities','flintcities'),),'IN':(('hancock','hoosier'),),'SD':(('blackhills','countyroll'),('badlands','countyroll')),'IL':(('civicroll','lakes'),('deskroll','lakes'),('illini','lincoln'),('countycheck','lincoln'),('yearbooks','lincoln')),'MN':(('councilreview','north'),('gopher','north'),('civicroll','north'),('deskroll','north'),('seatcheck','north'),('localroll','north'),('grain','north'),('bluffs','north'),('northstar','north'),('lakeside','north'),('glacier','north'),('cedar','north')),'NY':(('civicroll','empire'),('deskroll','empire'),('seatcheck','empire'),('localroll','empire'),('hills','empire'),('nycheck','empire'),('adirondack','empire'),('counsel','empire'),('yearbooks','empire'),('canal','empire'))}.get(geo['state'],()):
        roster=[q for q in b.get(source,{}).get('rows',{}).get(c,[]) if q.get('currentOffice')
                or (source=='prairiecities' and q.get('corroborationOnly'))]
        if not roster:continue
        for i,p in enumerate(primary):
            if p['feed']!=prior or not p.get('evidence'):continue
            hits=[q for q in roster if same_office(p,q)]
            if len(hits)==1 and sum(same_office(r,hits[0]) for r in primary)==1 and not any(r is not p and r['id']==identity(c,hits[0]) for r in primary):
                q=hits[0]
                primary[i]={**{k:v for k,v in q.items() if k not in ('corroborationOnly','currentOffice')},
                            'feed':source,'currentOffice':True,'id':q.get('existing') or identity(c,q)}
    # Higher-priority public rosters can list both duties together. Do not
    # reinstate a separate clerk or treasurer from a secondary directory.
    combined=[p for p in primary if p['role']=='clerk_treasurer']
    if combined:
        rank={k:i for i,k in enumerate(('linked',)+SOURCES)}
        best=min(rank[p['feed']] for p in combined)
        if any(p['role'] in ('clerk','treasurer') and rank[p['feed']]<best for p in primary):
            primary=[p for p in primary if p['role']!='clerk_treasurer']
        else:
            primary=[p for p in primary if p['role'] not in ('clerk','treasurer') or rank[p['feed']]<=best]
    # A current county roster supersedes an earlier result for the same ID,
    # including a trustee who subsequently became a highway commissioner.
    if geo['state']=='IL':
        official={p['id'] for p in primary if p['feed'] in ('sangamon','trustees','illini','crossroads','bluebook') and not p.get('evidence')}
        if official:
            primary=[p for p in primary if not (p['id'] in official and p.get('evidence'))]
    chosen=list({p['id']:p for p in reversed(primary)}.values())[::-1]
    for p in chosen:
        if c=='p2770708' and p['feed']=='north' and p.get('evidence')=='election':
            historical={('mayor','jeffreylsnyder'):('2024-07','https://www.beltramicountymn.gov/media/evej1yad/township-officers-list.pdf#page=8'),
                        ('treasurer','jessicalarson'):('2025-05','https://www.beltramicountymn.gov/media/wkgpj2od/town-officers-2025.pdf#page=9')}
            old=historical.get((p['role'],key(p['name'])))
            if old:p['historical']=dict(edition=old[0],url=old[1])
        if p['feed'] in ('citypanels','publicpanels','villageboards','localroutes','plainsoffices','dekalbmo','prairievillages','councilreview','jewell','harvey','meadowview','resilience','platteroll','hancock','sheridan','sunridge','heartlandia','dakotaridge','showme','suncreek','heartfield','dakotafield','sunland','heartwood','dakotaview','hoosier','civicroll','prairieview','blackhills','riverbend','sunrise','cornfield','meadow','carolina','deskroll','flintwest','tallgrass','prairiedog','seatcheck','badlands','wheat','harvest','wyoming','localroll','utica','hills','maple','valley','range','grain','summit','bluffs','canal','glacier','cedar','countyroll','dakota','prairiesky','river','uplands','trustees','frontier','illini','hawkeye','northstar','sunflower','nycheck','adirondack','counsel','countycheck','lakeside','catskill','crossroads','bluebook'):
            # Same public profile, same unit and spelling. Preserve each
            # additional office while retaining one graph node.
            extra=[{k:q[k] for k in ('role','title','url','checked')}
                   for q in primary if q['feed']==p['feed'] and q['id']==p['id'] and q['role']!=p['role']
                   and q['name'].casefold()==p['name'].casefold()]
            if extra:p['otherOffices']=extra
        if p['feed'] in ('citypanels','publicpanels','villageboards','localroutes','plainsoffices','dekalbmo','prairievillages','councilreview','jewell','harvey','meadowview','resilience','platteroll','hancock','sheridan','sunridge','heartlandia','dakotaridge','showme','suncreek','heartfield','dakotafield','sunland','heartwood','dakotaview','hoosier','civicroll','prairieview','blackhills','riverbend','sunrise','cornfield','meadow','carolina','deskroll','flintwest','tallgrass','prairiedog','seatcheck','badlands','wheat','harvest','wyoming','localroll','utica','hills','maple','valley','range','grain','summit','bluffs','canal','glacier','cedar','yearbooks','hudson','empire','gopher','sangamon','lincoln','dakota','river','trustees','illini','lakes','uplands','northstar','nycheck','adirondack','counsel','countycheck','lakeside','catskill','crossroads','bluebook'):supporting_record(b,c,p)
        if p['feed']=='prairiecities':
            supporting_record(b,c,p)
            if p.get('indexedRoll'):
                # An indexed county row cannot certify itself. Resolve only
                # a unique, role-specific match with the independent roll.
                if p.get('support'):
                    p.pop('evidence',None)
                    p['currentOffice']=True
                else:
                    p.pop('currentOffice',None)
                    p['evidence']='directory'
        if p['feed']=='localroll':
            for field in ('unitName','directoryType','printed'):p.pop(field,None)
    return chosen,other

def compose(b,c,shared):
    primary,other=candidates(b,c,shared)
    fix=b.get('edits',{}).get(c,{})
    selected={p['id']:p for p in primary if p['id'] not in fix.get('hidden',())}
    for p in fix.get('added',[]):
        selected[p['id']]=dict(p,feed='edit')
    return list(selected.values()),other

def names(b,code):
    item=b['names']['rows'].get(code,{})
    zh=b.get('edits',{}).get(code,{}).get('zh') or item.get('zh','')
    return {**item,'zh':zh}
def index(data):
    b=data.get('municipal')
    if not b:return []
    shared=county_leaders(data);out=[]
    for code,g in b['geo']['rows'].items():
        chosen,alt=compose(b,code,shared)
        out.append(dict(id=code,name=g['name'],state=g['state'],kind=g['kind'],counties=g['counties'],
                        zh=names(b,code)['zh'],count=len(chosen),leaders=sum(p['role'] in LEAD for p in chosen),
                        council=sum(board_member(p) for p in chosen),
                        manualRows=sum(bool(p.get('manual')) for p in chosen),
                        backed=sum(bool(p.get('support')) for p in chosen),
                        election=sum(p.get('evidence')=='election' for p in chosen),
                        filing=sum(p.get('evidence')=='filing' for p in chosen),
                        localContact=sum(p.get('evidence')=='directory' and not p.get('swis') for p in chosen),
                        pendingRecords=sum(bool(p.get('evidence')) for p in chosen),
                        evidenceOnly=bool(chosen) and all(p.get('evidence') in ('election','directory','filing') for p in chosen),
                        pinned=code in b.get('edits',{}),conflict=bool(alt)))
    return out
def board_member(p):
    if p['role']=='town_officer' and p.get('currentOffice') and not p.get('evidence'):
        return p['title'] in ('Township Supervisor','Township Board Chair')
    return p['role'] in BOARD and (p['role']!='deputy' or re.search('pro tem|council',p['title'],re.I) is not None)
def stats(data,items=None):
    if items is None:items=index(data)
    return dict(municipal_geo=len(items),municipal_people=sum(x['count'] for x in items),towns_with_people=sum(bool(x['count']) for x in items),
                towns_with_leaders=sum(bool(x['leaders']) for x in items),towns_with_council=sum(bool(x['council']) for x in items),
                towns_with_both=sum(bool(x['leaders'] and x['council']) for x in items))
def profile(data,c):
    b=data.get('municipal',{})
    P.require(c in b.get('geo',{}).get('rows',{}),'未找到市镇')
    primary,other=candidates(b,c,county_leaders(data))
    return dict(source=primary,alternates=other,edited=b.get('edits',{}).get(c,{}))
def edit(db,obj):
    P.checkbase(db,obj)
    data=P.current(db);c=obj['id']
    current=profile(data,c)
    edits=data['municipal'].setdefault('edits',{})
    if obj.get('reset') is True:edits.pop(c,None)
    else:
        e={}
        if obj.get('zh','').strip():e['zh']=P.clean(obj['zh'],120)
        hidden=sorted(set(obj.get('hidden',[])))
        P.require(set(hidden)<={p['id'] for p in current['source']},'基础名录已更新，请刷新')
        hidden=sorted(set(hidden)|(set(current['edited'].get('hidden',()))-{p['id'] for p in current['source']}))
        if hidden:e['hidden']=hidden
        added=[]
        for p in obj.get('added',[]):
            name=P.clean(p['name'],140)
            r=dict(name=name,title=P.clean(p['title']),role=p['role'],zh=P.clean(p['zh']) if p.get('zh') else '',
                   url=p['url'],checked=P.eastern())
            check_person(r)
            r['id']=identity(c,r)
            added.append(r)
        P.require(len(added)<=120 and len(set(p['id'] for p in added))==len(added),'补录人员重复或过多')
        if added:e['added']=added
        if e:edits[c]=e
        else:edits.pop(c,None)
        chosen,_=compose(data['municipal'],c,county_leaders(data))
        P.require(sum(p['role'] in LEAD for p in chosen)<=1,'请先隐藏原首长条目，再补录新首长')
    P.publish(db,data,'市镇档案修订 · '+c)

def public(data):
    """Expose the published roster, not conflicts/hidden entries or feed caches."""
    b=data.get('municipal')
    if not b:return data
    shared=county_leaders(data)
    from feeds import municipal_sites
    sites=b['geo'].get('siteIndex') or municipal_sites.seed()
    units={}
    for code,g in b['geo']['rows'].items():
        people,_=compose(b,code,shared)
        unit={k:g[k] for k in ('stem','name','state','counties','kind','lat','lon','aliases','subordinate','parent','consolidated') if k in g}
        unit.update(names(b,code))
        host=sites['hosts'].get(code,'')
        if re.fullmatch(r'[a-z][a-z0-9-]{1,61}[a-z0-9]\.gov',host):unit['govSite']='https://'+host+'/'
        if people:unit['people']=people
        mt=b['minutes']['rows'].get(code,[])
        if mt:
            unit['meeting']=dict(date=mt[0]['asOf'],body=mt[0]['body'],url=mt[0]['url'],names=[[p['name'],p['title']] for p in mt])
        units[code]=unit
    # Group only posts on the verified county contract and staff directories.
    from feeds.municipal_counsel import COUNTY,LIST
    contracted=[p for u in units.values() for p in u.get('people',[])
                if p['feed']=='counsel' and p['url']==COUNTY and p.get('support')
                and p['role']=='assessor' and p['title'].endswith('shared assessment service')]
    if len(contracted)>1 and len({p['name'] for p in contracted})==1:
        for p in contracted:
            p['contractSource']=LIST
            p['sharedOffices']=[q['id'] for q in contracted if q is not p]
    # Renville County publishes a separate assessor for each township.
    # Limit these links to reviewed people on that one county roster.
    roster='https://www.renvillecountynd.org/department/county-directory/'
    assignments={}
    for code,u in units.items():
        if '38075' not in u['counties'] or u['kind']!='township':continue
        for p in u.get('people',[]):
            if (p['role']=='assessor' and p['feed']=='flint' and not p.get('evidence')
                and p['url']==roster and p['name'] in ('Gabe Titus','Robin Stark','Diana Krause')):
                assignments.setdefault(p['name'],[]).append(p)
    for group in assignments.values():
        if len(group)<2:continue
        for p in group:
            p['contractSource']=roster
            p['sharedOffices']=[q['id'] for q in group if q is not p]
    # Same listing across towns requires reciprocal matches, including
    # office contact fields verified by the feed. Never match names alone.
    admins={c:p for c,u in units.items() if u['state']=='OK' for p in u.get('people',[])
            if p['feed']=='resilience' and p['role']=='flood_admin'}
    for c,p in admins.items():
        peers=[admins[x]['id'] for x in p.get('registryPeers',[]) if x in admins
               and admins[x]['name']==p['name'] and c in admins[x].get('registryPeers',[])
               and admins[x]['url']==p['url'] and admins[x]['checked']==p['checked']]
        if peers:p.update(registryOffices=peers)
    for p in admins.values():p.pop('registryPeers',None)
    # All fifteen township panels in the reviewed county workbook list
    # the same assessor. Do not link a partial, expired or changed edition.
    from feeds.municipal_sheridan import URL as sheridan_url
    assessor_posts=[p for u in units.values() if '38083' in u['counties'] and u['kind']=='township'
                    for p in u.get('people',[]) if p['feed']=='sheridan' and p['role']=='assessor'
                    and p.get('asOf')=='2026' and not p.get('evidence') and p['url']==sheridan_url]
    if len(assessor_posts)==15 and {p['name'] for p in assessor_posts}=={'Tanya Mueller'}:
        for p in assessor_posts:
            p['contractSource']=sheridan_url
            p['sharedOffices']=[q['id'] for q in assessor_posts if q is not p]
    # A reviewed assignment group is removed by the reader whenever the
    # source, membership or terms change. A name match alone is insufficient.
    clerk_posts=[p for u in units.values() if '38013' in u['counties'] and u['kind']=='township'
                 for p in u.get('people',[]) if p['feed']=='bison' and not p.get('evidence')
                 and p.get('postingGroup')=='burke-clerks-2026' and p['role'] in ('clerk','deputy_clerk')]
    if len(clerk_posts)==6 and len({(p['name'],p['url'].split('#')[0]) for p in clerk_posts})==1:
        for p in clerk_posts:
            p['contractSource']=p['url'].split('#')[0]
            p['sharedOffices']=[q['id'] for q in clerk_posts if q is not p]
    for tag in ('league','wyoming'):
        for code,group in b.get(tag,{}).get('rows',{}).items():
            for entry in group:
                if not entry.get('leagueBoard'):continue
                hits=[p for p in units[code].get('people',[]) if not p.get('evidence') and same_office(p,entry)]
                if len(hits)==1:hits[0]['leagueBoard']=entry['leagueBoard']
    # The published delegate list names one representative per town.
    # Alternates and unconfirmed identities are not linked.
    for code,group in b.get('piedmont',{}).get('rows',{}).items():
        reps=[x for x in group if x.get('policySource')]
        if len(reps)!=1:continue
        matches=[p for p in units[code].get('people',[]) if not p.get('evidence')
                 and p['role']==reps[0]['role'] and key(p['name'])==key(reps[0]['name'])]
        if len(matches)==1:matches[0]['policySource']=reps[0]['policySource']
    # A previously verified local mayor may have priority over this roster.
    # Link only a matching person in the identical municipality and office.
    for code,group in b.get('canal',{}).get('rows',{}).items():
        for seat in group:
            if seat.get('votingBody')!='DCTC':continue
            for p in units[code].get('people',[]):
                if not p.get('evidence') and same_office(p,seat):
                    p['votingBody']='DCTC'
                    p['votingSource']=seat['url']
    meta=dict(data['meta'])
    issues=set(meta.get('stale',[]))
    if any(b.get(k,{}).get('warnings') or 'municipal_'+k in issues for k in SOURCES):
        issues.add('municipal_people')
    meta['stale']=sorted(issues)
    # Keep acquisition details outside of the public page. Display only
    # public source URLs to explain a retained verification date.
    monitor=b['al'].get('monitor',{})
    retry=[u for u in b['al']['sources'] if monitor.get(u) in ('unavailable','check')]
    from feeds import township_portals
    return {**data,'meta':meta,'municipal':{'portals':township_portals.public(b['geo']),'retry':retry,'rows':units,'projections':b['geo']['projections'],'vintage':b['geo']['vintage'],
                                 'dates':{k:b[k]['checked'] for k in PARTS if k in b}}}

def unexpired(part,day,k=None):
    # No stale-cache path may extend the end of a published term.
    def current(p):
        if p.get('reviewBy',day)<day:return False
        if p.get('termMonth'):return p['termMonth']>day[:7]
        if k=='gopher' and p.get('endYear') and p['role'] not in ('mayor','council'):
            return int(p['endYear'])>int(day[:4])
        if p.get('startYear') and int(p['startYear'])>int(day[:4]):return False
        return p.get('end',day)>=day and int(p.get('endYear') or day[:4])>=int(day[:4])
    rows={key:[p for p in group if current(p)] for key,group in part['rows'].items()}
    rows={key:group for key,group in rows.items() if group}
    if not rows and part.get('rows'):return {**part,'expired':True,'rows':{}}
    return {**part,'rows':rows}

def merge(data,old,jobs,report,today):
    base=old.get('municipal',{});b=dict(base)
    for k in PARTS:
        tag='municipal_'+k
        try:
            value=jobs[k].result()
            check_part(k,value,today,b.get('geo',{}).get('rows',{}),data['counties']['geo']['rows'])
            if k in base:
                prior=base[k]
                P.require(value['checked']>=prior['checked'],'市镇核对日期回退')
                if k in REGIONAL:prior=unexpired(prior,today,k)
                P.require(len(value['rows'])>=len(prior['rows'])*(.75 if k=='minutes' else .94),'市镇名录缩减异常')
                if k=='geo':P.require(set(value['rows'])>=set(prior['rows']),'市镇代码变化需复核')
            if k in REGIONAL:value=unexpired(value,today,k)
            b[k]=value
            n=len(value['rows']) if k in ('geo','names') else sum(map(len,value['rows'].values()))
            report['feeds'][tag]=dict(asof=value['checked'],sources=value['sources'][:30],warnings=value.get('warnings',[])[:50],count=n)
        except Exception as exc:
            if k in REGIONAL:b[k]=unexpired(base.get(k) or load_part(k),today,k)
            report['feeds'][tag]={'error':str(exc)[:350] or type(exc).__name__}
    if not all(k in b for k in PARTS):return
    data['municipal']=b
    # A newly collected mayor may clash with an editorial replacement.
    # Keep the previous roster until a reviewer can reconcile the two.
    shared=county_leaders(data)
    for code,edit in b.get('edits',{}).items():
        if not edit.get('added'):continue
        occupants=[p for p in compose(b,code,shared)[0] if p['role'] in LEAD]
        if len(occupants)>1:
            for k in SOURCES:
                prior=base.get(k,{}).get('rows',{}).get(code)
                if prior:b[k]['rows'][code]=prior
                else:b[k]['rows'].pop(code,None)
            report['feeds']['municipal_'+(occupants[0]['feed'] if occupants[0]['feed'] in SOURCES else 'mayor')].setdefault('warnings',[]).append(code+' 首长与补录冲突，保留原记录')
    data['meta']['checked']['municipal_geo']=b['geo']['checked']
    data['meta']['checked']['municipal_people']=max(b[k]['checked'] for k in SOURCES)
    diff=0
    imports=0
    # The first release with per-position checkpoints adds independently
    # validated directories. Never exempt removals, edits, or later reruns.
    expanding=(base.get('offices',{}).get('rows') and not base['offices'].get('indices')
               and len(b['offices'].get('indices',{}))==99 and not b['offices'].get('warnings'))
    if base:
        lake_states={c[1:3] for c in base.get('lakes',{}).get('rows',{})}
        for c in b['geo']['rows']:
            if c not in base['geo']['rows']:continue
            def idx(package):
                return {p['id']:p for p in compose(package,c,shared)[0]}
            a,z=idx(base),idx(b)
            for pid in sorted(set(a)|set(z)):
                if pid in a and pid in z and all(a[pid].get(field)==z[pid].get(field) for field in ('name','role','district','title','end','termEnd','endYear')):continue
                action='新增' if pid not in a else '移出' if pid not in z else '变更'
                p=z.get(pid) or a[pid]
                report['changes'].append(['市镇'+action,p.get('zh',''),p['name'],p['title'],c,pid])
                # Routine term transitions are recognized only for records
                # tied to a specific election, office and statutory term.
                def transition(record,expired):
                    if expired and record.get('reviewBy',today)<today:return True
                    if expired and record.get('feed')=='gopher':
                        return bool(record.get('termMonth','9999-12')<=today[:7] or
                                    (record['role'] not in ('mayor','council') and not record.get('termMonth') and int(record.get('endYear',9999))<=int(today[:4])))
                    if expired and record.get('feed') in ('empire',*LOCAL_REPORTS) and record.get('end'):
                        return record['end']<today
                    if expired and record.get('feed') in ('prairie','gopher') and record.get('endYear'):
                        return int(record['endYear'])<int(today[:4])
                    if record.get('feed')!='north' or record.get('evidence')!='election':return False
                    day=base.get('north',{}).get('checked') or today
                    return (day<=record['end']<today if expired else day<record['since']<=today)
                turnover=(action=='移出' and transition(p,True) or action=='新增' and transition(p,False)
                          or action=='变更' and transition(a[pid],True) and transition(z[pid],False))
                initial=p['feed'] in ('states','offices',*REGIONAL) and not base.get(p['feed'],{}).get('rows')
                if p['feed']=='lakes' and c[1:3] not in lake_states:initial=True
                if turnover or action=='新增' and (initial or (expanding and p['feed']=='offices' and imports<6200)):
                    imports+=1
                diff+=1
    report['municipalChanges']=diff
    report['initialMunicipalAdditions']=imports
