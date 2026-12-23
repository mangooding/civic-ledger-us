"""Local-only server. No arbitrary filesystem paths or remote execution endpoints."""
import argparse,hashlib,http.cookies,json,mimetypes,re,secrets,threading,time,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
import portal as P,collector
from feeds.records import retain
import localities, municipal

class Problem(Exception):
    def __init__(self,status,text):
        self.status=status
        super().__init__(text)

attempts={}
lock=threading.Lock()
def throttle(key,limit):
    with lock:
        now=time.monotonic()
        attempts[key]=[ts for ts in attempts.get(key,[]) if ts>now-60]
        if len(attempts[key])>=limit:raise Problem(429,'请求次数过多，请稍后再试')
        attempts[key].append(now)

def listing(db,sql,*params):
    result=[]
    for r in db.execute(sql,params):
        row=dict(r)
        for k in ['report','detail','summary']:
            if k in row:row[k]=json.loads(row[k])
        result.append(row)
    return result

def overview(db):
    data=P.current(db)
    return dict(version=P.version(db),date=data['meta']['date'],checked=data['meta']['checked'],
      counts={**{k:len(data[k]) for k in ['congress','federal','governors','committees','votes']},**localities.metrics(data.get('counties',{})),**municipal.stats(data)},
      schedule=P.flag(db,'schedule'),scheduler=P.flag(db,'scheduler','尚未登记 Windows 任务'),
      runs=listing(db,'SELECT * FROM runs ORDER BY id DESC LIMIT 20'),
      logs=listing(db,'SELECT * FROM logs ORDER BY id DESC LIMIT 100'),
      versions=listing(db,'SELECT id,at,label FROM versions ORDER BY id DESC'),
      candidates=listing(db,"SELECT id,base,at,label,summary FROM candidates WHERE status='pending' ORDER BY id DESC"),
      reviews=listing(db,"SELECT * FROM reviews WHERE status='pending' ORDER BY at DESC"),
      feedback=listing(db,'SELECT * FROM feedback ORDER BY done,id DESC LIMIT 200'),news=data['news'])

def decide(db,path,obj):
    P.checkbase(db,obj)
    approve=obj['approve']
    P.require(type(approve) is bool,'请选择审核结果')
    table='candidates' if path=='candidate' else 'reviews'
    r=db.execute(f"SELECT * FROM {table} WHERE id=? AND status='pending'",(obj['id'],)).fetchone()
    P.require(r,'该记录已处理')
    db.execute(f'UPDATE {table} SET status=? WHERE id=?',('approved' if approve else 'rejected',r['id']))
    if path=='candidate':
        P.require(P.version(db)==r['base'],'基础版本变动，请重新采集')
        if approve:P.publish(db,P.unpack(r['data']),'通过 '+r['label'])
        db.execute('UPDATE candidates SET data=NULL WHERE id=?',(r['id'],))
    elif approve:
        detail=json.loads(r['detail']);section=detail['feed']
        data=P.current(db);person=detail['person'];pid=detail['oldId']
        old=P.people(data).get(pid)
        P.require(old and any(x['id']==pid for x in data[section]),'原人员已不在此岗位，请重新核对')
        P.require(person['office']==old['office'] and person.get('state')==old.get('state'),'岗位发生变化')
        values=obj['values']
        for k in ['zh','name','party','url','since','bio']:person[k]=values[k]
        P.require(len(person['bio'])==4 and all(person['bio']),'请完整填写四语履历')
        if person['id']!=pid:
            P.require(person['since']>old['since'],'新任期必须晚于原任期')
            if not re.fullmatch('[a-zA-Z0-9_-]{1,90}',person['id']):
                person['id']='post-'+secrets.token_hex(9)
        date=P.eastern()
        retain(data,[p if p['id']!=pid else person for p in data[section]],section,date)
        data['meta']['date']=date
        if not any(x['detail']['feed']==section for x in listing(db,"SELECT detail FROM reviews WHERE status='pending'")):
            data['meta']['review']=[k for k in data['meta'].get('review',[]) if k!=section]
        P.publish(db,data,'采集审核 '+person['name'])
    P.audit(db,'通过审核' if approve else '驳回',path+' '+str(r['id'])[:24])

