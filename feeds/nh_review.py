"""NH county convention membership under RSA 24:1 and the seat table in RSA 662:5.

The reviewed snapshot crosswalk binds alternate WhoGoverns names to specific
Open States UUIDs, districts and House profiles. No fuzzy matching at runtime.
The raw county projection is kept out of the public site, for checksum cache hits.
"""
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
import json
import re
import tarfile

import yaml

from .county_people import _entry, _key
from .http_client import get

BASE = json.loads((Path(__file__).resolve().parents[1]/'data'/'nh_conventions.json').read_bytes())
COUNTIES = {name: f'33{2*i+1:03d}' for i, name in enumerate(sorted(BASE['seats']))}
SEATS = {f'{c} {i}': n for c, counts in BASE['seats'].items() for i,n in enumerate(counts, 1)}
HOUSE = 'https://gc.nh.gov/house/members/member.aspx?'
LIST = 'https://gc.nh.gov/downloads/members.txt'
TITLE = 'County Convention Member'
REPO = 'https://github.com/openstates/people/tree/{}/data/nh/legislature'
YORK = '15ab5cb8-4d5d-4f71-9042-80779fbb8a76'
SHERMAN = 'eb2cdf48-8379-4ed3-9810-c10f63514ba8'


def _require(condition, reason):
    if not condition:
        raise ValueError('NH: '+reason)


def _roster(day, ref='refs/heads/main'):
    """Read only current NH lower-chamber offices from an in-memory public archive."""
    res = get('https://codeload.github.com/openstates/people/tar.gz/'+ref, timeout=(10, 55))
    res.raise_for_status()
    _require(len(res.content) < 25_000_000, 'archive size')
    members = []
    with tarfile.open(fileobj=BytesIO(res.content), mode='r:gz') as tar:
        commit = tar.pax_headers.get('comment','')
        _require(re.fullmatch(r'[0-9a-f]{40}', commit), 'archive revision')
        for entry in tar:
            if not entry.isfile() or not re.fullmatch(r'[^/]+/data/nh/legislature/[^/]+\.yml',entry.name):
                continue
            _require(entry.size < 250_000, 'member file size')
            obj = yaml.safe_load(tar.extractfile(entry))
            active = [r for r in obj['roles'] if r['type']=='lower' and
                      r['jurisdiction']=='ocd-jurisdiction/country:us/state:nh/government'
                      and str(r.get('start_date') or '') <= day < str(r.get('end_date') or '9999')]
            if not active:
                continue
            _require(len(active)==1, 'multiple active districts')
            urls = {r['url'] for k in ('links','sources') for r in obj.get(k,[]) if r['url'].startswith(HOUSE)}
            profiles = {u[len(HOUSE):] for u in urls}
            preferred = {p for p in profiles if p.startswith('pid=')} or profiles
            uid = obj['id'].removeprefix('ocd-person/')
            # A historical source for Lucius points to Christine. Use his own profile.
            if uid=='4854b313-26e5-49a3-8095-76298f96ced3' and preferred=={'pid=11641','pid=9874'}:
                preferred = {'pid=9874'}
            _require(len(preferred)==1, 'ambiguous public profile')
            members.append(dict(uuid=uid, name=obj['name'], district=active[0]['district'],
                                profile=preferred.pop()))
    return commit, members


def _boards(bundle):
    return [(code,row) for code in COUNTIES.values() for row in bundle['rows'].get(code,[])
            if row['role']=='governing_board']


def _crosscheck(raw, members, day):
    _require(len(SEATS)==203 and len(members)==400 and Counter(p['district'] for p in members)==SEATS,
             'state House seat distribution')
    for key in ('profile','uuid'):
        _require(len({p[key] for p in members})==400, 'duplicate '+key)
    baseline = {p['uuid']:p for p in BASE['members']}
    names = defaultdict(set)
    required = set()
    people = {}
    for p in members:
        uid = p['uuid']
        _require(re.fullmatch(r'[0-9a-f-]{36}',uid) and re.fullmatch(r'(?:pid|member)=\d+',p['profile']),
                 'invalid profile')
        code = COUNTIES[p['district'].split()[0]]
        people[uid] = (code,p)
        names[code,p['name']].add(uid)
        prior = baseline.get(uid)
        if prior and all(prior[k]==p[k] for k in ('name','district','profile')):
            if prior.get('countyName'):
                names[code,prior['countyName']].add(uid)
            else:
                continue  # specific gaps reviewed against named profiles in the pinned release
        required.add(uid)
    matched = {}
    stale = duplicates = 0
    for code,row in raw:
        _require(row['title']==TITLE and row['url']==LIST and not row.get('interim'), 'county source changed')
        candidates = names[code,row['name']]
        if (not candidates and code=='33001' and row['name']=='Sheri Minor' and
                row['personId']==_key(code,'nh:sheri-minor') and '2026-12-02'<=day<'2028-12-01'):
            stale += 1
            _require(stale==1, 'unexpected expired term')
            continue
        _require(len(candidates)==1, 'unresolved county identity')
        uid, = candidates
        if uid in matched:
            duplicates += 1
            _require(duplicates==1 and uid==YORK and row['personId']==matched[uid]['personId']
                     ==_key('33013','nh:cody-w-york'), 'unresolved duplicate')
        else:
            matched[uid] = row
    _require(required<=matched.keys(), 'missing independent county evidence')
    result = defaultdict(list)
    for uid,(code,p) in sorted(people.items(),key=lambda item:item[1][1]['name']):
        name = 'Rory Lovett Sherman' if uid==SHERMAN else p['name']
        district = p['district']
        row = _entry(code, 'openstates:'+uid, 'convention:'+district, name, 'governing_board',
                     f'{TITLE} · State Representative · {district}', HOUSE+p['profile'], day)
        _require(row, 'invalid county office')
        if uid in matched:
            row['personId'] = matched[uid]['personId']
        row.update(nhDistrict=district, nhOpenStatesID=uid)
        result[code].append(row)
    _require(len({r['personId'] for group in result.values() for r in group})==400, 'duplicate identity')
    return result, dict(counties=len(result), districts=len(SEATS), seats=len(members), matched=len(matched),
                        supplemented=len(members)-len(matched), expired=stale, duplicates=duplicates)


