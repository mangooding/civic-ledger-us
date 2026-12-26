"""County-published board rosters found through the county office directory."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
import json
import re

from .http_client import issue
from .municipal_mayor import ROOT, _key, _plain, _read, _package


def davison(raw, places, day):
    # Only the name and title are in the first cell. Skip contact columns.
    body=raw.decode('utf8','replace')
    if 'Township Board Members' not in body:raise ValueError('unexpected board page')
    roles={'Supervisor':'board','Treasurer':'treasurer','Clerk':'clerk',
           'Chairman':'chair','Vice-Chairman':'vicechair'}
    result=defaultdict(list)
    current=None
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.I|re.S):
        cell=re.search(r'<t[dh]\b[^>]*>(.*?)</t[dh]>',tr,re.I|re.S)
        if not cell:continue
        label=_plain(cell[1])
        if label.endswith(' Township'):
            current=places.get(_key(label[:-9].replace('Mt. ','Mount ')))
            continue
        if not current or not label:continue
        label=label.replace(', Jr. Treasurer',', Jr., Treasurer')
        name,_,title=label.rpartition(', ')
        if title=='Treas':title='Treasurer'
        if title not in roles or not re.fullmatch("[a-zA-Z.' ,-]+",name) or len(name.split())<2:
            raise ValueError('invalid officer')
        result[current].append(dict(name=name,title='Township '+title,role=roles[title],
            checked=day,reviewBy=(date.fromisoformat(day)+timedelta(days=60)).isoformat()))
    if set(result)!=set(places.values()):raise ValueError('township missing')
    for people in result.values():
        count=Counter(p['role'] for p in people)
        if (len(people)!=5 or len({_key(p['name']) for p in people})!=5
                or count['clerk']!=1 or count['treasurer']!=1 or count['chair']!=1
                or count['vicechair']>1):
            raise ValueError('board changed')
    return result


def check_sac(raw,group,geo):
    # Restrict matches to one township heading and one officeholder block.
    text=raw.decode('utf8','replace')
    parts=re.split(r'<h2\b[^>]*>(.*?)</h2>',text,flags=re.I|re.S)
    towns={_key(_plain(k)):_key(_plain(v)) for k,v in zip(parts[1::2],parts[2::2])}
    for c,records in group.items():
        section=towns.get(_key(geo[c]['stem']),'')
        for p in records:
            match=_key(p['name']+p['title'].removeprefix('Township '))
            if section.count(match)!=1:raise ValueError('officer changed')
            post=section.partition(match)[2].partition('termends')
            if len(post[0])>230 or 'trustee' in post[0] or 'clerk' in post[0] or not post[2].startswith(str(p['endYear'])):
                raise ValueError('term changed')


def refresh(previous, day, reader=_read):
    seed=json.loads((ROOT/'data/municipal_registers.json').read_bytes())
    old=previous or seed
    if day==old['checked'] and old.get('sources')==seed['sources']:return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    rows={};warnings=[]
    for county,url in seed['countySources'].items():
        saved={c:[p for p in ps if p['reviewBy']>=day] for c,ps in old['rows'].items() if c[1:6]==county}
        saved={c:v for c,v in saved.items() if v}
        if not saved and county!='46035':continue
        try:
            raw=reader(url)
            if county=='46035':
                places={_key(geo[c]['stem']):c for c in seed['rows'] if c.startswith('s46035')}
                saved={c:[dict(p,url=url) for p in ps] for c,ps in davison(raw,places,day).items()}
            elif county=='19161':
                check_sac(raw,saved,geo)
                saved={c:[dict(p,checked=day) for p in ps]for c,ps in saved.items()}
            elif sha256(raw).hexdigest()!=seed['digests'][county]:
                raise ValueError('new directory edition')
        except Exception as exc:
            warnings.append(county+' ('+issue(exc)+')')
        rows.update(saved)
    result=dict(_package(rows,day,warnings,seed['digests']),sources=seed['sources'])
    if not rows:result['expired']=True
    return result
