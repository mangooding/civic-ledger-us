"""Build the public, static edition from checked-in data or this project's cloud snapshot."""
import argparse
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import collector
import municipal
import localities
import portal as P
from tools import build

STATE = ROOT / '.pages-state'
CACHE = STATE / 'feeds.json.gz'
OUT = ROOT / '_site'
CORE = {'federal','governors','congress','committees','previous','votes','archive','news','meta','counties','municipal'}
FEED_KEYS = {'federal','governors','congress','votes','county_geo','county_people','county_names'}
FEED_KEYS.update('municipal_'+name for name in municipal.PARTS)


def validate(data):
    P.require(set(data)==CORE and data['news']==[], 'Unexpected editorial or account fields')
    P.require(set(data['counties'])=={'geo','names','people'}, 'Unexpected county fields')
    P.require(set(data['municipal'])==set(municipal.PARTS), 'Unexpected municipal fields')
    P.require(set(data['meta']) <= {'date','congress','previousDate','previousSource','checked','sources','review','stale','heldCountyStates'}, 'Unexpected metadata')
    P.require(set(data['meta']['checked']) <= FEED_KEYS|{'municipal_people'}, 'Unexpected date labels')
    P.validate(data)


def public_input(data):
    # municipal.public() in the renderer applies the final municipal source precedence.
    counties=data['counties']
    fields={'geo':('rows','views','congress','vintage'), 'names':('rows',),
            'people':('rows','checked','websites','governments')}
    clean={k:{f:counties[k][f] for f in keys if f in counties[k]} for k,keys in fields.items()}
    return {**data,'counties':clean}


def review_cohort(bundle, shared,filename='review_cohort.json'):
    """Track each original public ID and office, not just changes in town totals."""
    cohort=json.loads((ROOT/'data'/filename).read_bytes())
    stats=Counter(towns=len(cohort))
    for code,original in cohort.items():
        current,_=municipal.compose(bundle,code,shared)
        pending=sum(bool(p.get('evidence')) for p in current)
        stats['mixed' if 0<pending<len(current) else 'roster_only' if current and not pending else 'pending_or_empty']+=1
        for suffix,role,provisional in original:
            ident='mu-'+code+'-'+suffix
            direct=[p for p in current if p['id']==ident]
            # supporting_record already requires a unique same-office name match
            # in this unit, with no incompatible term or district.
            supported=[p for p in current if p.get('support') and municipal.identity(code,p['support'])==ident]
            matches=[p for p in direct or supported if p['role']==role]
            if len(matches)==1:
                if filename!='review_cohort.json':
                    stats['with_secondary_source']+=int(bool(matches[0].get('support')))
                result='pending' if matches[0].get('evidence') else 'listed'
            elif direct:result='different_role'
            else:result='unmatched'
            stats[('previously_pending_' if provisional else 'previously_listed_')+result]+=1
    return dict(stats)


def review_flow(items):
    """Keep denominator changes separate from loss or gain of evidence."""
    start={}
    for state,number in [('empty',4738),('unconfirmed',5024),('mixed',1744)]:
        codes=json.loads((ROOT/'data'/f'review_{number}.json').read_bytes())
        P.require(len(codes)==number and start.keys().isdisjoint(codes),'Overlapping review cohorts')
        start.update(dict.fromkeys(codes,state))
    flows={s:Counter() for s in ('empty','unconfirmed','mixed','listed')}
    reasons=Counter()
    for item in items:
        n,p=item['count'],item['pendingRecords']
        status='empty' if not n else 'unconfirmed' if p==n else 'mixed' if p else 'listed'
        flows[start.get(item['id'],'listed')][status]+=1
        reasons['election']+=item['election']
        reasons['filing']+=item['filing']
        reasons['local_directory']+=item['localContact']
        reasons['state_directory']+=p-item['election']-item['filing']-item['localContact']
    return dict(baseline='3707491',town_transitions=flows,pending_records=reasons)


def county_publishers(data):
    # A state or association roster for a county is a lookup route only.
    # It cannot establish that a county site recovered or a town is complete.
    from feeds.township_portals import state_offices
    from urllib.parse import urlsplit
    rows=data['counties']['people']['rows']
    current=data['meta']['date']
    hosts={}
    for f in state_offices():
        sources={urlsplit(p['url']).hostname for p in rows.get(f,[])
                 if p.get('checked')==current and not p.get('evidence')
                 and p.get('url','').startswith('https://')}
        if sources:hosts[f]=len(sources)
    return dict(covered=len(hosts),multiple=sum(n>1 for n in hosts.values()),
                without_source=sorted(set(state_offices())-hosts.keys()))


