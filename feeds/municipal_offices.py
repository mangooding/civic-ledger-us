"""Additional public municipal positions. Check and retain individual position indexes independently."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time
import requests
from . import municipal_directory as D

POSITIONS={
    'executive':'president',
    'manager':'city-manager town-manager city-administrator village-administrator town-administrator village-manager',
    'clerk_treasurer':'recorder-treasurer town-clerk-treasurer-3 clerk-treasurer-2 clerk-treasurer',
    'clerk':'city-clerk town-clerk municipal-clerk clerk city-secretary city-recorder',
    'treasurer':'treasurer', 'fiscal':'fiscal-officer',
    'attorney':'city-attorney town-attorney', 'judge':'municipal-court-judge municipal-judge',
    'fire_chief':'fire-chief', 'police_chief':'police-chief chief-of-police',
    'finance':'finance-director', 'works':'public-works-director',
    'deputy':'mayor-pro-tem-3 mayor-pro-tem-place-5-4 mayor-pro-tem-place-1-4',
    'council':('city-councilmember-place-1-3 city-councilmember-place-2-3 city-councilmember-place-3-3 '
               'city-councilmember-place-4-3 city-councilmember-place-5-3 city-councilmember-place-6-3 '
               'city-councilmember-place-1-2 city-councilmember-place-2-2 city-councilmember-place-3-2 '
               'city-councilmember-place-4-2 city-councilmember-place-5-2 '
               'councilmember-place-1-2 councilmember-place-2-2 councilmember-place-3-2 '
               'councilmember-place-4-2 councilmember-place-5-2 council-member-place-1-4 '
               'council-member-place-2-5 council-member-place-3-4 council-member-place-2-4 '
               'council-member-place-4-3 council-member-place-3-5 council-member-place-5-2 '
               'council-member-place-4-4 council-member-place-1-5')
}
POSITIONS.update(
    assistant_manager='assistant-city-manager deputy-city-manager assistant-town-manager deputy-town-manager',
    deputy_clerk='deputy-clerk deputy-town-clerk', court_clerk='court-clerk city-court-clerk',
    court_admin='court-administrator', engineer='city-engineer town-engineer', planning='planning-director',
    hr='human-resources-director', development='community-development-director',
    parks='parks-and-recreation-director', library='library-director',
    planning_member='planning-commissioner', chair='select-board-chair')
for family,more in {
    'attorney':'attorney solicitor law-director', 'works':'director-of-public-works',
    'finance':'director-of-finance', 'clerk_treasurer':'city-clerk-treasurer-4 town-clerk-treasurer-2',
    'judge':'city-judge chief-judge judge town-magistrate',
    'clerk':'town-secretary town-recorder',
    'council':('councilmember-district-1-5 councilmember-district-3-4 councilmember-district-2-5 '
               'council-member-place-5-3 councilmember-district-4-5 councilperson council-member-place-6-2 metro-councilmember'),
    'deputy':'mayor-pro-tem-place-3-2 councilmember-mpt mayor-pro-tem-place-4-4 mayor-pro-tem-place-2-4'
}.items():POSITIONS[family]+=' '+more
POSTS={slug:role for role,slugs in POSITIONS.items() for slug in slugs.split()}
INVALID=re.compile(r'\b(?:llc|llp|pllc|corp|law firm|attorneys?|associates|county|department|dept|authority|agency|district|'
                   r'police|chief|officers?|treasurer|financial|management|fund|ordinances?|fees?|fire|rescue|'
                   r'municipal|planning|government|information|elections?|water|land (?:use|portal|evidence)|licenses?|permits?|store|'
                   r'payments?|pay|agenda|court|dog|voter|building|form[s]?|contact|business|tax|taxes|collector|'
                   r'village|township|state|phone|font|homepage|constitutional|calendar|zoning|appeals|of|plus|'
                   r'fax|budget|bio park|development|commission|association|registration|division|county|site|'
                   r'code|pay bill|web page|staff|questions|shelter|compliance|register|vote|assistant|swears|bylaws|hours|medical|vacancies|other|log in|staff|links)\b',re.I)

def classify(slug,name,unit,g):
    if INVALID.search(name) or name.count('(')!=name.count(')') or re.search(r'\b(?:PC|INC|PA|PLC)\b',name):return
    role=POSTS[slug]
    # "President" alone may mean a board chair. Require the Illinois
    # incorporated village/town form, with a matching jurisdiction type.
    prefix=D.PREFIX.match(unit)
    exact=prefix and prefix[1].lower()==g['kind']
    if role=='executive' and not (g['state']=='IL' and exact and g['kind'] in ('village','town')):return
    if g['kind']=='township' or (g['state']=='WI' and g['kind']=='town'):
        if not exact or role not in ('clerk','treasurer','clerk_treasurer','fiscal'):return
    if prefix and not exact and prefix[1].lower()!='municipality':return
    return role

def parse(files,day,geo,previous=None):
    idx=D.lookup_index(geo)
    prior=(previous or {}).get('indices',{})
    indices={}
    merged=defaultdict(dict)
    warnings=[]
    for slug,body in files:
        old=prior.get(slug,{})
        try:
            if not body:raise ValueError('index unavailable')
            new=D.parse([(slug,body)],day,geo,classify=classify,idx=idx)
            if not new or sum(map(len,new.values()))<max(3,sum(map(len,old.values()))*.8):
                raise ValueError('incomplete index '+slug)
        except ValueError:
            if not old:raise
            new=old
            warnings.append(slug+' 读取失败，保留原记录')
        indices[slug]=new
        for code,people in new.items():
            for p in people:
                name=D.key(p['name'])
                earlier=merged[code].get(name)
                if not earlier or (earlier['role']=='council' and p['role'] in ('deputy','chair')):
                    merged[code][name]=p
    if set(indices)!=set(POSTS):raise ValueError('职位索引不完整')
    rows={code:list(entries.values()) for code,entries in sorted(merged.items())}
    clean={}
    for code,items in D.clean_rows(rows,geo,exact=True).items():
        counts=Counter(x['role'] for x in items)
        # Multiple distinct names for a singular office need a local source.
        group=[x for x in items if counts[x['role']]==1 or x['role'] in
               ('council','judge','planning_member','assistant_manager','deputy_clerk')]
        if group:clean[code]=group
    if len(clean)<6000 or sum(map(len,clean.values()))<12500 or len(warnings)==len(POSTS):
        raise ValueError('市镇部门名录大面积缺失')
    return dict(rows=clean,sources=[D.BASE+'positions/'],checked=day,indices=indices,warnings=warnings)

def refresh(previous,day):
    if (previous.get('checked')==day and set(previous.get('indices',{}))==set(POSTS)
            and not previous.get('warnings')):return previous
    geo=json.loads((D.ROOT/'data/municipal_geo.json').read_bytes())['rows']
    def fetch(slug):
        time.sleep(.65)
        try:
            r=D.get(D.BASE+'positions/'+slug+'/',timeout=(10,55))
            r.raise_for_status()
            return slug,r.content
        except (requests.RequestException,ValueError):
            return slug,None
    with ThreadPoolExecutor(2) as pool:
        return parse(pool.map(fetch,POSTS),day,geo,previous)
