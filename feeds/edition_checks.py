"""Compare reviewed township editions in both PDF reading orders.

This check can identify the same rows on a reflowed page. It never supplies
a new incumbent, checked date or extension to an old term.
"""
from collections import defaultdict
from io import BytesIO
import re
from .municipal_mayor import _key


def roster_matches(text, records, geo):
    groups=defaultdict(list)
    for code,p in records:groups[code].append(p)
    if not groups:return False
    # Require explicit unit sections or county tables that repeat the unit
    # on every row. Stop before the next township, including namesakes.
    titles={'board':('trustee','supervisor','townshipboard','boardmember','townboard'),
            'chair':('chair','supervisor'),'clerk':('clerk',),'treasurer':('treas',),
            'clerk_treasurer':('clerk','treas'),'fiscal':('fiscalofficer','fiscal'),
            'executive':('trustee',)}
    raw=' '.join(text.split()).casefold()
    if not re.search(r'\b(?:townships?|towns?|twps?)\b',raw):return False
    sections=[]
    for c in groups:
        name=geo[c]['stem']
        tokens=[re.escape(t) for t in re.findall(r"[\w]+",name.casefold())]
        label=r'[\s.\-]+'.join(tokens)
        if c.startswith('s39147') and name.lower()=='loudon':label='loud[eo]n'
        sections.extend((x.start(),c) for x in re.finditer(
            r'\b(?:(?:township|town|twp)\.? (?:of )?)?'+label+r'\b(?=\s*(?:township|town\b|twp\b|trustee|fiscal|supervisor|chair|clerk|treasurer|[-:]))',raw))
    sections.sort()
    spans=defaultdict(list)
    for i,(start,c) in enumerate(sections):
        end=sections[i+1][0] if i+1<len(sections) else len(raw)
        spans[c].append(_key(raw[start:min(start+2800,end)]))
    for c,people in groups.items():
        for p in people:
            name=_key(p.get('printedName',p['name']))
            labels=titles.get(p['role'],())
            if not name or not labels:return False
            if not any(name in part and any(a in part for a in labels) for part in spans[c]):return False
    return True


def check_pdf(blob,pairs,geo):
    from pypdf import PdfReader
    if not blob.startswith(b'%PDF-'):return False
    pages=PdfReader(BytesIO(blob)).pages
    if not 1<=len(pages)<=170:return False
    for mode in ('plain','layout'):
        text='\n'.join(p.extract_text(extraction_mode=mode) for p in pages)
        if roster_matches(text,pairs,geo):return True
    return False