def coverage(data):
    county=data['counties']['people']['rows']
    items=municipal.index(data)
    town=municipal.stats(data,items)
    nh=data['counties']['people'].get('nhReview',{})
    al=data['municipal']['al']
    b=data['municipal']
    shared=municipal.county_leaders(data)
    def evidence(k,label):
        return [sum(p.get('evidence')==label for p in municipal.compose(b,c,shared)[0]) for c in b[k]['rows']]
    from feeds import municipal_sites, township_portals
    sites=b['geo'].get('siteIndex') or municipal_sites.seed()
    election=[i['election'] for i in items]
    directory=evidence('empire','directory')
    return {'as_of': data['meta']['date'],
            'checked':{**data['meta']['checked'],**{'municipal_'+k:v['checked'] for k,v in data['municipal'].items() if v['checked']}},
            'counts':{'national':len(P.people(data)), 'county_offices':sum(map(len,county.values())),**town},
            'verification':{
                'towns_without_people_by_state':dict(sorted(Counter(i['state'] for i in items if not i['count']).items())),
                'towns_with_only_election_or_state_contacts':sum(i['evidenceOnly'] for i in items),
                'municipal_gov_sites':{'checked':sites['checked'],'count':len(sites['hosts']),
                    'retained':bool(sites.get('retained')),'source':sites['source'],
                    'without_roster':sum(i['id'] in sites['hosts'] and not i['count'] for i in items)},
                'municipal_source_warnings':{k:len(v['warnings']) for k,v in b.items() if v.get('warnings')},
                'towns_without_people_by_type':dict(Counter(i['kind'] for i in items if not i['count'])),
                'county_publishers':county_publishers(data),
                'township_cohort_6102':township_portals.coverage(items,b['geo'],data['counties']['people'].get('websites')),
                'review_flow':review_flow(items),
                'review_cohort_1744':review_cohort(b,shared,'review_1744.json'),
                'review_cohort_5024':review_cohort(b,shared,'review_5024.json'),
                'review_cohort_1726':review_cohort(b,shared,'review_1726.json'),
                'review_cohort_4943':review_cohort(b,shared,'review_4943.json'),
                'review_cohort_1390':review_cohort(b,shared,'review_1390.json'),
                'review_cohort_4120':review_cohort(b,shared,'review_4120.json'),
                'review_cohort_1386':review_cohort(b,shared,'review_1386.json'),
                'review_cohort_4056':review_cohort(b,shared,'review_4056.json'),
                'review_cohort_1361':review_cohort(b,shared,'review_1361.json'),
                'review_cohort_3759':review_cohort(b,shared,'review_3759.json'),
                'review_cohort_1343':review_cohort(b,shared,'review_1343.json'),
                'review_cohort_3598':review_cohort(b,shared,'review_3598.json'),
                'review_cohort_1336':review_cohort(b,shared,'review_1336.json'),
                'review_cohort_3304':review_cohort(b,shared,'review_3304.json'),
                'review_cohort_1321':review_cohort(b,shared,'review_1321.json'),
                'review_cohort_3030':review_cohort(b,shared,'review_3030.json'),
                'review_cohort_1231':review_cohort(b,shared,'review_1231.json'),
                'review_cohort_3054':review_cohort(b,shared,'review_3054.json'),
                'review_cohort_1206':review_cohort(b,shared,'review_1206.json'),
                'review_cohort_3015':review_cohort(b,shared,'review_3015.json'),
                'review_cohort_1216':review_cohort(b,shared,'review_1216.json'),
                'review_cohort_3046':review_cohort(b,shared,'review_3046.json'),
                'review_cohort_1181':review_cohort(b,shared,'review_1181.json'),
                'review_cohort_3101':review_cohort(b,shared,'review_3101.json'),
                'review_cohort_1073':review_cohort(b,shared,'review_1073.json'),
                'review_cohort_3301':review_cohort(b,shared,'review_3301.json'),
                'review_cohort_1046':review_cohort(b,shared,'review_1046.json'),
                'review_cohort_3156':review_cohort(b,shared,'review_3156.json'),
                'review_cohort_885':review_cohort(b,shared,'review_885.json'),
                'review_cohort_3068':review_cohort(b,shared,'review_3068.json'),
                'review_cohort_767':review_cohort(b,shared,'review_767.json'),
                'review_cohort_710':review_cohort(b,shared,'review_mixed.json'),
                'review_cohort_319':review_cohort(b,shared),
                'towns_mixed_evidence':sum(0<i['pendingRecords']<i['count'] for i in items),
                'municipal_records_needing_confirmation':sum(i['pendingRecords'] for i in items),
                'il_filing_records':sum(i['filing'] for i in items),
                'county_directory_leads':sum(i['localContact'] for i in items),
                'manually_reviewed_records':sum(i['manualRows'] for i in items),
                'municipal_offices_with_second_source':sum(i['backed'] for i in items),
                'municipal_units_with_second_source':sum(bool(i['backed']) for i in items),
                'wi_mds_clerks':sum(any(p.get('feed')=='lakes' for p in municipal.compose(b,c,shared)[0])
                                    for c in b['lakes']['rows'] if c.startswith(('s55','p55'))),
                'ny_state_contact_records':sum(directory),
                'towns_without_roster':town['municipal_geo']-town['towns_with_people'],
                'municipal_election_records':sum(election),
                'towns_with_election_evidence':sum(bool(n) for n in election),
                'nh_conventions':{k:nh[k] for k in ('checked','counties','seats','districts','matched','supplemented','expired','duplicates','held') if k in nh},
                'local_sources_to_retry':[url for url,status in al.get('monitor',{}).items() if status in ('unavailable','check')],
                'local_sources_reviewed':al.get('reviewed',[]),
                'local_source_errors':al.get('failedChecks',{}),
                'co04_vacancy':any('lauren-boebert-resigns-congress' in u for u in data['meta']['sources'].get('congress',[]))
            },
            'held_county_states':data['meta'].get('heldCountyStates',[]),
            'parishes_checked':len(data['municipal']['mayor'].get('parishChecks',{})),
            'stale': sorted(set(data['meta'].get('stale',[]))),
            'review': sorted(set(data['meta'].get('review',[])))}


