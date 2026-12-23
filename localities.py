"""County supplements live in the same reviewed, versioned snapshot as Congress."""
import json, re, secrets
from copy import deepcopy
from importlib import import_module
from pathlib import Path
import portal as P

PARTS = ('geo','names','people')
ROOT = Path(__file__).resolve().parent
FIPS = re.compile('[0-9]{5}')
TERRITORIES = {'pr':('72',), 'islands':('60','66','69','78')}

def records(bundle, code):
    pinned = bundle.get('edits',{}).get(code,{})
    return [p for p in bundle.get('people',{}).get('rows',{}).get(code,[]) if p['id'] not in pinned.get('hidden',[])]+pinned.get('added',[])

def metadata(bundle, code):
    detail = bundle.get('names',{}).get('rows',{}).get(code,{})
    pinned = bundle.get('edits',{}).get(code,{})
    return {**detail, 'zh':pinned.get('zh', detail.get('zh','')),
            'url':pinned.get('url',bundle.get('people',{}).get('websites',{}).get(code) or detail.get('url') or '')}

def metrics(bundle):
    geo=bundle.get('geo',{}).get('rows',{})
    return dict(county_geo=len(geo),county_names=sum(bool(metadata(bundle,c)['zh']) for c in geo),
                county_people=sum(len(records(bundle,c)) for c in geo),
                counties_with_people=sum(bool(records(bundle,c)) for c in geo))

def check_officials(items):
    P.require(isinstance(items,list) and len(items)<=600,'县级名录格式异常')
    seen=set()
    for p in items:
        P.clean(p['name'])
        P.clean(p['role'],100)
        P.clean(p['id'],180)
        P.require(re.fullmatch('[a-zA-Z0-9_-]+',p['id']) and p['id'] not in seen,'县级人物编号无效或重复')
        seen.add(p['id'])
        if p.get('personId'):P.require(re.fullmatch('county-[0-9]{5}-[a-zA-Z0-9_-]+',p['personId']),'县级人员编号错误')
        P.check_url(p['url'])
        if p.get('zh'):P.clean(p['zh'])
        if p.get('title'):P.clean(p['title'],300)
        if p.get('checked'):P.check_date(p['checked'])

def check_part(key,part,today,geo=None):
    P.check_date(part['checked'])
    P.require(part['checked']<=today,'县级资料核对日超前')
    for u in part['sources']:P.check_url(u)
    rows=part['rows']
    P.require(isinstance(rows,dict) and rows and all(FIPS.fullmatch(k) for k in rows),'县级 FIPS 无效或空数据')
    if key=='geo':
        states=set(part['views'])
        P.require(len(rows)>=3200 and len(states)==56 and {v['state'] for v in rows.values()}==states,'州或县级名录有缺口')
        P.require(isinstance(part['congress'],int),'缺少选区届次')
        for k,v in part['views'].items():
            P.require(re.fullmatch('[A-Z]{2}',k) and re.fullmatch(r'[-\d. ]+',v),'地图范围不正确')
        for c,r in rows.items():
            P.clean(r['name'])
            P.require(re.fullmatch(r'[MmLlZzHhVv0-9., +\-Ee]*',r.get('path','')),'县界数据错误 '+c)
            d=r['districts']
            P.require(isinstance(d,list) and len(d)==len(set(d)) and all(type(n) is int and 0<=n<=53 for n in d),'选区不正确 '+c)
    elif key=='names':
        P.require(len(rows)>=3000,'县名表明显不完整')
        for item in rows.values():
            for k in ('zh','es','fr'):
                if item.get(k):P.clean(item[k])
            if item.get('url'):P.check_url(item['url'])
    else:
        for u in part.get('websites',{}).values():
            if u:P.check_url(u)
        for c,items in rows.items():
            if geo is not None:P.require(c in geo,'未知县级编号 '+c)
            P.require(all(p.get('personId','').startswith('county-'+c+'-') for p in items),'人员归属县不符 '+c)
            check_officials(items)

def validate(bundle):
    if not bundle:return
    today=P.eastern()
    for key in PARTS:check_part(key,bundle[key],today,bundle['geo']['rows'])
    for code,e in bundle.get('edits',{}).items():
        P.require(code in bundle['geo']['rows'],'县级修订无法定位')
        if e.get('zh'):P.clean(e['zh'])
        if e.get('url'):P.check_url(e['url'])
        check_officials(e.get('added',[]))

