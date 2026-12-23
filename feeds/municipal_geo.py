"""US municipalities from 2025 Census geography, not a point-in-polygon lookup.

p = Census place; for eight consolidated cities use their full CONCIT code.
s = county subdivision; c = county-equivalent municipality.
Census 157 parts include every county served; the representative point can
fall in only one of them. No CDP or inactive charter is treated as a city.
"""
import csv
from collections import defaultdict
from datetime import date
from io import BytesIO, StringIO
import math
import re
from zipfile import ZipFile

from . import county_geo

_GAZ = 'https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_{}_national.zip'
SOURCES = [_GAZ.format(k) for k in ('place','cousubs','counties')] + [
    'https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025.csv',
    'https://www2.census.gov/geo/tiger/GENZ2025/shp/cb_2025_us_county_5m.zip',
    'https://www2.census.gov/geo/tiger/TIGER2025/COUSUB/tl_2025_60_cousub.zip',
    'https://www2.census.gov/geo/tiger/TIGER2025/COUSUB/tl_2025_66_cousub.zip',
]
DOCS = [
    'https://www2.census.gov/programs-surveys/popest/technical-documentation/file-layouts/2020-2025/SUB-EST2025.pdf',
    'https://www.census.gov/library/reference/code-lists/functional-status-codes.html',
]
# Census uses a balance feature (FUNCSTAT F) for cartography of a
# consolidated government. These are useful additional search terms.
ALIASES = {
    '1303436':['Athens','Athens-Clarke County'],
    '1304200':['Augusta','Augusta-Richmond County'],
    '1349008':['Macon'], '1321017':['Cusseta'], '1332528':['Georgetown'],
    '2028410':['Tribune'], '2146027':['Lexington'],
    '2148003':['Louisville','Louisville Metro'], '3011390':['Butte'],
    '3001675':['Anaconda'], '4732742':['Hartsville'],
    '4744382':['Lynchburg'], '4752004':['Nashville'],
    '3651000':['New York City','NYC'], '1150000':['Washington, D.C.','District of Columbia']
}


def _gazetteer(payload):
    with ZipFile(BytesIO(payload)) as z:
        content=county_geo._read(z,'.txt')
    return csv.DictReader(StringIO(content.decode('utf-8-sig')),delimiter='|')


def _point(rings):
    """Interior marker for MP, outside the coverage of the national gazetteer."""
    ring=max(rings,key=lambda ring:abs(sum(x*yy-y*xx for (x,y),(xx,yy) in zip(ring,ring[1:]))))
    ys=[y for x,y in ring]
    y=(min(ys)+max(ys))/2
    xs=sorted(x+(y-a)*(xx-x)/(b-a) for (x,a),(xx,b) in zip(ring,ring[1:]) if (a<=y<b or b<=y<a))
    _,x=max((r-l,(r+l)/2) for l,r in zip(xs[::2],xs[1::2]))
    return dict(INTPTLAT=y, INTPTLONG=x)


def _county_info(payload):
    coords=defaultdict(list)
    counties={}
    mp={}
    with ZipFile(BytesIO(payload)) as z:
        for r,rings in zip(county_geo._table(z),county_geo._polygons(z),strict=True):
            st,code=r['STUSPS'],r['GEOID']
            counties[code]=st
            coords[st].extend(p for ring in rings for p in ring)
            if st=='MP':
                mp[code]=dict(NAME=r['NAMELSAD'],USPS=st, **_point(rings))
    # Same state projection as county_geo._view, before integer rounding.
    projections={}
    for st, points in coords.items():
        xs,ys=zip(*points)
        west,north=min(xs),max(ys)
        aspect=math.cos(math.radians((north+min(ys))/2))
        scale=1024/max((max(xs)-west)*aspect,north-min(ys))
        projections[st]=[west,north,aspect,scale]
    return counties,mp,projections


