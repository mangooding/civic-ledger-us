"""Daily and manual updates share the same database claim and publication pipeline."""
import argparse,datetime as dt,json,sys,traceback,hashlib
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from importlib import import_module
import portal as P
import localities, municipal
from feeds.records import BODIES,retain,fetch_votes

def reserve(db,mode):
    clock=P.now();today=clock[:10]
    limit=(dt.datetime.fromisoformat(clock)-dt.timedelta(minutes=50)).isoformat()
    db.execute("UPDATE runs SET status='interrupted',ended=? WHERE status='running' AND at<?",(clock,limit))
    if db.execute("SELECT 1 FROM runs WHERE status='running'").fetchone():return
    if mode=='daily':
        schedule=P.flag(db,'schedule',P.DEFAULTS)
        if not schedule['enabled'] or clock[11:16]<schedule['time']:return
        rows=db.execute("SELECT * FROM runs WHERE at>=? AND mode='daily' ORDER BY id DESC",(today,)).fetchall()
        if rows and (len(rows)>=3 or any(r['status'] in ('published','pending','unchanged') for r in rows)
                     or (dt.datetime.fromisoformat(clock)-dt.datetime.fromisoformat(rows[0]['at'])).total_seconds()<210):return
    rid=db.execute("INSERT INTO runs(at,mode,status,report) VALUES(?,?,'running','{}')",(clock,mode)).lastrowid
    return rid,P.version(db),P.current(db)

def summarize(old,data):
    a=P.people(old);b=P.people(data)
    diff=[]
    for k in sorted(a.keys()|b.keys()):
        p=b.get(k) or a[k]
        if k not in a:kind='新增'
        elif k not in b:kind='移出名录'
        elif a[k]!=b[k]:kind='变更'
        else:continue
        diff.append([kind,p['zh'],p['name'],p['office'],p.get('state',''),k])
    return diff

def read_source(key,current,asof):
    return import_module('feeds.'+key+'_feed').collect(current,asof)

def merge(base,key,result,today):
    data=deepcopy(base)
    meta=data['meta']; asof=result['asof']
    P.check_date(asof)
    P.require(meta['checked'][key]<=asof<=today,'来源日期回退或超前')
    people=result['data'][key]
    indexed=P.people(base)
    for p in people:
        for field in data.get('overrides',{}).get(p['id'],{}):
            if p['id'] in indexed and field in indexed[p['id']]:p[field]=indexed[p['id']][field]
    retain(data,people,key,asof)
    if key=='congress':
        if 'previous' in result['data']:
            meta['previousSource']=next((u for u in meta['sources'].get('congress',[]) if 'legislators-current.yaml' in u),'https://github.com/unitedstates/congress-legislators')
            data['previous']=result['data']['previous']
            meta['previousDate']=meta['checked'][key]
        meta['congress']=result['term']
        data['committees']=result['data']['committees']
    if not any(any(term in w for term in ['保留原记录','读取失败','保留原资料','无法读取']) for w in result.get('warnings',[])):
        meta['checked'][key]=asof
    meta['date']=max(meta['checked'][k] for k in BODIES)
    for u in result['sources']:P.check_url(u)
    meta['sources'][key]=result['sources']
    P.validate(data)
    return data

