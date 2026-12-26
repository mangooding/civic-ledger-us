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
from . import election_guides
from .municipal_mayor import ROOT, _plain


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


def refresh(geo,day,fetch=page):
    doc=catalog()
    seed=json.loads((ROOT/'data/township_portals.json').read_bytes())
    previous=geo.get('townshipIndex') or seed
    if previous.get('attempted','')<=seed['attempted']:previous=seed
    guides=election_guides.refresh(previous.get('guides',{}),day)
    hosts=doc['scan']
    # The previous deployment only scanned a subset. Also resume timed-out
    # sweeps without hitting successful or failed hosts twice in one day.
    remaining={f for f in hosts if previous.get('last',{}).get(f)!=day}
    if not remaining:return dict(previous,guides=guides)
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
    return dict(attempted=day,guides=guides,entries=entries,last=last,unreadable=sorted(unreadable))


def public(geo):
    doc=catalog()
    seed=json.loads((ROOT/'data/township_portals.json').read_bytes())
    checks=geo.get('townshipIndex') or seed
    if checks.get('attempted','')<seed['attempted']:checks=seed
    guides=election_guides.public(checks)
    # The guide identifies an office, never the person. Discard the link if
    # both reviewed editions have changed or are no longer available.
    roles={f:role for f,role in election_guides.edition()['roles'].items() if f in guides}
    return dict(electionGuides=guides,guideRoles=roles,elections=doc['states'],countyOffices=doc['offices'],
                localOffices=doc['local'],countyEntries=doc['indexed'],
                countySites={f:'https://'+host+'/' for f,host in doc['registrations'].items()},
                officeDirectories={f:entry['links'] for f,entry in checks['entries'].items()})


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
    return dict(direct_county_hosts=len(doc['scan']),hosts_attempted=len(examined),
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
