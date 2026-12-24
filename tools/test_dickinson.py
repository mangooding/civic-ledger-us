"""Dickinson County roster layouts, empty seats and changed headings."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from feeds.municipal_plains import Directory, _dickinson


class DickinsonTests(unittest.TestCase):
    def setUp(self):
        self.d=Directory('2026-12-24')

    def test_single_space_and_empty_seats(self):
        page="""DICKINSON COUNTY TOWNSHIP OFFICERS
TRUSTEE (2028)
HOLLAND TREASURER (2028) Alice Green 555 Test Street
CLERK (2026) John Jones PO Box 200
TRUSTEE    (2028)   Joe White  100 Example Ave
LINCOLN   TREASURER (2028)
CLERK   (2026)  Steve Smith,Jr.     99 Example St"""
        _dickinson(self.d,[page])
        self.assertEqual(len(self.d.rows),2)
        self.assertEqual({(p['role'],p['name'])for g in self.d.rows.values()for p in g},
                         {('treasurer','Alice Green'),('clerk','John Jones'),
                          ('board','Joe White'),('clerk','Steve Smith, Jr.')})

    def test_split_name_and_wrong_sequence(self):
        page="""DICKINSON COUNTY TOWNSHIP OFFICERS
FRAGRANT TRUSTEE (2028) Alice Green
HILL TREASURER (2028) Jane Miller
CLERK (2026) Joe Smith"""
        _dickinson(self.d,[page])
        self.assertEqual(len(self.d.rows),1)
        with self.assertRaises(ValueError):
            _dickinson(self.d,[page.replace('TREASURER','CLERK')])
        with self.assertRaises(ValueError):
            _dickinson(self.d,[page.replace('DICKINSON','OTHER')])


if __name__=='__main__':unittest.main()
