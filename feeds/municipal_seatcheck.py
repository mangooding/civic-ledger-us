"""Second, local sources for named NY and MN offices. Never import new people
from an election result, combine namesakes, or silently change a ward.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
import re
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _key, _package, _read
from .edition_checks import edition_matches, reviewed_pages, page_text, office_text
from .http_client import issue
from .directory_checks import retry_hosts


def in_office(text,p,unit):
    if _key(unit) not in _key(text):return False
    name=r'\s+'.join(map(re.escape,p['name'].split()))
    role={'mayor':r'mayor','council':r'council(?:\s*(?:member|person|or))?|alder(?:man|woman)',
          'assessor':r'(?:sole |town |village |city )?assessor'}[p['role']]
    district=p.get('district')
    if district:
        word={'C':'Central','W':'West','E':'East','1':'First','2':'Second',
              '3':'Third','4':'Fourth','5':'Fifth','6':'Sixth'}.get(str(district))
        if not word:return False
        number=r'(?:'+word+'|'+re.escape(str(district))+r'(?:st|nd|rd|th)?)'
        ward=r'\b(?:(?:ward|district)\s*'+number+'|'+number+r'\s*(?:ward|district))\b'
    for hit in re.finditer(r'(?<!\w)'+name+r'(?!\w)',text,re.I):
        left=text[max(0,hit.start()-72):hit.start()]
        right=text[hit.end():hit.end()+72]
        context=left+' '+right
        if re.search(r'\b(former|retired|candidate|elect|resigned|acting|assistant|vacant)\b',context,re.I):continue
        if p['role']=='assessor' and _key(unit) not in _key(context):continue
        if not (re.search(r'\b'+role+r'\b[\s,:–-]*$',left,re.I) or re.match(r'[\s,:–-]*(?:city )?'+role+r'\b',right,re.I)):continue
        if district and not re.search(ward,context,re.I):continue
        return True
    return False


def refresh(previous,day,reader=_read):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_seatcheck.json').read_bytes())
    old=previous or seed
    if day==seed['checked']:return seed
    editions,version=reviewed_pages()
    retry=retry_hosts(old,seed,day,version)
    if retry==set():return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    sites=defaultdict(lambda:defaultdict(list))
    held={(c,p['existing']):p for c,g in old['rows'].items() for p in g if p['reviewBy']>=day}
    for c,group in seed['rows'].items():
        for p in group:sites[urlsplit(p['url']).hostname][p['url'].partition('#')[0]].append((c,p))

    def batch(item):
        host,urls=item
        rows=[]
        warnings=[]
        stop=False
        for url,group in urls.items():
            reason='retained after host failure'
            text=''
            if not stop:
                try:
                    raw=reader(url)
                    if raw.startswith(b'%PDF'):
                        from pypdf import PdfReader
                        from io import BytesIO
                        text=' '.join(page.extract_text() for page in PdfReader(BytesIO(raw)).pages)
                    else:
                        text=page_text(raw)
                    reason='office review'
                except Exception as exc:
                    text=''
                    reason=issue(exc)
                    stop=reason in ('HTTP 401','HTTP 403','HTTP 429')
            # Keep the larger reviewed section separate from automatic
            # renewal. No name or role is inferred from a menu by itself.
            specific=office_text(raw,url) if reason=='office review' and not raw.startswith(b'%PDF') and url in editions else text
            reviewed=edition_matches(editions.get(url),specific,group,day)
            unmatched=False
            for c,p in group:
                historical='.pdf' in url.lower()
                if historical and day>p['reviewBy']:
                    unmatched=True
                    continue
                if reviewed:
                    rows.append((c,dict(p,checked=day,indexedRoll=False)))
                elif text and in_office(text,p,geo[c]['stem']):
                    until=p['reviewBy'] if historical else (today+timedelta(days=30)).isoformat()
                    rows.append((c,dict(p,checked=day,indexedRoll=False,reviewBy=until)))
                else:
                    unmatched=True
                    prior=held.get((c,p['existing']))
                    if prior:rows.append((c,prior))
            if unmatched:warnings.append(host+' '+group[0][0]+' ('+reason+')')
        return rows,warnings

    rows=defaultdict(list)
    warnings=[]
    if retry:
        for c,people in old['rows'].items():
            for p in people:
                if urlsplit(p['url']).hostname not in retry and p['reviewBy']>=day:rows[c].append(p)
        warnings=[w for w in old.get('warnings',[]) if w.partition(' ')[0] not in retry]
    with ThreadPoolExecutor(6) as pool:
        for current,errors in pool.map(batch,((host,urls) for host,urls in sites.items() if not retry or host in retry)):
            warnings.extend(errors)
            for c,p in current:rows[c].append(p)
    result=dict(_package(rows,day,warnings),sources=seed['sources'],edition=version)
    if retry:result['transientRetry']=day
    if not rows:result['expired']=True
    return result
