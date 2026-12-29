"""Kansas city rolls. Indexed county lists need a second office-level match."""
from datetime import date, timedelta
import json
import re
from urllib.parse import urlsplit

from .municipal_mayor import ROOT, _read, _package, _plain
from .http_client import issue

SOUTH = 'https://southhutchinson.gov/page/city-council'


def south_matches(raw, people):
    """The city's HTML embeds the elected panel separately from its staff."""
    if len(raw)>5_000_000:return False
    text = raw.decode('utf8','replace')
    if 'South Hutchinson' not in text:return False
    panels = re.findall(r'(?is)<strong>Elected Officials</strong></p><ul>(.*?)</ul>',text)
    if len(panels)!=1:return False
    # Only the role and the name before the phone and separate email link.
    rows = re.findall(r'(?is)<li><p>([^<(]+)',panels[0])
    expected = []
    for p in people:
        role = {'Mayor':'Mayor','Council President':'President of Council',
                'City Council Member':'Councilmember'}.get(p['title'])
        if not role:return False
        expected.append(role+' '+p['name'])
    return (len(rows)==len(re.findall(r'(?i)<li\b',panels[0]))
            and sorted(_plain(row).strip() for row in rows)==sorted(expected))


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_prairiecities.json').read_bytes())
    old=previous or seed
    if old.get('attempted')==day and reader is _read:return old
    today=date.fromisoformat(day)
    rows={}
    notes=[]
    for url in seed['sources']:
        group={c:ps for c,ps in seed['rows'].items() if ps[0]['url']==url}
        if url!=SOUTH:
            # Use the dated comparison only within its original review window.
            # A successful HTTP status alone cannot renew an indexed edition.
            group={c:ps for c,ps in group.items() if ps[0]['checked']<=day<=ps[0]['reviewBy']}
            if not group:continue
        try:
            raw=reader(url)
            if url==SOUTH:
                for c,ps in group.items():
                    if south_matches(raw,ps):
                        cutoff=(today+timedelta(days=7)).isoformat()
                        rows[c]=[dict(p,checked=day,reviewBy=cutoff) for p in ps]
                    else:
                        notes.append('South Hutchinson (office review)')
                continue
            notes.append(urlsplit(url).hostname+' (edition review)')
        except Exception as exc:
            notes.append(urlsplit(url).hostname+' ('+issue(exc)+')')
            if url==SOUTH:
                group={c:[p for p in old['rows'].get(c,[]) if p['checked']<=day<=p['reviewBy']] for c in group}
        rows.update(group)
    return dict(_package(rows,day,notes),attempted=day,sources=seed['sources'],expired=not any(rows.values()))