def compare(current, previous):
    P.require(current['as_of']>=previous['as_of'], 'National snapshot regressed')
    for key,day in previous['checked'].items():
        P.require(current['checked'].get(key,'')>=day,'Source date regressed: '+key)
    for key,number in previous['counts'].items():
        P.require(current['counts'].get(key,0)>=number*.94,'Coverage dropped unexpectedly: '+key)


def guard_counties(old,data,changes):
    """Quarantine large county roster replacements at the state boundary."""
    changes=localities.pending_changes(old,data,changes)
    states=Counter(row[4][:2] for row in changes if row[0].startswith('县级'))
    if sum(states.values())<=70:return
    held={state for state,n in states.items() if n>70}
    if sum(n for state,n in states.items() if state not in held)>70:
        held=set(states)
    prior=old['counties']['people']
    current=data['counties']['people']
    rows={code:items for code,items in current['rows'].items() if code[:2] not in held}
    rows.update({code:items for code,items in prior['rows'].items() if code[:2] in held})
    # Never stamp retained rows as freshly verified on the next manifest cache hit.
    data['counties']['people']={**current,'rows':rows,'manifest':{}}
    data['meta']['review']=sorted(set(data['meta']['review'])|{'county_people'})
    data['meta']['heldCountyStates']=sorted(set(data['meta'].get('heldCountyStates',[]))|held)
    print('Retained previous county roster for state FIPS',sorted(held))


def refresh(old,source_status=None):
    # Some readers use temporary workspaces. No local account or database is created.
    (ROOT/'var').mkdir(exist_ok=True)
    report={'feeds':{},'changes':[]}
    data,reviews=collector.acquire(old,P.eastern(),report)
    P.require(set(report['feeds'])==FEED_KEYS, 'Incomplete collection pass')
    from feeds.directory_checks import reconcile
    checks=reconcile(data,report,P.eastern())
    if source_status is not None:source_status.update(checks)
    stale=set(data['meta']['stale'])
    for name,check in checks.items():
        if check.get('same_day_sources') and check.get('unresolved')==0:
            stale.discard(name)
    for key,result in sorted(report['feeds'].items()):
        if result.get('warnings') or result.get('error'):stale.add(key)
        status='retained' if result.get('error') else 'check' if result.get('warnings') else 'ok'
        print(key,status,result.get('count','-'),result.get('asof','-'),flush=True)
    data['meta']['stale']=sorted(stale)
    live={'federal','governors','congress','county_people','municipal_directory','municipal_mayor','municipal_council','municipal_al'}
    P.require(any(not report['feeds'][k].get('error') for k in live),'No live office feed available')
    changes=report.get('municipalChanges',0)
    # New independent sources can add thousands of offices on their first import.
    # Apply the normal daily guard once those sources already have a baseline.
    starting=old['municipal']['directory'].get('pending') or len(old['municipal']['mayor']['rows'])<=2
    national=[r for r in report['changes'] if not r[0].startswith(('县级','市镇'))]
    P.require(len(national)<=70,'Large national revision needs review')
    guard_counties(old,data,report['changes'])
    if not starting:P.require(changes-report.get('initialMunicipalAdditions',0)<=1800,'Large municipal revision needs review')
    validate(data)
    print('Checked changes',len(report['changes']),'pending official reviews',len(reviews))
    return data


