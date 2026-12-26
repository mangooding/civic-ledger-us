"""Municipal clerk, recorder and treasurer lists from two Secretaries of State.

Only public names, offices and their jurisdictions enter the published data.
A cached edition cannot extend a term. A changed position needs review.
"""
from collections import defaultdict
from datetime import date,timedelta
from io import BytesIO
import json
import re

from .municipal_mayor import ROOT, _plain, _key, _package, _read
from .http_client import issue


def wv_table(raw):
    table={}
    document=raw.decode('utf8','replace')
    for part in re.findall(r'<table\b.*?</table>',document,re.I|re.S):
        found=False
        for tr in re.findall(r'<tr\b.*?</tr>',part,re.I|re.S):
            cols=[_plain(x).strip() for x in re.findall(r'<t[hd]\b[^>]*>(.*?)</t[hd]>',tr,re.I|re.S)]
            if len(cols)!=5:continue
            if [_key(x) for x in cols]==['city','county','address','clerk','recorder']:
                found=True
                continue
            if not found:continue
            town,county,_,clerk,recorder=cols
            key=(_key(town),_key(county))
            if key in table:raise ValueError('duplicate jurisdiction')
            table[key]={'clerk':_key(clerk),'recorder':_key(recorder)}
    return table


def vt_table(raw):
    from pypdf import PdfReader
    if not raw.startswith(b'%PDF'):raise ValueError('not a guide')
    body='\n'.join(p.extract_text() for p in PdfReader(BytesIO(raw)).pages)
    if not re.search(r'Updated\s+\w+\s+2026',body[:1500],re.I):
        raise ValueError('guide year changed')
    return vt_sections(body)


def vt_sections(text):
    table={}
    parts=re.split(r"(?im)^\s*([A-Z][A-Za-z '.-]{1,45})\s*\(([A-Za-z ]{2,26}) County\)\s*$",text)
    for town,county,body in zip(parts[1::3],parts[2::3],parts[3::3]):
        row={}
        for line in body.splitlines()[:48]:
            hit=re.fullmatch(r"(?i)\s*(clerk|treasurer)\s*:\s*([a-z .’'-]{3,65})\s*",line)
            if hit:row[hit[1].lower()]=_key(hit[2])
            hit=re.fullmatch(r"(?i)\s*([a-z .’'-]{3,65}),\s*(clerk|treasurer)\s*",line)
            if hit:row[hit[2].lower()]=_key(hit[1])
        key=(_key(town),_key(county))
        if key not in table:table[key]=row
        else:table[key]={}  # town and village namesakes
    return table


def matches(rec,observed):
    roles={'clerk_recorder':('clerk','recorder'),'clerk_treasurer':('clerk','treasurer')}
    return all(observed.get(r)==_key(rec['name']) for r in roles.get(rec['role'],(rec['role'],)))


def refresh(previous,day,reader=_read):
    current=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_register.json').read_bytes())
    old=previous or seed
    if old['checked']==day:return old
    wv,vt=seed['sources']
    out=defaultdict(list)
    warnings=[]
    for url,parse in ((wv,wv_table),(vt,vt_table)):
        if url==vt and day>'2026-12-31':
            warnings.append('VT guide needs next edition')
            continue
        try:
            table=parse(reader(url,limit=18_000_000))
            if len(table)<170:raise ValueError('incomplete directory')
        except Exception as exc:
            warnings.append(('WV' if url==wv else 'VT')+' ('+issue(exc)+')')
            for code,records in old['rows'].items():
                for p in records:
                    if p['url']==url and day<=p['reviewBy']:out[code].append(p)
            continue
        failed=0
        for code,group in seed['rows'].items():
            if group[0]['url']!=url:continue
            unit=seed['units'][code]
            observed=table.get((_key(unit['town']),_key(unit['county'])),{})
            for p in group:
                if matches(p,observed):
                    deadline=(current+timedelta(days=30)).isoformat() if url==wv else p['reviewBy']
                    out[code].append(dict(p,checked=day,indexedRoll=False,reviewBy=deadline))
                else:failed+=1
        if failed:warnings.append(('WV' if url==wv else 'VT')+' (changed entries '+str(failed)+')')
    result=dict(_package(out,day,warnings),sources=seed['sources'])
    if not out:result['expired']=True
    return result
