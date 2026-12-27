"""City councils and commissions reviewed against South Dakota municipal sites.

Keep the ordered context used for a role, including ward and term if posted.
An unrelated date, an inbox or a mention in a meeting archive cannot appoint
a replacement. Network failures do not advance the date of a successful read.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_direct import page, visible
from .municipal_mayor import ROOT, _key, _package


def aligned(raw, profile, people):
    """Check the reviewed council section in order, allowing small layout gaps."""
    text=visible(raw)
    cursor=0
    for phrase,gap in profile['sequence']:
        term=_key(phrase)
        pos=text.find(term,cursor)
        if not term or pos<0 or (gap is not None and pos-cursor>gap):
            return False
        cursor=pos+len(term)
    proof=[_key(phrase) for phrase,_ in profile['sequence']]
    return all(any(_key(p['name']) in item for item in proof) for p in people)


def refresh(previous, day, reader=page):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_dakotaview.json').read_bytes())
    if day==seed['checked']:
        return seed
    old=previous or seed
    if old.get('checked')==day and old.get('sources')==seed['sources']:
        return old
    cutoff=(today-timedelta(days=30)).isoformat()
    def review(code):
        group=seed['rows'][code]
        url=group[0]['url']
        host=urlsplit(url).hostname
        if not all(p['url']==url for p in group):
            raise ValueError('different municipal sites in same reviewed roster')
        try:
            raw=reader(url)
            if not aligned(raw,seed['profiles'][code],group):
                return code,[],host+' (office review)'
        except Exception as exc:
            held=[p for p in old.get('rows',{}).get(code,[]) if cutoff<=p['checked']<=day
                  and p.get('reviewBy',day)>=day and p['url']==url]
            return code,held,host+' ('+issue(exc)+')'
        live=[dict(p,checked=day) for p in group if p.get('reviewBy',day)>=day]
        return code,live,host+' (term review)' if len(live)<len(group) else None

    warnings=[]
    rows={}
    with ThreadPoolExecutor(4) as pool:
        for code,group,warning in pool.map(review,seed['rows']):
            if group:
                rows[code]=group
            if warning:
                warnings.append(warning)
    result=dict(_package(rows,day,warnings),sources=seed['sources'])
    if not rows:
        result['expired']=True
    return result
