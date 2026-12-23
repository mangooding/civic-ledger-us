"""Local publication store. SQLite serializes collectors, admin edits and rollbacks."""
import contextlib,datetime as dt,hashlib,json,os,re,secrets,sqlite3,tempfile,time,zlib
from pathlib import Path
from urllib.parse import urlsplit
from tools import build
from feeds.records import BODIES

ROOT=Path(__file__).resolve().parent
STATE=ROOT/'var'
CST=dt.timezone(dt.timedelta(hours=8))
DEFAULTS={'enabled':True,'time':'09:00','auto':True}
def now():return dt.datetime.now(CST).isoformat(timespec='seconds')
def eastern():
    utc=dt.datetime.now(dt.timezone.utc)
    # Current US federal DST rule, for Windows installations without an IANA tz database.
    def sunday(month,minimum,hour):
        x=dt.datetime(utc.year,month,minimum,hour,tzinfo=dt.timezone.utc)
        return x+dt.timedelta(days=(6-x.weekday())%7)
    offset=4 if sunday(3,8,7)<=utc<sunday(11,1,6) else 5
    return (utc-dt.timedelta(hours=offset)).date().isoformat()
def dump(obj):return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def pack(obj):return zlib.compress(dump(obj).encode())
def unpack(data):return json.loads(zlib.decompress(data))
@contextlib.contextmanager
def database(write=False):
    db=sqlite3.connect(STATE/'plaza.sqlite3',timeout=20,isolation_level=None)
    db.row_factory=sqlite3.Row
    try:
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:db.close()
def audit(db,op,info=''):
    db.execute('INSERT INTO logs(at,op,info) VALUES (?,?,?)',(now(),op,str(info)[:1500]))
def derive(pw,salt):
    return hashlib.scrypt(pw.encode(),salt=salt,n=32768,r=8,p=1,maxmem=64*1024*1024)
def password(db,pw):
    if not isinstance(pw,str) or not 12<=len(pw)<=128:raise ValueError('密码长度为 12 至 128 位')
    salt=secrets.token_bytes(24)
    db.execute('INSERT OR REPLACE INTO account VALUES(1,?,?)',(salt,derive(pw,salt)))
    db.execute('DELETE FROM sessions')
def verify(db,pw):
    r=db.execute('SELECT salt,pw FROM account').fetchone()
    return secrets.compare_digest(derive(str(pw)[:129],r['salt']),r['pw'])
def setflag(db,k,v):
    db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(k,dump(v)))
def flag(db,k,default=None):
    r=db.execute('SELECT value FROM settings WHERE key=?',(k,)).fetchone()
    return json.loads(r[0]) if r else default
def initialize():
    STATE.mkdir(parents=True,exist_ok=True)
    with database(True) as db:
        for schema in [
          'settings(key TEXT PRIMARY KEY,value TEXT)','account(id INTEGER PRIMARY KEY,salt BLOB,pw BLOB)',
          'sessions(id TEXT PRIMARY KEY,csrf TEXT,expires INTEGER)',
          'logs(id INTEGER PRIMARY KEY,at TEXT,op TEXT,info TEXT)',
          'runs(id INTEGER PRIMARY KEY,at TEXT,ended TEXT,mode TEXT,status TEXT,report TEXT)',
          'versions(id INTEGER PRIMARY KEY,at TEXT,label TEXT,data BLOB)',
          'roster_parts(key TEXT PRIMARY KEY,data BLOB NOT NULL)',
          'roster_links(vid INTEGER,key TEXT,PRIMARY KEY(vid,key))',
          'reviews(id TEXT PRIMARY KEY,at TEXT,status TEXT,detail TEXT)',
          'candidates(id INTEGER PRIMARY KEY,at TEXT,base INTEGER,status TEXT,label TEXT,summary TEXT,data BLOB)',
          'feedback(id INTEGER PRIMARY KEY,at TEXT,note TEXT,done INTEGER DEFAULT 0)']:
            db.execute('CREATE TABLE IF NOT EXISTS '+schema)
        if not db.execute('SELECT 1 FROM account').fetchone():
            secret=secrets.token_urlsafe(20)
            password(db,secret)
            (STATE/'首次登录.txt').write_text('公职图谱 · 本机后台\nadmin\n'+secret+'\n修改密码后此文件自动移除。','utf8')
        if not db.execute('SELECT 1 FROM versions').fetchone():
            saved=ROOT/'data/current.json'
            data=json.loads(saved.read_text('utf8')) if saved.is_file() else build.seed()
            validate(data)
            db.execute('INSERT INTO versions(at,label,data) VALUES(?,?,?)',(now(),'建站资料',pack(data)))
            setflag(db,'schedule',DEFAULTS)
            audit(db,'建库',data['meta']['date'])
