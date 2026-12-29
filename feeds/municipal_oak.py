"""Township board and clerk rosters from published Minnesota town websites.

A page recovered by name search may be a different edition. Do not change
review dates on indexed records, merge names across seats or extend terms.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .edition_checks import edition_matches, reviewed_pages, office_text
from .municipal_mayor import ROOT, _key, _package, _plain, _read


def _check(body, digest, records):
    text = _key(_plain(re.sub(r'(?is)<(style|script).*?</\1>', ' ',
                               body.decode('utf8', 'replace'))))
    if not any(k in text for k in ('clerk', 'supervisor', 'chair', 'treasurer')):
        raise ValueError('review office headings')
    if any(_key(p['name']) not in text for _, p in records):
        raise ValueError('review office change')
    # Matching a name without an independently reviewed page can detect an
    # omission, but gives no proof that the role is unchanged.
    if digest and sha256(body).hexdigest() != digest:
        raise ValueError('review edition')
    return bool(digest)


def refresh(previous, day, reader=_read):
    today = date.fromisoformat(day)
    seed = json.loads((ROOT/'data/municipal_oak.json').read_bytes())
    old = previous or seed
    editions,version=reviewed_pages()
    # Keep this feed's reviewed township pages independent of other readers.
    local_editions=json.loads((ROOT/'data/oak_editions.json').read_bytes())
    editions={**editions,**local_editions}
    # A reviewed replacement supersedes an earlier cached roster of this
    # office only. Never copy unrelated archived seats over live updates.
    code='s2713725928'
    if old.get('edition')!=version and code in seed['rows']:
        replacement=seed['rows'][code]
        cached=old['rows'].get(code,[])
        if max((p['checked'] for p in cached),default='')<=max(p['checked'] for p in replacement):
            old=dict(old,rows={**old['rows'],code:replacement})
    sites = defaultdict(dict)
    for code, group in old['rows'].items():
        for p in group:
            if (p['reviewBy'] < day or p.get('endYear', 9999) < today.year
                    or p.get('end', day) < day):
                continue
            host = urlsplit(p['url']).hostname.removeprefix('www.')
            sites[host].setdefault(p['url'], []).append((code, p))

    from .directory_checks import retry_town_pages
    retry,kept=None,[]
    if old.get('checked')==day and set(old.get('sources',()))==set(seed['sources']):
        if old.get('officeRetry')==day:return old
        # Bind an alert to one previously reviewed roster. A missing page,
        # a challenge or a denied sibling must never trigger a parallel read.
        warnings=old.get('warnings',[])
        notes=defaultdict(list)
        for note in warnings:notes[note.partition(' ')[0]].append(note)
        by_code=defaultdict(list)
        for host,group in sites.items():
            for url,pairs in group.items():by_code[pairs[0][0]].append((host,url))
        eligible={c for c,issues in notes.items() if len(by_code[c])==1
                  and all(w.endswith(' (ValueError)') for w in issues)
                  and by_code[c][0][1] in editions}
        blocked={host for c in notes.keys()-eligible for host,_ in by_code[c]}
        eligible={c for c in eligible if by_code[c][0][0] not in blocked}
        retry={by_code[c][0][1] for c in eligible}
        kept=[w for w in warnings if w.partition(' ')[0] not in eligible]
        if not retry:
            retry,kept=retry_town_pages(old,seed,day,old.get('edition'),sites)
        if not retry:return old

    def update(pages):
        result = []
        halted = False
        for url, pairs in pages.items():
            renewed, error = False, None
            if retry is not None and url not in retry:
                result.append((pairs,False,None))
                continue
            if halted:
                error = 'retained after host failure'
            else:
                try:
                    raw=reader(url)
                    if edition_matches(editions.get(url),office_text(raw,url),pairs,day):
                        # A reviewed rendering can confirm the listed offices but
                        # must not extend the original term or review window.
                        pairs=[(c,dict(p,checked=day)) for c,p in pairs]
                    elif url in local_editions:
                        # Same names on a changed page do not prove unchanged roles.
                        raise ValueError('review edition')
                    else:
                        renewed = _check(raw, seed['digests'].get(url), pairs)
                except Exception as exc:
                    error = issue(exc)
                    halted = error in ('HTTP 429', 'HTTP 403', 'HTTP 401')
            result.append((pairs, renewed, error))
        return result

    rows, warnings = defaultdict(list), kept
    with ThreadPoolExecutor(4) as pool:
        for group in pool.map(update, sites.values()):
            for pairs, renewed, error in group:
                if error:
                    warnings.append(pairs[0][0]+' ('+error+')')
                for code, p in pairs:
                    if renewed:
                        cutoff = (today + timedelta(days=60)).isoformat()
                        if p.get('endYear'):
                            cutoff = min(cutoff, max(p['reviewBy'], str(p['endYear']-1)+'-12-31'))
                        p = dict(p, checked=day, reviewBy=cutoff)
                    rows[code].append(p)
    result = dict(_package(rows, day, warnings, seed['digests']), sources=seed['sources'],edition=version)
    if retry is not None:result.update(transientRetry=day,officeRetry=day)
    if not result['rows']:
        result['expired'] = True
    return result
