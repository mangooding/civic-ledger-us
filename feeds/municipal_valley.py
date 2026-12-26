"""Named Ohio and Indiana township offices. No contact data, candidates or expired terms."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read
from .municipal_summit import text, witness
from .municipal_ohboards import BOE, _check_elected

LICKING='https://lickingcounty.gov/depts/planning/zoninginfo/'


def county_table(raw, url, town, day):
    """The township supplies this table to the county. Read only the name column."""
    body=raw.decode('utf8','replace').split('Disclaimer:')[0]
    if _key(town+' Township') not in _key(_plain(body)) or 'Licking County' not in body:
        raise ValueError('township title')
    group=[]
    role=''
    for tr in re.findall(r'(?is)<tr\b[^>]*>(.*?)</tr>',body):
        cells=re.findall(r'(?is)<td\b[^>]*>(.*?)</td>',tr)
        if not cells:
            continue
        label=_plain(cells[0]).strip()
        if not label or re.fullmatch(r'[() 0-9.\-]{10,20}',label):
            continue
        if label.endswith(':') or re.search(r'(?i)<strong',cells[0]):
            role={'townshiptrustees':'board','fiscalofficer':'fiscal'}.get(_key(label),'')
            continue
        if not role:
            continue
        if not re.fullmatch(r"[A-Z][a-zA-Z.'() -]{2,62}",label) or len(label.split())<2 or re.search(
                r'\b(former|vacant|appointed|resigned|board|trustee|acting|pending|unknown|interim|candidate|officer|roads|inspector)\b', label,re.I):
            raise ValueError('review first column')
        group.append(dict(name=label,role=role,checked=day,url=url,
                          reviewBy=(date.fromisoformat(day)+timedelta(days=90)).isoformat(),
                          title='Township Trustee' if role=='board' else 'Township Fiscal Officer'))
    if (sorted(p['role'] for p in group)!=['board']*3+['fiscal']
            or len(set(_key(p['name']) for p in group))!=4):
        raise ValueError('expected four distinct officeholders')
    return group


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_valley.json').read_bytes())
    if day==seed['checked']:
        return seed
    if previous and previous.get('checked')==day and previous.get('sources')==seed['sources']:
        return previous
    groups=defaultdict(list)
    for code,people in seed['rows'].items():
        for p in people:
            groups[p['url']].append((code,p))
    rows=defaultdict(list)
    warnings=[]
    def fetch(url):
        entries=groups[url]
        code=entries[0][0]
        label=urlsplit(url).hostname+' '+code[1:6]
        saved=[p for c,p in entries if day<=p['reviewBy']]
        if url in seed['tables']:
            old=(previous or {}).get('rows',{}).get(code,[])
            saved=[p for p in old or saved if p['url']==url and day<=p['reviewBy']]
        elif not saved:
            return code,[],''
        try:
            raw=reader(url)
        except Exception as exc:
            return code,saved,label+' ('+issue(exc)+')'
        try:
            if url in seed['tables']:
                return code,county_table(raw,url,seed['tables'][url],day),''
            if url.startswith(BOE):
                _check_elected(raw,entries,{code:{'stem':seed['precincts'][url]}})
            elif witness(text(raw),[p['name'] for c,p in entries])!=seed['digests'][url]:
                raise ValueError('changed')
            return code,[dict(p,checked=day) for p in saved],''
        except Exception:
            return code,[],label+' (roster changed)'
    # County and precinct hosts are serial, with a stop on rate limits.
    def host_batch(urls):
        from time import sleep
        output=[]
        blocked=False
        for url in urls:
            if blocked:
                code=groups[url][0][0]
                prior=(previous or seed).get('rows',{}).get(code,[])
                group=[p for p in prior if p['url']==url and day<=p['reviewBy']]
                output.append((code,group,''))
                continue
            if output and reader is _read:
                sleep(.6)
            entry=fetch(url)
            output.append(entry)
            blocked=bool(re.search(r'HTTP (401|403|429)\b',entry[-1]))
        return output
    hosts=defaultdict(list)
    for url in seed['sources']:
        hosts[urlsplit(url).hostname].append(url)
    with ThreadPoolExecutor(5) as pool:
        for batch in pool.map(host_batch,hosts.values()):
            for code,group,warning in batch:
                if group:
                    rows[code].extend(group)
                if warning:
                    warnings.append(warning)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:
        result['expired']=True
    return result
