"""Offline tests for non-elective roles and source boundaries."""
from pathlib import Path
import json
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from feeds import municipal_resilience as d
from feeds import municipal_harvey as ks

from feeds import municipal_flintcities as league
from feeds import municipal_jewell as jewell
from feeds import municipal_councilreview as local

DAY='2026-12-27'

class RegistryTest(unittest.TestCase):
    def test_minnesota_boundaries(self):
        check=dict(city='Clontarf',panel=['Treasurer Example Name 2028'])
        city=b'City of Clontarf: Title Name Term Ends '
        text=b'Treasurer Example Name 2028'
        self.assertTrue(local.matches(city+text,check))
        self.assertFalse(local.matches(city+b'City of Danvers '+text,check))
        self.assertFalse(local.matches(city+text+b' '+text,check))
        self.assertFalse(local.matches(b'Fridley Councilmember Ward 2',dict(city='Fridley',panel=['Councilmember Ward 1'])))

    def test_no_renewal_when_unavailable(self):
        def failed(url):raise ConnectionError()
        res=local.refresh(None,'2026-12-28',failed)
        self.assertEqual(res['rows']['p2700190'][0]['checked'],DAY)
        self.assertTrue(local.refresh(res,'2027-01-04',failed)['expired'])

    def test_card_scope(self):
        p=dict(name='Abc Def',title='Mayor')
        for s,expected in [('City of Elm Abc Def, Mayor,',True),
                           ('City of Elm Abc Def, Mayor Pro Tem,',False),
                           ('City of Elm City of Pine Abc Def, Mayor,',False),
                           ('City of Elm View All Abc Def, Mayor,',False)]:
            self.assertEqual(league.confirmed(s.encode(),'Elm',p),expected)
    def test_canvass_replacement(self):
        result=jewell.refresh(None,'2026-12-28',lambda _:b'New document')
        self.assertFalse(result['rows'])
        self.assertTrue(result['hold'])

    def test_panels(self):
        html=b'''<h1>Adair County</h1><h2>Emergency Coordinators</h2>
        <div id="emergency-coord-row"><strong>Adair Co.</strong><br/>County Person<br/>
        <strong>Gibbs</strong><br/>Example One<br/>ignored</div>
        <h2>Floodplain Administrators</h2>
        <div id="floodplain-admin-row"><strong>Gibbs</strong><br/>Town Hall<br/>
        <strong>Kirksville</strong><br/>Example Two<br/>ignored</div></main>'''
        rows=d.missouri(html,'29001','Adair County',DAY)
        self.assertEqual(sorted((p['name'],p['role']) for v in rows.values() for p in v),
                         [('Example One','emergency_coord'),('Example Two','flood_admin')])
        with self.assertRaises(ValueError):d.missouri(html,'29003','Andrew County',DAY)
        with self.assertRaises(ValueError):d.missouri(html[:197],'29001','Adair County',DAY)

    def test_matching_is_reciprocal_and_no_contact_export(self):
        key={('OK','place'+str(i)):str(i) for i in range(301)}
        csv='Community,First and Last Name,Phone,Email\n'
        csv+=''.join(f'Place{i},Sample Person,5555551234,desk{0 if i==1 else i}@example.org\n' for i in range(301))
        with patch.object(d,'places',return_value=key):
            rows=d.oklahoma(csv.encode(),DAY)
            self.assertEqual(rows['0'][0]['registryPeers'],['1'])
            self.assertEqual(rows['1'][0]['registryPeers'],['0'])
            self.assertNotIn('registryPeers',rows['2'][0])
            self.assertNotRegex(json.dumps(rows),'5555551234|@')
            with self.assertRaises(ValueError):d.oklahoma(csv.encode()[:600],DAY)

    def test_ambiguity_and_expiry(self):
        a=d.record('Sample Name','emergency_coord',d.SEMA+'001',DAY)
        b=dict(a,name='Someone Else')
        self.assertFalse(d.merge({'a':{'A':[a]},'b':{'A':[b]}},DAY))
        self.assertFalse(d.merge({'a':{'A':[a]}},'2027-02-01'))
        self.assertTrue(ks.refresh(None,'2026-12-28',lambda _:b'%PDF-test')['expired'])
        self.assertTrue(ks.refresh(None,'2027-01-01')['expired'])

if __name__=='__main__':unittest.main()
