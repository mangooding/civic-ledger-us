"""Published transitions are separate from the active-office database.

Check each reviewed seat against the latest public handover evidence. Never
insert prospective members into a roster or infer a departure from term end.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from .municipal_mayor import _read, _key, _plain
from .http_client import issue

FILE=Path(__file__).resolve().parents[1]/'data/office_watch.json'


def district_list(body):
    from pypdf import PdfReader
    if not body.startswith(b'%PDF') or len(body)>8_000_000:raise ValueError('House PDF')
    doc=PdfReader(BytesIO(body))
    if not 3<=len(doc.pages)<=12:raise ValueError('House edition')
    return parse_house('\n'.join(page.extract_text() for page in doc.pages))


def parse_house(text):
    if '120th CONGRESS' not in text:raise ValueError('Congress changed')
    by_seat={}
    for line in text.splitlines():
        m=re.match(r'(.+?),\s+(?:(\d+)(?:st|th|d|nd|rd)|At Large,)\s*([A-Z]{2})\.',line)
        if not m:continue
        name,n,state=m.groups()
        seat=state+'-'+str(int(n or '0'))
        if seat in by_seat or '[' in name:raise ValueError('duplicate or withdrawn')
        last,first,*rest=name.split(', ')
        by_seat[seat]=' '.join([first,last]+rest)
    if len(by_seat)!=435:raise ValueError('incomplete district roll')
    return by_seat


def check_group(url,rows,reader):
    try:
        body=reader(url,limit=8_000_000)
        if rows[0]['office']=='rep':
            seats=district_list(body)
            return {p['id']:_key(seats.get(p['id'][4:],''))==_key(p['incoming']) for p in rows},''
        text=_plain(re.sub(r'(?is)<(script|style|nav|noscript)\b.*?</\1>',' ',body.decode('utf8','replace')))
        if len(text)<100 or '2027' not in text:raise ValueError('edition')
        clean=_key(text)
        matches={}
        for p in rows:
            if p['office']=='senator':
                label=STATE_NAMES[p['state']]
                ok=_key(p['incoming']+' '+label) in clean
            else:
                when=date.fromisoformat(p['date'])
                # Some city event pages use Jan. 14, 2027, others an ISO
                # calendar entry. The day must match, not just the month.
                dates=[_key(when.strftime('%B')+str(when.day)+str(when.year)),
                       _key(when.strftime('%b')+str(when.day)+str(when.year)),
                       _key(p['date'])]
                names=_key(p['incoming']) in clean
                ceremony='inaugurat' in clean
                if p['office']=='mayor':
                    ceremony='installation' in clean and _key(p['outgoing']) in clean
                ok=names and ceremony and any(d in clean for d in dates)
            matches[p['id']]=ok
        return matches,''
    except Exception as exc:
        return {},issue(exc)


STATE_NAMES=dict(IA='Iowa',KS='Kansas',AL='Alabama',IL='Illinois',KY='Kentucky',
                 LA='Louisiana',ME='Maine',MI='Michigan',MN='Minnesota',MS='Mississippi',
                 MT='Montana',NC='North Carolina',NH='New Hampshire',SC='South Carolina',
                 TX='Texas',WY='Wyoming')


def package(day,refresh=False,reader=_read):
    base=json.loads(FILE.read_bytes())
    rows=base['rows']
    ids={p['id'] for p in rows}
    if len(ids)!=len(rows):raise ValueError('Repeated appointment')
    groups={}
    for p in rows:
        if p.get('nextSeat') and p['nextSeat'] not in ids:raise ValueError('Invalid move')
        for u in p['sources']:
            site=urlsplit(u)
            if site.scheme!='https' or not site.hostname.endswith('.gov'):raise ValueError('Public source expected')
        p['observed']=p.get('recorded',base['asOf'])
        if p['status']!='recorded' and p['date']>=day:groups.setdefault(p['sources'][0],[]).append(p)
    if refresh:
        with ThreadPoolExecutor(max_workers=4)as pool:
            tasks=[(group,pool.submit(check_group,u,group,reader)) for u,group in groups.items()]
            for group,task in tasks:
                hits,reason=task.result()
                for p in group:
                    if reason:p['retained']=True
                    elif hits.get(p['id']):p['observed']=day
                    else:p['recheck']=True
                print('Handover review',group[0]['office'],len(group),sum(hits.values()),reason or 'read')
    # A contradictory roster or a past date is never an active prediction.
    review={p['id'] for p in rows if p.get('recheck')}
    for p in rows:
        if p.get('nextSeat') in review:p.pop('nextSeat')
    # Both ends refer to one conditional handover, never two independent
    # probabilities. These editorial bands are not fitted to individual people.
    by_id={p['id']:p for p in rows}
    for p in rows:
        if day < p['date'] and not p.get('recheck') and not p.get('retained'):
            band={('rep','preliminary'):95,('senator','scheduled'):99,
                  ('governor','scheduled'):99,('mayor','scheduled'):99}
            if (pct:=band.get((p['office'],p['status']))):
                p['estimatePct']=pct
        if p.get('nextSeat') and p['id'] not in review:
            dest=by_id[p['nextSeat']]
            if not p.get('outId') or dest.get('inId')!=p['outId'] or p['state']!=dest['state'] or dest.get('fromSeat'):
                raise ValueError('Ambiguous handover')
            dest['fromSeat']=p['id']
        elif p.get('recheck'):
            p.pop('nextSeat',None)
    return base
