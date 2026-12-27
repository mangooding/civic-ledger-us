"""WAM 2026 directory, elected offices and municipal association board.

An unchanged dated publication does not renew terms or imply a new check
of an officeholder. Hold changes for review, and stop on the cutoff date.
"""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from .municipal_mayor import ROOT, _package, _read
from .http_client import issue


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_wyoming.json').read_bytes())
    old=previous or seed
    url=seed['sources'][0]
    if seed['checked']==day:return seed
    if old.get('checked')==day and old.get('sources')==seed['sources']:return old
    warnings=[]
    rows=defaultdict(list)
    try:
        body=reader(url,limit=32000000)
        if not body.startswith(b'%PDF') or sha256(body).hexdigest()!=seed['digests'][url]:
            raise ValueError('edition changed')
        source=seed
    except Exception as exc:
        warnings.append('WY municipal directory ('+issue(exc)+')')
        source=old
    for c,group in source['rows'].items():
        for p in group:
            if day<=p['reviewBy'] and int(day[:4])<=p.get('endYear',9999):
                rows[c].append(p)
    if not rows:warnings.append('WY municipal directory (new edition required)')
    out=dict(_package(rows,day,warnings,seed['digests']),sources=[url])
    if not rows:out['expired']=True
    return out
