"""Dated South Dakota township records, excluding meeting attendees and addresses.

The September 2024 road plan mailer is historical. In contrast the recent
signed board decisions, hearing notices and minutes recording the performance
of duties identify who held an office after the 2026 annual vote. No dated
record can extend its own review deadline.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def signed(raw, code, people, stem):
    """Require a dated township-specific decision and explicit duties."""
    if not people:
        return False
    html=raw.decode('utf8','replace')
    html=re.sub(r'(?is)<(script|style|nav|header|footer|noscript|iframe|form|svg)\b.*?</\1>|<!--.*?-->',' ',html)
    page=_key(_plain(html))
    unit=_key(stem)+'township'
    if code=='s4601323780':
        # Garland's minutes say "Treasure" twice. Do not infer a role
        # from attendance or the vote alone. The dated report follows
        # the vote, and the same full name held the county-listed seat.
        if (len(people)!=1 or people[0]['role']!='treasurer' or
                people[0]['asOf']!='2026-03-03' or unit!='garlandtownship' or
                _key(people[0]['name'])!='landondennert'):
            return False
        header=unit+'noticeof3326proceedingstheannualtownshipmeetingwasheldontuesdaymarch3rd2026'
        minutes=page.partition(header)[2][:850]
        attendance, _, actions=minutes.partition('timwaselectedchairman')
        return ('thosepresent' in attendance and attendance.count('landon')==1
                and 'landondennert' in attendance
                and 'landonwaselectedtreasurejolynnwaselectedclerkthetreasurereportwaspresentedbylandonandapproved'
                in actions)
    if code=='s4610937980':
        # The publisher is in Grant, but this township is in Roberts County.
        name=_key(people[0]['name'])
        return (len(people)==1 and people[0]['role']=='clerk'
                and people[0]['asOf']=='2026-10-02'
                and 'robertscountysouthdakota' in page
                and 'datedthisseconddayofoctober2026' in page
                and name+unit+'clerk' in page
                and name+'clerkoftheboardofsupervisorsof'+unit in page)
    if not code.startswith('s46051'):
        return False
    stamp={'2026-09-28':'28th','2026-09-29':'29th'}.get(people[0]['asOf'])
    if not stamp:
        return False
    header='townshipboardof'+unit+'ofgrantcountysouthdakotaheldonthe'+stamp+'dayofseptember2026'
    if header not in page:
        return False
    decision=page.split(header,1)[1]
    if 'dulyqualifiedandactingclerkofthetownshipboardof'+unit not in decision:
        return False
    for p in people:
        name=_key(p['name'])
        if p['role']=='treasurer':
            if name+'treasurer' not in decision.split('absent',1)[0]:
                return False
        else:
            role={'chair':'chairman','board':'supervisor','clerk':'clerk'}.get(p['role'])
            if not role or 's'+name+role+unit not in decision:
                return False
    return True


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    seed=json.loads((ROOT/'data/municipal_blackhills.json').read_bytes())
    if day==seed['checked']:
        return seed
    if previous and previous.get('checked')==day and previous.get('sources')==seed['sources']:
        return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    groups=defaultdict(lambda:defaultdict(list))
    rows=defaultdict(list)
    for code, people in seed['rows'].items():
        for person in people:
            if person['asOf']<=day<=person['reviewBy']:
                url=person['url'].partition('#')[0]
                groups[urlsplit(url).hostname][code].append(person)
                rows[code].append(person)

    def verify(part):
        checked=set()
        warnings=[]
        for code,people in part.items():
            url=people[0]['url'].partition('#')[0]
            if url in checked:
                continue
            checked.add(url)
            try:
                raw=reader(url)
                if url in seed['digests']:
                    # A new edition needs a separate check of all 23 chair labels.
                    ok=sha256(raw).hexdigest()==seed['digests'][url]
                else:
                    ok=signed(raw,code,people,geo[code]['stem'])
                if not ok:
                    warnings.append(url+' (edition review)')
            except Exception as exc:
                reason=issue(exc)
                warnings.append(url+' ('+reason+')')
                if reason in ('HTTP 401','HTTP 403','HTTP 429','SSLError','ConnectionError'):
                    break
        return warnings

    with ThreadPoolExecutor(3) as pool:
        warnings=[w for result in pool.map(verify,groups.values()) for w in result]
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not result['rows']:
        result['expired']=True
    return result