def load_part(k):
    part=json.loads((ROOT/'data'/('county_'+k+'.json')).read_bytes())
    if k!='people':return part
    from feeds.nh_review import offline
    offline(part)
    return combine(part,{},None)

def combine(main,prior,day):
    """Keep the mainland checksum cache separate from territorial sources."""
    main['supplements']={}
    for tag,prefixes in TERRITORIES.items():
        path=ROOT/'data'/('county_'+tag+'.json')
        old=prior.get('supplements',{}).get(tag)
        if not old and not path.is_file():continue
        if old:old={**old,'rows':{f:r for f,r in prior['rows'].items() if f.startswith(prefixes)}}
        try:
            if day and old:
                extra=import_module('feeds.county_'+tag).refresh(deepcopy(old),day)
            else:extra=json.loads(path.read_bytes())
            check_part('people',extra,day or P.eastern())
            P.require(all(c.startswith(prefixes) for c in extra['rows']),'属地代码不匹配')
            P.require(not old or set(extra['rows'])>=set(old['rows']),'属地名录缺项')
        except Exception as exc:
            if not old:raise
            extra=old
            main.setdefault('warnings',[]).append(tag+' 读取失败，保留原记录 · '+str(exc)[:120])
        main['supplements'][tag]={k:v for k,v in extra.items() if k!='rows'}
        if extra.get('rosterDate'):
            for c,items in extra['rows'].items():
                for row in items:row['asOf']=extra.get('corrections',{}).get(c,extra['rosterDate'])
        main['rows'].update(extra['rows'])
        main.setdefault('warnings',[]).extend(extra.get('warnings',[]))
        main['sources'].extend(extra['sources'])
    attach_directories(main,prior,day)
    return main

def attach_directories(main,prior,day):
    from feeds import county_supplement as supplement
    seed=json.loads((ROOT/'data/county_supplement.json').read_bytes())
    old=prior.get('directories') or seed
    if old['checked']<=seed['checked'] and set(old['sources'])!=set(seed['sources']):old=seed
    try:
        extra=supplement.refresh(old,day) if day else old
        check_part('people',extra,day or P.eastern())
        P.require(extra['checked']>=old['checked'],'补充名录日期回退')
        P.require(sum(map(len,extra['rows'].values()))>=.94*sum(map(len,old['rows'].values())),'补充名录异常缩减')
    except Exception as exc:
        extra=old
        main.setdefault('warnings',[]).append('补充名录读取失败，保留原记录 · '+str(exc)[:120])
    main['directories']=extra
    main['sources']=list(dict.fromkeys(main['sources']+extra['sources']))
    main.setdefault('warnings',[]).extend(extra.get('warnings',[]))
    for code,items in extra['rows'].items():
        dest=main['rows'].setdefault(code,[])
        known={(supplement._norm(p['name']),p['role']) for p in dest}
        roles={p['role'] for p in dest}
        for p in items:
            key=(supplement._norm(p['name']),p['role'])
            if key in known:continue
            if p['role'] in roles and p['role']!='governing_board':continue
            known.add(key)
            dest.append(p)

def pending_changes(old,data,changes):
    '''Skip only reviewed NH seats and the initial checked-in directory additions.'''
    from feeds.nh_review import pending_changes as check_nh
    changes=check_nh(old,data,changes)
    before=old['counties']['people'].get('directories',{}).get('rows',{})
    seed=json.loads((ROOT/'data/county_supplement.json').read_bytes())
    initial={(f,r['id']) for f,ps in seed['rows'].items() if f not in before for r in ps}
    return [r for r in changes if not (r[0]=='县级新增' and (r[4],r[5]) in initial)]

def refresh(k,old,day,congress=119):
    previous=deepcopy(old.get(k)) if old else None
    if not previous:return load_part(k)
    refresh_part=import_module('feeds.county_'+k).refresh
    if k=='people':
        prefixes=sum(TERRITORIES.values(),())
        # Avoid re-dating independent directory rows on a WhoGoverns checksum hit.
        extras={p['id'] for ps in previous.get('directories',{}).get('rows',{}).values() for p in ps}
        rows={c:[p for p in items if p['id'] not in extras] for c,items in previous['rows'].items() if not c.startswith(prefixes)}
        core={**previous,'rows':{c:r for c,r in rows.items() if r}}
        from feeds.nh_review import reconcile
        result=refresh_part(core,day)
        reconcile(previous,result,day)
        return combine(result,previous,day)
    return refresh_part(previous,day,congress) if k=='geo' else refresh_part(previous,day)

