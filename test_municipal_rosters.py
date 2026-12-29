"""Offline regressions for office editions and conflicting municipal titles."""
import unittest

import municipal
from feeds import municipal_flintcities
from feeds.municipal_civicroll import signature
from feeds.municipal_deskroll import locate


class MunicipalRosters(unittest.TestCase):
    def test_randall_does_not_merge_different_given_names(self):
        code = 'p2058450'
        seed = municipal.load_part('flintcities')
        row, = [q for q in seed['rows'][code] if q['name'] == 'Quinten Jones']
        self.assertEqual(row['evidence'], 'directory')
        self.assertNotIn('support', row)
        day = '2026-12-29'
        stale = dict(row, currentOffice=True, support={'asOf': '2025-11-04', 'evidence': 'election'})
        stale.pop('evidence')
        newer = dict(stale, support={'asOf': '2026-11-03', 'evidence': 'election'})
        for person, expected in [(stale, row), (newer, newer)]:
            cache = dict(seed, attempted=day, rows={code: [person]})
            refreshed = municipal_flintcities.refresh(cache, day)
            self.assertEqual(refreshed['rows'][code], [expected])
            self.assertTrue(person['currentOffice'])

    def test_only_unrelated_page_changes_are_ignored(self):
        edition = {'section': ['Directory', 'Town Board', 'Planning Dept']}
        page = b'Directory Town Board Alex Dale Ward 4 Planning Dept ' + b'Calendar ' * 10
        digest = signature(page, edition)
        self.assertEqual(signature(page + b'next meeting', edition), digest)
        for changed in [page.replace(b'Ward 4', b'Ward 3'),
                        page.replace(b'Alex', b'Former member Alex')]:
            self.assertNotEqual(signature(changed, edition), digest)
        for changed in [page + b'Town Board', page + b'Planning Dept',
                        page.replace(b'Directory', b'Archive')]:
            with self.assertRaises(ValueError):
                signature(changed, edition)

    def test_beekman_clerk_and_second_office(self):
        code = 's3602705452'
        text = 'Town of Beekman Senior Clerk Amy Goetz Town Clerk Alicia Turenchalk'
        self.assertFalse(locate(text, 'Beekman', dict(name='Amy Goetz', role='clerk')))
        self.assertTrue(locate(text, 'Beekman', dict(name='Alicia Turenchalk', role='clerk')))
        bundle = {k: municipal.load_part(k) for k in ('civicroll', 'empire', 'deskroll')}
        bundle['geo'] = {'rows': {code: {'state': 'NY', 'kind': 'town'}}}
        people, _ = municipal.compose(bundle, code, {})
        clerks = [p for p in people if p['role'] == 'clerk']
        self.assertEqual([p['name'] for p in clerks], ['Alicia Turenchalk'])
        self.assertEqual([q['role'] for q in clerks[0]['otherOffices']], ['tax_collector'])
        del bundle['civicroll']
        held, _ = municipal.compose(bundle, code, {})
        self.assertFalse(any(p['name'] == 'Amy Goetz' and p['role'] == 'clerk' for p in held))

    def test_two_documents_from_one_host_do_not_count_as_independent(self):
        from urllib.parse import urlsplit
        for tag in ('localroutes', 'plainsoffices', 'villageboards'):
            for group in municipal.load_part(tag)['rows'].values():
                for p in group:
                    host = urlsplit(p['url']).hostname
                    if p.get('support'):
                        self.assertNotEqual(host, urlsplit(p['support']['url']).hostname)
                    if p.get('otherDocument'):
                        self.assertEqual(host, urlsplit(p['otherDocument']['url']).hostname)

    def test_budget_is_not_an_incumbency_certificate(self):
        from feeds import municipal_prairievillages as rolls
        seed = municipal.load_part('prairievillages')
        self.assertTrue(all(p['evidence'] == 'directory'
                            for group in seed['rows'].values() for p in group))
        def failed(url):
            raise TimeoutError()
        after = rolls.refresh(seed, '2026-12-30', failed)
        self.assertTrue(after['warnings'])
        self.assertEqual(seed['rows'], after['rows'])
        self.assertTrue(rolls.refresh(after, '2027-01-29', failed)['expired'])

    def test_changed_council_panel_is_not_carried_over(self):
        from feeds import municipal_publicpanels as panels
        seed = municipal.load_part('publicpanels')
        page = b"""import('/api/public/mwjsPeople?district=1')"""
        script = b'var mwjsMemberData={"categories":[{"name":"Council"}],"people":[]}'
        result = panels.refresh(seed, '2026-12-30',
                                lambda u: script if '/api/public/' in u else page)
        self.assertTrue(result['expired'])
        self.assertTrue(result['warnings'])
        self.assertFalse(result['rows'])
        with self.assertRaises(ValueError):
            list(panels.panel('https://example.gov/',
                              lambda _: b"""import('https://elsewhere.example/api/public/mwjsPeople?x')"""))

    def test_desk_recheck_keeps_unaffected_or_refused_hosts(self):
        from feeds.municipal_deskroll import review_hosts
        day='2026-12-29'
        seed=dict(sources=['a','b','c'])
        old=dict(checked=day,sources=['c','a','b'],warnings=[
            'new.gov p1 (office review)', 'refused.gov p2 (office review)',
            'refused.gov p3 (HTTP 403)', 'paused.gov p4 (HTTP 429)'])
        self.assertEqual(review_hosts(old,seed,day),{'new.gov'})
        self.assertIsNone(review_hosts(old,seed,'2026-12-30'))
        self.assertEqual(review_hosts(dict(old,officeRetry=day),seed,day),set())

    def test_interstitial_is_not_a_roster_change(self):
        from feeds.municipal_mayor import _access_screen
        from feeds.directory_checks import failure_reason
        self.assertTrue(_access_screen(b'<meta http-equiv="refresh" content="/.well-known/sgcaptcha/">'))
        self.assertTrue(_access_screen(b'<title>Just a moment&hellip;</title> /.within.website/x/cmd/anubis/'))
        self.assertFalse(_access_screen(b'<title>Office directory</title> Former Clerk'))
        self.assertEqual(failure_reason('example.gov (DirectoryAccessError)'), 'access_screen')
        self.assertEqual(failure_reason('example.gov (office review)'), 'content_review')
