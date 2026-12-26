"""Dated New York office and transportation council rolls.

Read the published edition daily. Suspend a changed document for review;
neither an unchanged file nor an old snapshot extends the stated term.
"""
from datetime import date
from hashlib import sha256
import json
from urllib.parse import urlsplit
from .municipal_mayor import ROOT, _read, _package
from .http_client import issue


def refresh(previous,day,reader=_read):
    return check_roll('canal',previous,day,reader)


def check_roll(tag,previous,day,reader):
    date.fromisoformat(day)
    seed=json.loads((ROOT/f'data/municipal_{tag}.json').read_bytes())
    old=previous or seed
    if seed['checked']==day and old.get('sources')==seed['sources']:
        return seed
    if old.get('checked')==day:return old
    rows={}
    warnings=[]
    for url in seed['sources']:
        if not any(p['url'].partition('#')[0]==url and p.get('since','')<=day<=p.get('end',p.get('reviewBy',''))
                   for ps in seed['rows'].values() for p in ps):
            continue
        group=seed
        try:
            body=reader(url,limit=26_000_000)
            if sha256(body).hexdigest()!=seed['digests'][url]:
                warnings.append(urlsplit(url).hostname+' (edition changed)')
                continue
        except Exception as exc:
            group=old
            warnings.append(urlsplit(url).hostname+' ('+issue(exc)+')')
        for c,ps in group['rows'].items():
            for p in ps:
                if p['url'].partition('#')[0]==url and p.get('since','')<=day<=p.get('end',p.get('reviewBy','')):
                    rows.setdefault(c,[]).append(p)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
