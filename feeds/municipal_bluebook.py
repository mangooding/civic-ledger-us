"""Washington County IL, current Blue Book linked by the County Clerk.

This edition supersedes the similarly named 39-page scan. The reviewed
township subset requires the same name and office on the county website.
Titles and official page numbers for municipal boards come from pp. 27–34.
A date of publication does not establish an officeholder's term end.
"""
from datetime import date
from hashlib import sha256
import re
from urllib.parse import urljoin

from .municipal_mayor import _package, _read

CLERK='https://washingtonco.illinois.gov/county-clerk-and-recorder/'
BOOK='https://washingtonco.illinois.gov/wp-content/uploads/2025-2026-BLUE-BOOK-1.pdf'


def refresh(previous, day, reader=_read):
    date.fromisoformat(day)
    prior=previous or {}
    if prior.get('checked')==day and not prior.get('warnings') and prior.get('sources')==[BOOK]:
        return prior
    valid={c:[p for p in group if p['reviewBy']>=day] for c,group in prior.get('rows',{}).items()}
    valid={c:group for c,group in valid.items() if group}
    digests=prior.get('digests',{})
    warnings=[]
    try:
        directory=reader(CLERK).decode('utf-8')
        links={urljoin(CLERK,link) for link in re.findall(r'''href=["']([^"']*BLUE-BOOK[^"']*\.pdf)["']''',directory,re.I)}
        if links!={BOOK}:raise ValueError('yearbook changed')
        raw=reader(BOOK)
        if not raw.startswith(b'%PDF-') or sha256(raw).hexdigest()!=digests.get(BOOK):
            raise ValueError('unreviewed edition')
        if not valid:raise ValueError('review due')
    except Exception as exc:
        warnings.append(f'Washington County IL ({type(exc).__name__})')
    result=dict(_package(valid,day,warnings,digests),sources=[BOOK])
    if not valid:result['expired']=True
    return result
