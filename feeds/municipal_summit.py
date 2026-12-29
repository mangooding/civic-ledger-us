"""Town-level office lists and Indiana board terms checked against official rosters."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import re
from urllib.parse import urlsplit
from .municipal_mayor import ROOT, _key, _plain, _read, _package
from .directory_checks import failure_reason, sources
from .http_client import issue


def text(raw):
    if raw.startswith(b'%PDF-'):
        from pypdf import PdfReader
        return '\n'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(BytesIO(raw)).pages)
    return _plain(re.sub(r'(?is)<(style|script|nav|svg)\b.*?</\1>', ' ', raw.decode('utf8','replace')))


def witness(body, names):
    # Compare the reviewed roster and surrounding headings without storing
    # contact details, changing calendars, or site navigation in public data.
    body=_key(body)
    ranges=[]
    for name in names:
        key=_key(name)
        pos=body.find(key)
        if pos<0:
            raise ValueError('name missing')
        ranges.append((pos,pos+len(key)))
    start=min(x for x,y in ranges)
    end=max(y for x,y in ranges)
    return sha256(body[max(0,start-36):end+36].encode()).hexdigest()


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_summit.json').read_bytes())
    if seed['checked']==day:
        return seed
    grouped=defaultdict(list)
    for code,people in seed['rows'].items():
        for p in people:
            grouped[p['url']].append((code,p))
    held=sources((previous or seed)['rows'])
    rows=defaultdict(list)
    warnings=[]
    urls=seed['sources']
    partial=bool(previous and previous.get('checked')==day and previous.get('sources')==urls)
    if partial:
        # A reviewed edition can change on the same day. Replaying every
        # unrelated host would replace successful reads with transient errors.
        by_host=defaultdict(list)
        for url in urls:
            by_host[urlsplit(url).hostname].append(url)
        notes=defaultdict(list)
        for message in previous.get('warnings',[]):
            notes[message.partition(' (')[0]].append(message)
        changed=set()
        prior_digests=previous.get('digests',{})
        for host,links in by_host.items():
            if any(failure_reason(w)!='content_review' for w in notes[host]):
                continue
            changed.update(u for u in links if u in prior_digests and prior_digests[u]!=seed['digests'][u])
            if notes[host] and len(links)==1 and previous.get('reviewRetry')!=day:
                changed.add(links[0])
        if not changed:return previous
        # A shared host label does not identify a specific failed page.
        for host,messages in notes.items():
            if not by_host[host] or not set(by_host[host])<=changed:
                warnings.extend(messages)
        for url,group in held.items():
            if url not in changed:
                for c,p in group:
                    if p['reviewBy']>=day:rows[c].append(p)
        urls=[u for u in urls if u in changed]

    def visit(url):
        records=[(c,p)for c,p in grouped[url] if day<=p['reviewBy']]
        if not records:
            return [],''
        host=urlsplit(url).hostname
        try:
            raw=reader(url)
        except Exception as exc:
            # A rejected or truncated download provides no evidence of a
            # vacancy. Keep only people actually present in the prior run.
            return [(c,p) for c,p in held[url] if p['reviewBy']>=day],host+' ('+issue(exc)+')'
        try:
            fingerprint=witness(text(raw),[p['name'] for c,p in grouped[url]])
            if fingerprint!=seed['digests'][url]:
                return [],host+' (roster changed)'
            return [(c,dict(p,checked=day)) for c,p in records],''
        except ValueError:
            return [],host+' (roster changed)'
        except Exception as exc:
            return [(c,p) for c,p in held[url] if p['reviewBy']>=day],host+' ('+issue(exc)+')'

    with ThreadPoolExecutor(5) as pool:
        for group,warning in pool.map(visit,urls):
            for code,p in group:
                rows[code].append(p)
            if warning:
                warnings.append(warning)
    output=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if partial:output['reviewRetry']=day
    if not rows:
        output['expired']=True
    return output
