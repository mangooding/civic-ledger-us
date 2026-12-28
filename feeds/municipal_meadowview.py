"""Emmet County public appointment motions and Hamlin's archived roster.

Hamlin's replacement site lists three of its thirteen townships. The live
municipal_north feed controls those panels. Keep the other indexed panels
provisional only while the county continues to omit them.
"""
from datetime import date
from hashlib import sha256
import json
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _read, _package, _plain, _key


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_meadowview.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous.get('checked')==day and previous.get('digests')==seed['digests']:
        return previous
    rows={}
    warnings=[]
    for i,url in enumerate(seed['sources']):
        active=[(c,p) for c,group in seed['rows'].items() for p in group
                if p['url'].split('#')[0]==url and p['checked']<=day<=p['reviewBy']]
        if not active:continue
        try:
            body=reader(url,limit=25_000_000)
            if not i:
                page=_key(_plain(body.decode('utf8','replace')))
                if not all(name+'township' in page for name in ('brantford','castlewood','cleveland')):
                    raise ValueError('incomplete county roster')
                # An online panel, even one with new names, supersedes its index entry.
                active=[(c,p) for c,p in active if seed['places'][c]+'township' not in page]
            elif not body.startswith(b'%PDF') or sha256(body).hexdigest()!=seed['digests'][url]:
                warnings.append('Emmet '+str(i)+' (edition review)')
                continue
        except Exception as exc:
            warnings.append(urlsplit(url).hostname+' '+str(i)+' ('+issue(exc)+')')
        for c,p in active:rows.setdefault(c,[]).append(p)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'],places=seed['places'])
    if not result['rows']:result['expired']=True
    return result
