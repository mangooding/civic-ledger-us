"""Kansas township registers and separately scoped county election returns.

The November 2024 certified results are dated historical evidence. They never
become live confirmations. Trustee/treasurer regular terms follow K.S.A.
25-1601 and 25-313. Directory extensions require a fresh role-specific match.
"""
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _plain, _package, _read


def _document(body):
    if body.startswith(b'%PDF'):
        from pypdf import PdfReader
        return '\n'.join(p.extract_text() for p in PdfReader(BytesIO(body)).pages)
    return _plain(re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', body.decode('utf8','replace')))


def _observed(text, code, town, person):
    def words(value):
        return r'\b'+r'\W+'.join(re.findall(r'[A-Za-z0-9]+',value))+r'\b'
    name=words(person['name'])
    office=words(person['title'].removeprefix('Township '))
    place=words(town)
    county=code[1:6]
    if county=='20043':
        return bool(re.search(name+r'\W+'+place+r'\W+township\W+'+office,text,re.I))
    if county=='20161':
        year='2027' if person['role']=='clerk' else '2029'
        pattern=place+r'\W+'+office+r'\W+'+name+r'[^\n]*?\bJanuary\s+'+year+r'\b'
        return any(re.search(pattern,line,re.I) for line in text.splitlines())
    heading=r'(?i)\b([a-z]+(?:\s+[a-z]+)?)\s+township\b'
    start=re.search(place+r'\s+township\b',text,re.I)
    if not start:
        return False
    block=re.split(heading,text[start.end():],maxsplit=1)[0]
    return bool(re.search(office+r'\W+'+name,block,re.I))


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_wheat.json').read_bytes())
    old=previous or seed
    if old['checked']==day:
        return old
    until=(date.fromisoformat(day)+timedelta(days=30)).isoformat()
    rows=defaultdict(list)
    groups=defaultdict(list)
    warnings=[]
    for code,people in seed['rows'].items():
        for p in people:
            if p.get('evidence')=='election':
                if p['since']<=day<=p['end']:
                    rows[code].append(p)
            else:
                end='2027-01-10' if p['role']=='clerk' else '2029-01-07'
                if day<=end:
                    groups[p['url'].split('#')[0]].append((code,p,end))
    for url,items in groups.items():
        try:
            text=_document(reader(url))
        except Exception as exc:
            text=''
            warnings.append('KS '+items[0][0][1:6]+' ('+issue(exc)+')')
        hits=0
        for code,p,end in items:
            if text and _observed(text,code,seed['towns'][code],p):
                rows[code].append(dict(p,checked=day,indexedRoll=False,reviewBy=min(until,end)))
                hits+=1
            else:
                for prior in old['rows'].get(code,[]):
                    if (prior['name'],prior['title'],prior['url'])==(p['name'],p['title'],p['url']) and prior['reviewBy']>=day:
                        rows[code].append(prior)
        if text and hits!=len(items):
            warnings.append(f'KS {items[0][0][1:6]} ({hits}/{len(items)})')
    result=dict(_package(rows,day,warnings),sources=seed['sources'],towns=seed['towns'])
    if not result['rows']:
        result['expired']=True
    return result
