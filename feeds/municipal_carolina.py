"""North Carolina municipal results, cross-checked against certified tables.

The election and the precinct file describe the same vote. They are not
independent proof of assumption of office. A correction requires a fresh
comparison. Preserve the original evidence date until reviewed.
"""
from collections import defaultdict
from datetime import date
from hashlib import sha256
from pathlib import Path
import json
from .http_client import issue
from .municipal_mayor import ROOT, _package, _read

def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_carolina.json').read_bytes())
    if day==seed['checked']:return seed
    if previous and previous.get('checked')==day and previous.get('digests')==seed['digests']:
        return previous
    warnings=[]
    expired=set()
    for url,expected in seed['digests'].items():
        try:
            body=reader(url)
            if sha256(body).hexdigest()!=expected:
                expired.add(url)
                warnings.append(Path(url).name+' (edition changed)')
        except Exception as exc:
            warnings.append(Path(url).name+' ('+issue(exc)+')')
    rows=defaultdict(list)
    for c,group in seed['rows'].items():
        for p in group:
            if day>p['reviewBy'] or p['asOf']>day:continue
            if p['url'].partition('#')[0] in expired or p['contest'] in expired:continue
            rows[c].append(p)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
