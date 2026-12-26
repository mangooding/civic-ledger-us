"""Additional Cass County township staff registers.

Only the county's township staff sections qualify. Ignore links, consultants,
unassigned departments and candidate lists. The indexed baseline is short-lived.
Only a successful live reread of the whole roster extends the review period.
"""
from datetime import date, timedelta
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _key, _plain, _package, _read


def _observed(body, town, people):
    text=body.decode('utf8','replace')
    title=re.search(r'(?is)<title\b[^>]*>(.*?)</title>',text)
    if not title or not _key(_plain(title[1])).startswith(_key(town)+'townshipcasscounty'):
        return False
    text=re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ',text)
    records=set()
    for tag,card in re.findall(r'(?is)<(li|tr)\b[^>]*>(.*?)</\1>',text):
        fields=[_key(_plain(x)) for x in re.split(r'<[^>]+>',card) if _key(_plain(x))]
        if len(fields)>=2:
            records.add(tuple(fields[:2]))
    for p in people:
        given,surname=p['name'].split()
        title=_key(p['title'].removeprefix('Township '))
        if (_key(surname+given),title) not in records and (_key(given+surname),title) not in records:
            return False
    return True


def refresh(previous,day,reader=_read):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_drift.json').read_bytes())
    old=previous or seed
    if old['checked']==day:
        return old
    rows={}
    warnings=[]
    for code,town in seed['towns'].items():
        records=seed['rows'][code]
        url=records[0]['url']
        try:
            if not _observed(reader(url),town,records):
                raise ValueError('township staff changed')
            until=(today+timedelta(days=45)).isoformat()
            rows[code]=[dict(p,checked=day,reviewBy=until) for p in records]
        except Exception as err:
            warnings.append('ND Cass '+town+' ('+issue(err)+')')
            retained=[p for p in old['rows'].get(code,[]) if p['reviewBy']>=day]
            if retained:
                rows[code]=retained
    result=dict(_package(rows,day,warnings),sources=seed['sources'],towns=seed['towns'])
    if not rows:
        result['expired']=True
    return result
