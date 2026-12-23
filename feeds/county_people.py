"""County rosters, not claims of real-time incumbency. CC0: whogoverns.org/data.

Only public names, roles and source references are retained. No contact lists.
Office IDs in the source identify seats. Its person IDs are state:name slugs,
so never infer that identically named officials in different counties are one.
"""
from __future__ import annotations
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import date
import hashlib
import html
from io import StringIO, BytesIO
import re
from urllib.parse import quote, urlsplit, urlunsplit

from .http_client import get

BASE = 'https://whogoverns.org/'
FILES = ('divisions.csv', 'governments.csv', 'offices.csv', 'terms.csv')
PERSON_EXCLUDE = re.compile(
    r'[\d/@<>&;\\]|(?:\b(?:vacan(?:t|cy)|clerk|court|state|unfilled|unknown|district|'
    r'county|elections?|commissioner|tbd|vacated|unavailable|office|agency|official|'
    r'presiding|board|sheriff|contract(?:ed)?|multiple|pllc|llc|associates|polling|'
    r'partnership|services|department|vacancies|information|appointed|executive|'
    r'management|registration|and|elected|circuit|economic development|address)\b)', re.I)
ROLES = set("""governing_board election_officer prosecutor assessor court_clerk sheriff clerk
other treasurer recorder judge coroner justice_of_the_peace auditor tax_collector
county_executive registrar surveyor superintendent_of_schools probate_judge
county_counsel county_judge administrator constable highway_superintendent
public_administrator public_defender register_of_wills controller engineer
veterans_service_officer highway_commissioner drain_commissioner prothonotary
chief_probation_officer clerk_of_the_board county_librarian high_bailiff
jury_commissioner license_commissioner""".split())


def _read(url, limit=20_000_000):
    response = get(url, timeout=(10, 45))
    response.raise_for_status()
    if not 0 < len(response.content) <= limit:
        raise ValueError('County directory size outside expected range')
    return response.content


def _clean(text):
    return ' '.join(html.unescape(text).split())


def _url(text):
    text = text.strip()
    if not text or len(text)>1024 or re.search(r'[<>"\\\x00-\x1f\x7f]', text):
        return ''
    try:
        u = urlsplit(text)
        if (u.scheme not in ('http','https') or not u.hostname or u.username is not None
                or not re.fullmatch(r'[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', u.hostname)
                or u.port not in (None, 80, 443)):
            return ''
    except ValueError:
        return ''
    return urlunsplit((u.scheme, u.netloc, *(quote(s, safe='!$&()*+,;=:@/?%') for s in u[2:])))


def _rows(raw, name):
    return csv.DictReader(StringIO(raw[name+'.csv'].decode('utf-8-sig'),newline=''))


def _key(fips, source_id, seat=''):
    value = source_id if not seat else source_id + '\0' + seat
    key = hashlib.sha256(value.encode('utf-8')).hexdigest()[:20]
    return ('county-office-' if seat else 'county-') + fips + '-' + key


def _entry(fips, person, office, name, role, title, source, day):
    name = _clean(name)
    title = _clean(title)
    source = _url(source)
    if (not source or not person or not title or len(title)>160 or re.search('[<>@]',title)
            or not 2 <= len(name.split()) <= 8 or len(name)>85 or PERSON_EXCLUDE.search(name)):
        return None
    return dict(name=name, role=role, title=title, url=source, checked=day,
                id=_key(fips, person, office), personId=_key(fips, person))


