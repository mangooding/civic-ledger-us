"""Town government rosters reviewed by jurisdiction and office.

Recheck the same site's visible name and role together. For a council list
without individual titles require the reviewed sequence of members. Do not
automatically turn an unmatched string, vacancy, or contact into a successor.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
import re
from urllib.parse import urljoin,urlsplit

from .municipal_mayor import _plain,_package,_key,ROOT
from .municipal_sites import seed
import json
import requests


def page(url):
    host=urlsplit(url).hostname.removeprefix('www.')
    for _ in range(4):
        loc=urlsplit(url)
        if loc.scheme!='https' or loc.netloc not in (host,'www.'+host):
            raise ValueError('roster moved')
        with requests.get(url,timeout=(6,18),allow_redirects=False,stream=True)as r:
            if r.is_redirect:
                url=urljoin(url,r.headers['location'])
                continue
            r.raise_for_status()
            if 'text/html' not in r.headers.get('Content-Type','').lower():
                raise ValueError('expected HTML')
            buf=bytearray()
            for block in r.iter_content(65536):
                buf.extend(block)
                if len(buf)>3_000_000:raise ValueError('roster size')
            return bytes(buf)
    raise ValueError('redirect chain')


def visible(raw):
    s=raw.decode('utf-8','replace')
    s=re.sub(r'(?is)<(script|style|nav|header|footer|noscript|iframe|form|svg)\b.*?</\1>|<!--.*?-->',' ',s)
    return _key(_plain(s))


def refresh(previous,day,reader=page):
    if previous and previous.get('checked')==day:return previous
    manifest=json.loads((ROOT/'data/municipal_direct.json').read_bytes())
    hosts=seed()['hosts']
    previous=previous or manifest
    def check(code):
        specs=manifest['rows'][code]
        active=[p for p in specs if not p.get('end') or day<=p['end']]
        if not active:return [],''
        url=active[0]['url']
        try:
            place=urlsplit(url)
            if place.scheme!='https' or place.netloc.removeprefix('www.')!=hosts[code]:
                raise ValueError('cross-jurisdiction link')
            text=visible(reader(url))
            if not text:raise ValueError('empty')
        except Exception as exc:
            # Retry daily without advancing the date on a failed read.
            until=(date.fromisoformat(day)-timedelta(days=30)).isoformat()
            return [p for p in previous['rows'].get(code,[]) if p['checked']>=until
                    and (not p.get('end') or day<=p['end'])],type(exc).__name__
        found=[]
        if active[0].get('listOrder'):
            # Require the same list in order, close to the same heading.
            active.sort(key=lambda p:p['listOrder'])
            keys=[_key(active[0]['match'][0])]+[_key(p['name']) for p in active]
            if not re.search('.{0,480}?'.join(keys),text):return [],'council list changed'
        for p in active:
            witness=p['match']
            if not all(_key(piece) in text for piece in witness):continue
            if not any(_key(p['name']) in _key(piece) for piece in witness):continue
            found.append(dict(p,checked=day))
        return found,'' if len(found)==len(active) else 'roster changed'
    rows={};warnings=[]
    with ThreadPoolExecutor(5) as pool:
        for code,(found,reason) in zip(manifest['rows'],pool.map(check,manifest['rows'])):
            if found:rows[code]=found
            if reason:warnings.append(hosts[code]+' ('+reason+')')
    result=dict(_package(rows,day,warnings),sources=manifest['sources'])
    if not rows:result['expired']=True
    return result
