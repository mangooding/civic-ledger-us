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
from .municipal_deskroll import reviewed_section, review_hosts


TIOGA='https://www.tiogacountyny.gov/departments/real-property-assessment-rolls/'
PREVIOUS_TIOGA='https://www.ph.tiogacountyny.com/departments/real-property-assessment-rolls/'
# Reviewed local spellings alongside the existing state-record names.
TIOGA_NAMES={'Catherine Kozemko':'Catherine Kozemko','Denise M. Spaulding':'Denise Spaulding',
             'Frances J. Butler':'Frances Butler','Terie W. Huseby':'Terie Huseby'}


def tioga_offices(raw):
    """Join town tabs to assessor panels by ID, never by street or postal city."""
    html=raw.decode('utf8','replace')
    sections=[s for s in re.findall(r'(?is)<section\b[^>]*>(.*?)</section>',html)
              if re.search(r'(?i)Town &amp; Village Assessors\s*</h1>',s)]
    if len(sections)!=1:return {}
    section=sections[0]
    tabs=re.findall(r'(?is)<a href="#(tab-\d+)"[^>]*\brole="tab"[^>]*>([^<>]+)</a>',section)
    panels=re.findall(r'(?is)<div role="tabpanel" class="tab-pane[^"]*" id="(tab-\d+)">(.*?)</div>',section)
    labels=dict(tabs)
    if (len(labels)!=len(tabs) or len(set(labels.values()))!=len(tabs)
            or len(tabs)!=len(panels) or set(labels)!=set(dict(panels))):return {}
    offices={}
    for tab,body in panels:
        # The official Tioga panel splits one name across adjacent <strong> tags.
        match=re.match(r'(?is)\s*<p>((?:<strong>[^<>]+</strong>)+)</p>',body)
        if match and not re.search(r'(?i)\b(?:former|vacant|retired|acting|interim|resigned)\b',body):
            offices[labels[tab]]=re.sub(r'(?i)</?strong>','',match[1]).strip()
    return offices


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
    # Invalidate the replaced directory only, without re-fetching every
    # unrelated host on a second same-day run.
    changed=PREVIOUS_TIOGA in old.get('sources',[])
    if changed:
        old=dict(old,sources=sorted(TIOGA if u==PREVIOUS_TIOGA else u for u in old['sources']))
    # Shared edition changes on unrelated hosts do not justify a second
    # complete fetch. Only revisit office mismatches once on the same date.
    retry=review_hosts(old,seed,day)
    if changed and retry is not None:
        retry.update((urlsplit(PREVIOUS_TIOGA).hostname,urlsplit(TIOGA).hostname))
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
            edition=editions.get(url)
            reviewed=edition_matches(edition,reviewed_section(specific,edition),group,day)
            tioga=tioga_offices(raw) if url==TIOGA and reason=='office review' else {}
            unmatched=False
            for c,p in group:
                historical='.pdf' in url.lower()
                if historical and day>p['reviewBy']:
                    unmatched=True
                    continue
                if url==TIOGA:
                    if (c.startswith('s36107') and p['role']=='assessor' and p['name'] in TIOGA_NAMES
                            and tioga.get(geo[c]['stem'])==TIOGA_NAMES[p['name']]):
                        rows.append((c,dict(p,checked=day,indexedRoll=False,
                                            reviewBy=(today+timedelta(days=30)).isoformat())))
                    else:
                        unmatched=True
                        prior=held.get((c,p['existing']))
                        if (not prior or prior['url']==PREVIOUS_TIOGA) and p['reviewBy']>=day:prior=p
                        if prior and prior['url']==TIOGA:rows.append((c,prior))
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
        # A county may publish several directories. The warning names
        # the first unit of the affected URL, not all units on the host.
        flagged=set(old.get('warnings',[]))
        targets={url for host in retry for url,group in sites.get(host,{}).items()
                 if host+' '+group[0][0]+' (office review)' in flagged}
        if changed:targets.update((PREVIOUS_TIOGA,TIOGA))
        if not targets:return old
        sites={host:{u:g for u,g in urls.items() if u in targets}
               for host,urls in sites.items() if host in retry}
        for c,people in old['rows'].items():
            for p in people:
                if p['url'].partition('#')[0] not in targets and p['reviewBy']>=day:rows[c].append(p)
        attempted={host+' '+group[0][0]+' (office review)'
                   for host,urls in sites.items() for group in urls.values()}
        warnings=[w for w in old.get('warnings',[]) if w not in attempted and
                  not (changed and w.partition(' ')[0]==urlsplit(PREVIOUS_TIOGA).hostname)]
    with ThreadPoolExecutor(6) as pool:
        for current,errors in pool.map(batch,((host,urls) for host,urls in sites.items() if not retry or host in retry)):
            warnings.extend(errors)
            for c,p in current:rows[c].append(p)
    result=dict(_package(rows,day,warnings),sources=seed['sources'],edition=version)
    if retry:result['officeRetry']=day
    if not rows:result['expired']=True
    return result
