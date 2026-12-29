"""Public research links. Neither a portal nor a link is evidence of office."""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import html
import re
import time
from urllib.parse import urljoin,urlsplit

from .municipal_direct import page
from . import election_guides, county_documents, nebraska_budgets
from .municipal_mayor import ROOT, _plain, _key


@lru_cache(maxsize=1)
def catalog():
    return json.loads((ROOT/'data/township_sources.json').read_bytes())


def shortlist(host,raw,origin=None):
    candidates={}
    for href,label in re.findall(r'''(?is)<a\s[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',raw.decode('utf8','replace')):
        label=_plain(label)
        if len(label)>70 or not re.search(r'(?i)\b(?:township(?:s| officials| officers| trustees)?|trustees|officeholders?|county yearbook|town officers|public officials|municipal officials|city officials|town boards?|municipal directory|elected officials|county directory|blue book|board of elections|election department)\b',label):continue
        if re.search(r'(?i)202[0-3]|precinct|support|propert|assess|budget|bid|news|funding|tax|sale|zoning|meeting|maps?|records request|forms?|school|drainage|boundar|minutes|notices?|permit|job|emergen|agenda|application|sample ballot|roads?|training|reports?|court|public hearing',label):continue
        path=html.unescape(href).strip()
        if not path or 'tourism' in path.lower() or path.startswith(('#','?','../')):continue
        url=urljoin(origin or 'https://'+host+'/',path).partition('#')[0]
        if len(url)>248 or not re.fullmatch(r'https://[A-Za-z0-9./_%~?&=,+!-]+',url):continue
        target=urlsplit(url)
        if target.netloc not in (host,'www.'+host) or target.path=='/' or url==origin:continue
        candidates[url]=bool(re.search('township|municipal|town boards?',label,re.I))
    return sorted(candidates,key=lambda u:(not candidates[u],len(u)))[:2]


CLERK_HOSTS={
    '18165':'vermilliongov.us',
    '19053':'decaturcountyia.municipalone.com',
    '19087':'henry.county.iowa.sites.gmdsolutions.net',
    '19089':'howard.county.iowa.sites.gmdsolutions.net',
    '19111':'leecounty.org',
    '19121':'madison.county.iowa.sites.gmdsolutions.net',
    '19129':'millscoia.us',
    '20005':'atchisoncountyks.org',
    '20095':'kingmancoks.org',
    '20145':'pawneecountykansas.com',
    '20147':'phillipscountyks.org',
    '20151':'ks-prattcounty.civicplus.com',
    '20171':'scottcountyks.com',
    '20207':'woodson-county.cichosting.com',
    '38023':'dividecountynd.hosted.civiclive.com',
    '39019':'carrollcountyohio.us',
    '39047':'fayette-co-oh.com',
    '39051':'fultoncountyoh.com',
    '39081':'jeffersoncountyengineer.com',
    '39095':'lucascountyengineer.org',
    '39153':'summitengineer.net',
    '39167':'washingtongov.org',
    '46127':'unioncountysd.org',
    '17149':'pikecountyil.org','20013':'brcoks.org','20019':'chautauquacountyks.com',
    '20033':'comanchecoks.org','20047':'edwardscountyks.org','20123':'mitchellcountykansas.com',
    '20143':'ottawa-county.cichosting.com','20145':'pawneecountykansas.org',
    '20089':'jewellcountykansas.net',
    '29063':'dekalbcountymo.com',
    '39005':'ashlandcountyoh.us',
    '38021':'dickeynd.com',
    '38029':'emmonsnd.com',
    '38081':'sargentnd.com',
    '39037':'mydarkecounty.com',
    '39105':'meigsengineer.org'
}


def check_secondary(index, day, fetch=page):
    """Test other publicly listed government routes. Do not infer a person."""
    targets=set(index.get('unreadable',[]))
    if not targets:return dict(index,secondary={})
    routes=json.loads((ROOT/'data/county_routes.json').read_bytes())
    counties=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    previous=index.get('secondary',{})
    if fetch is page:
        index=check_office_guides(index,day)
        index=county_documents.refresh(index,day)
    def check(f):
        prior=previous.get(f,{})
        if prior.get('date')==day and (prior.get('status')=='found' and prior.get('url') in routes[f] or prior.get('routes')==routes[f]):return prior
        result={'date':day,'status':'no_candidate','routes':routes[f]}
        for url in routes[f]:
            host=urlsplit(url).hostname.removeprefix('www.')
            county=counties[f]
            # Non-government suffixes must be the county's own catalogued
            # domain or one of its reviewed replacement clerk offices.
            canonical=urlsplit(catalog()['scan'].get(f,'')).hostname
            local=canonical and host==canonical.removeprefix('www.')
            if host==CLERK_HOSTS.get(f):local=True
            if f=='39129' and host=='pickaway.org' and urlsplit(url).path=='/':local=True
            if re.search('twp|township',host):continue
            if (not re.fullmatch(r'https://[A-Za-z0-9./_%~!-]+(?:\?(?:id=\d+&catid=\d+|catid=\d+&id=\d+(?:&print=1)?))?',url)
                    or not local and not host.endswith(('.gov','.'+county['state'].lower()+'.us'))):continue
            try:
                body=fetch(url)
                text=_plain(re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ',body.decode('utf8','replace')))
                # Exclude empty, parked, error and challenge pages even on HTTP 200.
                if (len(text)<140 or re.search(r'(?i)access denied|verify you are human|enable cookies|just a moment|one moment, please|checking your browser|page not found|404 not found|domain for sale',text[:800])
                        or _key(county['name'].removesuffix(' County')) not in _key(text)
                        or not re.search(r'(?i)\b(county|townships?|auditor|elections|trustees|clerk)\b',text)):
                    result['status']='content'
                    continue
                links=shortlist(host,body,url)
                return dict(result,status='found',url=url,links=links)
            except Exception as exc:
                status=getattr(getattr(exc,'response',None),'status_code',None)
                result['status']=str(status) if status else type(exc).__name__
                if status==429:break
        return result
    chosen=sorted(targets.intersection(routes))
    with ThreadPoolExecutor(6) as pool:
        return dict(index,secondary=dict(zip(chosen,pool.map(check,chosen))))


def refresh(geo,day,fetch=page):
    doc=catalog()
    seed=json.loads((ROOT/'data/township_portals.json').read_bytes())
    previous=geo.get('townshipIndex') or seed
    if previous.get('attempted','')<=seed['attempted']:previous=seed
    nebraska=nebraska_budgets.refresh(previous.get('nebraska'),geo['rows'],day) if fetch is page else nebraska_budgets.seed()
    guides=election_guides.refresh(previous.get('guides',{}),day)
    hosts=doc['scan']
    # The previous deployment only scanned a subset. Also resume timed-out
    # sweeps without hitting successful or failed hosts twice in one day.
    remaining={f for f in hosts if previous.get('last',{}).get(f)!=day}
    if not remaining:return check_secondary(dict(previous,guides=guides,nebraska=nebraska),day,fetch)
    priority=Counter(f for c in doc['townships'] for f in geo['rows'][c]['counties'] if f in remaining)
    # Each direct county host is distinct. Attempt all of them daily. If a
    # widespread outage consumes the budget, resume with the unvisited ones.
    stop=time.monotonic()+15*60
    deferred=object()
    ordered=sorted(priority,key=lambda f:(previous.get('last',{}).get(f,''),-priority[f],f))
    last=previous.get('last',{}).copy()
    unreadable=set(previous.get('unreadable',[]))
    entries=previous.get('entries',{}).copy()
    def probe(f):
        if time.monotonic()>=stop:return deferred
        url=hosts[f]
        host=urlsplit(url).hostname.removeprefix('www.')
        if not re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,14}',host):return None
        try:urls=shortlist(host,fetch(url),url)
        except Exception:return None
        found=[]
        for dest in urls:
            if re.search(r'(?i)\.(pdf|xlsx?|docx?)(?:\?|$)',dest):continue
            try:found.extend(shortlist(host,fetch(dest),dest))
            except Exception:continue
        return [u for u in dict.fromkeys(urls+found) if u!=url][:3]
    alternates=doc.get('alternate',{})
    # Recheck an alternate after a failed original county site, then return
    # to the normal daily rotation rather than probing a dead URL first.
    ordered.sort(key=lambda f:not(f in alternates and f in unreadable))
    batch=ordered
    with ThreadPoolExecutor(8)as pool:
        for f,urls in zip(batch,pool.map(probe,batch)):
            if urls is deferred:continue
            last[f]=day
            if urls is None:
                unreadable.add(f)
                continue
            unreadable.discard(f)
            if urls:entries[f]=dict(checked=day,links=urls)
            else:entries.pop(f,None)
    checked=dict(attempted=day,guides=guides,nebraska=nebraska,entries=entries,last=last,
                 unreadable=sorted(unreadable),secondary=previous.get('secondary',{}))
    return check_secondary(checked,day,fetch)


@lru_cache(maxsize=1)
def state_offices():
    return json.loads((ROOT/'data/county_office_guides.json').read_bytes())


def check_office_guides(index,day,reader=None):
    # Keep this separate from local availability. An accessible statewide
    # directory is not evidence that individual county websites reopened.
    from .municipal_mayor import _read
    from .http_client import issue
    from io import BytesIO
    reader=reader or _read
    counties=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    documents={}
    for f,entry in state_offices().items():
        url,_,anchor=entry['url'].partition('#')
        documents.setdefault(url,{})[f]=anchor
    last=index.get('stateChecks',{})
    def check(url):
        if last.get(url,{}).get('date')==day:return last[url]
        confirmed=[]
        try:
            raw=reader(url,limit=24_000_000)
            if raw.startswith(b'%PDF'):
                from pypdf import PdfReader
                pages=PdfReader(BytesIO(raw)).pages
                text={int(v[5:]):_key(pages[int(v[5:])-1].extract_text())
                      for v in set(documents[url].values()) if v.startswith('page=')}
            else:
                html=_plain(re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ',raw.decode('utf8','replace')))
                if len(html)<300 or re.search(r'(?i)verify you are human|access denied|page not found',html[:500]):
                    raise ValueError('content unavailable')
                text={0:_key(html)}
            for f,anchor in documents[url].items():
                n=int(anchor[5:]) if anchor.startswith('page=') else 0
                name=_key(counties[f]['name'].removesuffix(' County'))
                if name in text.get(n,''):confirmed.append(f)
            return dict(date=day,located=sorted(confirmed))
        except Exception as exc:
            return dict(date=day,located=[],error=issue(exc))
    urls=sorted(documents)
    with ThreadPoolExecutor(4) as pool:
        return dict(index,stateChecks=dict(zip(urls,pool.map(check,urls))))


def independently_read(checks):
    """Separate HTTPS reads of reviewed county offices, valid only on the read day."""
    routes=json.loads((ROOT/'data/county_routes.json').read_bytes())
    proof=json.loads((ROOT/'data/county_route_checks.json').read_bytes())
    blocked=set(checks.get('unreadable',[]))
    return {f:item for f,item in proof.items()
            if f in blocked and item['day']==checks.get('attempted')
            and item['url'] in routes.get(f,[])
            and re.fullmatch(r'[a-f0-9]{64}',item['sha256'])}


def public(geo):
    doc=catalog()
    seed=json.loads((ROOT/'data/township_portals.json').read_bytes())
    checks=geo.get('townshipIndex') or seed
    if checks.get('attempted','')<seed['attempted']:checks=seed
    guides=election_guides.public(checks)
    # The guide identifies an office, never the person. Discard the link if
    # both reviewed editions have changed or are no longer available.
    roles={f:role for f,role in election_guides.edition()['roles'].items() if f in guides}
    second={f:v for f,v in checks.get('secondary',{}).items()
            if v.get('status')=='found' and v.get('date')==checks.get('attempted')}
    # Preserve cloud failures in the scan. Independent reads never affect
    # primary-site status, a township's roster, or an official's tenure.
    for f,proof in independently_read(checks).items():
        second.setdefault(f,proof)
    offices={f:entry['links'] for f,entry in checks['entries'].items()}
    for f,v in second.items():
        if v.get('links'):offices[f]=list(dict.fromkeys(v['links']+offices.get(f,[])))[:4]
    located={f:v['date'] for v in checks.get('stateChecks',{}).values() for f in v['located']}
    offices_by_fips={f:dict(entry,located=located.get(f)) for f,entry in state_offices().items()}
    # Township-specific state filings remain leads until an office and
    # signatory are both established. Do not count them as recovered sites.
    budgets=json.loads((ROOT/'data/kansas_budgets.json').read_bytes())
    verified=county_documents.public(checks)
    # Expose only reviewed government links and jurisdiction codes. A file
    # failing today's read cannot be counted as a working county directory.
    leads={f:dict(url=entry['url'],towns=sorted(entry['places']))
           for f,entry in county_documents.catalogue().items() if f not in verified}
    # County archives seen in indexed copies are discovery links only. Do
    # not include these in checked documents or accessible county sites.
    archives=json.loads((ROOT/'data/county_archive_leads.json').read_bytes())
    for f,lead in archives.items():
        if f not in verified:leads.setdefault(f,lead)
    prior=json.loads((ROOT/'data/indiana_prior.json').read_bytes())
    nebraska=checks.get('nebraska') or nebraska_budgets.seed()
    return dict(nebraskaFiles=nebraska['files'],nebraskaChecked=nebraska['checked'],nebraskaStatus=nebraska.get('status','ok'),
        priorResults=prior,budgetFiles=budgets,archiveLeads=leads,rosterDocuments=verified,officeGuides=offices_by_fips,secondarySites={f:v['url'] for f,v in second.items()},electionGuides=guides,guideRoles=roles,elections=doc['states'],countyOffices=doc['offices'],
                localOffices=doc['local'],countyEntries=doc['indexed'],
                countySites={f:'https://'+host+'/' for f,host in doc['registrations'].items()},
                officeDirectories=offices)


def coverage(items,geo,websites=None):
    doc=catalog()
    original=set(doc['townships'])
    unit={i['id']:i for i in items if i['id'] in original}
    links=public(geo)
    states=Counter(i['state'] for i in unit.values() if not i['count'])
    counties={f for c in unit for f in geo['rows'][c]['counties']}
    direct=set(links['countyOffices'])|set(links['countySites'])|set(links['localOffices'])|set(websites or {})
    located=direct|set(links['countyEntries'])
    run=geo.get('townshipIndex') or {}
    examined={f for f,when in run.get('last',{}).items() if when==run.get('attempted')}
    blocked=sorted(examined.intersection(run.get('unreadable',[])))
    secondary=run.get('secondary',{})
    return dict(direct_unreadable_fips=blocked,
        independent_county_reads=sorted(independently_read(run)),
        roster_document_checks={f:q['status'] for f,q in run.get('documentChecks',{}).items()},
        roster_document_towns=sum(len(q['towns']) for q in links['rosterDocuments'].values()),
        indexed_no_local_or_document=sorted((set(state_offices()) & set(blocked))
                                           -links['secondarySites'].keys()-links['rosterDocuments'].keys()),
        indexed_office_guides=len(state_offices()),
        indexed_county_text_found=sum(bool(v['located']) for v in links['officeGuides'].values()),
        indexed_documents_checked=len(run.get('stateChecks',{})),
        indexed_primary_restored=sorted(set(state_offices()).intersection(examined)-set(blocked)),
        indexed_secondary_found=sorted(set(state_offices()).intersection(links['secondarySites'])),
        indexed_still_no_local=sorted(set(state_offices()).intersection(blocked)-links['secondarySites'].keys()),verified_alternate_hosts=len(links['secondarySites']),
        secondary_status={f:v['status'] for f,v in secondary.items() if f in blocked},
        counties_without_readable_local_route=len(set(blocked)-links['secondarySites'].keys()),
        direct_county_hosts=len(doc['scan']),hosts_attempted=len(examined),
        hosts_unreadable=len(examined.intersection(run.get('unreadable',[]))),
        scan_date=run.get('attempted'),counties=len(counties),counties_with_federal_guide=len(counties & set(links['electionGuides'])),
        counties_with_guide_role=len(counties & set(links['guideRoles'])),
        counties_with_link=len(counties & located),
        counties_index_only=len((counties & located)-direct),
        county_links=sum(any(f in located for f in geo['rows'][c]['counties'])for c in unit),
        original=len(original),tracked=len(unit),still_empty=sum(states.values()),
        no_records_by_state=dict(states),newly_listed=sum(i['count']>i['pendingRecords'] for i in unit.values()),
        provisional_only=sum(i['count']>0 and i['count']==i['pendingRecords'] for i in unit.values()),
        election_portal=sum(i['state'] in links['elections'] for i in unit.values()),
        directory_link=sum(any(f in links['officeDirectories'] for f in geo['rows'][c]['counties']) for c in unit),
        registered_county_site=sum(any(f in links['countySites']for f in geo['rows'][c]['counties'])for c in unit))
