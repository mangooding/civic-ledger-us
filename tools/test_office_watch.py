"""Offline checks that the watchlist never promotes a missed or changed listing."""
from pathlib import Path
import json,sys,unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from feeds import office_watch as w


class WatchCheck(unittest.TestCase):
    def test_seat_integrity(self):
        data=w.package('2026-12-29')
        by_id={p['id']:p for p in data['rows']}
        self.assertEqual(len(by_id),len(data['rows']))
        for p in by_id.values():
            if p.get('nextSeat'):
                dest=by_id[p['nextSeat']]
                self.assertEqual(dest['inId'],p['outId'])
                self.assertEqual(dest['state'],p['state'])
            self.assertNotEqual(p['incoming'],p.get('outgoing'))
            self.assertTrue(p['incomingZh'])
            if p['office']=='rep':self.assertEqual(p['id'],f"rep-{p['state']}-{p['district']}")

    def test_fallback_and_freeze(self):
        def refused(*args,**kwargs):raise ConnectionError()
        rows=w.package('2026-12-29',True,refused)['rows']
        self.assertTrue(all(r['retained'] and r['observed']<'2026-12-29' for r in rows if r['status']!='recorded'))
        calls=[]
        w.package('2027-01-31',True,lambda *a,**kw:calls.append(a))
        self.assertEqual(calls,[])

    def test_estimates_are_conditional(self):
        items={p['id']:p for p in w.package('2026-12-29')['rows']}
        for p in items.values():
            if p['status']=='recorded':
                self.assertNotIn('estimatePct',p)
                continue
            self.assertEqual(p['estimatePct'],95 if p['reason']=='house' else 99)
            if p.get('nextSeat'):
                self.assertEqual(items[p['nextSeat']]['fromSeat'],p['id'])
        for p in w.package('2027-01-31')['rows']:
            self.assertNotIn('estimatePct',p)
        for p in w.package('2026-12-29',True,lambda *a,**k:b'')["rows"]:
            self.assertNotIn('estimatePct',p)
        mismatch=('2027 '+('different name '*16)).encode()
        for p in w.package('2026-12-29',True,lambda *a,**k:mismatch)['rows']:
            self.assertNotIn('estimatePct',p)
            if p.get('recheck'):
                self.assertNotIn('fromSeat',p)
                self.assertNotIn('nextSeat',p)

    def test_state_context(self):
        p=dict(office='senator',state='KS',incoming='Example Name',id='senator-KS')
        for state,expected in [('Iowa',False),('Kansas',True)]:
            body=('2027 Senators elect Example Name ('+state+')'+' additional text'*8).encode()
            found,problem=w.check_group('https://www.senate.gov/',[p],lambda *a,**kw:body)
            self.assertFalse(problem)
            self.assertEqual(found[p['id']],expected)

    def test_incomplete_house(self):
        for page in ['120th CONGRESS\nMember, Example, 1st IA...','119th CONGRESS','120th CONGRESS\n[Member, Example], 1st IA...']:
            with self.assertRaises(ValueError):w.parse_house(page)


if __name__=='__main__':unittest.main()
