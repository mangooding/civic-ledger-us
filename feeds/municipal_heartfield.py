"""Iowa township offices with explicit appointment terms and dated county rolls.

Re-check intact, reviewed editions. Neither re-reading an old appointment
nor a host outage is evidence of a new term. Never revive an expired seat.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
import json
from urllib.parse import urlsplit

from .directory_checks import fingerprint, sources
from .http_client import issue
from .municipal_mayor import ROOT, _package, _read


def _fetch(url):
    # The entire issue containing the published board proceedings is 31 MB.
    return _read(url,limit=38_000_000)


def refresh(previous,day,reader=_fetch):
    date.fromisoformat(day)
    part=json.loads((ROOT/'data/municipal_heartfield.json').read_bytes())
    if day==part['checked'] and reader is _fetch:return part
    if previous and previous.get('checked')==day and previous.get('editions')==part['editions']:
        return previous
    groups=sources(part['rows'])
    old={(c,p['name'],p['url'],p['role']):p for c,ps in (previous or part)['rows'].items() for p in ps}

    def inspect(url):
        roster=groups[url]
        active=[(c,p) for c,p in roster if p['checked']<=day<=min(p['end'],p['reviewBy'])]
        if not active:return [],None
        if fingerprint(roster)!=part['editions'][url]:
            return [],urlsplit(url).hostname+' (roster changed)'
        try:
            body=reader(url)
            if not body.startswith(b'%PDF') or sha256(body).hexdigest()!=part['digests'][url]:
                raise ValueError('edition changed')
            return active,None
        except Exception as exc:
            retained=[]
            for c,p in active:
                prior=old.get((c,p['name'],p['url'],p['role']))
                if prior and prior['reviewBy']>=day and prior['end']>=day:
                    retained.append((c,prior))
            return retained,urlsplit(url).hostname+' '+active[0][0]+' ('+issue(exc)+')'

    rows={}
    warnings=[]
    with ThreadPoolExecutor(3) as pool:
        for group,warning in pool.map(inspect,part['sources']):
            for code,p in group:rows.setdefault(code,[]).append(p)
            if warning:warnings.append(warning)
    result=dict(_package(rows,day,warnings,part['digests']),sources=part['sources'],editions=part['editions'])
    if not rows:result['expired']=True
    return result
