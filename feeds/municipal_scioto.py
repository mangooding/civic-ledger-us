"""Ohio township trustees and fiscal officers. The initial public county
directories were transcribed from indexed official editions. Every subsequent
check needs the same township section and staff list in the original file.
Never infer an appointment from a vacancy, a postal city, or an RPC seat.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from .http_client import issue as directory_issue
import json
import re

from .municipal_mayor import ROOT,_read,_plain,_package,_key


def sections(blob, county):
    if blob.startswith(b'%PDF'):
        from pypdf import PdfReader
        return '\n'.join(p.extract_text(extraction_mode='layout') for p in PdfReader(BytesIO(blob)).pages)
    if county!='Franklin':raise ValueError('expected county PDF')
    s=blob.decode('utf8')
    return '\n'.join(_plain(r) for r in re.split(r'(?i)</(?:td|tr|div|h\d|p)>|<br\s*/?>',s))


def recheck(text, county, groups):
    # Require each known person to remain in their own township block.
    # Omit all auto-renewals on a changed office, year or incomplete block.
    body=_key(text)
    if 'trustee' not in body or 'fiscalofficer' not in body:raise ValueError('roster headings')
    start={}
    for code,records in groups.items():
        label=_key(records[0]['townshipName'])
        header=label+('township' if county in ('Franklin','Knox','Morgan') else '')
        first=min((body.find(_key(p['name'])) for p in records),default=-1)
        off=body.rfind(header,0,first)
        if off<0 or first-off>700:raise ValueError('township changed')
        start[off]=code
    if len(start)!=len(groups):raise ValueError('overlapping names')
    positions=sorted(start)
    for i,begin in enumerate(positions):
        part=body[begin:min(begin+2100,positions[i+1] if i+1<len(positions) else len(body))]
        records=groups[start[begin]]
        if any(_key(p['name']) not in part for p in records):raise ValueError('person changed')
        if county in ('Franklin','Knox','Columbiana','Morgan','Huron'):
            for p in records:
                if p['role']!='fiscal':continue
                if abs(part.find('fiscalofficer')-part.find(_key(p['name'])))>140 or 'fiscalofficer' not in part:
                    raise ValueError('fiscal officer mismatch')
        if re.search(r'(?:former|resigned|deceased|retired)',part):raise ValueError('term review')


def refresh(previous,day,reader=_read):
    existing=previous or json.loads((ROOT/'data/municipal_scioto.json').read_bytes())
    if existing.get('checked')==day and not existing.get('warnings'):return existing
    pending=defaultdict(dict)
    for code,group in existing['rows'].items():
        eligible=[p for p in group if p.get('end',day)>=day and p['reviewBy']>=day]
        if eligible:pending[group[0]['publisher']][code]=eligible
    def check(k):
        group=pending[k]
        url=next(iter(group.values()))[0]['url']
        try:
            raw=reader(url,limit=24_000_000)
            recheck(sections(raw,k),k,group)
            # Retain the date on the reviewed edition, even after a successful
            # online check. A fresh term or different member needs new evidence.
            return ''
        except Exception as err:return k+' ('+directory_issue(err)+')'
    with ThreadPoolExecutor(3) as pool:warnings=[s for s in pool.map(check,pending)if s]
    rows={c:g for area in pending.values()for c,g in area.items()}
    doc=dict(_package(rows,day,warnings),sources=existing['sources'])
    if not rows:doc['expired']=True
    return doc
