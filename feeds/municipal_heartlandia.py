"""Indexed Iowa county minutes and published resolutions for three offices.

The seed is a dated observation from the indexed text. A response or a
partial match never changes the appointment date or extends the window.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
import json
from urllib.parse import urlsplit

from .http_client import issue
from .directory_checks import fingerprint, sources
from .municipal_mayor import ROOT, _package, _read, _plain, _key


def _check(body,person,place):
    if '#page=' in person['url']:
        if not body.startswith(b'%PDF'):raise ValueError('missing meeting minutes')
        from pypdf import PdfReader
        text=PdfReader(BytesIO(body)).pages[int(person['url'].partition('#page=')[2])-1].extract_text()
    else:
        text=_plain(body.decode('utf8','replace'))
    content=_key(text)
    name=_key(person['name'])
    role=_key(place+person['title'])
    start=content.find(name)
    if start<0:raise ValueError('not found in proceedings')
    nearby=content[max(0,start-240):start+300]
    if person['role']=='clerk':
        if not ('appoint'+name in nearby and role in nearby and
                'termendingdecember312028motioncarried' in nearby.replace('endingon','ending')):
            raise ValueError('appointment needs review')
    elif not ('oathofoffice' in nearby and name+role in nearby and 'generalelection' in nearby):
        raise ValueError('oath needs review')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_heartlandia.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous['checked']==day and previous.get('editions')==seed['editions']:
        return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    groups=sources(seed['rows'])
    def collect(url):
        group=groups[url]
        active=[(c,p) for c,p in group if p['checked']<=day<=min(p['reviewBy'],p.get('end',p['reviewBy']))]
        if not active:return [],None
        if fingerprint(group)!=seed['editions'][url]:
            return [],urlsplit(url).hostname+' (roster changed)'
        try:
            body=reader(url)
            for c,p in active:_check(body,p,geo[c]['stem'])
        except Exception as exc:
            return active,urlsplit(url).hostname+' '+active[0][0]+' ('+issue(exc)+')'
        return active,None
    rows={}
    warnings=[]
    with ThreadPoolExecutor(3) as pool:
        for group,warning in pool.map(collect,seed['sources']):
            for c,p in group:rows.setdefault(c,[]).append(p)
            if warning:warnings.append(warning)
    result=dict(_package(rows,day,warnings),sources=seed['sources'],editions=seed['editions'])
    if not rows:result['expired']=True
    return result
