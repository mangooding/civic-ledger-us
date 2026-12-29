"""Iowa county appointments and term lists, pending direct verification.

The two Delaware reprints must agree. Exclude a resigned trustee, two vacancy
fills lacking dates, a spelling conflict and all Diamond Lake trustee seats
(the October 2025 agenda lists a new appointment). Neither an indexed PDF
nor a later HTTP success alone can establish that a person still serves.
"""
from collections import defaultdict
from datetime import date
from io import BytesIO
import json
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _key, _package, _read
from .http_client import issue


def matches(raw, records, geo):
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF'):
        return False
    pages=PdfReader(BytesIO(raw)).pages
    cache={}
    for code,p in records:
        number=int(p['url'].split('#page=')[1])-1
        if number not in cache:
            cache[number]=_key(pages[number].extract_text())
        fields=[p['name'],geo[code]['stem'],'clerk' if p['role']=='clerk' else 'trustee']
        if p.get('endYear'):fields.append(str(p['endYear']))
        if not all(_key(field) in cache[number] for field in fields):
            return False
    return True


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_iowaverify.json').read_bytes())
    if previous and previous.get('attempted')==day and reader is _read:return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    docs=defaultdict(list)
    for c,ps in seed['rows'].items():
        for p in ps:
            if p['evidence']!='directory' or not p['indexedRoll']:
                raise ValueError('indexed document cannot prove service')
            if (p['checked']<=day<=min(p['reviewBy'],p.get('end','9999-12-31'))
                    and int(day[:4])<=p.get('endYear',9999)):
                docs[p['url'].split('#')[0]].append((c,p))
    # Rotate one document per host each day, including the first check.
    # Compare both published copies of the January appointments.
    primary,other,_,_,_=seed['sources']
    if primary in docs:
        docs[other]=docs[primary]
    groups=defaultdict(list)
    for u in sorted(docs):groups[urlsplit(u).hostname].append(u)
    hold=set((previous or {}).get('hold',[]))
    warnings=[]
    for host,urls in groups.items():
        url=urls[date.fromisoformat(day).toordinal()%len(urls)]
        try:
            if matches(reader(url),docs[url],geo):
                hold.discard(url)
            else:
                hold.add(url)
        except Exception as exc:
            warnings.append(host+' ('+issue(exc)+')')
    warnings.extend(urlsplit(u).hostname+' (edition review)' for u in sorted(hold) if u in docs)
    rows=defaultdict(list)
    for url,records in docs.items():
        if url==other or url in hold or (url==primary and other in hold):continue
        for c,p in records:rows[c].append(p)
    return dict(_package(rows,day,warnings),sources=seed['sources'],attempted=day,
                hold=sorted(hold),expired=not rows)
