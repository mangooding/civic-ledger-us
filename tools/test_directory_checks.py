"""Offline regression checks for county directories and same-day recovery."""
import unittest
from copy import deepcopy
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from feeds.directory_checks import reconcile,fingerprint
from feeds.township_portals import shortlist
from feeds.municipal_midwest import _michigan


class DirectoryTests(unittest.TestCase):
    def test_auditor_register(self):
        from feeds import nebraska_budgets as ne
        from unittest.mock import patch
        sample=next(u for u in ne.seed()['files'].values() if 'Alexis_Township_Butler_County_' in u)
        geo={'A':dict(state='NE',stem='Alexis',kind='township',counties=['31023'])}
        def panel(f):
            values=['Butler County','Townships','Alexis Township Butler County',ne.YEAR,'<a href="'+f+'">PDF</a>']
            return ''.join('<tr><td>'+v+'</td></tr>' for v in values).encode()
        self.assertEqual(ne.parse(panel(sample),'Townships',geo,1),{'A':sample})
        self.assertFalse(ne.parse(panel(sample.replace('Butler','Gage')),'Townships',geo,0))
        self.assertFalse(ne.parse(panel(sample),'Townships',dict(geo,B=geo['A']),0))
        with patch.object(ne.requests,'post') as post:
            post.return_value.content=b'<tr></tr>'
            check=ne.refresh(None,geo,'2026-12-28')
            self.assertEqual(check['checked'],ne.seed()['checked'])
            self.assertEqual(check['files'],ne.seed()['files'])
            self.assertNotEqual(check['status'],'ok')

    def test_retry_town_pages(self):
        from feeds.directory_checks import retry_town_pages
        day='2026-12-27'
        old=dict(sources=['a'],checked=day,warnings=['A (ConnectionError)','B (HTTP 404)','C (HTTP 403)','D (Timeout)'])
        sites={'first':{'a':[('A',{})]},'other':{'b':[('B',{})]},'restricted':{'c':[('C',{})],'d':[('D',{})]}}
        self.assertEqual(retry_town_pages(old,old,day,None,sites),({'a'},old['warnings'][1:]))
        sites['first']['duplicate']=[('A',{})]
        self.assertFalse(retry_town_pages(old,old,day,None,sites)[0])

    def test_retry_transient_host_only(self):
        from feeds.directory_checks import retry_hosts
        day='2026-12-27'
        part=dict(checked=day,sources=['x'],edition='a',warnings=[
            'slow.test c1 (ReadTimeout)','blocked.test (HTTP 403)',
            'busy.test (HTTP 429)','changed.test (office review)',
            'error.test (HTTP 500)','mixed.test c2 (ConnectTimeout)','mixed.test c3 (HTTP 401)'])
        self.assertEqual(retry_hosts(part,part,day,'a'),{'slow.test','error.test'})
        self.assertEqual(retry_hosts(dict(part,transientRetry=day),part,day,'a'),set())
        self.assertIsNone(retry_hosts(part,part,'2026-12-28','a'))

    def test_filing_scope(self):
        from feeds.municipal_showme import extract
        d=dict(p291=dict(state='MO',kind='city',stem='Sample',counties=['29001']))
        county={'29001':{'name':'Adair County'}}
        def check(name='Alex Example, Mayor',region='adair',filed='2026-04-01'):
            return extract([(region,'09-001-0001','City of Sample',name,filed,'2025-12-31')],
                            d,county,set(d),'2026-12-27')
        self.assertEqual(check()['p291'][0]['evidence'],'directory')
        self.assertFalse(check('Board of Trustees, Mayor'))
        self.assertFalse(check('Alex Example, Contact'))
        self.assertFalse(check(region='other'))
        self.assertFalse(check(filed='2027-01-01'))

    def test_indiana_election_boundary(self):
        from feeds.municipal_hoosier import outcome
        def result(*people):
            return outcome(dict(NumofSeats=2,Candidates=dict(Candidate=[
                dict(NAME_ON_BALLOT=name,TOTAL=n,isWinner=flag) for name,n,flag in people])))
        win=('Alex Jones',102,'T')
        self.assertEqual(result(win,('Casey Lake',80,'T'),('Harper Bell',80,'F')),[win[:2]])
        self.assertEqual(result(win,('River Park',40,None)),[])
        self.assertEqual(result(('Write In',10,'T'),('Alex Jones',0,'T')),[])
        self.assertEqual(result(win,('Casey Lake',80,'T'),('Harper Bell',70,'T')),[])

    def test_spencer_requires_all_six_supplemental_subdivisions(self):
        from feeds.municipal_midwest import _spencer, SPENCER_TOWNS, Directory
        source='Trustees '+ ' / '.join(name+' - '+unit for unit,name in SPENCER_TOWNS.items())
        directory=Directory('2026-12-27')
        with self.assertRaises(ValueError):
            _spencer(directory,source.replace(' - Huff',' - Grass'))
        self.assertFalse(directory.rows)
        _spencer(directory,source)
        self.assertEqual(len(directory.rows),6)
        self.assertTrue(all(c.startswith('s18147') for c in directory.rows))
        self.assertEqual(directory.rows['s1814710576'][0]['name'],'Angie Schmidt')

    def test_iowa_tally_does_not_fill_vacancies_or_break_ties(self):
        from feeds.municipal_riverbend import safe_winners
        def row(title,write):
            return ''.join('<td>'+cell+'</td>' for cell in
                [title, 'Chris Smith 16 · 50%', 'Robin Avery 12 · 37.5%', write, '4'])
        self.assertIsNone(safe_winners(row('Oak Township Trustee vacancy','4')))
        self.assertFalse(safe_winners(row('Oak Township Trustee','16'))[1])
        self.assertEqual(safe_winners(row('Oak Township Trustee','4'))[1][0][0],'Chris Smith')

    def test_changed_directory_does_not_renew_a_seat(self):
        from feeds import municipal_civicroll
        from unittest.mock import patch
        import json
        url='https://example.gov/council'
        raw=b'<html><body>'+b'Town Board '*12+b'Official: Chris Smith</body></html>'
        p=dict(role='board',title='Board Member',name='Chris Smith',url=url,
               checked='2026-12-20',reviewBy='2026-12-24')
        edition=dict(until='2026-12-31',digest=municipal_civicroll.signature(raw),
                     roster=fingerprint([('unit',p)]))
        seed=dict(checked=p['checked'],rows={'unit':[p]},sources=[url],editions={url:edition})
        with patch.object(Path,'read_bytes',return_value=json.dumps(seed).encode()):
            def run(day,source):
                return municipal_civicroll.refresh(None,day,lambda _:source)
            changed=raw.replace(b'Chris',b'Andrea')
            self.assertEqual(run('2026-12-22',changed)['rows']['unit'][0]['checked'],p['checked'])
            self.assertTrue(run('2026-12-25',changed)['expired'])
            self.assertEqual(run('2026-12-25',raw)['rows']['unit'][0]['reviewBy'],edition['until'])
            self.assertTrue(run('2027-01-01',raw)['expired'])

    def setUp(self):
        self.p=dict(name='Example Clerk',role='clerk',url='https://example.gov/roster',checked='2026-12-23')
        self.data={'municipal':{'test':dict(rows={'unit':[self.p]},warnings=['Office (HTTP 403)'])}}
        self.receipt={'day':'2026-12-24','checks':{'test':[dict(
            source=self.p['url'],roster=fingerprint([('unit',self.p)]),label='Office (',dated=True)]}}

    def check(self,day='2026-12-24'):
        return reconcile(self.data,{'feeds':{'municipal_test':{}}},day,self.receipt)['municipal_test']

    def test_all_fields_and_day(self):
        for change in [dict(role='board'),dict(name='New Clerk'),dict(evidence='directory'),dict(district='2')]:
            with self.subTest(change=change):
                self.data['municipal']['test']['rows']['unit']=[dict(self.p,**change)]
                self.assertEqual(self.check()['unresolved'],1)
        self.data['municipal']['test']['rows']['unit']=[self.p,deepcopy(self.p)]
        self.assertEqual(self.check()['unresolved'],1)
        self.data['municipal']['test']['rows']['unit']=[self.p]
        self.assertEqual(self.check('2026-12-25')['unresolved'],1)
        self.assertEqual(self.p['checked'],'2026-12-23')
        report=self.check()
        self.assertEqual(report['source_warnings'],1)
        self.assertEqual(report['unresolved'],0)
        self.assertEqual(self.p['checked'],'2026-12-24')

    def test_changed_layout_not_resolved_by_snapshot(self):
        self.data['municipal']['test']['warnings']=['Office (ValueError)']
        self.assertEqual(self.check()['unresolved'],1)

    def test_alert_flow(self):
        from feeds.directory_checks import compare_failures
        old=dict(commit="previous",labels={"test":["A (HTTP 403)","A (HTTP 403)","B"],"offline":["X"]})
        now={"test":{"remaining":[dict(label="A (Timeout)",reason="timeout"),
                                  dict(label="C (deferred)",reason="deferred_host")]},
             "offline":{"retained":True}}
        self.assertEqual(compare_failures(now,old),dict(baseline="previous",from_baseline=1,
            newly_seen=1,not_repeated=2,uncompared=1,unresolved=2,deferred=1,direct_or_review=1))

    def test_register_joint_office(self):
        from feeds.municipal_register import matches,wv_table
        html=b"""<table><tr><th>City</th><th>County</th><th>Address</th><th>Clerk</th><th>Recorder</th></tr>
        <tr><td>Town</td><td>Green</td><td></td><td>Jane Doe</td><td>Vacant</td></tr></table>"""
        person={"name":"Jane Doe","role":"clerk_recorder"}
        def proof(raw):return matches(person,wv_table(raw)[("town","green")])
        self.assertFalse(proof(html))
        self.assertTrue(proof(html.replace(b"Vacant",b"Jane Doe")))

    def test_league_role_and_town(self):
        from feeds.municipal_league import board
        observed=board(b"<td>Mayor A. B. Smith, Union</td><td>Vacant</td>")
        self.assertEqual(observed,{("mayor","absmith","union")})

    def test_edition_deadlines(self):
        from feeds import municipal_hills as hills
        def offline(*a,**kw):raise TimeoutError()
        self.assertTrue(hills.refresh({},"2027-02-01",offline)["expired"])
        old=hills.refresh({},"2027-01-01",offline)
        people=[q for group in old["rows"].values() for q in group]
        self.assertGreater(len(people),40)
        self.assertTrue(all(p["endYear"]>=2027 and p["checked"]<"2027-01-01" for p in people))

    def test_assessor_columns(self):
        from feeds.municipal_localroll import confirm
        raw=b"<tr><td>Example</td><td>Hall</td><td>Pat North</td><td>Jane South</td></tr>"
        p=dict(directoryType="monroe",unitName="Example",printed="Pat North",role="assessor")
        self.assertTrue(confirm(raw,[("town",p)]))
        self.assertFalse(confirm(raw,[("town",dict(p,role="tax_collector"))]))
        self.assertFalse(confirm(raw,[("town",dict(p,unitName="Other"))]))

    def test_county_document_requires_township_context(self):
        from feeds.county_documents import locate
        body=b'<table><tr><td>Red Township</td><td>Casey Hill</td></tr>'*10
        cases={'one':['Red',['Casey Hill']],'two':['Blue',['Taylor North']]}
        self.assertEqual(locate(body,cases),['one'])
        self.assertEqual(locate(body.replace(b'Township',b'Village'),cases),[])
        self.assertEqual(locate(body.replace(b'Casey Hill',b'Unknown Person'),cases),[])

    def test_reflowed_township_sections(self):
        from feeds.edition_checks import roster_matches
        geo={'a':dict(stem='Casey'),'b':dict(stem='Green')}
        seats=[('a',dict(name='Mary Hill',role='executive')),('b',dict(name='John Dale',role='executive'))]
        raw='Casey Township Trustee Mary Hill. Green Township Trustee John Dale.'
        self.assertTrue(roster_matches(raw,seats,geo))
        self.assertFalse(roster_matches(raw.replace('Mary Hill','').replace('John Dale','Mary Hill John Dale'),seats,geo))
        self.assertFalse(roster_matches(raw.replace('Trustee','Secretary'),seats,geo))

    def test_named_council_ward(self):
        from feeds.municipal_seatcheck import in_office
        p=dict(name="Jane Hill",role="council",district="3")
        text="Example council and staff. Jane Hill, Council Member Ward 3"
        self.assertTrue(in_office(text,p,"Example"))
        self.assertFalse(in_office(text,p,"Green"))
        self.assertFalse(in_office(text.replace('3','2'),p,"Example"))
        self.assertFalse(in_office(text.replace('Jane','Former Jane'),p,"Example"))

    def test_reviewed_seat_edition(self):
        from hashlib import sha256
        from feeds.directory_checks import fingerprint
        from feeds.edition_checks import edition_matches
        p=dict(name="Beth J West",role="council",url="https://example.gov/council",district="1")
        group=[('p1',p)]
        text="Council members. Beth West, Ward 1"
        edition=dict(reviewed='2026-12-27',until='2027-01-05',
                     text=sha256(text.encode()).hexdigest(),roster=fingerprint(group))
        self.assertTrue(edition_matches(edition,text,group,'2026-12-28'))
        self.assertFalse(edition_matches(edition,text+' retired',group,'2026-12-28'))
        self.assertFalse(edition_matches(edition,text,[('p1',dict(p,district='2'))],'2026-12-28'))
        self.assertFalse(edition_matches(edition,text,group,'2027-01-06'))

    def test_local_directory_evidence(self):
        from feeds.municipal_deskroll import locate
        p=dict(role='clerk',name='Alex M. West')
        self.assertTrue(locate("Salem Town Clerk: Alex West","Salem",p))
        for label in ("Deputy Town Clerk","Town Court Clerk","Former Clerk","Town Clerk-Treasurer"):
            self.assertFalse(locate("Salem "+label+": Alex West","Salem",p))
        self.assertFalse(locate("Salem Clerk Alex West","Milton",p))
        self.assertFalse(locate("Salem Clerk Alex West","Salem",dict(p,district='1')))

    def test_alert_accounting(self):
        from feeds.directory_checks import failure_breakdown
        result=failure_breakdown({'municipal_a':dict(remaining=[
            dict(reason='http_403'),dict(reason='deferred_host',index_match=dict(records=6))]),
            'municipal_b':dict(retained=True)})
        self.assertEqual((result['groups'],result['affected'],result['deferred'],result['indexed_offices']),(1,2,1,6))
        self.assertEqual(result['retained'],['municipal_b'])

    def test_scope(self):
        page=b'''<a href="https://elsewhere.example/">Township Directory</a>
        <a href="/tourism/">Cities and Townships</a>
        <a href="/file">Township budgets</a>
        <a href="javascript:alert(1)">Township officers</a>
        <a href="/public">Township officers</a>'''
        self.assertEqual(shortlist('example.gov',page),['https://example.gov/public'])

    def test_daily_portal_sweep(self):
        import json
        from feeds import township_portals as portals
        from feeds.municipal_mayor import ROOT
        geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())
        seen=[]
        def directory(u):
            seen.append(u)
            return b'<html>No links</html>'
        day=portals.election_guides.edition()['checked']
        index=portals.refresh(geo,day,directory)
        expected=set(portals.catalog()['scan'])
        self.assertEqual({f for f,v in index['last'].items() if v==day},expected)
        self.assertEqual(len(seen),len(expected))
        portals.refresh(dict(geo,townshipIndex=index),day,directory)
        self.assertEqual(len(seen),len(expected))
        missed=sorted(expected)[0]
        index['last'].pop(missed)
        seen.clear()
        portals.refresh(dict(geo,townshipIndex=index),day,directory)
        self.assertEqual(seen,[portals.catalog()['scan'][missed]])

    def test_chenango_board_scope(self):
        from feeds.municipal_adirondack import indexed_boards
        from feeds.directory_checks import failure_reason
        groups=indexed_boards('2026-12-25')
        self.assertEqual((len(groups),sum(map(len,groups.values()))),(16,62))
        self.assertFalse(indexed_boards('2027-01-01'))
        self.assertEqual(failure_reason('Township (HTTP 403)'),'http_403')
        self.assertEqual(failure_reason('Township (ValueError)'),'content_review')

    def test_riley_continuation_and_wrong_term(self):
        from types import SimpleNamespace
        from feeds.municipal_sunflower import _riley
        geo=SimpleNamespace(geo={'k':{'stem':'Oak'}})
        rows={'k':[dict(name='Ada Example',title='Township Clerk',endYear=2027)]}
        page='Oak Clerk Ada Example December 2026 January 2027'
        self.assertEqual(_riley(geo,['Heading',page],rows),rows)
        for bad in (page.replace('2027','2029'),page.replace('Clerk','Trustee'),page+page,
                    page.replace('January','Elm Treasurer January')):
            with self.assertRaises(ValueError):_riley(geo,[bad],rows)

    def test_registers_do_not_cross_town_boundaries(self):
        from feeds.municipal_registers import check_sac, davison
        geo={'s1':{'stem':'Bay'}}
        seats={'s1':[dict(name='Anne Example',title='Township Clerk',endYear=2028)]}
        good=b'<h2>Bay</h2>Anne Example Clerk Term Ends: 2028'
        check_sac(good,seats,geo)
        for bad in (good.replace(b'2028',b'2026'),good.replace(b'Bay',b'Bay</h2><h2>Lake')):
            with self.assertRaises(ValueError):check_sac(bad,seats,geo)
        jobs=['Clerk','Supervisor','Supervisor','Chairman','Treasurer']
        body='Township Board Members<tr><td>Bay Township</td></tr>'+''.join(
            '<tr><td>John '+n+', '+r+'</td><td>Not exported</td></tr>' for n,r in zip('ABCDE',jobs))
        records=davison(body.encode(),{'bay':'s1'},'2026-12-25')
        self.assertEqual(len(records['s1']),5)
        self.assertNotIn('Not exported',str(records))
        with self.assertRaises(ValueError):davison(body.replace('Clerk','Supervisor').encode(),{'bay':'s1'},'2026-12-25')

    def test_official_alternate_needs_county_and_visible_page(self):
        from feeds.township_portals import check_secondary
        initial={'unreadable':['17029']}
        html=b'Coles County Clerk '+b'Government resources '*10
        for text in (b'404 Not Found '+html,html.replace(b'Coles',b'Douglas')):
            result=check_secondary(initial,'2026-12-25',lambda url:text)
            self.assertEqual(result['secondary']['17029']['status'],'content')
        result=check_secondary(initial,'2026-12-25',lambda url:html)
        self.assertEqual(result['secondary']['17029']['status'],'found')
        self.assertEqual(result['unreadable'],['17029'])
        self.assertEqual(check_secondary(result,'2026-12-25',lambda url:b'bad'),result)
        self.assertFalse(check_secondary(dict(result,unreadable=[]),'2026-12-26')['secondary'])

    def test_township_portals(self):
        from feeds.township_portals import catalog
        data=catalog()
        self.assertEqual(sum(f.startswith('39')for f in data['offices']),88)
        self.assertIn('/adams/',data['offices']['39001'])
        self.assertIn('Benson',data['indexed']['38005'])
        self.assertIn('Auditors.aspx',data['indexed']['46003'])
        self.assertIn('/elections/',data['local']['18041'])

    def test_town_board_column_order(self):
        from feeds.municipal_lakeside import _check_offices
        doc=b'Trustee Board Member Board Member Clerk Baker - 2 T T B B A A C C'
        g=[dict(name=n,title=t,role=r) for n,t,r in [
            ('A A','Township Board Member','board'), ('T T','Township Trustee','board'),
            ('C C','Township Clerk','clerk'), ('B B','Township Board Member','board')]]
        _check_offices('Linn',doc,{'k':g},{'k':'Baker'})
        with self.assertRaises(ValueError):
            _check_offices('Linn',doc.replace(b'C C',b'Vacant'),{'k':g},{'k':'Baker'})

    def test_credential_is_not_an_office(self):
        from feeds.municipal_midwest import _mi_name
        card='Example Township Clerk</h2></div><div class="card-body">Jane Sample, MiPMC, Clerk<br/>'
        self.assertEqual(_mi_name(card,dict(stem='Example'))[1],'clerk')
        self.assertIsNone(_mi_name(card.replace('MiPMC','Former'),dict(stem='Example')))

    def test_deferred_pages_are_not_http_failures(self):
        data={'municipal':{'bluffs':{'warnings':['one (HTTP 403)','two (HTTP 403)'],
              'rows':{'one':[{'url':'https://example.gov/1'}],'two':[{'url':'https://example.gov/2'}]}}}}
        a=reconcile(data,{'feeds':{'municipal_bluffs':{}}},'2026-12-26',{'day':'2026-12-25'})
        self.assertEqual(a['municipal_bluffs']['remaining_by_reason'],{'http_403':1,'deferred_host':1})
        self.assertEqual(a['municipal_bluffs']['unresolved'],2)

    def test_office_end_and_department_scope(self):
        from feeds.municipal_deskroll import locate
        p=dict(role='board',name='Mary Taylor')
        self.assertFalse(locate('Oak Township Road Supervisor Mary Taylor', 'Oak', p))
        self.assertTrue(locate('Oak Township Supervisor Mary Taylor', 'Oak', p))
        p['role']='council'
        phrase='City of Oak Council Member Mary Taylor term expires: December 31, 2024'
        self.assertFalse(locate(phrase,'Oak',p,'2026-12-27'))

    def test_partial_transcription_adds_only_original_page(self):
        from feeds.municipal_direct import same_day_expansions
        day="2026-12-27"
        previous=dict(rows={'unit':[dict(self.p,checked=day,title='Clerk')]})
        prior=previous['rows']['unit']
        full=prior+[dict(prior[0],name='Ada Example',role='mayor',title='Mayor')]
        manifest=dict(rows={'unit':full},verifiedExpansions={'unit':dict(source=self.p['url'],checked=day)})
        self.assertEqual(same_day_expansions(previous,manifest,day),manifest['rows'])
        self.assertFalse(same_day_expansions(previous,manifest,'2026-12-28'))
        full[1]['url']='https://another.example.gov'
        self.assertFalse(same_day_expansions(previous,manifest,day))

    def test_independent_county_file_never_rolls_forward(self):
        from feeds import county_documents as docs
        f='46029'
        proof=docs.catalogue()[f]['independent']
        day=proof['day']
        entry=dict(url=proof['url'],day=day,status='ValueError',towns=[])
        checks=dict(attempted=day,documentChecks={f:entry})
        self.assertEqual(len(docs.public(checks)[f]['towns']),17)
        self.assertEqual(entry['status'],'ValueError')
        entry['day']=checks['attempted']='2026-12-28'
        self.assertFalse(docs.public(checks))

    def test_budget_links_are_scoped_to_kansas(self):
        import json
        from feeds.municipal_mayor import ROOT
        geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
        files=json.loads((ROOT/'data/kansas_budgets.json').read_bytes())
        self.assertEqual(len(files),len(set(files.values())))
        for code,url in files.items():
            self.assertEqual((geo[code]['state'],geo[code]['kind']),('KS','township'))
            self.assertRegex(url,r'^https://admin[.]ks[.]gov/browse/files/[0-9a-f-]+/download$')

    def test_canvass_only_no_term(self):
        from feeds.municipal_carolina import refresh, ROOT
        from municipal import check_person
        import json
        seed=json.loads((ROOT/'data/municipal_carolina.json').read_bytes())
        self.assertGreater(len(seed['rows']),100)
        for group in seed['rows'].values():
            for p in group:
                self.assertEqual(p['evidence'],'election')
                self.assertFalse(p.get('since') or p.get('end'))
                check_person(p)
        changed=refresh(seed,'2026-12-28',lambda u:b'changed')
        self.assertTrue(changed.get('expired'))
        self.assertTrue(changed['warnings'])
        def unavailable(u):raise OSError('unavailable')
        stale=refresh(seed,'2026-12-28',unavailable)
        self.assertEqual(seed['rows'],stale['rows'])
        self.assertTrue(stale['warnings'])
        self.assertTrue(refresh(seed,'2027-10-01',unavailable)['expired'])

    def test_retry_only_outstanding_sources(self):
        from feeds.directory_checks import already_read
        a,b="https://a.example.gov","https://b.example.gov"
        feed=dict(checked="2026-12-27",warnings=["B (HTTP 404)"],sources=[a,b])
        def skip(url,label,day="2026-12-27",records=True):
            return already_read(feed,day,url,label,records)
        self.assertTrue(skip(a,"A "))
        self.assertFalse(skip(b,"B "))
        self.assertFalse(skip(a,"A ","2026-12-28"))
        self.assertFalse(skip(a,"A ",records=False))
        self.assertFalse(skip(a+"/new","A "))

    def test_eden_interstitial_and_vacancy(self):
        from feeds import municipal_adirondack as ny
        main=ny.URL[ny.EDEN]
        pages={main:b"<title>One moment, please...</title>",
               ny.EDEN_STAFF:b"<title>Staff Directory | Town of Eden, New York</title>NYS Certified Assessor, Michael Rados"}
        self.assertEqual(ny.eden_document(pages.get)[1],ny.EDEN_STAFF)
        import json
        seed=json.loads((ny.ROOT/'data/municipal_adirondack.json').read_bytes())
        def read(url):
            if url not in pages:raise OSError()
            return pages[url]
        result=ny.refresh(seed,'2026-12-28',reader=read)
        self.assertEqual(result['rows'][ny.EDEN][0]['url'],ny.EDEN_STAFF)
        self.assertEqual(result['rows'][ny.EDEN][0]['checked'],'2026-12-28')
        pages[main]=b"NYS Certified Assessor: Vacant"
        self.assertNotIn(ny.EDEN,ny.refresh(result,'2026-12-29',reader=read)['rows'])
        self.assertEqual(ny.eden_document(pages.get)[1],main)
        pages[main]=pages[ny.EDEN_STAFF]=b"<title>One moment, please...</title>"
        with self.assertRaises(ValueError):ny.eden_document(pages.get)

    def test_eden_department_assessor(self):
        from feeds import municipal_adirondack as ny
        import json
        seed=json.loads((ny.ROOT/'data/municipal_adirondack.json').read_bytes())
        code='s3602923415'
        for body,expected in [(b'Michael Rados, NYS Certified Assessor',1),
                              (b'NYS Certified Assessor: Michael Rados',1),
                              (b'NYS Certified Assessor: vacant. Former staff: Michael Rados',0)]:
            d=ny.Directory('2026-12-26')
            ny.parse(d,seed['rows'],code,body)
            self.assertEqual(len(d.rows.get(code,[])),expected)

    def test_richland_township_sections(self):
        from feeds.municipal_flint import _richland
        html=(b'<h3>Example Township</h3><table><tr><td></td><td>Officer Name</td><td></td></tr>'
              b'<tr><td></td><td>Alex Example, Clk/Trs</td><td></td></tr></table>'
              b'<h3>Example City</h3><table><tr><td></td><td>Other Example, Trs</td><td></td></tr></table>')
        self.assertEqual(list(_richland(html)),[('Example','Alex Example','clerk_treasurer')])

    def test_secondary_county_route_content_and_cache(self):
        from feeds.township_portals import check_secondary
        date='2026-12-25'
        index={'unreadable':['17009']}
        bad=check_secondary(index,date,lambda url:b'Other County elections '+b'office '*30)
        self.assertEqual(bad['secondary']['17009']['status'],'content')
        good=check_secondary(index,date,lambda url:b'Brown County Election Office '+b'clerk '*30)
        self.assertEqual(good['secondary']['17009']['status'],'found')
        self.assertEqual(check_secondary(good,date,lambda url:self.fail('duplicate request')),good)
        failed=check_secondary(good,'2026-12-26',lambda url:b'Brown County access denied '+b'clerk '*30)
        self.assertNotIn('url',failed['secondary']['17009'])

    def test_directory_subpages(self):
        root='https://example.gov/county/office/'
        self.assertEqual(shortlist('example.gov',b'<a href="officers">Township trustees</a>',root),
                         [root+'officers'])
        self.assertFalse(shortlist('example.gov',b'<a href="/jobs">Township training</a>',root))

    def test_county_yearbook_expiry(self):
        from feeds.municipal_yearbooks import refresh
        def blocked(*args,**kwargs):raise ConnectionError('unavailable')
        from feeds.municipal_mayor import ROOT
        import json
        original=json.loads((ROOT/'data/municipal_yearbooks.json').read_bytes())
        result=refresh(None,'2026-12-26',blocked)
        self.assertTrue(result['warnings'])
        self.assertEqual(sorted((c,p['name'],p['checked'])for c,g in result['rows'].items()for p in g),
                         sorted((c,p['name'],p['checked'])for c,g in original['rows'].items()for p in g))
        self.assertTrue(refresh(result,'2027-01-01',blocked)['expired'])

    def test_new_roster_does_not_restore_withdrawn_offices(self):
        from feeds import municipal_direct as direct
        import json
        doc=json.loads((direct.ROOT/'data/municipal_direct.json').read_bytes())
        old=deepcopy(doc)
        code='s2606373160'
        people=old['rows'].pop(code)
        old['sources'].remove(people[0]['url'])
        old['rows'].pop('s2613113520')
        merged=direct.refresh(old,doc['checked'])
        self.assertEqual(merged['rows'][code],people)
        self.assertNotIn('s2613113520',merged['rows'])
        self.assertNotIn(code,old['rows'])
        def page(url):
            if url==people[0]['url']:
                return b'Sherman Township Huron County Township Board Trustees Martin Block Review Steven Schulte'
            return b''
        found=direct.refresh(merged,'2026-12-25',page)
        self.assertEqual([p['name']for p in found['rows'][code]],['Martin Block'])

    def test_federal_locator_is_page_specific(self):
        from feeds import election_guides as guides
        book=guides.edition()
        status=guides.refresh({},book['checked'])
        both=guides.public(dict(guides=status))
        self.assertEqual(len(both),506)
        self.assertTrue(all(len(v)==2 and all('#page=' in u for u in v)for v in both.values()))
        status['available']=['US']
        self.assertTrue(all(len(v)==1 and 'eVAG.pdf' in v[0] for v in guides.public(dict(guides=status)).values()))
        self.assertFalse(guides.public(dict(guides=guides.refresh({},'2028-01-01'))))

    def test_county_election_roll_requires_correct_district(self):
        from feeds import municipal_hudson
        seats=['CITY MAYOR 4 X DIANA M PALMER','CITY COUNCIL MEMBER AT LARGE 4 X MARY B GOODEN']
        seats.extend('WARD '+str(n)+' WARD COUNCIL MEMBER 4 X '+name for n,name in enumerate(
            ('DANIEL E DONOHUE','ROBERT LANDRY','DANIEL A RICE','BENJAMIN LAPHAM','SEAN P PALLADINO'),1))
        page='\n'.join('GLENS FALLS '+seat+' 1/1/2026 12/31/2029' for seat in seats)
        parse=lambda body:municipal_hudson.parse('GlensFalls',[body],'2026-12-25')
        self.assertEqual(len(parse(page)['p3629333']),7)
        with self.assertRaises(ValueError):
            parse(page.replace('WARD 2','WARD 1'))

    def test_trustee_changed_county_html(self):
        from feeds.municipal_yearbooks import trustee_roster
        person=dict(title='Township Trustee',name='Taylor Test',townLabel='Green Township')
        records=[('s1809929178',person)]
        self.assertEqual(trustee_roster(b'Trustees: Green Township: Taylor Test',records),records)
        self.assertEqual(trustee_roster(b'Trustees: Green Township: Pat Lane; North Township: Taylor Test',records),[])

    def test_partial_michigan_recheck(self):
        class Cache:
            day='2026-12-24'
        old={'town':[dict(self.p,checked=Cache.day)]}
        result,ok=_michigan(Cache(),{'town':{}},old,[])
        self.assertTrue(ok)
        self.assertEqual(result,old)


if __name__=='__main__':unittest.main()
