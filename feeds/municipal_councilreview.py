"""Small Minnesota roster panels, checked separately from election returns."""
from datetime import date, timedelta
import json
from .municipal_mayor import ROOT, _package, _read
from .edition_checks import page_text
from .http_client import issue


def matches(raw, check):
    if len(raw)>4_000_000 or raw.lstrip().startswith(b'%PDF'):
        return False
    text=page_text(raw)
    name=check['city']
    if name.casefold() not in text.casefold():
        return False
    # Swift County publishes one long list. Never match another city's clerk.
    if name in ('Holloway','Clontarf'):
        marker='City of '+name+':'
        if text.count(marker)!=1:return False
        text=text.partition(marker)[2].partition('Title Name Term')[2].partition('City of ')[0]
    return all(text.count(item)==1 for item in check['panel'])


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_councilreview.json').read_bytes())
    last=previous or seed
    if last.get('checked')==day and reader is _read:return last
    current=date.fromisoformat(day)
    rows={}
    warnings=[]
    for url in seed['sources']:
        raw=None
        try:
            raw=reader(url)
        except Exception as exc:
            warnings.append(url.split('/')[2]+' ('+issue(exc)+')')
        for c,people in seed['rows'].items():
            if people[0]['url']!=url:continue
            if raw is None:
                # An outage does not advance the previous person-level check.
                held=[p for p in last['rows'].get(c,[]) if p['reviewBy']>=day]
                if held:rows[c]=held
                continue
            if not matches(raw,seed['checks'][c]):
                warnings.append(c+' (office review)')
                continue
            until=(current+timedelta(days=7)).isoformat()
            rows[c]=[dict(p,checked=day,reviewBy=until) for p in people]
    result=dict(_package(rows,day,warnings),sources=seed['sources'])
    result['expired']=not result['rows']
    return result
