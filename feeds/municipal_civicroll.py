"""Current public-office records reviewed against municipal and county editions.

A reviewed page can corroborate a single person on a larger board. Bind the
review to the exact visible text and the reviewed roster. Never roll a term
forward on a successful download or mistake a changed page for a vacancy.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
from urllib.parse import urlsplit
import json

from .directory_checks import fingerprint
from .http_client import issue
from .municipal_deskroll import clean, reviewed_section
from .municipal_mayor import ROOT, _package, _read


def signature(raw,edition=None):
    if raw.startswith(b'%PDF'):
        return sha256(raw).hexdigest()
    page=clean(raw)
    text=reviewed_section(page,edition)
    if not text or len(page)<100:
        raise ValueError('empty directory')
    return sha256(text.encode()).hexdigest()


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_civicroll.json').read_bytes())
    if day==seed['checked']:
        return seed
    if previous and previous.get('checked')==day and previous.get('editions')==seed['editions']:
        return previous
    grouped=defaultdict(lambda:defaultdict(list))
    for code,people in seed['rows'].items():
        for person in people:
            url=person['url'].split('#')[0]
            grouped[urlsplit(url).hostname][url].append((code,person))
    last={(c,p['url'],p['name'],p['role']):p for c,ps in (previous or seed)['rows'].items() for p in ps}
    def collect(job):
        host,files=job
        results=[]
        warnings=[]
        blocked=False
        for url,roster in files.items():
            edition=seed['editions'][url]
            ok=False
            why='retained after host failure'
            if not blocked:
                try:
                    ok=(fingerprint(roster)==edition['roster'] and
                        signature(reader(url),edition)==edition['digest'])
                    why='edition changed'
                except Exception as exc:
                    why=issue(exc)
                    blocked=why in ('HTTP 401','HTTP 403','HTTP 429')
            if not ok:
                warnings.append(host+' '+roster[0][0]+' ('+why+')')
            for c,p in roster:
                if p.get('endYear',9999)<int(day[:4]):
                    continue
                if ok:
                    # Bound undated web directories even when they remain online.
                    until=min(edition['until'],(date.fromisoformat(day)+timedelta(days=30)).isoformat())
                    if until>=day:
                        results.append((c,dict(p,checked=day,reviewBy=until)))
                    else:
                        warnings.append(host+' '+c+' (edition expired)')
                else:
                    old=last.get((c,p['url'],p['name'],p['role']))
                    # A newly reviewed local roster may be absent in the
                    # previous release. Retain only the original dates.
                    if old is None and p['checked']==day<=min(p['reviewBy'],edition['until']):
                        old=p
                    if old and old['reviewBy']>=day:
                        results.append((c,old))
        return results,warnings

    rows=defaultdict(list)
    warnings=[]
    with ThreadPoolExecutor(5) as pool:
        for people,errors in pool.map(collect,grouped.items()):
            for c,p in people:
                rows[c].append(p)
            warnings.extend(errors)
    result=dict(_package(rows,day,sorted(set(warnings))),sources=seed['sources'],editions=seed['editions'])
    if not rows:
        result['expired']=True
    return result
