"""Check public WV municipal board memberships by office and town."""
from collections import defaultdict
from datetime import date, timedelta
import json
import re

from .municipal_mayor import ROOT, _key, _plain, _read, _package
from .http_client import issue


def board(raw):
    entries=set()
    for td in re.findall(r'(?is)<td\b[^>]*>(.*?)</td>',raw.decode('utf8','replace')):
        hit=re.fullmatch(r'(Mayor|Councilor|City Manager|Clerk) (.+?), (.*)',_plain(td))
        if hit:entries.add(tuple(map(_key,hit.groups())))
    return entries


def refresh(previous,day,reader=_read):
    current=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_league.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day and old.get('sources')==seed['sources']:return old
    rows=defaultdict(list)
    warnings=[]
    try:
        seen=board(reader(seed['sources'][0]))
        if len(seen)<20:raise ValueError('incomplete board')
    except Exception as exc:
        warnings.append('WV municipal league ('+issue(exc)+')')
        for code,group in old['rows'].items():
            for p in group:
                if p['reviewBy']>=day:rows[code].append(p)
    else:
        geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
        for code,group in seed['rows'].items():
            for p in group:
                match=tuple(map(_key,(p['title'],p['name'],geo[code]['stem'])))
                if match in seen:
                    rows[code].append(dict(p,checked=day,reviewBy=(current+timedelta(days=30)).isoformat()))
                else:warnings.append(code+' (changed board)')
    result=dict(_package(rows,day,warnings),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
