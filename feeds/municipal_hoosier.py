"""Election Division certified-result flags and totals are election evidence only.

Cross-county contests use the statewide race and all reporting regions. The
office ID, subdivision, candidate, number of seats, totals and cutoff must
agree. Exclude vacancies, ties at the boundary, zero totals and write-ins.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from datetime import date
import json
import re

from .municipal_mayor import ROOT, _key, _package, _read
from .http_client import issue

PORTAL='https://enr.indianavoters.in.gov/'
PREFIX=PORTAL+'archive/'
DATES={2022:'2022-11-08',2023:'2023-11-07',2024:'2024-11-05'}
ROLES={'1002':'mayor','1014':'clerk','1001':'clerk_treasurer','1032':'council',
       '1037':'council','1030':'judge','1031':'judge','1021':'executive','1023':'board'}


def array(value):
    return value if isinstance(value,list) else [value] if value else []


def outcome(row):
    people=array(row.get('Candidates',{}).get('Candidate'))
    seats=int(row['NumofSeats'])
    if not people or not 1<=seats<=12:return []
    if any(type(p.get('TOTAL'))!=int or p['TOTAL']<0 or p.get('isWinner') not in ('T','F') for p in people):return []
    wins=[p for p in people if p['isWinner']=='T']
    floor=max([0]+[p['TOTAL'] for p in people if p['isWinner']!='T'])
    if len(wins)>seats or len({_key(p['NAME_ON_BALLOT']) for p in people})!=len(people):return []
    out=[]
    for p in wins:
        n=' '.join(p['NAME_ON_BALLOT'].split())
        if p['TOTAL']<=floor or len(n.split())<2 or len(n)>85:continue
        if re.search(r'(?i)write[ -]?in|vacant|unknown|scattering|none of|no candidate|[0-9@/<>]',n):continue
        out.append((n,p['TOTAL']))
    return out


def verified(raw,year,category):
    root=json.loads(raw)['Root']
    cat=root['OfficeCategory']
    if cat['OFFICECATEGORYID']!=category:raise ValueError('office group changed')
    area=defaultdict(list)
    for unit in array(cat['Regions']['Region']):
        f=unit.get('MAP_FIPS','')
        if not re.fullmatch('18[0-9]{3}',f):continue
        for rec in array((unit.get('RegionSummary')or{}).get('Race')):
            area[rec['OFFICEID']].append((f,rec))
    for row in array(root['StatewideSummary']['Race']):
        parts=area.get(row['OFFICEID'])
        if not parts or len({f for f,_ in parts})!=len(parts):continue
        title=' '.join(row['OFFICE_TITLE'].split())
        if re.search('vacan|unexpired|special|remainder|referendum|to fill|short term|partial term',title,re.I):continue
        if any((r['OFFICE_TITLE'],r['NumofSeats'])!=(row['OFFICE_TITLE'],row['NumofSeats']) for _,r in parts):continue
        total=Counter()
        for f,rec in parts:
            for p in array(rec.get('Candidates',{}).get('Candidate')):
                total[_key(p['NAME_ON_BALLOT'])]+=p['TOTAL']
        state={_key(p['NAME_ON_BALLOT']):p['TOTAL'] for p in array(row.get('Candidates',{}).get('Candidate'))}
        if dict(total)!=state:continue
        wins=outcome(row)
        if wins:
            yield row['OFFICEID'],title,sorted(f for f,_ in parts),wins


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_hoosier.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous.get('checked')==day and previous.get('digests')==seed['digests']:return previous
    rows=defaultdict(list)
    warnings=[]
    groups=defaultdict(list)
    for code,people in seed['rows'].items():
        for p in people:
            if p['asOf']<=day<=p['reviewBy']:groups[p['contest']].append((code,p))
    for url,pairs in sorted(groups.items()):
        if not re.fullmatch(re.escape(PREFIX)+r'202[34]General/data/OffCatC_\d{4}_A\.json',url):
            raise ValueError('unexpected election source')
        try:
            if sha256(reader(url)).hexdigest()!=seed['digests'][url]:
                warnings.append(url.split('archive/')[1]+' (edition changed)')
                continue
        except Exception as exc:
            warnings.append(url.split('archive/')[1]+' ('+issue(exc)+')')
        for c,p in pairs:rows[c].append(p)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