def _parse(raw, day):
    year = date.fromisoformat(day).year
    counties = {r['geoid']:r for r in _rows(raw,'divisions') if re.fullmatch(r'\d{5}', r['geoid'])}
    sites, governments = {}, {}
    for g in _rows(raw,'governments'):
        fips = g['geoid']
        if fips not in counties:
            raise ValueError('County government has no corresponding FIPS')
        has_gov = counties[fips]['has_county_government']
        governments[fips] = dict(hasGov={'true':True,'false':False}.get(has_gov),
            body=_clean(g['governing_body_name']), form=g['form'], vintage=g['source_vintage'])
        url = _url(g['website_url'])
        if url:
            sites[fips] = url

    seats = {}
    for office in _rows(raw, 'offices'):
        fips = office['geoid']
        if fips not in counties:
            continue  # two-digit state FIPS includes congressional and state offices
        key = office['office_id']
        if key in seats or not key.startswith(fips+':') or office['role'] not in ROLES:
            raise ValueError('Invalid or new county office type')
        seats[key] = office
    rows = defaultdict(list)
    for r in _rows(raw,'terms'):
        key = r['office_id']
        office = seats.pop(key,None)
        if not office:
            if re.match(r'^\d{5}:', key):
                raise ValueError('County term mismatch')
            continue
        if r['status'] not in ('filled','interim'):
            continue
        end = int(r['term_end_year'] or 0)
        if end and not year <= end <= year+30:
            continue
        fips, role = office['geoid'], office['role']
        # The state roster's combined Sheriff/Coroner column is not evidence of
        # a second office in LA, which has its own Department of Medical Examiner.
        if fips=='06037' and role=='coroner' and r['person_id']=='ca:robert-g-luna':
            continue
        entry = _entry(fips, r['person_id'], key, r['person_name'], role,
                       office['title'], r['source_url'], day)
        if entry:
            if end:
                entry['endYear'] = end
            if r['status']=='interim':
                entry['interim'] = True
            if r['is_chair']=='true':
                entry['chair'] = True
            rows[fips].append(entry)
    if seats or len(governments)<3100 or len(sites)<1800:
        raise ValueError('Incomplete county source tables')
    return dict(checked=day, sources=[BASE+'data']+[BASE+'dump/'+f for f in FILES],
                rows=dict(rows), governments=governments, websites=sites)


_DIRECTORIES = {
    'AZ': 'https://azsheriffs.org/sheriffs/',
    'ME': 'https://www.mainesheriffs.org/sheriffDirectory',
    'MT': 'https://www.mspoa.org/sheriffsinmt',
    'UT': 'https://utahsheriffs.org/sheriff-directory',
    'Pima': 'https://www.pimasheriff.org/our-organization',
    'WA': 'https://www.courts.wa.gov/court_dir/courtdirectory.pdf',
}

# County directories which do not permit machine ingestion. Retain their
# independent observation date until superseded by a full machineable record.
_DATED = {
    '04023': ('David Hathaway','https://www.santacruzcountyaz.gov/m/directory/employee?eid=373'),
    '23021': ('Robert Young','https://www.piscataquis.us/sheriff/sheriffs-office/'),
    '49003': ('Kevin Potter','https://www.boxeldercountyut.gov/m/directory/employee?eid=6'),
    '49051': ('Jared Rigby','https://www.wasatchsheriff.gov/sheriffrigby'),
}
_LA_BOARD = 'https://bos.lacounty.gov/executive-office/about-us/board-of-supervisors/'
_LA_CEO = 'https://ceo.lacounty.gov/meet-joseph-m-nicchitta/'


def _local_board():
    s = _read(_LA_BOARD,2_000_000).decode('utf8')
    roster = re.findall(r'<span>(First|Second|Third|Fourth|Fifth) District</span></h6>'
                        r'[\s\S]{1,1500}?<h4 class="card-title">([^<]{2,70})</h4>',s)
    if len(roster)!=5 or len(dict(roster))!=5:
        raise ValueError('Incomplete Los Angeles board')
    return roster


def _apply_la(bundle, previous, day, future):
    items = bundle['rows'].get('06037',[])
    # A dated local appointment supersedes the state annual roster's old CEO.
    for index, item in enumerate(items):
        if day>='2026-12-23' and item['role']=='administrator' and item['name']=='Fesia Davenport':
            items[index] = _entry('06037','local:joseph m. nicchitta','administrator',
                'Joseph M. Nicchitta','administrator','Chief Executive Officer',_LA_CEO,'2026-12-23')
    try:
        board = [_entry('06037','local:'+_clean(name).casefold(),'governing_board:'+district,
                       name,'governing_board','Board of Supervisors · '+district+' District',
                       _LA_BOARD,day) for district,name in future.result()]
        if not all(board):
            raise ValueError('Invalid Los Angeles board')
    except Exception as exc:
        bundle['warnings'].append(f'洛杉矶县监事会未刷新 ({type(exc).__name__})')
        board = [item.copy() for item in previous.get('rows',{}).get('06037',[])
                 if item['url']==_LA_BOARD]
    # Never reintroduce the superseded annual roster if the live page is down.
    bundle['rows']['06037'] = board + [p for p in items if p['role']!='governing_board']
    bundle['sources'] += [_LA_BOARD,_LA_CEO]


