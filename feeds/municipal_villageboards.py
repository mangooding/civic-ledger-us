"""Public office labels embedded by Nebraska city and village websites."""
from collections import defaultdict
from datetime import date, timedelta
from html import unescape
import json
import re
from urllib.parse import urljoin

from .http_client import issue
from .municipal_mayor import ROOT, _plain, _package, _read

ALVO='https://www.alvo.gov/board-of-trustee'
LOUP='https://loupcityne.gov/city-government/'
PAGES={
    'p3129470': (LOUP,),
    'p3101150': (ALVO,),
    'p3104615': ('https://bertrandne.gov/trustees','https://bertrandne.gov/staff'),
    'p3108150': ('https://cedarbluffsne.gov/board','https://cedarbluffsne.gov/staff'),
    'p3111825': ('https://curtis-ne.gov/electedofficials',)
}
TITLES={'Trustee':'board', 'Chairperson':'chair', 'Vice Chair':'vicechair',
        'Village Clerk/Treasurer':'clerk_treasurer','Clerk/Treasurer':'clerk_treasurer',
        'Mayor':'mayor','West Ward':'council','East Ward':'council',
        'Council President: East Ward':'council'}


def visible_offices(url, reader):
    raw=reader(url).decode('utf8','strict')
    if url==LOUP:
        text=_plain(raw).split('Current Governing Body',1)[-1]
        if not text.startswith('Mayor:') and not text.strip().startswith('Mayor:'):
            raise ValueError('changed government roster')
        for name,title,term in [
            ('Andrew Iske','Mayor','December 7, 2030'),
            ('Maggie Sekutera','Council President','December 5, 2028'),
            ('Marc Krueger','Council Member','December 5, 2028'),
            ('Jennifer Smydra','Council Member','December 3, 2030'),
            ('Randy Heil','Council Member','December 3, 2030')]:
            field={'Andrew Iske':'Mayor: '+name, 'Maggie Sekutera':name+' Council President',
                   'Marc Krueger':name+' Zoning Administrator'}.get(name,name+' Council')
            if field+' Term: '+term not in text:
                raise ValueError('office or term changed')
            yield name,title
        return
    if url==ALVO:
        text=_plain(raw)
        # Exclude the explicitly vacant seat and two 2026 term endings.
        for name, title in [('Karen Morgan','Trustee'),('Chris Juilfs','Chairperson')]:
            match=re.search(re.escape(title+': '+name)+r'(?: \(Filled [^)]{1,80}\))? Term: 2024-2028',text)
            if not match:
                raise ValueError('appointment or term changed')
            yield name,title
        return
    # Parse the page's own public People module as data only. Never evaluate
    # code or use the general directory, contact fields or hidden templates.
    links=re.findall(r"""import\(['"](/api/public/mwjsPeople\?[^'"\\\s]+)['"]\)""",raw)
    if len(links)!=1:
        raise ValueError('unknown public roster')
    script=reader(urljoin(url,unescape(links[0]))).decode('utf8')
    prefix='var mwjsMemberData='
    if not script.startswith(prefix):
        raise ValueError('directory format')
    data=json.JSONDecoder().raw_decode(script,len(prefix))[0]
    for entry in data['people']:
        label=entry['cats'][0]['ItemText'].strip()
        if url.endswith('/staff') and label not in ('Village Clerk/Treasurer','Clerk/Treasurer'):
            continue
        if label not in TITLES:
            raise ValueError('unknown office')
        yield ' '.join(entry['personName'].split()),label


def refresh(previous, day, reader=_read):
    if reader is _read and previous and previous.get('checked')==day:
        return previous
    seed=json.loads((ROOT/'data/municipal_villageboards.json').read_bytes())
    old=defaultdict(list)
    for code,group in (previous or {}).get('rows',{}).items():
        for p in group:
            old[p['url']].append(p)
    rows=defaultdict(list)
    warnings=[]
    for code,pages in PAGES.items():
        for url in pages:
            records=[q for q in seed['rows'][code] if q['url']==url]
            if code=='p3111825' and day>seed['rows'][code][0]['reviewBy']:
                continue
            try:
                found=list(visible_offices(url,reader))
                if not records or sorted(found)!=sorted((q['name'],q['title']) for q in records):
                    warnings.append(code+' '+url.rsplit('/',1)[1]+' (office review)')
                    continue
                cutoff=(date.fromisoformat(day)+timedelta(days=28)).isoformat()
                for q in records:
                    if q.get('end','9999')<day:continue
                    if q.get('evidence') and url!=LOUP:
                        if q['reviewBy']>=day:
                            rows[code].append(q)
                    else:
                        current=dict(q,checked=day,reviewBy=cutoff)
                        if url==LOUP:
                            current.pop('evidence',None)
                            current.pop('indexedRoll',None)
                        rows[code].append(current)
            except Exception as exc:
                warnings.append(code+' '+url.rsplit('/',1)[1]+' ('+issue(exc)+')')
                kept=[q for q in old[url] if q['reviewBy']>=day]
                if kept:rows[code].extend(kept)
    return dict(_package(dict(rows),day,warnings),expired=not rows,
                sources=sorted(u for pages in PAGES.values() for u in pages))
