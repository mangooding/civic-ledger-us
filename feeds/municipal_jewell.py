"""Jewell County write-in canvass and the city's current government page."""
from hashlib import sha256
import json
from datetime import date,timedelta
import re

from .municipal_mayor import ROOT,_plain,_package,_read
from .http_client import issue
CITY='https://jewell.krwa.net/City-Government/Staff-Council-Boards'

def city_matches(raw):
    text=_plain(re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>',' ',raw.decode('utf8','replace')))
    return ('City Council Darrell Bohnert, Mayor Josh Burks, President Don Delzeit Gaye Daniels Derek Birdsell Staff Kevin Thompson, City Clerk Susan Flinn, Treasurer' in text)

def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_jewell.json').read_bytes())
    if day==seed['checked'] and reader is _read:return seed
    old=previous or seed
    if old.get('attempted')==day and reader is _read:return old
    notes=[];rows={}
    try:
        if not city_matches(reader(CITY)):
            notes.append('Jewell city (office review)')
        else:
            until=(date.fromisoformat(day)+timedelta(days=30)).isoformat()
            rows['p2035475']=[dict(p,checked=day,reviewBy=until) for p in seed['rows']['p2035475']]
    except Exception as exc:
        notes.append('Jewell city ('+issue(exc)+')')
        prior=[p for p in old['rows'].get('p2035475',[]) if p['reviewBy']>=day]
        if prior:rows['p2035475']=prior
    hold=set(old.get('hold',[]))
    if day<='2027-03-31':
        for url,digest in seed['digests'].items():
            try:
                if sha256(reader(url)).hexdigest()!=digest:
                    hold.add(url);notes.append('Jewell county (edition review)')
                else:hold.discard(url)
            except Exception as exc:
                notes.append('Jewell county ('+issue(exc)+')')
                if notes[-1].endswith(('403)','429)')):break
        for c,ps in seed['rows'].items():
            if c!='p2035475' and ps[0]['contest'] not in hold:rows[c]=ps
    return dict(_package(rows,day,notes,seed['digests']),sources=seed['sources'],hold=sorted(hold),attempted=day,expired=not rows)