def _wa_clerks(raw, lookup, previous):
    # Only the 17 gaps in the aggregated roster are needed. Cache a match to
    # this exact PDF so a normal refresh doesn't need a PDF parser installed.
    digest = hashlib.sha256(raw).hexdigest()
    if digest == previous.get('waDigest'):
        found = {fips:r['name'] for fips,group in previous['rows'].items() for r in group
                 if r['url']==_DIRECTORIES['WA']}
        if found:
            return found
    if digest == 'dc792d1a44a0d04bdd570a0700b099de7308728c2d782032bcd5e4794c84dc7f':
        return {
            '53003':'McKenzie A Campbell','53007':'Martin D Young','53011':'Scott G Weber',
            '53015':'Staci L Myklebust','53021':'Michael J Killian','53023':'Marie M Gormsen',
            '53025':'Kimberly A Allen','53027':'Kym R Foster','53031':'Amanda L Hamilton',
            '53041':'Scott A Tinney','53043':'Traci A Gants','53045':'Charles G Rhodes',
            '53057':'Melissa A Beaton','53059':'Grace D Cross','53063':'Timothy W Fitzgerald',
            '53065':'Michelle M Gagnon-Enright','53071':'Kathy A Martin'}
    if not raw.startswith(b'%PDF') or len(raw)>4_000_000:
        raise ValueError('Unexpected WA directory format')
    from pypdf import PdfReader  # optional, only for a changed source
    found = {}
    current = None
    for page in PdfReader(BytesIO(raw)).pages[:160]:
        for line in page.extract_text().splitlines():
            line = _clean(line)
            if re.fullmatch(r'[A-Z ]+ COUNTY',line):
                current = lookup.get(('WA',line.lower()))
            elif current and (m:=re.match(r'^([^,]{2,70}), County Clerk\b',line)):
                found[current] = m[1]
                current = None
    if len(found)<32:
        raise ValueError('WA county clerk coverage decreased')
    return found


def _state_roster(code, lookup, previous):
    raw = _read(_DIRECTORIES[code])
    if code=='WA':
        return _wa_clerks(raw,lookup,previous), hashlib.sha256(raw).hexdigest()
    s = raw.decode('utf-8').replace(r'\"','"')
    if code=='AZ':
        records = [(c,n) for n,c in re.findall(r'class="sheriff-name"[^>]*>([^<]+)</div>\s*'
            r'<div class="sheriff-county"[^>]*>([^<]+)', s)]
    elif code=='UT':
        records = [(c,n) for n,c in re.findall(r'<h4 class="card-title">Sheriff ([^<]+)</h4>'
            r'[\s\S]{0,270}?class="field-value [^"]*">([^<>]+ County)</span>',s)]
    elif code=='MT':
        pairs = re.findall(r'''"title":"([^"]+ County) Sheriff's Office","jobtitle":"(.{1,180}?)","''',s)
        records = [(c.replace(r'\u0026','and'), n.split(r'\u0026')[0].replace(r'\\"','"'))
                   for c,n in pairs]
    elif code=='ME':
        records = re.findall(r'"([^"]+ County)":\[\{"header":"[^"]+","id":"[^"]+","title":"([^"]+)"', s)
    elif code=='Pima':
        records = [('Pima County',n) for n in re.findall(r'<strong>Sheriff ([^<]{3,65})</strong>', s)]
    else:
        raise ValueError('Unknown local directory')
    found = {}
    for county, name in records:
        fips = lookup.get(('AZ' if code=='Pima' else code,_clean(county).lower()))
        if not fips or fips in found:
            raise ValueError('Unmatched or ambiguous county')
        found[fips] = _clean(name)
    if len(found)<{'AZ':13,'ME':16,'MT':56,'UT':27,'Pima':1}[code]:
        raise ValueError('Incomplete sheriff directory')
    return found, None