def version(db):return db.execute('SELECT MAX(id) FROM versions').fetchone()[0]
def write_version(db,data,label):
    """Store unchanged state-level roster blocks only once across daily versions."""
    payload=dict(data)
    parts=set()
    for layer in ('municipal','counties'):
        if layer not in data:continue
        payload[layer]=dict(data[layer])
        for name,source in data[layer].items():
            if name=='edits' or not isinstance(source,dict) or not isinstance(source.get('rows'),dict):continue
            info={k:v for k,v in source.items() if k!='rows'}
            groups={}
            for code,item in source['rows'].items():
                state=code[1:3] if layer=='municipal' else code[:2]
                groups.setdefault(state,{})[code]=item
            info['_blocks']=[]
            for block in groups.values():
                raw=dump(block).encode()
                # Replace exact per-row check dates with a marker invalid for source dates.
                if 'checked' in info:
                    raw=raw.replace(('"checked":"'+info['checked']+'"').encode(),b'"checked":"@day"')
                key=hashlib.sha256(raw).hexdigest()
                if not db.execute('SELECT 1 FROM roster_parts WHERE key=?',(key,)).fetchone():
                    db.execute('INSERT INTO roster_parts VALUES(?,?)',(key,zlib.compress(raw)))
                parts.add(key)
                info['_blocks'].append(key)
            payload[layer][name]=info
    vid=db.execute('INSERT INTO versions(at,label,data) VALUES(?,?,?)',(now(),label,pack(payload))).lastrowid
    db.executemany('INSERT INTO roster_links VALUES(?,?)',[(vid,key) for key in parts])
    db.execute('DELETE FROM versions WHERE id>1 AND id<=?',(vid-60,))
    db.execute('DELETE FROM roster_links WHERE vid NOT IN (SELECT id FROM versions)')
    db.execute('DELETE FROM roster_parts WHERE key NOT IN (SELECT key FROM roster_links)')
def current(db,vid=None):
    r=db.execute('SELECT data FROM versions WHERE id=?',(vid or version(db),)).fetchone()
    if not r:raise ValueError('未找到该版本')
    data=unpack(r[0])
    for layer in ('municipal','counties'):
        for source in data.get(layer,{}).values():
            if not isinstance(source,dict) or '_blocks' not in source:continue
            rows={}
            for key in source.pop('_blocks'):
                block=db.execute('SELECT data FROM roster_parts WHERE key=?',(key,)).fetchone()
                if not block:raise ValueError('版本缺少名录分块')
                raw=zlib.decompress(block[0])
                if 'checked' in source:
                    raw=raw.replace(b'"checked":"@day"',('"checked":"'+source['checked']+'"').encode())
                rows.update(json.loads(raw))
            source['rows']=rows
    return data
def people(data):
    return {p['id']:p for k in BODIES for p in data[k]}
def require(condition,msg):
    if not condition:raise ValueError(msg)
def check_date(s):
    require(isinstance(s,str) and len(s)==10 and dt.date.fromisoformat(s).isoformat()==s,'日期格式应为 YYYY-MM-DD')
def check_url(url):
    u=urlsplit(url)
    require(u.scheme in ('http','https') and u.hostname and not u.username and not re.search(r'[\s<>"\\]',url),'无效资料链接')
def clean(value,n=240):
    require(isinstance(value,str) and 0<len(value.strip())<=n and not re.search(r'[\x00-\x08<>]',value),'字段为空、过长或含无效符号')
    return value.strip()