def merge(data,old,results,report,today):
    bundle=dict(old.get('counties',{}))
    for k in PARTS:
        tag='county_'+k
        try:
            value=results[k].result()
            check_part(k,value,today,bundle.get('geo',{}).get('rows'))
            prev=bundle.get(k)
            if prev:
                P.require(value['checked']>=prev['checked'],'核对日期回退')
                P.require(len(value['rows'])>=len(prev['rows'])*.97,'县级名录异常缩减')
                if k=='geo':P.require(set(prev['rows'])<=set(value['rows']),'地理编码变化需人工核对')
                if k=='people':
                    for c in sorted(set(prev['rows'])|set(value['rows'])):
                        def people(part):
                            return {p['id']:p for p in part['rows'].get(c,[])}
                        a,b=people(prev),people(value)
                        for pid in sorted(set(a)|set(b)):
                            p=b.get(pid) or a[pid]
                            if a.get(pid)==b.get(pid):continue
                            fields=('name','role','title','endYear','url','interim','chair')
                            if pid in a and pid in b and all(a[pid].get(f)==b[pid].get(f) for f in fields):continue
                            kind='新增' if pid not in a else '移出' if pid not in b else '变更'
                            report['changes'].append(['县级'+kind,p.get('zh',''),p['name'],p.get('title') or p['role'],c,pid])
            bundle[k]=value
            count=sum(map(len,value['rows'].values())) if k=='people' else len(value['rows'])
            report['feeds'][tag]=dict(asof=value['checked'],sources=value['sources'][:30],warnings=value.get('warnings',[])[:30],count=count)
        except Exception as exc:
            report['feeds'][tag]={'error':str(exc)[:320] or type(exc).__name__}
    if all(k in bundle for k in PARTS):
        data['counties']=bundle
        for k in PARTS:data['meta']['checked']['county_'+k]=bundle[k]['checked']
        if data['meta']['congress']!=bundle['geo']['congress']:
            report['feeds']['county_geo']['error']='届次不符，已暂停县与众院选区关联'

def index(data):
    b=data.get('counties',{})
    out=[]
    for c,r in b.get('geo',{}).get('rows',{}).items():
        m=metadata(b,c)
        out.append(dict(id=c,name=r['name'],zh=m['zh'],state=r['state'],url=m['url'],districts=r['districts'],
                        pinned=c in b.get('edits',{}),count=len(records(b,c))))
    return out

def edit(db,obj):
    P.checkbase(db,obj)
    data=P.current(db)
    b=data['counties']; code=obj['id']
    P.require(code in b['geo']['rows'],'县级编号不存在')
    edits=b.setdefault('edits',{})
    if obj.get('reset') is True:edits.pop(code,None)
    else:
        e={}
        zh=obj.get('zh','').strip()
        url=obj.get('url','').strip()
        if zh:e['zh']=P.clean(zh)
        if url:P.check_url(url);e['url']=url
        # Local additions are kept separately from the automatic roster.
        added=[]
        old={p['id']:p for p in edits.get(code,{}).get('added',[])}
        for p in obj.get('added',[]):
            name=P.clean(p['name']);title=P.clean(p['title'])
            P.check_url(p['url'])
            pid=p.get('id')
            if pid not in old:pid='manual-'+secrets.token_hex(7)
            added.append(dict(name=name,title=title,role='custom',url=p['url'],id=pid,
                              zh=P.clean(p['zh']) if p.get('zh') else '',checked=P.eastern()))
        hidden=list(set(obj.get('hidden',[])))
        ids={p['id'] for p in b['people']['rows'].get(code,[])}
        P.require(set(hidden)<=ids,'县级名录已更新，请刷新')
        check_officials(added)
        if added:e['added']=added
        if hidden:e['hidden']=hidden
        if e:edits[code]=e
        else:edits.pop(code,None)
    P.publish(db,data,'县级档案修订 · '+code)