def offline(bundle):
    """Install the reviewed NH county extract alongside the older national release."""
    if bundle['checked']!=BASE['checked']:return
    for code in COUNTIES.values():
        bundle['rows'][code]=[r for r in bundle['rows'][code] if r['role']!='governing_board']
    for office,person,name in BASE['countySeats']:
        code=office[:5]
        bundle['rows'][code].append(_entry(code,person,office,name,'governing_board',TITLE,LIST,BASE['checked']))
    # The bundled national checksums do not cover the later NH county extract.
    bundle['manifest']={}
    reconcile({},bundle)
    _require(bundle['nhReview'].get('seats')==400, 'offline review')


def reconcile(previous, current, day=None):
    """Apply before localities.merge. Only a dated online refresh can fetch data."""
    prior = previous.get('nhReview',{})
    checked = current['checked']
    raw = _boards(current)
    if not raw and not _boards(previous):
        return
    try:
        _require((day or checked)==checked and checked>=BASE['checked'], 'source date')
        if any('nhDistrict' in row for _,row in raw):
            _require(len(raw)==400 and all('nhDistrict' in row for _,row in raw)
                     and current.get('manifest',{}).get('version')==previous.get('manifest',{}).get('version'),
                     'unexpected county cache')
            raw = prior['raw']
        if checked==BASE['checked']:
            commit, members = BASE['commit'], BASE['members']
        else:
            _require(day, 'no offline snapshot for this date')
            commit, members = _roster(day)
        groups, stats = _crosscheck(raw,members,checked)
        for code, items in groups.items():
            current['rows'][code] = [r for r in current['rows'].get(code,[]) if r['role']!='governing_board'] + items
        sources = [REPO.format(commit),*list(BASE['sources'].values())[:2]]
        current['sources'] = list(dict.fromkeys(sources+current['sources']))
        current['nhReview'] = dict(checked=checked,commit=commit,sources=sources,raw=raw,**stats)
    except Exception as exc:
        # Preserve timestamps and retry from the original county release after any failure.
        for code in COUNTIES.values():
            if code in previous['rows']:
                current['rows'][code] = previous['rows'][code]
            else:
                current['rows'].pop(code,None)
        current['manifest'] = {}
        current['nhReview'] = {**prior,'held':True}
        current.setdefault('warnings',[]).append('NH: previous roster retained · '+str(exc)[:100])


def pending_changes(old,data,changes):
    """Leave the audit report intact. Only the validated convention is exempt from bulk review."""
    current = data['counties']['people']
    review = current.get('nhReview',{})
    if review.get('held'):
        meta = data['meta']
        meta['heldCountyStates'] = sorted(set(meta.get('heldCountyStates',[]))|{'33'})
        meta['review'] = sorted(set(meta.get('review',[]))|{'county_people'})
        return changes
    if review.get('checked')!=current.get('checked') or review.get('seats')!=400:
        return changes
    boards = _boards(current)
    if Counter(r.get('nhDistrict') for _,r in boards)!=SEATS:
        return changes
    approved = {(c,r['id']) for c,r in boards}
    approved.update((c,r['id']) for c,r in _boards(old['counties']['people'])
                    if 'nhDistrict' in r or (r['url']==LIST and r['title']==TITLE))
    return [r for r in changes if not (r[0].startswith('县级') and (r[4],r[5]) in approved)]


def verify_snapshot():
    """Reproduce the checked-in roster independently of today's live sources."""
    commit, members = _roster(BASE['checked'], BASE['commit'])
    _require(commit==BASE['commit'], 'pinned commit mismatch')
    expected = {p['uuid']:{k:v for k,v in p.items() if k!='countyName'} for p in BASE['members']}
    _require({p['uuid']:p for p in members}==expected, 'roster differs from reviewed snapshot')
    _require(Counter(p['district'] for p in members)==SEATS, 'district table mismatch')
    print(commit, BASE['checked'], len(COUNTIES), 'counties', len(SEATS), 'districts', len(members), 'members')


if __name__=='__main__':
    verify_snapshot()
