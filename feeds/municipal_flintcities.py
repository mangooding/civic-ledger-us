"""Kansas municipal league member listings. Index hits alone are provisional."""
from collections import defaultdict
from datetime import date,timedelta
import json
import re
from time import sleep

from .municipal_mayor import ROOT,_plain,_read,_package
from .http_client import issue

def confirmed(raw,place,p):
    if len(raw)>4_000_000:return False
    s=_plain(re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>',' ',raw.decode('utf8','replace')))
    # Only the city's member card, never a "related" or news item.
    card=s.split('View All')[0]
    start=re.search(r'\bCity of '+re.escape(place)+r'\b',card,re.I)
    if not start:return False
    card=re.split(r'\bCity of ',card[start.end():],maxsplit=1,flags=re.I)[0]
    return bool(re.search(r'(?<![\w.-])'+re.escape(p['name'])+r'\s*,\s*'+re.escape(p['title'])+r'(?:\s*,|$|\s{1,}$)',card,re.I))

def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_flintcities.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    old=previous or seed
    # The Jewell final canvass p.1 prints Quentin Jones. The city index
    # prints Quinten Jones. Withdraw this join even in a same-day cache,
    # leaving other members and any later independent sources untouched.
    randall='p2058450'
    for i,p in enumerate(old['rows'].get(randall,[])):
        proof=p.get('support',{})
        if (p['name']=='Quinten Jones' and p['role']=='council' and
                proof.get('evidence')=='election' and proof.get('asOf')=='2025-11-04'):
            roster=old['rows'][randall].copy()
            roster[i]=dict(p,evidence='directory')
            roster[i].pop('currentOffice',None)
            roster[i].pop('support')
            old=dict(old,rows={**old['rows'],randall:roster})
    if old.get('attempted')==day and reader is _read:return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    rows=defaultdict(list)
    for c,ps in old['rows'].items():
        rows[c].extend(p for p in ps if p['reviewBy']>=day)
    # Do not keep querying a website after a refusal. On a successful
    # rotation verify the exact position independently for each person.
    codes=sorted(c for c,v in rows.items() if v)
    issues=dict(old.get('problems',{}))
    if codes:
        first=((date.fromisoformat(day)-date.fromisoformat(seed['checked'])).days-1)*13%len(codes)
        for c in (codes+codes)[first:first+min(13,len(codes))]:
            ps=rows[c]
            try:
                raw=reader(ps[0]['url'])
                hits=[confirmed(raw,geo[c]['stem'],p) for p in ps]
                if not any(hits):raise ValueError('changed layout or roster')
                for i,hit in enumerate(hits):
                    if hit:
                        rows[c][i]=dict(ps[i],checked=day,indexedRoll=False,
                            reviewBy=(date.fromisoformat(day)+timedelta(days=30)).isoformat())
                if all(hits):issues.pop(c,None)
                else:issues[c]='office review'
                issues.pop('www.lkm.org',None)
            except Exception as exc:
                reason=issue(exc)
                if reason in ('HTTP 401','HTTP 403','HTTP 429','ConnectionError','SSLError','ReadTimeout','ConnectTimeout'):
                    issues['www.lkm.org']=reason
                    break
                issues[c]=reason
            if reader is _read:sleep(.7)
    notes=[k+' ('+v+')' for k,v in sorted(issues.items())]
    active={c:v for c,v in rows.items() if v}
    return dict(_package(active,day,notes),attempted=day,sources=seed['sources'],
                expired=not active,problems=issues)