def acquire(old,today,report):
    """Fetch and merge a candidate in memory. No database, session or publication."""
    core={k:v for k,v in old.items() if k not in ('counties','municipal')}
    data=deepcopy(core)
    # Feed comparisons always use original values, not the editor's translation overrides.
    raw=deepcopy(core)
    raw['term']=old['meta']['congress']
    lookup=P.people(raw)
    for pid,fields in old.get('overrides',{}).items():
        if pid in lookup:lookup[pid].update(fields)
    reviews=[]
    with ThreadPoolExecutor(9) as ex:
        jobs={k:ex.submit(read_source,k,raw,today) for k in BODIES}
        county_jobs={k:ex.submit(localities.refresh,k,old.get('counties'),today,old['meta']['congress']) for k in localities.PARTS}
        town_jobs={k:ex.submit(municipal.refresh,k,old.get('municipal',{}),today) for k in municipal.PARTS}
        for k,f in jobs.items():
            try:
                result=f.result()
                data=merge(data,k,result,today)
                report['feeds'][k]={**{n:result[n] for n in ('asof','warnings','sources')},'count':len(data[k])}
                reviews.extend((k,r) for r in result.get('review',[]))
            except Exception as e:
                report['feeds'][k]={'error':str(e)[:500] or type(e).__name__}
    try:
        vr=fetch_votes(data,today)
        P.validate(data)
        data['meta']['checked']['votes']=today
        data['meta']['sources']['votes']=vr['sources']
        report['feeds']['votes']={**vr,'count':len(data['votes'])}
    except Exception as e:
        data['votes']=old['votes']
        report['feeds']['votes']={'error':str(e)[:360]}
    report['changes']=summarize(old,data)
    localities.merge(data,old,county_jobs,report,today)
    municipal.merge(data,old,town_jobs,report,today)
    if all(r.get('error') for r in report['feeds'].values()):raise ValueError('全部采集源未通过核验，已保留上版')
    failures=[k for k,r in report['feeds'].items() if r.get('error') or any(any(term in w for term in ['保留原记录','读取失败','保留原资料','无法读取','未刷新']) for w in r.get('warnings',[]))]
    data['meta']['stale']=failures
    data['meta']['review']=sorted({key for key,_ in reviews})
    data['meta'].pop('heldCountyStates',None)
    if data.get('counties',{}).get('people',{}).get('nhReview',{}).get('held') or (
            '33' in old['meta'].get('heldCountyStates',[]) and 'county_people' in failures):
        data['meta']['heldCountyStates']=['33']
        data['meta']['review']=sorted(set(data['meta']['review'])|{'county_people'})
    return data,reviews

def collect(job,mode='manual'):
    rid,base,old=job
    report={'feeds':{},'changes':[]}
    try:
        today=P.eastern()
        data,reviews=acquire(old,today,report)
        failures=data['meta']['stale']
        label=f"采集 #{rid} · {len(report['changes'])} 条人物差异"
        with P.database(True) as db:
            P.require(P.version(db)==base,'采集期间出现新版本，保留人工更新，请重新采集')
            P.require(db.execute('SELECT status FROM runs WHERE id=?',(rid,)).fetchone()[0]=='running','本次任务已超时')
            auto=P.flag(db,'schedule')['auto'] and mode!='preview'
            town_changes=report.get('municipalChanges',0)
            ordinary=localities.pending_changes(old,data,report['changes']) if old.get('counties') else report['changes']
            if len(ordinary)-town_changes>70 or town_changes-report.get('initialMunicipalAdditions',0)>1800:auto=False
            if not auto:
                db.execute("UPDATE candidates SET status='expired',data=NULL WHERE status='pending' AND base=?",(base,))
                db.execute("INSERT INTO candidates(at,base,status,label,summary,data) VALUES(?,?,'pending',?,?,?)",
                           (P.now(),base,label,P.dump(report),P.pack(data)))
                status='pending'
            elif data==old:status='unchanged'
            else:
                P.publish(db,data,label)
                status='published'
            if failures:status='partial'
            for k,r in reviews:
                review={'feed':k,**r}
                token=hashlib.sha256(P.dump(review).encode()).hexdigest()
                db.execute('INSERT OR IGNORE INTO reviews VALUES(?,?,?,?)',(token,P.now(),'pending',P.dump(review)))
            report['review']=len(reviews)
            db.execute('UPDATE runs SET status=?,ended=?,report=? WHERE id=?',(status,P.now(),P.dump(report),rid))
            P.audit(db,'采集完成',label+' · '+status)
        return status,report
    except BaseException as e:
        report['error']=str(e)[:500] or type(e).__name__
        with P.database(True) as db:
            db.execute("UPDATE runs SET status='failed',ended=?,report=? WHERE id=?",(P.now(),P.dump(report),rid))
            P.audit(db,'采集失败',report['error'])
        return 'failed',report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['manual','daily','preview'],default='daily')
    args=p.parse_args()
    P.initialize()
    with P.database(True) as db:
        job=reserve(db,args.mode)
    if not job:return 0
    status,report=collect(job,args.mode)
    if sys.stdout:
        print(status,report.get('error',''),len(report['changes']))
        print({k:v.get('error',v.get('count')) for k,v in report['feeds'].items()})
    return int(status in ('failed','partial'))
if __name__=='__main__':
    try:rc=main()
    except Exception:
        if P.STATE.is_dir():(P.STATE/'任务异常.log').write_text(P.now()+'\n'+traceback.format_exc(),'utf8')
        raise
    sys.exit(rc)
