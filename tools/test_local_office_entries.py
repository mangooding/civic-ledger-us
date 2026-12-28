"""Focused regressions for verified local office entries."""
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from feeds import municipal_localroll as mn, municipal_seatcheck as ny

DAY='2026-12-27'
FELTON=(b'<h1 class="entry-title">Mayor</h1><div class="entry-content">'
        b"<p>The responsibility of the City of Felton's Mayor is to serve residents, "
        b'guiding our community through continued growth and success.</p>'
        b'<p>Aaron Belka</p></div>')
TIOGA=(b'<section><h1>Town &amp; Village Assessors</h1>'
       b'<a href="#tab-5" role="tab">Barton</a><a href="#tab-2" role="tab">Tioga</a>'
       b'<div role="tabpanel" class="tab-pane" id="tab-2">'
       b'<p><strong>De</strong><strong>nise Spaulding</strong></p><p>Barton, NY</p></div>'
       b'<div role="tabpanel" class="tab-pane active" id="tab-5"><p><strong>Catherine Kozemko</strong></p></div></section>')


class LocalOfficeTests(unittest.TestCase):
    def test_mayor(self):
        pair=[('p2720834',dict(url=mn.FELTON,unitName='Felton',role='mayor',name='Aaron Belka'))]
        self.assertTrue(mn.confirm(FELTON+b'weather',pair))
        for raw in (FELTON*2, FELTON.replace(b'Felton',b'Other'), FELTON.replace(b'Aaron',b'New'),
                    FELTON.replace(b'Mayor</h1>',b'Former Mayor</h1>'),FELTON.replace(b'residents',b'former mayor')):
            self.assertFalse(mn.confirm(raw,pair))

    def test_town_panels(self):
        self.assertEqual(ny.tioga_offices(TIOGA),dict(Barton='Catherine Kozemko',Tioga='Denise Spaulding'))
        for raw in (TIOGA*2,TIOGA.replace(b'tab-5',b'tab-2'),TIOGA.replace(b'Assessors',b'Clerks'),
                    TIOGA.replace(b'href="#tab-2"',b'href="#tab-7"')):
            self.assertFalse(ny.tioga_offices(raw))
        self.assertNotIn('Tioga',ny.tioga_offices(TIOGA.replace(b'Barton, NY',b'vacant')))


if __name__=='__main__':
    unittest.main()
