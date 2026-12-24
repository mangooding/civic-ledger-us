"""Public website leads. A domain registration is never evidence of service."""
import csv
from collections import defaultdict
from io import StringIO
import json
import re
from .municipal_mayor import _key,_read,ROOT

URL='https://raw.githubusercontent.com/cisagov/dotgov-data/main/current-full.csv'
REGISTRY='https://get.gov/about/data/'

def match(geo,data,day):
    lookup=defaultdict(set)
    for code,g in geo.items():
        if g.get('subordinate') or g['kind']=='county':continue
        for label in (g['stem'],*g.get('aliases',[])):
            stem=_key(label)
            if len(stem)<3:continue
            for name in (g['kind']+'of'+stem,stem+g['kind']):
                lookup[g['state'],name].add(code)
    found=defaultdict(set)
    rows=csv.DictReader(StringIO(data.decode('utf-8-sig')))
    for row in rows:
        if row['Domain type']!='City' or row['Suborganization name'].strip():continue
        host=row['Domain name'].lower()
        if not re.fullmatch(r'[a-z][a-z0-9-]{1,61}[a-z0-9]\.gov',host):continue
        org=_key(row['Organization name'])
        codes=lookup.get((row['State'],org),())
        if len(codes)!=1:continue
        c=next(iter(codes))
        g=geo[c]
        stem=_key(g['stem'])
        # Do not infer jurisdiction from a mailing address or a domain alone.
        # Omit service-specific sites, other counties and duplicate names.
        key=_key(host[:-4])
        if stem not in key:continue
        rest=key.replace(stem,'',1)
        for word in ('township','borough','village','town','city','twp','of',g['state'].lower()):
            rest=rest.replace(word,'',1)
        if rest:continue
        found[c].add(host)
    out={c:next(iter(hosts)) for c,hosts in sorted(found.items()) if len(hosts)==1}
    if len(out)<1800:raise ValueError('Incomplete government domain list')
    return dict(checked=day,source=REGISTRY,hosts=out)

def seed():
    return json.loads((ROOT/'data/municipal_domains.json').read_bytes())

def refresh(existing,day,reader=_read):
    previous=existing.get('siteIndex') or seed()
    if previous['checked']==day:return previous
    try:
        data=match(existing['rows'],reader(URL),day)
        if len(data['hosts'])<.9*len(previous['hosts']):raise ValueError('Registry coverage changed')
        return data
    except Exception:
        return dict(previous,retained=True)
