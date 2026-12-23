"""Isolated publication and permissions checks. Never changes the working database."""
import copy,datetime as dt,json,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
import requests
import portal as P,collector,server

class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=P.ROOT
        (root/'output').mkdir(exist_ok=True)
        temp=tempfile.TemporaryDirectory(dir=root/'output')
        cls.addClassCleanup(temp.cleanup)
        folder=Path(temp.name)
        cls.enterClassContext(patch.object(P,'STATE',folder/'var'))
        cls.enterClassContext(patch.object(P,'ROOT',folder))
        cls.data=json.loads((root/'data/current.json').read_bytes())
        P.atomic(folder/'data/current.json',P.dump(cls.data).encode())
        P.initialize()
        cls.server=server.Server(('127.0.0.1',0),server.Handler)
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.base='http://127.0.0.1:'+str(cls.server.server_port)
        cls.api=cls.base+'/api/admin/'
        cls.s=requests.Session();cls.s.trust_env=False
        cls.addClassCleanup(cls.s.close)
        cls.pw=(P.STATE/'首次登录.txt').read_text('utf8').splitlines()[2]

    def get(self,key):
        r=self.s.get(self.api+key,timeout=40)
        self.assertEqual(r.status_code,200,r.text[:120]);return r.json()
    def post(self,key,expected=200,**kw):
        r=self.s.post(self.api+key,json=kw,timeout=90)
        self.assertEqual(r.status_code,expected,r.text[:120]);return r.json()
    def login(self):
        auth=self.post('login',username='admin',password=self.pw)
        self.s.headers['X-CSRF-Token']=auth['csrf']
    def test_1_access(self):
        for path in ['/var/plaza.sqlite3','/var/首次登录.txt','/data/current.json','/server.py']:
            self.assertEqual(self.s.get(self.base+path).status_code,404)
        self.assertEqual(self.s.get(self.api+'export').status_code,401)
        self.login()
        self.assertEqual(self.s.post(self.api+'collect',json={},headers={'Origin':'https://example.org'}).status_code,403)
        self.assertEqual(self.s.post(self.api+'collect',json={},headers={'X-CSRF-Token':''}).status_code,403)
        self.assertEqual(self.s.get(self.api+'people',headers={'Host':'example.com'}).status_code,403)
        self.assertTrue(self.get('session')['authenticated'])
        self.post('logout')
        self.assertFalse(self.get('session')['authenticated'])
    def test_2_publish(self):
        self.login();profile=self.get('people')['items'][0];pid=profile['id']
        n=self.get('overview')['version']
        edited={**profile,'zh':'测试姓名','bio':['汉语','English','Español','Français']}
        self.post('edit',400,id=pid,base=n,values={**edited,'bio':['只填中文']})
        self.post('edit',400,id=pid,base=n,values={**edited,'url':'invalid'})
        self.post('edit',id=pid,base=n,values=edited)
        self.post('edit',400,id=pid,base=n,values=edited)
        self.assertIn('测试姓名',self.s.get(self.base+'/').content.decode())
        self.assertEqual(self.get('export')['federal'][0]['bio'],edited['bio'])
        self.post('edit',id=pid,base=n+1,reset=True)
        self.assertEqual(self.get('people')['items'][0]['zh'],profile['zh'])
        evt=dict(person=pid,date=P.eastern(),type='notice',url=profile['url'],titles=edited['bio'])
        self.post('news',base=n+2,**evt)
        item=self.get('overview')['news'][0]
        self.post('news',base=n+3,**{**item,'type':'start'})
        self.post('news',base=n+4,id=item['id'],remove=True)
        self.assertFalse(self.get('overview')['news'])
        self.post('rollback',id=n+3,base=n+5)
        self.assertEqual(self.get('overview')['news'],[item])
        self.post('rollback',id=n,base=n+6)
        self.assertEqual(self.s.post(self.base+'/api/feedback',json={'note':'test'}).status_code,200)
        self.post('feedback',id=1,done=True)
        self.assertEqual(self.get('overview')['feedback'][0]['done'],1)
    def test_3_preview(self):
        self.login()
        def fake(k,d,day):
            if k=='governors':raise ValueError('offline')
            result=dict(data={k:d[k]},term=119,asof=day,warnings=[],sources=[])
            if k=='congress':result['data']['committees']=d['committees']
            if k=='federal':
                person=d[k][1].copy()
                person.update(id='test-new',name='Review only',zh='新任测试',since=day)
                result['review']=[dict(oldId=d[k][1]['id'],person=person,reason='review')]
            return result
        old=self.get('overview')['version']
        with patch.object(collector,'read_source',fake), patch.object(collector.localities,'refresh',lambda k,old,day,term:old[k]), patch.object(collector.municipal,'refresh',lambda k,old,day:old[k]), patch.object(collector,'fetch_votes',return_value={'asof':P.eastern(),'sources':[],'warnings':[]}):
            self.post('collect',mode='preview')
            for _ in range(220):
                o=self.get('overview')
                if o['runs'][0]['status']!='running':break
                time.sleep(.3)
        self.assertEqual(o['version'],old)
        self.assertEqual(o['runs'][0]['status'],'partial')
        self.assertEqual(len(o['candidates']),1)
        self.post('candidate',base=old,id=o['candidates'][0]['id'],approve=True)
        self.assertEqual(self.get('export')['governors'],self.data['governors'])
        rev=o['reviews'][0]
        self.post('review',base=old+1,id=rev['id'],approve=True,values=rev['detail']['person'])
        self.assertEqual(self.get('export')['federal'][1]['id'],'test-new')
        self.post('rollback',id=old,base=old+2)
    def test_35_counties(self):
        self.login()
        index=self.get('counties')
        self.assertEqual(len(index['items']),3235)
        item=self.get('county/06037')
        x=item['source'][0]
        base=index['version']
        payload=dict(id='06037',base=base,hidden=[x['id']],zh='县级修订测试',
                     added=[dict(name='Sample Test',title='Example',zh='',url=x['url'])])
        self.post('county',400,**{**payload,'url':'javascript:invalid'})
        self.post('county',**payload)
        self.post('county',400,**payload)
        y=self.get('county/06037')
        self.assertEqual(y['edited']['hidden'],[x['id']])
        self.assertEqual(y['edited']['added'][0]['name'],'Sample Test')
        self.post('county',id='06037',base=base+1,reset=True)
        self.assertFalse(self.get('county/06037')['edited'])
    def test_36_towns(self):
        self.login()
        towns=self.get('towns')
        self.assertGreater(len(towns['items']),35000)
        code='p0115136'
        item=self.get('town/'+code)
        x=next(x for x in item['source'] if x['role']=='mayor')
        base=towns['version']
        payload=dict(id=code,base=base,hidden=[x['id']],zh='市镇修订测试',
                     added=[dict(name='Test Mayor',title='Mayor',role='mayor',zh='',url=x['url'])])
        self.post('town',400,**{**payload,'hidden':[]})
        self.post('town',400,**{**payload,'added':[{**payload['added'][0],'url':'javascript:invalid'}]})
        self.post('town',**payload)
        self.post('town',400,**payload)
        self.assertEqual(self.get('town/'+code)['edited']['hidden'],[x['id']])
        self.post('town',id=code,base=base+1,reset=True)
        self.assertFalse(self.get('town/'+code)['edited'])
    def test_4_schedule(self):
        self.login()
        self.post('schedule',400,enabled=True,time='30:30',auto=True)
        self.post('schedule',enabled=True,time='00:00',auto=True)
        with P.database(True) as db:
            job=collector.reserve(db,'daily')
            self.assertIsNotNone(job)
            self.assertIsNone(collector.reserve(db,'manual'))
            db.execute("UPDATE runs SET status='published' WHERE id=?",(job[0],))
            self.assertIsNone(collector.reserve(db,'daily'))
        self.post('password',current=self.pw,password='changed-for-test-only')
        self.assertFalse(self.get('session')['authenticated'])
        self.assertFalse((P.STATE/'首次登录.txt').exists())

if __name__=='__main__':unittest.main(verbosity=2)
