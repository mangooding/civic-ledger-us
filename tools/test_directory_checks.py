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

    def test_scope(self):
        page=b'''<a href="https://elsewhere.example/">Township Directory</a>
        <a href="/tourism/">Cities and Townships</a>
        <a href="/file">Township budgets</a>
        <a href="javascript:alert(1)">Township officers</a>
        <a href="/public">Township officers</a>'''
        self.assertEqual(shortlist('example.gov',page),['https://example.gov/public'])

    def test_partial_michigan_recheck(self):
        class Cache:
            day='2026-12-24'
        old={'town':[dict(self.p,checked=Cache.day)]}
        result,ok=_michigan(Cache(),{'town':{}},old,[])
        self.assertTrue(ok)
        self.assertEqual(result,old)


if __name__=='__main__':unittest.main()
