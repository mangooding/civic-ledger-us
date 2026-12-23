"""Retain historical identities and fetch the Senate confirmations for newly seated officials."""
import csv, datetime as dt, re
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import requests
if __package__:
    from . import http_client
else:
    import http_client

VOTE='https://voteview.com/static/data/out/'
CLERK='https://clerk.house.gov/Members/ViewVacancies'
BIO='https://bioguide.congress.gov/search/bio/'
OK='https://www.senate.gov/states/OK/senators.htm'
MP='https://governor.cnmi.gov/news/a-statement-on-the-passing-of-the-honorable-arnold-i-palacios/'
SC='https://www.senate.gov/states/SC/senators.htm'
OH='https://www.senate.gov/states/OH/senators.shtml'
DEPARTURES={
 'us-justice':('2026-04-02','exit','https://www.ca10.uscourts.gov/sites/ca10/files/opinions/010111413457.pdf#page=1'),
 'G000585':('2026-12-03','resign',CLERK),'H001082':('2026-11-27','resign',CLERK),
 'S001157':('2026-04-22','died',CLERK),'C001127':('2026-04-21','resign',CLERK),
 'G000594':('2026-04-14','resign',CLERK),'S001193':('2026-04-14','resign',CLERK),
 'L000578':('2026-01-06','died',CLERK),'G000596':('2026-01-05','resign',CLERK),
 'S001207':('2025-11-20','resign',CLERK),'G000590':('2025-07-20','resign',CLERK),
 'B000825':('2026-12-21','resign','https://www.cpr.org/2026/12/21/lauren-boebert-resigns-congress/'),
 'M001190':('2026-03-23','resign',OK),'H001104':('2026-12-15','exit',OH),
 'G000359':('2026-07-11','died',SC),'gov-mp':('2025-07-23','died',MP),
 'us-dhs':('2026-03-24','exit','https://www.whitehouse.gov/releases/2026/03/secretary-markwayne-mullin-is-ready-to-deliver-on-president-trumps-agenda/'),
 'us-labor':('2026-04-20','exit','https://www.oig.dol.gov/public/reports/oa/2026/50-26-004-01-001.pdf#page=18'),
 'us-dni':('2026-06-30','resign','https://abcnews.com/Politics/tulsi-gabbard-resigning-director-national-intelligence/story?id=133228795'),
 'us-cos':('2026-11-06','exit','https://www.whitehouse.gov/releases/2026/11/president-trump-names-stephen-miller-as-33rd-white-house-chief-of-staff/'),
}
ARMSTRONG=dict(id='A000383',name='Alan Armstrong',zh='艾伦·阿姆斯特朗',office='sen',state='OK',
               party='R',district=0,seatClass=2,since='2026-03-24',end='2026-11-30',why='exit',url=OK,terms=[])
BODIES=['federal','congress','governors']
def retain(data, new, key, asof):
    """Keep a change log for actual departures, including moves between houses."""
    archive={p['id']:p for p in data.get('archive',[])}
    current={p['id']:p for p in new}
    for p in data[key]:
        nxt=current.get(p['id'])
        if nxt and nxt['office']==p['office']:continue
        old=deepcopy(p)
        if nxt:old['id']='old-'+p['id']+'-'+p['since']
        event=DEPARTURES.get(p['id'])
        if event:
            old['end'],old['why'],old['url']=event
        elif key=='governors' and p['id'] in ('gov-nj','gov-va','gov-ak'):
            gov=next(g for g in new if g['state']==p['state'])
            old.update(end=gov['since'],why='exit',url=gov['url'])
        else:
            # Absence on a detection date is not evidence of resignation that day.
            old.update(end=asof,why='unlisted')
        if old.get('terms') and old['terms'][-1].get('end','')>old['end']:
            old['terms'][-1]['end']=old['end']
        archive[old['id']]=old
    if key=='congress' and asof>='2026-11-30' and ARMSTRONG['id'] not in current:
        archive.setdefault(ARMSTRONG['id'],ARMSTRONG)
    data[key]=new
    data['archive']=[p for k,p in archive.items() if k not in current]

def csvdata(term,table):
    url=VOTE+table+'/S'+str(term)+'_'+table+'.csv'
    r=http_client.get(url,timeout=(6,26))
    r.raise_for_status()
    if len(r.content)>18_000_000:raise ValueError('Voteview 文件异常')
    return list(csv.DictReader(r.content.decode('utf-8-sig').splitlines()))

def fetch_votes(data,today):
    term=int(data['meta']['congress'])
    confirmed={v.get('person','us-'+v['office']) for v in data['votes']}
    pending=[p for p in data['federal'] if p['office'] not in {'potus','vpotus','cos','justice_sc','chiefjustice'} and p['id'] not in confirmed]
    report=dict(asof=today,sources=['https://voteview.com/data'],warnings=[],added=0)
    if not pending:return report
    rolls=csvdata(term,'rollcalls')
    wanted={}
    for p in pending:
        surname=p['name'].split()[-1].casefold()
        matches=[r for r in rolls if r['vote_result']=='Nomination Confirmed'
                 and (dt.date.fromisoformat(p['since'])-dt.date.fromisoformat(r['date'])).days in range(0,32)
                 and r['vote_desc'].split(',')[0].casefold().endswith(' '+surname)]
        if len(matches)!=1:
            report['warnings'].append(p['name']+' 暂无唯一匹配的确认表决')
            continue
        r=matches[0]
        known={'us-dhs-mullin':63,'us-labor-sonderling':256,'us-justice-blanche':230,'us-dni-clayton':211}
        if p['id'] in known and int(r['clerk_rollnumber'])!=known[p['id']]:
            raise ValueError('表决编号不符')
        if p['id'] not in known and not all(re.search(r'\b'+re.escape(w)+r'\b',r['vote_desc'],re.I) for w in p['name'].split() if len(w)>2):
            report['warnings'].append(p['name']+' 需核对表决中的姓名')
            continue
        wanted[r['rollnumber']]=(p,r)
    if not wanted:return report
    with ThreadPoolExecutor(2) as pool:
        members,ballots=pool.map(lambda s:csvdata(term,s),['members','votes'])
    ids={m['icpsr']:m['bioguide_id'] for m in members if m['bioguide_id']}
    valid={p['id'] for k in ['congress','archive'] for p in data[k]}
    for n,(p,r) in wanted.items():
        votes={ids[b['icpsr']]:{'1':'Y','6':'N','9':'A'}[b['cast_code']] for b in ballots if b['rollnumber']==n and b['icpsr'] in ids}
        if set(votes)-valid or list(votes.values()).count('Y')!=int(r['yea_count']) or list(votes.values()).count('N')!=int(r['nay_count']):
            report['warnings'].append(p['name']+' 表决人数或议员编号有出入，暂缓加入')
            continue
        session=int(r['session'])
        number=int(r['clerk_rollnumber'])
        page=f'https://www.senate.gov/legislative/LIS/roll_call_votes/vote{term}{session}/vote_{term}_{session}_{number:05d}.htm'
        data['votes'].append(dict(person=p['id'],office=p['office'],date=r['date'],num=int(n)+10000*(term-119),number=number,url=page,ballots=votes))
        report['added']+=1
    data['votes'].sort(key=lambda v:v['date'])
    return report
