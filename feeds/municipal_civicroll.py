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

from .directory_checks import fingerprint, failure_reason
from .http_client import issue
from .municipal_deskroll import clean, reviewed_section
from .municipal_mayor import ROOT, _package, _read

CATTARAUGUS='https://www.cattco.gov/sites/default/files/downloads/county-directory-20260520-reduced-booklet-format.pdf'


def read_edition(url,reader):
    # The reviewed 36-page booklet is 6,898,909 bytes, above the generic
    # HTML reader's 6 MB cap. Keep the existing digest and all other limits.
    if url==CATTARAUGUS and reader is _read:
        return reader(url,limit=8_000_000)
    return reader(url)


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
    grouped=defaultdict(lambda:defaultdict(list))
    for code,people in seed['rows'].items():
        for person in people:
            url=person['url'].split('#')[0]
            grouped[urlsplit(url).hostname][url].append((code,person))
    rows=defaultdict(list)
    warnings=[]
    partial=bool(previous and previous.get('checked')==day and previous.get('sources')==seed['sources'])
    if partial:
        # Legacy warnings identify a municipality, sometimes with several
        # separate office pages. Recheck every page sharing that label, but
        # do not revisit successful siblings or a host that denied access.
        notes=previous.get('warnings',[])
        blocked={w.partition(' ')[0] for w in notes if failure_reason(w)!='content_review'}
        failed={w.partition(' (')[0] for w in notes if failure_reason(w)=='content_review'}
        touched=set()
        selected=defaultdict(dict)
        prior_editions=previous.get('editions',{})
        for host,files in grouped.items():
            if host in blocked:continue
            for url,roster in files.items():
                label=host+' '+roster[0][0]
                changed=url in prior_editions and prior_editions[url]!=seed['editions'][url]
                if changed or (label in failed and previous.get('reviewRetry')!=day):
                    selected[host][url]=roster
                    touched.add(label)
        if not selected:return previous
        grouped=selected
        reread={u for files in selected.values() for u in files}
        for code,people in previous['rows'].items():
            for p in people:
                if p['url'].partition('#')[0] not in reread and p['reviewBy']>=day:
                    rows[code].append(p)
        warnings=[w for w in notes if w.partition(' (')[0] not in touched]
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
                        signature(read_edition(url,reader),edition)==edition['digest'])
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

    with ThreadPoolExecutor(5) as pool:
        for people,errors in pool.map(collect,grouped.items()):
            for c,p in people:
                rows[c].append(p)
            warnings.extend(errors)
    result=dict(_package(rows,day,sorted(set(warnings))),sources=seed['sources'],editions=seed['editions'])
    if partial:result['reviewRetry']=day
    if not rows:
        result['expired']=True
    return result
