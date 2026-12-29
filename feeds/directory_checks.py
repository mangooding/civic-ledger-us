"""Join independent same-day directory checks, without masking outages.

The independent run uses the normal readers. Match the whole published
roster for the source, not a count or a surname. Never reuse an observation
on another day or change an election result into a current office.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re


def fingerprint(pairs):
    rows=sorted((code,p['name'],p['role'],p.get('title',''),p['url'],
                 str(p.get('district','')),p.get('end',''),str(p.get('endYear','')),
                 p.get('evidence','')) for code,p in pairs)
    return sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()


def sources(rows):
    groups=defaultdict(list)
    for code,group in rows.items():
        for p in group:
            groups[p['url'].partition('#')[0]].append((code,p))
    return groups


def already_read(feed, day, url, label, records):
    """Reuse this source's successful read during a same-day retry of its siblings.

    Only used by readers which account for every attempted source by label.
    Keep the original dates and evidence. Failed and new sources still run.
    """
    return bool(records and feed.get('checked') == day and url in feed.get('sources', ())
                and not feed.get('expired') and not feed.get('error')
                and not any(w.startswith(label) for w in feed.get('warnings', ())))


def failure_reason(issue):
    if 'DirectoryAccessError' in issue:return 'access_screen'
    if 'retained after host failure' in issue:return 'deferred_host'
    match=re.search(r'HTTP (\d{3})',issue)
    if match:return 'http_'+match[1]
    if 'Timeout' in issue:return 'timeout'
    if 'SSLError' in issue:return 'tls'
    if re.search('ConnectionError|HTTPError|ProxyError|ChunkedEncodingError',issue):return 'transport'
    if re.search(r'ValueError|edition|changed|PdfStreamError|format|office review|\(\d+/\d+\)',issue,re.I):return 'content_review'
    return 'other'


def retry_hosts(old, seed, day, version):
    """None for a full scan, an empty set for a cache hit, otherwise retry
    only transiently failed hosts once during a subsequent same-day run.
    Never retry an access denial or rate limit through another sibling URL.
    """
    if (old.get('checked')!=day or old.get('sources')!=seed['sources']
            or old.get('edition')!=version):
        return None
    if old.get('transientRetry')==day:return set()
    failed=defaultdict(set)
    for note in old.get('warnings',[]):
        failed[note.partition(' ')[0]].add(failure_reason(note))
    transient={'timeout','transport','http_500','http_502','http_503','http_504'}
    return {host for host,reasons in failed.items() if reasons & transient
            and reasons <= transient | {'deferred_host'}}


def retry_town_pages(old,seed,day,version,sites):
    """Resolve code-based alerts to unique URLs before allowing one transient retry."""
    retry=retry_hosts(old,seed,day,version)
    if not retry:return retry,[]
    hosts=defaultdict(set)
    pages=defaultdict(set)
    for host,group in sites.items():
        for url,pairs in group.items():
            code=pairs[0][0]
            hosts[code].add(host)
            pages[code].add(url)
    blocked=set()
    for note in old.get('warnings',[]):
        code=note.partition(' ')[0]
        if code not in retry or len(pages[code])!=1:
            blocked.update(hosts[code])
    eligible={c for c in retry if len(pages[c])==1 and not hosts[c]&blocked}
    return ({url for c in eligible for url in pages[c]},
            [note for note in old.get('warnings',[]) if note.partition(' ')[0] not in eligible])


def reconcile(data,report,day,receipt=None):
    if receipt is None:
        receipt=json.loads((Path(__file__).resolve().parents[1]/'data/directory_checks.json').read_bytes())
    checked=receipt['checks'] if receipt['day']==day else {}
    secondary=json.loads((Path(__file__).resolve().parents[1]/'data/indexed_directories.json').read_bytes())
    audits={}
    for name,status in report['feeds'].items():
        if not name.startswith('municipal_') and name!='county_people':continue
        if status.get('error'):
            audits[name]={'retained':True}
            continue
        key=name.removeprefix('municipal_')
        feed=data['counties']['people'] if key=='county_people' else data['municipal'][key]
        warnings=feed.get('warnings',[])
        if not warnings:continue
        # Always disclose failed downloads. Only connectivity failures can
        # use a complete same-day copy, never a layout, vacancy or term issue.
        pairs=sources(feed['rows']) if key in checked or key in ('bluffs','grain') else {}
        snapshots={}
        if key in ('bluffs','grain') and day>=secondary['reviewed']:
            for url,rows in pairs.items():
                saved=secondary['sources'].get(url)
                if saved and saved['roster']==fingerprint(rows):
                    snapshots[rows[0][0]]=dict(reviewed=secondary['reviewed'],records=saved['records'])
        # Public page indexes can be months old. Report them only as
        # historical supporting checks, never as a fresh fetch or recovery.
        outstanding=[];recovered=[];notes=[];remaining=[]
        # An older snapshot repeated the initial host error on every
        # remaining URL. Keep all affected labels, but don't claim that
        # an HTTP request was made for each of those pages.
        stopped=set()
        if key=='bluffs':
            hosts={code:p['url'].split('/')[2] for code,ps in feed['rows'].items() for p in ps}
        for issue in warnings:
            if key=='bluffs':
                code=issue.split(' ')[0]
                host=hosts.get(code)
                if host and host in stopped:
                    issue=code+' (retained after host failure)'
                elif host and re.search(r'HTTP (?:401|403|429)|SSLError|ConnectionError|Timeout',issue):
                    stopped.add(host)
            matches=[r for r in checked.get(key,[]) if issue.startswith(r['label'])
                     and (not r['label'].startswith('County directory') or issue.endswith(r['source']))]
            connectivity=re.search(r'DirectoryAccessError|HTTPError|HTTP \d{3}|SSLError|Timeout|ConnectionError|ProxyError|ChunkedEncodingError',issue)
            label=issue.split(' (')[0]
            if key=='hudson' and '名录读取异常' in issue:label=issue.split(' ')[0]
            if key=='county_people' and issue.startswith('County directory unavailable'):
                label=issue.split('): ')[-1]
            note=re.sub(r'https?://([^ /]+)\S*',r'\1',label).split(' · ')[0][:85]
            reason=re.search(r'(?:HTTP \d{3}|[A-Za-z]{1,32}(?:Error|Timeout)|Timeout)\b',issue)
            if 'retained after host failure' in issue:note+=' (deferred)'
            if reason:note+=' ('+reason[0]+')'
            notes.append(note if not re.search(r'@|\\|Traceback|token|password|secret',note,re.I) else 'directory')
            if connectivity and len(matches)==1:
                observation=matches[0]
                group=pairs.get(observation['source'])
                if group and fingerprint(group)==observation['roster']:
                    recovered.append(observation['source'])
                    for code,p in group:
                        if not p.get('evidence') and not p.get('manual') and observation.get('dated'):
                            p['checked']=day
                    continue
            outstanding.append(issue)
            detail=dict(label=notes[-1],reason=failure_reason(issue))
            if label in snapshots:detail['index_match']=snapshots[label]
            remaining.append(detail)
        if recovered:
            feed['warnings']=outstanding
            status['warnings']=outstanding
        audits[name]=dict(source_warnings=len(warnings),unresolved=len(outstanding),
                          same_day_sources=recovered,issues=notes[:60],remaining=remaining,
                          remaining_by_reason=dict(Counter(map(failure_reason,outstanding))))
    return audits


def failure_breakdown(audits):
    # A host deferral carries the same impact on freshness as a failed URL,
    # but no HTTP request was issued for it. Count the two separately.
    reasons=Counter()
    affected=0
    held=[]
    for key,status in audits.items():
        if status.get('retained'):
            held.append(key)
            continue
        records=status.get('remaining',[])
        if records:affected+=1
        reasons.update(x['reason'] for x in records)
    return dict(groups=affected,retained=sorted(held),by_reason=dict(reasons),
                affected=sum(reasons.values()),deferred=reasons['deferred_host'],
                indexed_offices=sum(x.get('index_match',{}).get('records',0)
                                    for s in audits.values() for x in s.get('remaining',[])))


def compare_failures(audits,baseline=None):
    # Count repeated public labels within a feed with multiplicity. A 403
    # becoming a timeout is still the same affected entry. Absence is not
    # proof of recovery (an edition or the sample may also have changed).
    if baseline is None:
        baseline=json.loads((Path(__file__).resolve().parents[1]/'data/alert_baseline.json').read_bytes())
    def keys(labels):
        return Counter(x.partition(' (')[0] for x in labels)
    original=baseline['labels']
    kept=added=gone=unknown=deferred=total=0
    for key in sorted(set(original)|set(audits)):
        old=keys(original.get(key,[]))
        audit=audits.get(key,{})
        if audit.get('retained'):
            unknown+=sum(old.values())
            continue
        issues=audit.get('remaining',[])
        now=keys(v['label'] for v in issues)
        total+=len(issues)
        deferred+=sum(v['reason']=='deferred_host' for v in issues)
        kept+=sum((old & now).values())
        gone+=sum((old-now).values())
        added+=sum((now-old).values())
    return dict(baseline=baseline['commit'],from_baseline=kept,newly_seen=added,
                not_repeated=gone,uncompared=unknown,unresolved=total,
                deferred=deferred,direct_or_review=total-deferred)
