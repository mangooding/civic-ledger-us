"""Individual mayoral and assessor confirmations and a municipal council."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import json
import re
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _key, _plain, _read, _package
from .http_client import issue
from .directory_checks import retry_hosts
from .edition_checks import edition_matches, reviewed_pages, page_text


def table(raw, source):
    """Only parse the named office column. Ignore the contact details."""
    rows={}
    text=raw.decode('utf8','replace')
    if source=='clerks':
        for part in re.split(r'(?i)<h[23]\b',text):
            match=re.match(r'(?i)Town of (.+?) ([-.\w ’\']+?), Town Clerk\b',_plain('<h3'+part))
            if match:rows[_key(match[1]),'clerk']=match[2].strip()
        return rows
    for tr in re.findall(r'(?is)<tr\b.*?</tr>',text):
        cols=[_plain(s) for s in re.findall(r'(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>',tr)]
        if len(cols)!=4 or cols[0].startswith('City'):continue
        unit=_key(cols[0]).removeprefix('townof')
        for index,role in [(2,'assessor'),(3,'tax_collector')]:
            if source=='genesee' and index==3:continue
            name=re.split(r'\s+(?=\(?\d)',cols[index])[0].strip()
            if re.fullmatch(r"[-.\w ’']{5,64}",name) and not re.search(r'\d|vacant|interim',name,re.I):
                rows[unit,role]=name
    return rows


FELTON='https://cityoffelton.com/mayor'


def felton_mayor(raw,people):
    """Match the named mayor below the official duties, excluding widgets."""
    if len(people)!=1:return False
    code,p=people[0]
    if (code!='p2720834' or p.get('role')!='mayor' or p.get('unitName')!='Felton'
            or p.get('url')!=FELTON):return False
    html=re.sub(r'(?is)<(script|style|nav|header|footer|noscript)\b.*?</\1>',' ',
                raw.decode('utf8','replace'))
    entries=re.findall(r'(?is)<h1\b[^>]*>\s*Mayor\s*</h1>\s*'
                       r'<div\s+class="entry-content">\s*(.*?)</div>',html)
    if len(entries)!=1:return False
    parts=re.fullmatch(r'(?is)\s*<p\b[^>]*>([^<>]+)</p>\s*<p\b[^>]*>([^<>]+)</p>\s*',entries[0])
    if not parts:return False
    duties,name=map(_plain,parts.groups())
    return (duties.startswith("The responsibility of the City of Felton's Mayor is to serve ")
            and duties.endswith('guiding our community through continued growth and success.')
            and not re.search(r'(?i)\b(?:vacant|vacancy|former|interim|resigned|acting|election)\b',duties)
            and name==p['name'])


def confirm(raw,people):
    if people and people[0][1].get('url')==FELTON:return felton_mayor(raw,people)
    source=people[0][1]['directoryType']
    if source in ('genesee','clerks','monroe'):
        offices=table(raw,source)
        if not offices:raise ValueError('county layout changed')
        return all(_key(offices.get((_key(p['unitName']),p['role']),''))==_key(p['printed'])
                   for c,p in people)
    text=_plain(re.sub(r'(?is)<(script|style)\b.*?</\1>',' ',raw.decode('utf8','replace')))
    if len(text)<120 or re.search(r'(?i)access denied|verify you are human|page not found',text):
        raise ValueError('directory unavailable')
    normalized=_key(text)
    if source=='savannah':
        return 'savannah' in normalized and all(
            _key(p['name']) in normalized.partition(_key(p['title']))[2][:83] for c,p in people)
    return all(_key(p['unitName']) in normalized and
               any(re.search(r'\bmayor\b',text[max(0,x.start()-45):x.end()+45],re.I)
                   for x in re.finditer(re.escape(p['name']),text,re.I)) for c,p in people)


def refresh(previous,day,reader=_read):
    today=date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_localroll.json').read_bytes())
    old=previous or seed
    editions,version=reviewed_pages()
    groups=defaultdict(list)
    for c,people in seed['rows'].items():
        for p in people:groups[p['url']].append((c,p))
    # A new edition elsewhere must not cause a second statewide read. Only
    # retry unambiguous office errors, never denials or a host's siblings.
    retry=None
    if old.get('checked')==day and set(old.get('sources',()))==set(seed['sources']):
        if old.get('officeRetry')==day:return old
        notes=defaultdict(list)
        for warning in old.get('warnings',()):
            notes[warning.partition(' ')[0]].append(warning)
        hosts=[urlsplit(u).hostname for u in groups]
        retry={host for host,issues in notes.items() if hosts.count(host)==1
               and all(w.endswith((' (ValueError)',' (office review)')) for w in issues)}
        if not retry:
            retry=retry_hosts(old,seed,day,old.get('edition')) or set()
        if not retry:return old

    def one(url):
        group=groups[url]
        try:
            raw=reader(url)
            if edition_matches(editions.get(url),page_text(raw),group,day):
                return [(c,dict(p,checked=day,indexedRoll=False)) for c,p in group],''
            if confirm(raw,group):
                return [(c,dict(p,checked=day,indexedRoll=False,
                                reviewBy=(today+timedelta(days=30)).isoformat())) for c,p in group],''
            warning='office review'
        except Exception as exc:
            warning=issue(exc)
        return [(c,p) for c in {x[0] for x in group} for p in old['rows'].get(c,[])
                if p['url']==url and p['reviewBy']>=day],urlsplit(url).hostname+' ('+warning+')'

    rows=defaultdict(list)
    warnings=[]
    if retry:
        for c,people in old['rows'].items():
            for p in people:
                if urlsplit(p['url']).hostname not in retry and p['reviewBy']>=day:rows[c].append(p)
        warnings=[w for w in old.get('warnings',[]) if w.partition(' ')[0] not in retry]
    with ThreadPoolExecutor(4) as pool:
        for records,warning in pool.map(one,(u for u in sorted(groups) if not retry or urlsplit(u).hostname in retry)):
            for c,p in records:rows[c].append(p)
            if warning:warnings.append(warning)
    result=dict(_package(rows,day,warnings),sources=seed['sources'],edition=version,feltonEntry=True)
    if retry:result.update(transientRetry=day,officeRetry=day)
    if not rows:result['expired']=True
    return result
