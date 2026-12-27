"""Iowa township offices, keeping publication dates and evidence classes distinct.

The secondary results table can only confirm its own prior transcription.
The links to official ZIP files identify the cited contests. They do not
establish that a name has been verified against a raw state file.
"""
from collections import defaultdict
from datetime import date
from html import unescape
from io import BytesIO
import json
import re
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _package, _read, _key
from .http_client import issue

TALLY='https://www.votedash.net/state/ia/elections?year=2024'
DIRECTORY='https://cms4files1.revize.com/buchanancounty/Township%20Trustees%20and%20Clerks%202025.pdf'
NOTICE='https://iaarchives.newzgroup.com/IALegals/2026/45940-2026-02-04_1002.pdf'


def plain(s):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', s)).split())


def key(s):
    return re.sub('[^a-z0-9]', '', s.lower())


def _candidates(cell):
    if not plain(cell) or plain(cell)=='Unopposed':
        return []
    results=[]
    for block in re.split(r'<br\s*/?>',cell):
        match=re.fullmatch(r'(.+?) ([0-9,]+) · \d+(?:\.\d+)?%', plain(block))
        if not match:return None
        results.append((match[1],int(match[2].replace(',',''))))
    return results


def safe_winners(row):
    t=re.findall(r'<td[^>]*>(.*?)</td>',row,re.S)
    if len(t)!=5:return None
    title=plain(t[0])
    match=re.fullmatch(r'(.+) Township Trustee(?: ([23]) seats)?',title)
    if not match:return None  # no special elections, vacancies, or ambiguous term labels
    town=match[1]
    seats=int(match[2] or 1)
    winners=_candidates(t[1])
    others=_candidates(t[2])
    write=plain(t[3]).replace(',','')
    if (not winners or len(winners)>seats or others is None or
            (write and not write.isdigit())):return None
    names=[key(n) for n,v in winners+others]
    if len(set(names))!=len(names):return None
    write=int(write or 0)
    last=max([write]+[v for n,v in others])
    safe=[]
    for name,votes in winners:
        if votes<=last or votes<=1:continue
        if sum(v>=votes for n,v in winners+others)>seats:continue
        if not re.fullmatch(r"[A-Za-zÀ-ÿ .,’'()-]{4,66}",name) or len(name.split())<2:continue
        if re.search(r'\b(vacant|write|scattering|unknown|total)\b|([a-z])\2\2',name,re.I):continue
        safe.append((name,votes,seats,write,last))
    return town,safe


def parse(raw):
    text=raw.decode('utf8','replace')
    if 'Iowa elections, 2024' not in text:raise ValueError('edition')
    docs={key(name):url for url,name in re.findall(
        r'<a href="(https://results\.enr\.clarityelections\.com/IA/[^"]+/reports/detailxml\.zip)"[^>]*>Iowa Secretary of State, 2024 General Election results, ([^<]+) County detail\.xml',text)}
    if len(docs)!=99:raise ValueError('Iowa county index')
    seen=defaultdict(list)
    for county,head,body in re.findall(r'<h3>([^<]+)</h3><div class="tbl">([^<]*<table[^>]*>.*?</thead>)<tbody>(.*?)</tbody>',text,re.S):
        k=key(unescape(county))
        if k not in docs or plain(head)!='Seat Won Others Write-ins Margin':continue
        for row in re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S):
            parsed=safe_winners(row)
            if parsed:seen[k,key(parsed[0])].append((docs[k],parsed[1]))
    return {k:v[0] for k,v in seen.items() if len(v)==1}


def _check_pdf(raw,records,geo):
    if not raw.startswith(b'%PDF'):raise ValueError('county publication unavailable')
    from pypdf import PdfReader
    pages=PdfReader(BytesIO(raw)).pages
    parsed={}
    for c,p in records:
        n=int(p['url'].split('#page=')[1])
        if n not in parsed:parsed[n]=_key(pages[n-1].extract_text())
        page=parsed[n]
        town=_key(geo[c]['stem']+' Township')
        section=page.partition(town)[2].split('township')[0]
        if _key(p['name']) not in section:raise ValueError('review township or name')
        if p['role']=='clerk' and 'clerk' not in section:raise ValueError('review office')


def refresh(previous,day,reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_riverbend.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    if previous and previous.get('checked')==day and previous.get('sources')==seed['sources']:return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    county=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    groups=defaultdict(list)
    rows=defaultdict(list)
    for c,group in seed['rows'].items():
        for p in group:
            if p['checked']<=day<=p['reviewBy']:
                rows[c].append(p)
                groups[p['url'].partition('#')[0]].append((c,p))
    errors=[]
    for url,group in groups.items():
        try:
            raw=reader(url)
            if url==TALLY:
                docs=parse(raw)
                for c,p in group:
                    k=(key(county[c[1:6]]['name'].removesuffix(' County')),key(geo[c]['stem']))
                    link,results=docs.get(k,('',[]))
                    if link!=p['contest'] or p['name'] not in {r[0]for r in results}:
                        raise ValueError('vote totals or contest changed')
            else:_check_pdf(raw,group,geo)
        except Exception as exc:
            errors.append(urlsplit(url).hostname+' '+group[0][0]+' ('+issue(exc)+')')
    result=dict(_package(rows,day,errors),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
