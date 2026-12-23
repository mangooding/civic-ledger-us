"""State directories. Check the public table layouts before accepting records."""
import csv
import io
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import urljoin, urlsplit

import requests
from .municipal_mayor import _plain, _key

IL='https://www.illinoiscomptroller.gov/constituent-services/local-government/contact-information-for-local-govts/'
WI='https://mds.wi.gov/View/Clerks'
PAGE='?ctl00_MainContent_RadGrid1ChangePage='
FIELDS=('UnitName','County','Description','Code','CEOFName','CEOLName','CEOTitle','CFOFName','CFOLName','CFOTitle')

def _fetch(url):
    if urlsplit(url).scheme!='https' or urlsplit(url).hostname not in (
        'www.illinoiscomptroller.gov','illinoiscomptroller.gov','files.illinoiscomptroller.gov',
        'depts.illinoiscomptroller.gov','mds.wi.gov'):
        raise ValueError('Unexpected directory host')
    r=requests.get(url,timeout=(7,20),allow_redirects=False)
    if r.status_code in (301,302,307,308):
        raise ValueError('redirect '+urlsplit(urljoin(url,r.headers['Location'])).path[:110])
    r.raise_for_status()
    if len(r.content)>28_000_000:raise ValueError('unexpected size')
    try:return r.content.decode('utf-8-sig')
    except UnicodeDecodeError:return r.content.decode('cp1252',errors='replace')

def _illinois():
    html=_fetch(IL)
    links=[urljoin(IL,unescape(url)) for url,body in re.findall(
        r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',html,re.S|re.I)
           if 'for all local governments' in _plain(body).lower() or '.csv' in url.lower()]
    if not links:raise ValueError('no public CSV link')
    for link in links:
        print('IL contact file',urlsplit(link).hostname,urlsplit(link).path[:120])
    if len(set(links))!=1:raise ValueError('CSV links ambiguous')
    records=csv.DictReader(io.StringIO(_fetch(links[0]),newline=''))
    header={_key(k):k for k in records.fieldnames if k}
    missing=[k for k in FIELDS if _key(k) not in header]
    if missing:raise ValueError('missing columns '+str(missing))
    return [{k:(row[header[_key(k)]] or '').strip() for k in FIELDS} for row in records]

def _clerks(html):
    rows=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',html,re.I|re.S):
        cells=[_plain(td) for td in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.I|re.S)]
        if len(cells)<5:continue
        for i,code in enumerate(cells[:2]):
            if re.fullmatch(r'\d{5}',code) and len(cells)>=i+4:
                rows.append(tuple(cells[i:i+4]))
                break
    return rows

def check_layout(source):
    """Only report schema, office counts and public geographic keys."""
    try:
        if source=='IL':
            items=_illinois()
            kinds=Counter(k['Description'] for k in items)
            print('IL categories',kinds.most_common(8))
            for kind in kinds:
                if not re.search('town|municipal|village|city',kind,re.I):continue
                group=[k for k in items if k['Description']==kind]
                print('IL units',kind,[(k['UnitName'],k['County'],k['Code']) for k in group[:4]])
                for column in ('CEOTitle','CFOTitle'):
                    print('IL roles',kind,column,Counter(k[column].lower() for k in group).most_common(8))
        else:
            html=_fetch(WI)
            rows=_clerks(html)
            print('WI page',len(html),len(rows),[t[:3] for t in rows[:2]])
            print('WI pages',list(dict.fromkeys(re.findall(r'RadGrid1ChangePage=([\d_]+)',html)))[:15],
                  re.findall(r'\d+ (?:items|pages|records)',_plain(html),re.I)[:5])
            if rows:
                other=_clerks(_fetch(WI+PAGE+'12'))
                print('WI next',len(other),[t[:3] for t in other[:3]])
    except Exception as exc:
        print(source,'layout unavailable',type(exc).__name__,str(exc)[:190])

def check_layouts():
    with ThreadPoolExecutor(2) as pool:list(pool.map(check_layout,['IL','WI']))

if __name__=='__main__':check_layouts()