def _build(inputs,day):
    table,mcd,cgs,popfile,boundary,american_samoa,guam=inputs
    counties,mp,projections=_county_info(boundary)
    parts=defaultdict(set)
    cons={}
    balances={}
    merged_counties=set()
    mcd_parts=defaultdict(set)
    for r in csv.DictReader(StringIO(popfile.decode('cp1252'))):
        state=r['STATE']
        county=state+r['COUNTY']
        place=state+r['PLACE']
        city=state+r['CONCIT']
        level=r['SUMLEV']
        if level=='157':
            parts[place].add(county)
        elif level=='170':
            cons[city]=r['NAME']
        elif level=='172' and r['FUNCSTAT']=='F':
            balances[place]=city
        elif level=='050' and r['FUNCSTAT']=='C':
            merged_counties.add(county)
        elif level=='071' and r['FUNCSTAT'] in 'ABF':
            mcd_parts[county+r['COUSUB']].add(place)
    rows={}
    def add(key,g,codes,name=None,**extras):
        name=name or g['NAME']
        suffix=re.search(r' (?:city and borough|charter township|city|town|township|borough|municipality|village|plantation|corporation|consolidated government|unified government|urban county|metropolitan government|metro government|Municipio|Municipality)$',name)
        stem=name[:suffix.start()] if suffix else name
        kind=suffix.group(0).strip().lower() if suffix else 'city'
        if kind in ('corporation','municipio','municipality'):kind='municipality'
        elif kind=='charter township':kind='township'
        elif ' ' in kind:kind='city'
        if name.startswith('Township '):kind='township'
        if name=='Princeton':kind='municipality'
        if not (codes and key not in rows and all(counties[c]==g['USPS'] for c in codes)):
            raise ValueError('Invalid municipal county coverage '+key)
        if key[0]=='p' and key[1:] in ALIASES:
            extras['aliases']=ALIASES[key[1:]]
        rows[key]=dict(name=name,stem=stem,state=g['USPS'],counties=sorted(codes),kind=kind,
                       lat=round(float(g['INTPTLAT']),6),lon=round(float(g['INTPTLONG']),6),**extras)

    for p in _gazetteer(table):
        code=p['GEOID']
        if code in balances:
            full=balances[code]
            add('p'+full,p,parts[code],cons[full],consolidated=True,balance=code)
        elif p['FUNCSTAT'] in ('A','B') or code=='1150000':
            extra={}
            if p['FUNCSTAT']=='B':extra['partialConsolidation']=True
            if code=='1150000' or any(c in {'24510','29510','32510'} or c.startswith('51') and int(c[2:])>=500 for c in parts[code]):
                extra['countyEquivalent']=True
            add('p'+code,p,parts[code],**extra)
    # Do not assign the county's consolidated status to smaller independent
    # municipalities located inside a merged county, e.g. Atlantic Beach.
    merged={c:[] for c in merged_counties}
    for key,r in rows.items():
        for c in r['counties']:
            if c in merged:merged[c].append(key)
    for code,keys in merged.items():
        key={'12031':'p1235000','20209':'p2036000'}.get(code)
        if not key:
            selected=[k for k in keys if rows[k].get('balance')]
            key,=selected or keys
        if key not in keys:raise ValueError('Missing consolidated city '+code)
        rows[key].update(consolidated=True,countyEquivalent=True)
    for sub in _gazetteer(mcd):
        code,status=sub['GEOID'],sub['FUNCSTAT']
        if status=='C':
            # A consolidated subdivision has the same officials as its containing
            # place. Keep that alternate geography without creating a second town.
            matches=['p'+balances.get(p,p) for p in mcd_parts[code] if 'p'+balances.get(p,p) in rows]
            # Milford Town also contains the separate Woodmont Borough.
            if len(matches)>1:
                matches=[key for key in matches if rows[key].get('balance')]
            if len(matches)!=1:raise ValueError('Unresolved consolidated township '+code)
            rows[matches[0]].setdefault('mergedSubdivisions',[]).append(code)
            continue
        if status not in ('A','B','G'):continue
        extra={}
        if status=='G':
            extra['subordinate']=True
            if sub['USPS']=='NY':extra['parent']='p3651000'
        elif status=='B':extra['partialConsolidation']=True
        add('s'+code,sub,[code[:5]],**extra)
    for c in _gazetteer(cgs):
        code=c['GEOID']
        if c['USPS']=='PR':
            add('c'+code,c,[code],countyEquivalent=True)
        elif code=='15003':
            add('c'+code,c,[code],'Honolulu city',countyEquivalent=True,consolidated=True)
    for code,c in mp.items():
        add('c'+code,c,[code],countyEquivalent=True)
    for st,payload in [('AS',american_samoa),('GU',guam)]:
        with ZipFile(BytesIO(payload)) as z:
            for record in county_geo._table(z):
                code=record['GEOID']
                if st=='AS' and record['FUNCSTAT']!='A':continue
                # Guam's municipalities elect mayors under territorial authority,
                # but Census does not classify them as general-purpose governments.
                if st=='GU' and record['LSAD']!='37':continue
                g=dict(NAME=record['NAMELSAD'],USPS=st,INTPTLAT=record['INTPTLAT'],INTPTLONG=record['INTPTLON'])
                add('s'+code,g,[code[:5]])
                unit=rows['s'+code]
                unit['stem']=record['NAME']
                if st=='GU':unit.update(subordinate=True,kind='municipality')
                else:unit['kind']='county'
    if (len(counties)!=3235 or len(rows)!=37363 or len(balances)!=8
            or set(rows['p3651000']['counties'])!={'36005','36047','36061','36081','36085'}):
        raise ValueError(f'Unexpected coverage, {len(rows)} Census municipalities')
    return dict(rows=dict(sorted(rows.items())),checked=day,vintage=2025,sources=SOURCES+DOCS,projections=projections)


def refresh(previous, day):
    """Check slow-changing annual reference files every 28 days."""
    day=date.fromisoformat(day).isoformat()
    if previous and previous.get('sources')==SOURCES+DOCS and previous.get('checked'):
        age=(date.fromisoformat(day)-date.fromisoformat(previous['checked'])).days
        if 0<=age<28:return previous
    inputs=[county_geo._get(url)[0] for url in SOURCES]
    return _build(inputs,day)