def _supplement(bundle, previous, day):
    previous = previous or {}
    rows, warnings = bundle['rows'], []
    lookup = {(state,name.lower()):fips for fips,(state,name) in bundle['manifest']['keys'].items()}
    entries = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        la = pool.submit(_local_board)
        tasks = {pool.submit(_state_roster,k,lookup,previous):k for k in _DIRECTORIES}
        for future in as_completed(tasks):
            code = tasks[future]
            try:
                roster, digest = future.result()
                if digest:
                    bundle['waDigest'] = digest
                entries[code] = roster
            except Exception as exc:
                # A failed optional directory must not prevent other states
                # from publishing or move the previous observation date.
                warnings.append(f'{code} 县级补录来源未刷新 ({type(exc).__name__})')
                for fips, group in previous.get('rows',{}).items():
                    for item in group:
                        if item['url']==_DIRECTORIES[code] and not rows.get(fips):
                            rows[fips]=[item.copy()]
    for code, source in _DIRECTORIES.items():
        role, title = ('court_clerk','County Clerk') if code=='WA' else ('sheriff','Sheriff')
        for fips, name in entries.get(code,{}).items():
            if rows.get(fips):
                continue
            interim = name.startswith('Interim Sheriff ')
            name = re.sub('^(Interim )?Sheriff ', '', name)
            item = _entry(fips,'local:'+name.casefold(),role,name,role,title,source,day)
            if item:
                if interim:
                    item['interim'] = True
                rows[fips] = [item]
    for fips,(name,source) in _DATED.items():
        if rows.get(fips) or day<'2026-12-23':
            continue
        item = _entry(fips,'local:'+name.casefold(),'sheriff',name,'sheriff','Sheriff',
                      source,'2026-12-23')
        if item:
            rows[fips] = [item]
    bundle['warnings'] = sorted(warnings)
    _apply_la(bundle,previous,day,la)
    bundle['sources'] += list(_DIRECTORIES.values()) + [p[1] for p in _DATED.values()]
    bundle['rows'] = dict(sorted(rows.items()))
    return bundle


def _validate(bundle, previous):
    rows = bundle['rows']
    old_rows = (previous or {}).get('rows',{})
    size = sum(map(len, rows.values()))
    old_size = sum(map(len, old_rows.values()))
    if (len(rows) < max(2850, len(old_rows)*.97) or size < max(25000,old_size*.90)
            or size != len({p['id'] for county in rows.values() for p in county})):
        raise ValueError('Invalid or incomplete county officeholder roster')
    return bundle


def refresh(previous, day):
    """Build a coherent snapshot or raise, leaving the last published one intact."""
    raw = {}
    manifest = _read(BASE+'dump/CHECKSUMS.txt', 50_000).decode('utf-8')
    hashes = {name:checksum for checksum,name in
              re.findall(r'^([0-9a-f]{64})\s+(\S+)',manifest,re.M)}
    if not set(FILES).issubset(hashes):
        raise ValueError('Incomplete WhoGoverns checksum manifest')
    version = [hashes[name] for name in FILES]
    prev = previous or {}
    cache = prev.get('manifest') or {}
    if (cache.get('version') == version and cache.get('schema') == 1 and cache.get('keys')
            and prev.get('checked','')[:4] == day[:4]):
        # Verify the publisher's release every day. The extra state sources
        # are independent, so their dates are never advanced by this shortcut.
        extra = set(_DIRECTORIES.values()) | {s for n,s in _DATED.values()} | {_LA_BOARD}
        rows = {fips:[dict(row,checked=day) for row in group if row['url'] not in extra]
                for fips,group in prev['rows'].items()}
        for item in rows.get('06037',[]):
            if item['url']==_LA_CEO:
                item['checked']='2026-12-23'
        bundle = dict(checked=day,sources=[BASE+'data']+[BASE+'dump/'+f for f in FILES],
                      rows={k:v for k,v in rows.items() if v},manifest=cache,
                      websites=prev['websites'],governments=prev['governments'])
    else:
        for name in FILES:
            raw[name] = _read(BASE+'dump/'+name)
            if hashlib.sha256(raw[name]).hexdigest()!=hashes[name]:
                raise ValueError('WhoGoverns publication mismatch: '+name)
        bundle = _parse(raw,day)
        lookup = {d['geoid']:[d['state_abbr'],d['full_name']]
                  for d in _rows(raw,'divisions')
                  if len(d['geoid'])==5 and d['state_abbr'] in _DIRECTORIES}
        bundle['manifest'] = dict(version=version, schema=1, keys=lookup)
    return _validate(_supplement(bundle, previous, day), previous)