def page(data,watch=None):
    raw=build.render(public_input(data),public_site=True,watch=watch)
    # Only the three generated scripts may execute. No fetch, service worker or form submission.
    scripts=re.findall(rb'<script>(.*?)</script>',raw,re.S)
    P.require(len(scripts)==3,'Unexpected script count')
    hashes=' '.join("'sha256-"+base64.b64encode(hashlib.sha256(s).digest()).decode()+"'" for s in scripts)
    policy=("default-src 'none'; script-src "+hashes+"; style-src 'unsafe-inline'; "
            "img-src data: blob:; connect-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'")
    header=('<meta http-equiv="Content-Security-Policy" content="'+policy+'">'
            '<meta name="referrer" content="no-referrer">'
            '<meta name="description" content="Explore U.S. public offices and relationships from town councils to Congress. 美国联邦、州、县与市镇公职图谱。">')
    raw=raw.replace(b'<meta charset="utf-8">',b'<meta charset="utf-8">'+header.encode(),1)
    P.require(len(raw)>1_000_000 and raw.endswith(b'</html>'),'Incomplete static site')
    denied=['/api/admin','/api/feedback','href="/admin','管理后台','意见反馈','首次登录.txt','plaza.sqlite3',
            '127.0.0.1:','// local-only:','sendFeedback(','civic_ledger_us=']
    for pattern in denied:
        P.require(pattern.encode() not in raw,'Local-only code appeared in public HTML')
    return raw


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('--refresh',action='store_true',help='Use only the project cloud cache and live public feeds')
    args=cli.parse_args()
    STATE.mkdir(exist_ok=True)
    data=build.seed()
    if args.refresh and CACHE.exists():
        data=json.loads(gzip.decompress(CACHE.read_bytes()))
        # Cached releases predate the new source keys. Bootstrap from the
        # checked-in public rosters before validation and diff the new index
        # independently. Never touch a local editor database.
        for k in ('states','offices',*municipal.REGIONAL):
            if k not in data['municipal']:data['municipal'][k]=municipal.load_part(k)
        print('Loaded the last validated cloud data')
    validate(data)
    baseline=coverage(data)
    directory_status={}
    if args.refresh:
        data=refresh(data,directory_status)
    metrics=coverage(data)
    metrics['verification']['source_status']=directory_status
    if args.refresh:
        from feeds.directory_checks import compare_failures, failure_breakdown
        metrics['verification']['alert_breakdown']=failure_breakdown(directory_status)
        metrics['verification']['alert_flow']=compare_failures(directory_status)
    compare(metrics,baseline)
    previous=STATE/'published.json'
    if args.refresh and previous.exists():
        prior=json.loads(previous.read_bytes())
        compare(metrics,prior)
        labels=prior.get('verification',{}).get('source_status',{})
        if labels and all('remaining' in v or v.get('retained') for v in labels.values()):
            reference=dict(commit=os.environ.get('PREVIOUS_COVERAGE',prior['as_of']),
                           labels={k:[x['label'] for x in v.get('remaining',[])] for k,v in labels.items()})
            metrics['verification']['alert_change']=compare_failures(directory_status,reference)
    from feeds.office_watch import package
    watch=package(data['meta']['date'],args.refresh)
    metrics['verification']['office_watch']=dict(
        named=len(watch['rows']),estimated=sum('estimatePct' in p for p in watch['rows']),
        transfers=sum('fromSeat' in p for p in watch['rows']),retained=sum(bool(p.get('retained')) for p in watch['rows']),
        recheck=sum(bool(p.get('recheck')) for p in watch['rows']))
    html=page(data,watch)
    OUT.mkdir(exist_ok=True)
    P.require(not OUT.is_symlink() and all(p.name=='index.html' and not p.is_symlink() for p in OUT.iterdir()),
              'Publish directory must contain only the public page')
    P.atomic(OUT/'index.html',html)
    if args.refresh:
        P.atomic(CACHE,gzip.compress(P.dump(data).encode(),compresslevel=4,mtime=0))
    status=P.dump(metrics)
    print('Page bytes',len(html),'public coverage',status)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf8') as out:
            # Avoid the per-argument/environment limit on Linux runners.
            encoded=base64.b64encode(gzip.compress(status.encode(),mtime=0)).decode('ascii')
            out.write('coverage='+encoded+'\n')
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf8') as out:
            out.write('## Published data candidate\n\n| Group | Records |\n| --- | ---: |\n')
            for k,n in metrics['counts'].items():out.write(f'| {k} | {n:,} |\n')
            out.write('\nSources with warnings or retained records: '+(', '.join(metrics['stale']) or 'none')+'\n')


if __name__=='__main__':
    main()
