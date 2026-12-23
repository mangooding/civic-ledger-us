"""Check public government directory formats. Never output names or form values."""
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.request import urlopen
from urllib.parse import urljoin, urlsplit
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import re

sources={
    'oh': 'https://ohioroster.ohiosos.gov/reports.aspx',
    'ohT': 'https://ohioroster.ohiosos.gov/muni_townships.aspx',
    'ohP': 'https://www.ohiosos.gov/office/media-center/publications/roster-of-ohio-officers',
    'ohNew': 'https://www.ohiosos.gov/preview/en-US/office/media-center/publications/roster-of-ohio-officers',
    'in': 'https://aimindiana.org/directory-v2/',
    'mo': 'https://www.sos.mo.gov/cmsimages/bluebook/2025-2026/8_Counties.pdf',
    'nd': 'https://www.gfcounty.nd.gov/our-county/property-taxes/township-directory',
    'ndlc':'https://ndlc.org/instant-access-to-city-information/',
}
def read(url):
    with urlopen(url,timeout=15) as r:
        return r.read(24_000_000),r.geturl()
def check(key):
    try:
        b,url=read(sources[key])
        print(key,'bytes',len(b),urlsplit(url).path[:95])
        if b.startswith(b'%PDF'):return
        html=b.decode('utf8','replace')
        def clean(v):
            return re.sub(r'\s+',' ',unescape(re.sub(r'<[^>]+>',' ',v))).strip()
        print(key,'tables',len(re.findall('<tr',html,re.I)),'inputs',re.findall(r'<(?:input|select)\b[^>]*?name=["\x27]([\w:$.-]{1,64})',html,re.I)[:22])
        links=set()
        for path,text in re.findall(r'<(?:a|iframe)\s[^>]*?(?:href|src)=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</(?:a|iframe)>',html,re.S|re.I):
            path=unescape(path)
            if not re.search('township|elected official|directory|roster|xlsx|village officials|city officials|mayors',path+' '+clean(text),re.I):continue
            link=urljoin(url,path)
            if link in links or len(links)>18 or len(link)>210:continue
            links.add(link)
            print(key,'link',link)
            if ('township' in (clean(text)+path).lower() and '.xlsx' in path.lower() and
                urlsplit(link).scheme=='https' and urlsplit(link).hostname.endswith('.ohiosos.gov')):
                z=ZipFile(BytesIO(read(link)[0]))
                workbook=ET.fromstring(z.read('xl/workbook.xml'))
                print(key,'workbook sheets',[s.get('name') for s in workbook.findall('.//{*}sheet')][:6])
                tree=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
                print(key,'sheet rows',len(tree.findall('.//{*}row')))
        if key.startswith('oh'):
            print(key,'controls',re.findall(r'(?:name|id)="([\w$:.-]*(?:township|town|excel|xlsx|report)[\w$:.-]*)"',html,re.I)[:24])
    except Exception as e:print(key,'status',type(e).__name__,getattr(e,'code',''))
with ThreadPoolExecutor(3) as pool:list(pool.map(check,sources))
