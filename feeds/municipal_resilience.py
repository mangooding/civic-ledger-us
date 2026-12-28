"""State-published municipal emergency and floodplain assignments.

Match explicit place headings only. No extrapolation from a county contact
to the towns it covers. Contact fields never leave the parser.
"""
from collections import defaultdict
import csv
from datetime import date,timedelta
from functools import lru_cache
from io import StringIO
import json
import re
from time import sleep

from .municipal_mayor import ROOT, _key, _plain, _read, _package
from .municipal_lakes import _valid_name
from .http_client import issue

OWRB='https://oklahoma.gov/content/dam/ok/en/owrb/csvs/floodplain-accreditation-table.csv'
SEMA='https://sema.dps.mo.gov/county/search.php?id='
OFFICES={'flood_admin':'Floodplain Administrator','emergency_coord':'Emergency Coordinator'}

@lru_cache(maxsize=1)
def places():
    rows=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    by=defaultdict(list)
    for c,g in rows.items():
        if g['state'] not in ('MO','OK') or g['kind'] not in ('city','town','village'):continue
        for f in (['OK'] if g['state']=='OK' else g['counties']):
            by[f,_key(g['stem'])].append(c)
    return {key:cs[0] for key,cs in by.items() if len(cs)==1}

def record(name,role,src,day):
    if name.casefold() in ('city hall','town hall','village hall') or not _valid_name(name) or len(name.split())<2 or re.search(
            r'\b(?:department|coordinator|emergency|vacant|fire|management|office|police|chief|contact|team|floodplain|senior staff|see|services|public|administrator|EMA|official|appointed|planning|works|engineer|director)\b',name,re.I):
        return None
    return dict(name=name,role=role,title=OFFICES[role],url=src,checked=day,
                evidence='directory',reviewBy=(date.fromisoformat(day)+timedelta(days=30)).isoformat())

def oklahoma(raw,day):
    table=csv.reader(StringIO(raw.decode('utf-8-sig')))
    if next(table,[])!=['Community','First and Last Name','Phone','Email']:
        raise ValueError('OWRB fields')
    rows=defaultdict(list)
    shared=defaultdict(list)
    for fields in table:
        if not any(fields):continue
        if len(fields)!=4:raise ValueError('OWRB columns')
        town,name,phone,mail=(x.strip() for x in fields)
        c=places().get(('OK',_key(town)))
        if not c:continue
        if c in rows:raise ValueError('OWRB duplicate jurisdiction')
        p=record(' '.join(name.split()),'flood_admin',OWRB,day)
        if not p:continue
        rows[c].append(p)
        # Only link an exact listed name, phone and work mailbox. Store
        # municipality IDs only, no individual contact values or hashes.
        digits=re.sub('[^0-9]','',phone)
        if len(digits)==10 and re.fullmatch(r'[^@ \s]+@[^@ \s]+\.\w+',mail):
            shared[name.casefold(),digits,mail.casefold()].append(c)
    if len(rows)<300:raise ValueError('OWRB partial directory')
    for group in shared.values():
        if 1<len(group)<=8:
            for c in group:rows[c][0]['registryPeers']=sorted(x for x in group if x!=c)
    return dict(rows)

def missouri(raw,f,county,day):
    text=raw.decode('utf8','replace')
    titles=[_plain(s) for s in re.findall(r'(?is)<h[12]\b[^>]*>(.*?)</h[12]>',text)]
    if county not in titles or not f.startswith('29'):raise ValueError('SEMA county mismatch')
    rows=defaultdict(list)
    seen=set()
    ambiguous=set()
    for title,role,tag in [('Emergency Coordinators','emergency_coord','emergency-coord-row'),
                           ('Floodplain Administrators','flood_admin','floodplain-admin-row')]:
        start=re.search(r'(?is)<h2>\s*'+title+r'\s*</h2>\s*<div[^>]*id="'+tag+r'"[^>]*>',text)
        if not start:raise ValueError('SEMA heading')
        panel=re.split(r'(?is)<h[1-4]\b|<footer\b|</main>',text[start.end():],maxsplit=1)[0]
        for place,person in re.findall(r'(?is)<strong>([^<]+)</strong>\s*<br\s*/?>([^<]*)',panel):
            town,name=_plain(place),_plain(person)
            if re.search(r'\b(?:county|co\.?|township|district)$',town,re.I):continue
            c=places().get((f,_key(town)))
            if not c:continue
            name=re.sub(r'(?:,\s*(?:CFM|P\.?\s*E\.?))+$','',name)
            person=record(name,role,SEMA+f[-3:],day)
            if not person:continue
            if (c,role) in seen:
                ambiguous.add((c,role))
                continue
            seen.add((c,role));rows[c].append(person)
    return {c:v for c,ps in rows.items() if (v:=[p for p in ps if (c,p['role']) not in ambiguous])}

def merge(parts,day):
    # A multi-county municipality may be listed twice. Keep only
    # unambiguous matching entries, never resolve conflicts by ordering.
    entries=defaultdict(dict)
    for group in parts.values():
        for c,ps in group.items():
            for p in ps:
                if p['reviewBy']>=day:entries[c,p['role']][_key(p['name'])]=p
    rows=defaultdict(list)
    for (c,role),items in entries.items():
        if len(items)==1:rows[c].append(next(iter(items.values())))
    return rows

def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_resilience.json').read_bytes())
    old=previous or seed
    if reader is _read and day==seed['checked']:return seed
    if old.get('attempted')==day and reader is _read:return old
    ct=json.loads((ROOT/'data/county_geo.json').read_bytes())['rows']
    counties=sorted(f for f,q in ct.items() if q['state']=='MO' and f!='29510')
    sources=[OWRB]+[SEMA+f[-3:] for f in counties]
    parts=defaultdict(lambda:defaultdict(list))
    for c,people in old['rows'].items():
        for p in people:
            if p['reviewBy']>=day:parts[p['url']][c].append(p)
    failures=dict(old.get('failures',{}))
    try:
        rows=oklahoma(reader(OWRB),day)
        if len(rows)<.9*len(parts[OWRB]):raise ValueError('OWRB partial')
        parts[OWRB]=rows
        failures.pop('OK',None)
    except Exception as exc:failures['OK']=issue(exc)
    # One week per pass. Keep each city's own check date on outages.
    offset=date.fromisoformat(day).toordinal()%7
    for f in counties[offset::7]:
        url=SEMA+f[-3:]
        try:
            updated=missouri(reader(url),f,ct[f]['name'],day)
            if not updated and parts[url]:raise ValueError('SEMA empty')
            parts[url]=updated
            failures.pop(f,None)
        except Exception as exc:
            failures[f]=issue(exc)
            if failures[f] in ('HTTP 403','HTTP 429'):break
        if reader is _read:sleep(.55)
    rows=merge(parts,day)
    warnings=[k+' ('+v+')' for k,v in sorted(failures.items())]
    return dict(_package(rows,day,warnings),sources=sources,attempted=day,
                expired=not rows,failures=failures)