def validate(data):
    if data.get('counties'):
        from localities import validate as validate_counties
        validate_counties(data['counties'])
    if data.get('municipal'):
        import municipal
        municipal.validate(data)
    date=data['meta']['date']
    check_date(date)
    require(date<=eastern(),'不能发布将来的数据')
    ids=set()
    seats=set()
    lang=build.read('src/i18n.js')
    for section in BODIES+['archive']:
        for p in data[section]:
            pid=p['id']
            require(re.fullmatch(r'[a-zA-Z0-9_-]{1,90}',pid) and pid not in ids,'重复或无效的人物编号 '+pid)
            ids.add(pid)
            clean(p['name']);clean(p['zh']);check_date(p['since']);check_url(p['url'])
            require(p['since']<=date and p['party'] in ('R','D','I',''),'日期或党派错误 '+pid)
            require(re.search(r'^'+re.escape(p['office'])+' ',lang,re.M),'职务翻译缺失 '+p['office'])
            if 'bio' in p:
                require(len(p['bio'])==4 and all(clean(b,2400) for b in p['bio']),'四语简介不完整 '+pid)
            if section=='congress':
                require(p['office'] in ('sen','rep','delegate') and re.fullmatch('[A-Z]{2}',p['state']),'国会席位无效')
                code=p['seatClass'] if p['office']=='sen' else p['district']
                require(isinstance(code,int) and (code in [1,2,3] if p['office']=='sen' else 0<=code<=60),'选区或席位类别无效')
                seat=(p['state'],p['office'],code)
                require(seat not in seats,'重复国会席位 '+str(seat));seats.add(seat)
            if section=='archive':
                check_date(p['end']);require(p['since']<=p['end']<=date,'离任日期无效 '+pid)
    for k,lo,hi in [('sen',90,100),('rep',400,435),('delegate',4,6)]:
        require(lo<=sum(p['office']==k for p in data['congress'])<=hi,'议员人数超出合理范围 '+k)
    require(50<=len(data['governors'])<=56 and len({p['state'] for p in data['governors']})==len(data['governors']),'地区首长名册有缺漏或重复')
    require(26<=len(data['federal'])<=55,'行政和司法名册异常')
    congress={p['id'] for p in data['congress']}
    require(25<=len(data['committees'])<=100,'委员会数量异常')
    for k,c in data['committees'].items():
        require(re.fullmatch('[A-Z0-9]{2,12}',k) and c['members'] and set(c['members'])<=congress,'委员会成员无效 '+k)
        if c.get('url'):check_url(c['url'])
    for v in data['votes']:
        require(v.get('person','us-'+v['office']) in ids and set(v['ballots'])<=ids and v['date']<=date,'表决缺少人物或日期不符')
        require(set(v['ballots'].values())<={'Y','N','A'},'无效投票')
        if v.get('url'):check_url(v['url'])
def atomic(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
def publish_files(data):
    validate(data)
    raw=build.render(data)
    require(len(raw)>1_000_000 and raw.endswith(b'</html>'),'生成页面不完整')
    atomic(ROOT/'data/current.json',dump(data).encode())
    atomic(ROOT/'index.html',raw)
def publish(db,data,label):
    old=current(db)
    try:publish_files(data)
    except BaseException:
        atomic(ROOT/'data/current.json',dump(old).encode())
        raise
    write_version(db,data,label)
    db.execute("UPDATE candidates SET status='expired',data=NULL WHERE status='pending'")
    audit(db,'发布',label+' · '+data['meta']['date'])
def checkbase(db,obj):
    require(version(db)==obj.get('base'),'已有较新的发布，请刷新后再操作')
def edit(db,obj):
    checkbase(db,obj)
    data=current(db)
    pid=obj.get('id')
    p=people(data).get(pid)
    require(p,'找不到人物')
    edits=data.setdefault('overrides',{})
    prior=edits.get(pid,{})
    if obj.get('reset'):
        require(prior,'该人物没有人工修订')
        p.update(prior)
        del edits[pid]
    else:
        fields=obj['values']
        patch={k:clean(fields[k],500) for k in ('zh','name','since','url')}
        patch['party']=fields['party']
        if fields.get('bio') and any(fields['bio']):
            require(len(fields['bio'])==4,'请填写四语简介')
            patch['bio']=[clean(b,2400) for b in fields['bio']]
        elif p.get('bio'):raise ValueError('请填写四语简介')
        for k,v in patch.items():
            if v!=p.get(k):prior.setdefault(k,p.get(k))
            p[k]=v
        require(prior,'内容未修改')
        edits[pid]=prior
    if p.get('bio') is None:p.pop('bio',None)
    publish(db,data,('取消修订 ' if obj.get('reset') else '人工修订 ')+pid)
def change_news(db,obj):
    checkbase(db,obj)
    data=current(db);allnews=data['news']
    key=obj.get('id')
    if key:
        require(any(k['id']==key for k in allnews),'找不到人事记录')
        allnews[:]=[k for k in allnews if k['id']!=key]
    if not obj.get('remove'):
        require(obj['person'] in people(data),'请选择人物')
        require(obj['type'] in ('start','renew','vote','exit','notice'),'记录类型错误')
        titles=[clean(s,400) for s in obj['titles']]
        require(len(titles)==4,'需要四种语言')
        check_url(obj['url']);check_date(obj['date'])
        require(obj['date']<=eastern(),'不能发布未来事件')
        allnews.append(dict(id=key or secrets.token_hex(8),titles=titles,person=obj['person'],url=obj['url'],date=obj['date'],type=obj['type']))
    publish(db,data,'人事记录维护')
