"""Public research links. Neither a portal nor a link is evidence of office."""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import html
import re
from urllib.parse import urljoin,urlsplit

from .municipal_direct import page
from .municipal_mayor import ROOT, _plain


@lru_cache(maxsize=1)
def catalog():
    return json.loads((ROOT/'data/township_sources.json').read_bytes())


def shortlist(host,raw):
    candidates={}
    for href,label in re.findall(r'''(?is)<a\s[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',raw.decode('utf8','replace')):
        label=_plain(label)
        if len(label)>70 or not re.search(r'(?i)\b(?:township(?:s| officials| officers| trustees)?|municipal officials|city officials|town boards?|municipal directory|elected officials|county directory|blue book|board of elections|election department)\b',label):continue
        if re.search(r'(?i)propert|assess|budget|bid|news|funding|tax|sale|zoning|meeting|maps?|records request|forms?|school|drainage|boundar|minutes|notices?|permit|job|emergen|agenda|application|sample ballot|roads?|training|reports?|court|public hearing',label):continue
        path=html.unescape(href).strip()
        if not path or 'tourism' in path.lower() or path.startswith(('#','?','../')):continue
        url=urljoin('https://'+host+'/',path).partition('#')[0]
        if len(url)>248 or not re.fullmatch(r'https://[A-Za-z0-9./_%~?&=,+!-]+',url):continue
        target=urlsplit(url)
        if target.netloc not in (host,'www.'+host) or target.path=='/':continue
        candidates[url]=bool(re.search('township|municipal|town boards?',label,re.I))
    return sorted(candidates,key=lambda u:(not candidates[u],len(u)))[:2]


def refresh(geo,day,fetch=page):
    doc=catalog()
    previous=geo.get('townshipIndex') or json.loads((ROOT/'data/township_portals.json').read_bytes())
    if previous.get('attempted')==day:return previous
    hosts=doc['registrations']
    priority=Counter(f for c in doc['townships'] for f in geo['rows'][c]['counties'] if f in hosts)
    # A bounded rolling check keeps the directory itself off the critical path.
    ordered=sorted(priority,key=lambda f:(previous.get('last',{}).get(f,''),-priority[f],f))
    last=previous.get('last',{}).copy()
    unreadable=set(previous.get('unreadable',[]))
    entries=previous.get('entries',{}).copy()
    def probe(f):
        try:return shortlist(hosts[f],fetch('https://'+hosts[f]+'/'))
        except Exception:return None
    batch=ordered[:24]
    with ThreadPoolExecutor(4)as pool:
        for f,urls in zip(batch,pool.map(probe,batch)):
            last[f]=day
            if urls is None:
                unreadable.add(f)
                continue
            unreadable.discard(f)
            if urls:entries[f]=dict(checked=day,links=urls)
            else:entries.pop(f,None)
    return dict(attempted=day,entries=entries,last=last,unreadable=sorted(unreadable))


def public(geo):
    doc=catalog()
    checks=geo.get('townshipIndex') or json.loads((ROOT/'data/township_portals.json').read_bytes())
    return dict(elections=doc['states'],countyOffices=doc['offices'],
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
    return dict(counties=len(counties),counties_with_link=len(counties & located),
        counties_index_only=len((counties & located)-direct),
        county_links=sum(any(f in located for f in geo['rows'][c]['counties'])for c in unit),
        original=len(original),tracked=len(unit),still_empty=sum(states.values()),
        no_records_by_state=dict(states),newly_listed=sum(i['count']>i['pendingRecords'] for i in unit.values()),
        provisional_only=sum(i['count']>0 and i['count']==i['pendingRecords'] for i in unit.values()),
        election_portal=sum(i['state'] in links['elections'] for i in unit.values()),
        directory_link=sum(any(f in links['officeDirectories'] for f in geo['rows'][c]['counties']) for c in unit),
        registered_county_site=sum(any(f in links['countySites']for f in geo['rows'][c]['counties'])for c in unit))
