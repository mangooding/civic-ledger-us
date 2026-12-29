"""DeKalb County, Missouri. Recheck the county attachment, not a bare page.
The April 2025 directory is dated evidence only. Exclude the conflicting
Camden roll until the Treasurer / Trustee roles can be reconciled.
"""
from hashlib import sha256
from html import unescape
import json
import re
from urllib.parse import urlsplit

from .http_client import issue
from .municipal_mayor import ROOT, _read, _plain, _package


def attachment(body):
    links = [unescape(href) for href, label in re.findall(
        r'''(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>''',
        body.decode('utf8', 'replace'))
        if _plain(label).strip().casefold() == 'township contact list']
    if len(links) != 1:
        raise ValueError('missing or duplicate directory')
    target = urlsplit(links[0])
    if target.scheme != 'https' or target.netloc != 'nebula.wsimg.com' or not re.fullmatch(r'/[0-9a-f]{32}', target.path):
        raise ValueError('new attachment host or format')
    return links[0]


def refresh(previous, day, reader=_read):
    seed=json.loads((ROOT/'data/municipal_dekalbmo.json').read_bytes())
    if day == seed['checked'] and reader is _read:
        return seed
    if day > seed['expires'] or day < seed['checked']:
        return dict(_package({},day,[]),expired=True)
    if previous and previous.get('checked')==day and previous.get('digest')==seed['digest']:
        return previous
    url=seed['sources'][0]
    try:
        pdf=reader(attachment(reader(url)))
        if not pdf.startswith(b'%PDF-') or sha256(pdf).hexdigest()!=seed['digest']:
            return dict(_package({},day,['dekalbcountymo.com (edition review)']),expired=True)
        warnings=[]
    except Exception as exc:
        warnings=['dekalbcountymo.com ('+issue(exc)+')']
    return dict(_package(seed['rows'],day,warnings),digest=seed['digest'],sources=[url])
