"""Reproduce the context panel using saved public files, not the live roster.

Supply directory containing 2015.xml ... 2025.xml (odd years), each from
https://clerk.house.gov/evs/{year}/roll001.xml, plus legislators-current.json
and legislators-historical.json from https://unitedstates.github.io/congress-legislators/.
The check is a House-only baseline, not training or a claim of a timely oath.
"""
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def count(folder):
    terms = {}
    for file in ('legislators-current.json', 'legislators-historical.json'):
        for p in json.loads((folder/file).read_bytes()):
            terms[p['id']['bioguide']] = p['terms']
    for year in range(2015, 2026, 2):
        root = ET.parse(folder/f'{year}.xml')
        assert root.findtext('.//vote-question').lower() == 'call by states'
        rows = root.findall('.//legislator')
        assert 430 < len(rows) == len({row.get('name-id') for row in rows}) <= 435
        missing = []
        for row in rows:
            code = row.get('name-id')
            # An unmatched name is not generally evidence of non-service.
            # Letlow (LA) died before the start of the 117th Congress.
            if code not in terms and (year, code) != (2021, 'L000555'):
                raise ValueError(code)
            if not any(t['type']=='rep' and t['state']==row.get('state') and
                       f'{year}-01-03' <= t['start'] <= f'{year}-01-31'
                       for t in terms.get(code, [])):
                missing.append(code)
        yield year, len(rows), missing


if __name__=='__main__':
    totals=list(count(Path(sys.argv[1])))
    for year,n,missing in totals:
        print(year,n-len(missing),n,missing)
    print('total',sum(n-len(m) for _,n,m in totals),sum(n for _,n,m in totals))
