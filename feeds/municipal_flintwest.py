"""Kansas township board appointments and final, dated county vote tables.

A canvass identifies an election result, not proof of taking office. Never
refresh a person's current-office date from a historical election or motion.
"""
from collections import defaultdict
from datetime import date
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _package, _read
from .municipal_wheat import _document


def _motion(text,town,p):
    words=lambda s:r'\s+'.join(re.escape(w) for w in s.split())
    office='Trustee' if p['role']=='board' else 'Treasurer'
    normalized=' '.join(text.split())
    found=re.search(r'To appoint '+words(p['name'])+' as '+office+' of '+words(town)+r' Township\b',normalized,re.I)
    return bool(found and re.search(r'MOTION PASSED 2-0',normalized[found.end():found.end()+165].split('To appoint')[0],re.I))


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_flintwest.json').read_bytes())
    old=previous or seed
    if old.get('checked')==day and old['sources']==seed['sources']:return old
    rows=defaultdict(list)
    groups=defaultdict(list)
    warnings=[]
    for code,people in seed['rows'].items():
        for p in people:
            if p.get('evidence')=='election':
                if p['since']<=day<=p['end']:rows[code].append(p)
            elif day<=p['reviewBy']:
                groups[p['url'].split('#')[0]].append((code,p))
    for url,pairs in groups.items():
        try:
            text=_document(reader(url))
            if not all(_motion(text,seed['towns'][c],p) for c,p in pairs):
                warnings.append(urlsplit(url).hostname+' (motion review)')
        except Exception as exc:
            warnings.append(urlsplit(url).hostname+' ('+issue(exc)+')')
        # The adopted motion is still evidence for the original date, never
        # a basis for renewing the appointee beyond the review boundary.
        for c,p in pairs:rows[c].append(p)
    result=dict(_package(rows,day,warnings),sources=seed['sources'],towns=seed['towns'])
    if not result['rows']:result['expired']=True
    return result