class Server(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=32

class Handler(BaseHTTPRequestHandler):
    server_version='CivicLedgerUS'
    sys_version=''
    def setup(self):
        super().setup()
        self.connection.settimeout(25)
    def log_message(self,*args):pass
    def send(self,payload,code=200,mime='application/json',**headers):
        if not isinstance(payload,bytes):payload=P.dump(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        script="'self'" if self.path.startswith(('/admin','/api/')) else "'self' 'unsafe-inline'"
        self.send_header('Content-Security-Policy',f"default-src 'self'; script-src {script}; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        for k,v in headers.items():self.send_header(k.replace('_','-'),v)
        self.end_headers()
        if self.command!='HEAD':self.wfile.write(payload)

    def handle_api(self,db,path,read,obj,headers):
        jar=http.cookies.SimpleCookie()
        try:jar.load(self.headers.get('Cookie',''))
        except http.cookies.CookieError:pass
        name='civic_ledger_us'
        key=hashlib.sha256((jar[name].value if name in jar else '').encode()).hexdigest()
        session=db.execute('SELECT csrf FROM sessions WHERE id=? AND expires>?',(key,time.time())).fetchone()
        attrs='; HttpOnly; SameSite=Strict; Path=/api/admin/; Max-Age='
        if path=='session' and read:return {'authenticated':bool(session),'csrf':session[0] if session else ''}
        if path=='login' and not read:
            throttle('login',10)
            if not P.verify(db,obj.get('password','')) or obj.get('username')!='admin':raise Problem(401,'用户名或密码错误')
            token=secrets.token_urlsafe(36);csrf=secrets.token_urlsafe(30)
            db.execute('DELETE FROM sessions WHERE expires<=? OR id=?',(time.time(),key))
            db.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),csrf,time.time()+28800))
            headers['Set_Cookie']=name+'='+token+attrs+'28800'
            P.audit(db,'登录')
            return {'authenticated':True,'csrf':csrf}
        if not session:raise Problem(401,'请先登录')
        if read:
            if path=='overview':return overview(db)
            if path=='towns':return dict(items=municipal.index(P.current(db)),version=P.version(db))
            if path.startswith('town/'):return dict(**municipal.profile(P.current(db),path.split('/')[-1]),version=P.version(db))
            if path=='counties':
                data=P.current(db)
                return dict(items=localities.index(data),version=P.version(db))
            if path.startswith('county/'):
                code=path.split('/')[-1];b=P.current(db)['counties']
                P.require(code in b['geo']['rows'],'未知县级编号')
                return dict(source=b['people']['rows'].get(code,[]),edited=b.get('edits',{}).get(code,{}),version=P.version(db))
            if path=='people':
                labels=dict(re.findall(r'^([a-z_]+) ([^|\n]+)\|',P.build.read('src/i18n.js'),re.M))
                data=P.current(db);items=[]
                for pid,p in P.people(data).items():
                    brief={k:v for k,v in p.items() if k!='terms'}
                    brief.update(label=labels.get(p['office'],p['office']),pinned=pid in data.get('overrides',{}))
                    items.append(brief)
                return dict(items=items,version=P.version(db))
            if path=='export':
                headers['Content_Disposition']='attachment; filename="civic-ledger-us-'+str(P.version(db))+'.json"'
                return P.current(db)
            raise Problem(404,'无此接口')
        if not secrets.compare_digest(self.headers.get('X-CSRF-Token','').encode(),session[0].encode()):
            raise Problem(403,'操作凭证已过期')
        if path in ('logout','password'):
            if path=='password':
                throttle('password',6)
                P.require(P.verify(db,obj.get('current','')),'原密码错误')
                P.password(db,obj['password'])
                self.erase_token=True
                P.audit(db,'修改密码','注销所有会话')
            else:
                db.execute('DELETE FROM sessions WHERE id=?',(key,))
                P.audit(db,'退出')
            headers['Set_Cookie']=name+'='+attrs+'0'
        elif path=='schedule':
            P.require(re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',obj['time']) and type(obj['enabled']) is bool and type(obj['auto']) is bool,'时间或开关值无效')
            cfg={k:obj[k] for k in P.DEFAULTS}
            P.setflag(db,'schedule',cfg);P.audit(db,'更新采集设置',P.dump(cfg))
        elif path=='collect':
            mode=obj.get('mode','manual')
            P.require(mode in ('manual','preview'),'无效采集模式')
            job=collector.reserve(db,mode)
            if not job:raise Problem(409,'已有任务在采集')
            self.job=(job,mode)
            return {'ok':True,'id':job[0]}
        elif path=='edit':P.edit(db,obj)
        elif path=='town':municipal.edit(db,obj)
        elif path=='county':localities.edit(db,obj)
        elif path=='news':P.change_news(db,obj)
        elif path in ('review','candidate'):decide(db,path,obj)
        elif path=='rollback':
            P.checkbase(db,obj)
            P.require(isinstance(obj['id'],int) and obj['id']>0,'无效版本号')
            P.publish(db,P.current(db,obj['id']),'恢复版本 #'+str(obj['id']))
        elif path=='feedback':
            db.execute('UPDATE feedback SET done=? WHERE id=?',(int(bool(obj['done'])),obj['id']))
            P.audit(db,'处理反馈',obj['id'])
        else:raise Problem(404,'无此接口')
        return {'ok':True}

    def dispatch(self):
        host=self.headers.get('Host','').lower()
        if host not in {f'{h}:{self.server.server_port}' for h in ['127.0.0.1','localhost']}:raise Problem(403,'仅限本机')
        path=urlsplit(self.path).path
        read=self.command in ('HEAD','GET')
        obj={}
        if not read:
            if self.headers.get('Origin','http://'+host)!='http://'+host or self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):raise Problem(403,'请求来源不匹配')
            if self.headers.get_content_type()!='application/json' or self.headers.get('Transfer-Encoding'):raise Problem(415,'仅接收 JSON')
            size=int(self.headers.get('Content-Length','0'))
            if not 1<=size<=100000:raise Problem(413,'请求长度异常')
            obj=json.loads(self.rfile.read(size))
            if not isinstance(obj,dict):raise Problem(400,'JSON 需为对象')
            P.dump(obj).encode()
        if path.startswith('/api/admin/'):
            headers={}
            with P.database(not read) as db:
                payload=self.handle_api(db,path[11:],read,obj,headers)
            if getattr(self,'erase_token',False):(P.STATE/'首次登录.txt').unlink(missing_ok=True)
            if getattr(self,'job',None):
                threading.Thread(target=collector.collect,args=self.job,daemon=False).start()
            return self.send(payload,**headers)
        if path=='/api/feedback' and not read:
            throttle('feedback',6)
            with P.database(True) as db:db.execute('INSERT INTO feedback(at,note) VALUES(?,?)',(P.now(),P.clean(obj['note'],2000)))
            return self.send({'ok':True})
        if not read:raise Problem(405,'不支持的请求')
        if path=='/health':return self.send({'service':'civic-ledger-us','port':self.server.server_port})
        if path=='/admin':return self.send(b'',302,Location='/admin/')
        if path=='/':path='/index.html'
        if path=='/admin/':path='/admin/index.html'
        if path in ('/index.html','/admin/index.html','/admin/admin.js','/admin/admin.css','/assets/mark.svg','/admin/mark.svg'):
            if path=='/admin/mark.svg':path='/assets/mark.svg'
            return self.send((P.ROOT/path[1:]).read_bytes(),mime={'.html':'text/html','.css':'text/css','.js':'text/javascript','.svg':'image/svg+xml'}[P.Path(path).suffix])
        raise Problem(404,'页面不存在')
    def handle_request(self):
        try:self.dispatch()
        except (ConnectionError,TimeoutError):pass
        except Problem as e:self.send({'error':str(e)},e.status)
        except (ValueError,KeyError,TypeError,IndexError,OverflowError,RecursionError) as e:self.send({'error':str(e)[:180]},400)
        except Exception as e:
            self.send({'error':'本地操作未完成 · '+type(e).__name__},500)
    do_GET=do_HEAD=do_POST=handle_request

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--port',type=int,default=8793)
    args.add_argument('--open',choices=['home','admin'])
    a=args.parse_args()
    P.initialize()
    if not (P.ROOT/'index.html').is_file() or not (P.ROOT/'data/current.json').is_file():
        with P.database(True) as db:
            P.publish_files(P.current(db))
    with Server(('127.0.0.1',a.port),Handler) as app:
        if a.open:webbrowser.open(f'http://127.0.0.1:{a.port}/'+('admin/' if a.open=='admin' else ''))
        app.serve_forever()
