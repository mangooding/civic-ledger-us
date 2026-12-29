"""Council and board panels on official municipal pages.

Read only public labels. Discard all other fields, including contact details.
The displayed municipality, module, person and office must remain together.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from html import unescape
import json
import re
from urllib.parse import urljoin

from .http_client import issue
from .municipal_mayor import ROOT, _package, _read


def panel(url, reader):
    html=reader(url).decode('utf8')
    links=re.findall(r"""import\(['"](/api/public/mwjsPeople\?[^'"\\\s]+)['"]\)""",html)
    if not 1<=len(links)<=2:
        raise ValueError('page changed')
    for path in links:
        blob=reader(urljoin(url,unescape(path))).decode('utf8')
        start='var mwjsMemberData='
        if not blob.startswith(start):
            raise ValueError('public panel format')
        data=json.JSONDecoder().raw_decode(blob,len(start))[0]
        heading=data['categories'][0]['name'].strip()
        for member in data['people']:
            name=' '.join(member['personName'].split())
            labels=[q['ItemText'].replace('\u200b','').strip() for q in member['cats']]
            yield name,heading,labels


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_publicpanels.json').read_bytes())
    if previous and day==previous.get('checked') and reader is _read:
        return previous
    cutoff=(date.fromisoformat(day)+timedelta(days=28)).isoformat()
    def check(c):
        group=seed['rows'][c]
        url=group[0]['url']
        try:
            found=list(panel(url,reader))
            if sorted(found)!=sorted(tuple(entry) for entry in seed['labels'][c]):
                return c,[],c+' (office review)'
            return c,[dict(p,checked=day,reviewBy=cutoff) for p in group
                      if int(p.get('endYear',9999))>=int(day[:4]) and p.get('end','9999')>=day],None
        except Exception as exc:
            old=(previous or {}).get('rows',{}).get(c,[])
            return c,[p for p in old if p.get('reviewBy','')>=day and p.get('end','9999')>=day
                      and int(p.get('endYear',9999))>=int(day[:4])],c+' ('+issue(exc)+')'
    rows={}
    warnings=[]
    with ThreadPoolExecutor(4) as pool:
        for c,group,note in pool.map(check,sorted(seed['rows'])):
            if group:rows[c]=group
            if note:warnings.append(note)
    return dict(_package(rows,day,warnings),sources=seed['sources'],expired=not rows)
