"""Ward County township register. Preserve an indexed copy for a bounded period.

Only a complete current county section may renew a person's review date.
Check jurisdiction, heading, name and position together; no matching across
nearby cities or from names elsewhere in the county directory.
"""
from datetime import date, timedelta
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


WARD = 'https://www.co.ward.nd.us/m/directory/department?did=41'
BACKUP = 'https://wardnd.gov/m/directory/department?did=41'


def _ward_matches(raw, seed):
    text = raw.decode('utf8','replace')
    text = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', text)
    lines = [_plain(x) for x in re.split(r'(?is)</?(?:h[1-6]|p|li|dt|dd|td|div|br|span|a)\b[^>]*>',text)]
    lines = [x for x in lines if x]
    if 'wardcounty' not in _key(' '.join(lines)):
        return set()
    by_key = {_key(town+' Township'):code for code,town in seed['towns'].items()}
    # Do not let one township's roster spill over into a namesake city.
    sections = {}
    code = None
    for line in lines:
        if re.fullmatch(r"[A-Za-z .’'-]+ (Township|City)",line):
            code = by_key.get(_key(line))
            if code:
                sections.setdefault(code,[]).append([])
        elif code:
            sections[code][-1].append(_key(line))
    matched = set()
    for c,blocks in sections.items():
        expected = {(_key(p['name']),_key(p['title'].removeprefix('Township '))) for p in seed['rows'][c]}
        for block in blocks:
            if all((n+t in block or any(block[j:j+2] == [n,t] for j in range(len(block)-1))) for n,t in expected):
                matched.add(c)
                break
    return matched


def refresh(previous,day,reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_range.json').read_bytes())
    old = previous or seed
    if old['checked']==day and old['sources']==seed['sources']:
        return old
    rows = {}
    warnings = []
    matched = set()
    failures = []
    for url in (WARD,BACKUP):
        try:
            hits = _ward_matches(reader(url),seed)
            if not hits:
                raise ValueError('township directory not recognized')
            matched |= hits
            for c in hits:
                rows[c]=[dict(p,checked=day,url=url,reviewBy=(today+timedelta(days=60)).isoformat())
                         for p in seed['rows'][c]]
            if matched == set(seed['towns']):
                break
        except Exception as exc:
            failures.append(issue(exc))
    if matched != set(seed['towns']):
        warnings.append('ND Ward township directories '+str(len(matched))+'/'+str(len(seed['towns']))+
                        ' ('+(', '.join(failures) or 'roster changed')+')')
    for c in set(seed['towns'])-matched:
        current = [p for p in old['rows'].get(c,[]) if p['reviewBy']>=day]
        if current:
            rows[c]=current
    doc = dict(_package(rows,day,warnings),sources=seed['sources'],towns=seed['towns'])
    if not rows:
        doc['expired']=True
    return doc
