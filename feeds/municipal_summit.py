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
    if (previous and previous.get('checked')==day and previous.get('sources')==seed['sources']
            and previous.get('digests')==seed['digests']):
        return previous
    grouped=defaultdict(list)
    for code,people in seed['rows'].items():
        for p in people:
            grouped[p['url']].append((code,p))

    def visit(url):
        records=[(c,p)for c,p in grouped[url] if day<=p['reviewBy']]
        if not records:
            return [],''
        host=urlsplit(url).hostname
        try:
            raw=reader(url)
            fingerprint=witness(text(raw),[p['name'] for c,p in grouped[url]])
            if fingerprint!=seed['digests'][url]:
                return [],host+' (roster changed)'
            return [(c,dict(p,checked=day)) for c,p in records],''
        except ValueError:
            return [],host+' (roster changed)'
        except Exception as exc:
            return records,host+' ('+issue(exc)+')'

    rows=defaultdict(list)
    warnings=[]
    with ThreadPoolExecutor(5) as pool:
        for group,warning in pool.map(visit,seed['sources']):
            for code,p in group:
                rows[code].append(p)
            if warning:
                warnings.append(warning)
    output=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:
        output['expired']=True
    return output
