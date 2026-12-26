"""Current township boards from county registers and an official township site.

Keep government codes and offices together. The PDF is edition-specific.
For indexed web tables a new observation must reproduce the complete set
of reviewed (town, person, office) tuples before extending the review date.
"""
from datetime import date, timedelta
from hashlib import sha256
import json
import re

from .municipal_mayor import ROOT, _key, _package, _plain, _read
from .municipal_countyroll import _person
from .http_client import issue


# The county's 2026–27 edition identifies one clerk on six appointment
# lines. No contact fields leave the reviewed document. A different edition
# or a change to even one name, post or citation cancels the entire link.
_BURKE_DIGEST = '57a0d4a73a67b5c94bd8743b727c720203be4b472bd09238e8333e6ed7031d01'
_BURKE_URL = 'https://www.burkecountynd.com/s/2026-2027.pdf'
_POSTS = {
    's3801325940': ('clerk', 1),
    's3801326940': ('deputy_clerk', 1),
    's3801341280': ('deputy_clerk', 2),
    's3801344020': ('clerk', 2),
    's3801353180': ('deputy_clerk', 2),
    's3801381020': ('deputy_clerk', 3),
}


def _link_posts(rows, edition_ok):
    found = {}
    for code, people in rows.items():
        for p in people:
            p.pop('postingGroup', None)
            if not edition_ok or code not in _POSTS:
                continue
            role, page = _POSTS[code]
            if (p['name'] == 'Amy Ones' and p['role'] == role and not p.get('evidence')
                    and p['url'] == _BURKE_URL+'#page='+str(page)):
                if code in found:
                    edition_ok = False
                found[code] = p
    if edition_ok and found.keys() == _POSTS.keys():
        for p in found.values():
            p['postingGroup'] = 'burke-clerks-2026'


def _web(raw, county):
    body = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', raw.decode('utf8', 'replace'))
    if county == '46027':
        text = _plain(body)
        if 'Fairview Township Board of Supervisors Clay County, South Dakota' not in text:
            raise ValueError('Township not identified')
        for role, title in [('chair','Chairperson'), ('board','Supervisor'),
                            ('treasurer','Treasurer'), ('clerk','Clerk')]:
            for name in re.findall(r"([A-Z][a-zA-Z'-]+ [A-Z][a-zA-Z'-]+)\s*,\s*"+title+r'\s*,', text):
                yield 'Fairview', name, role
        return
    if county == '46077':
        for town, part in re.findall(r'(?is)<h2\b[^>]*>(.*?)</h2>(.*?)(?=<h2\b|$)',body):
            label = _plain(town)
            if not label.endswith(' Township'):
                continue
            for item in re.findall(r'(?is)<li\b[^>]*>(.*?)</li>',part):
                m = re.match(r"^(Chairman|Clerk/Treasurer|Clerk|Treasurer|Supervisor)\s*[-–]\s*(.+?)(?:\s+[-–]|,|\s+\d|$)",_plain(item))
                if m and _person(m[2]):
                    yield label[:-9], m[2], {'Chairman':'chair','Clerk/Treasurer':'clerk_treasurer',
                        'Clerk':'clerk','Treasurer':'treasurer','Supervisor':'board'}[m[1]]
    elif county == '46089':
        text = _plain(body).split('Organized Townships within McPherson County and Officers')[-1]
        for part in re.finditer(r'([A-Z][a-z]+) Township (.+?)(?= [A-Z][a-z]+ Township |McPherson County Courthouse|$)',text):
            for name, title in re.findall(r"([A-Z][a-z]+(?: [A-Z][a-z]+){1,3}) \((Chairman|Clerk|Treasurer)\)",part[2]):
                if _person(name):
                    yield part[1], name, {'Chairman':'chair','Clerk':'clerk','Treasurer':'treasurer'}[title]


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_bison.json').read_bytes())
    old = previous or seed
    if old['checked'] == day and old['sources'] == seed['sources']:
        cached = {c:[dict(p) for p in people] for c,people in old['rows'].items()}
        prior_links = sum(p.get('postingGroup') == 'burke-clerks-2026'
                          for people in cached.values() for p in people)
        _link_posts(cached, day <= '2027-03-31' and prior_links == len(_POSTS)
                    and old.get('digests',{}).get(_BURKE_URL) == _BURKE_DIGEST)
        return dict(old, rows=cached)
    rows = {}
    edition_ok = False
    warnings = []
    for f, url in seed['countySources'].items():
        units = {code:town for code,town in seed['towns'].items() if code[1:6] == f}
        base = {c:[dict(p) for p in old['rows'].get(c,seed['rows'][c])] for c in units}
        if f == '38013' and day > '2027-03-31':
            continue
        try:
            body = reader(url)
            if f == '38013':
                if sha256(body).hexdigest() != seed['digests'][url]:
                    raise ValueError('Burke edition changed')
                edition_ok = url == _BURKE_URL and seed['digests'][url] == _BURKE_DIGEST
            else:
                expected = {(_key(town),_key(p['name']),p['role']) for c,town in units.items() for p in seed['rows'][c]}
                actual = {(_key(t),_key(n),r) for t,n,r in _web(body,f)}
                if actual != expected:
                    raise ValueError('Township register changed')
                deadline = (today + timedelta(days=60)).isoformat()
                base = {c:[dict(p,checked=day,reviewBy=deadline) for p in seed['rows'][c]] for c in units}
        except Exception as exc:
            warnings.append(f+' ('+issue(exc)+')')
        for c, records in base.items():
            valid = [p for p in records if p['reviewBy'] >= day]
            if valid:
                rows[c] = valid
    _link_posts(rows, edition_ok)
    doc = {**seed,**_package(rows,day,warnings,seed['digests']),'sources':seed['sources']}
    if not rows:
        doc['expired'] = True
    return doc
