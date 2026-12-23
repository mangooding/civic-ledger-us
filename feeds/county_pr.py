"""Municipal mayors for the 78 county equivalents in Puerto Rico.

The baseline was matched by municipality against pages 3–7 of the Puerto
Rico Energy Bureau's July 29, 2026 order. Cataño changed after that notice.
Poll the live directory for changes; never replace a verified mayor with a
single unverified spelling, a prior vacancy, or an unconfirmed successor.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import unicodedata
from html.parser import HTMLParser

from .http_client import get

ROOT = Path(__file__).resolve().parents[1]
ORDER = 'https://energia.pr.gov/wp-content/uploads/sites/7/2026/07/20260729-MI20260007-Resolucion.pdf'
DIRECTORY = 'https://www.coquilist.com/alcaldes'
CATANO = 'https://presenciapr.com/nuevo-alcalde-de-catano-inicia-administracion-con-cuatro-ordenes-ejecutivas/'
CATANO_CERT = 'https://www.primerahora.com/noticias/gobierno-politica/notas/cee-certifica-a-hiram-torres-montalvo-como-alcalde-de-catano/'
GURABO = 'https://www.fortaleza.pr.gov/prensa/gobernadora-da-la-bienvenida-a-nueva-alcaldesa-de-gurabo'
SOURCES = [ORDER, DIRECTORY, CATANO, CATANO_CERT, GURABO]


class _Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.texts = []
        self.buf = None

    def handle_starttag(self, tag, attrs):
        if tag == 'p':
            self.buf = []

    def handle_data(self, data):
        if self.buf is not None:
            self.buf.append(data)

    def handle_endtag(self, tag):
        if tag == 'p' and self.buf is not None:
            self.texts.append(' '.join(''.join(self.buf).split()))
            self.buf = None


def _key(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', s.lower()))


def _directory(html):
    geo = json.loads((ROOT/'data'/'county_geo.json').read_text('utf8'))['rows']
    codes = {_key(r['name'].removesuffix(' Municipio')): f for f, r in geo.items() if f.startswith('72')}
    doc = _Paragraphs()
    doc.feed(html)
    values = {}
    for town, line in zip(doc.texts, doc.texts[1:]):
        code = codes.get(_key(town))
        if not code:
            continue
        if code in values:
            raise ValueError('Puerto Rico: duplicate municipality '+code)
        values[code] = re.split(r' · (?:desde|since) ', line, maxsplit=1)[0].strip()
    if len(codes) != 78 or set(values) != set(codes.values()):
        raise ValueError(f'Puerto Rico: incomplete municipality list ({len(values)}/78)')
    return values


def _entry(code, name, title, url, day):
    def ident(prefix, text):
        key = hashlib.sha256(text.encode('utf8')).hexdigest()[:20]
        return prefix + code + '-' + key
    return dict(id=ident('county-office-', 'municipal_mayor'),
                personId=ident('county-', _key(name)), name=name, role='municipal_mayor',
                title=title, url=url, checked=day)


def _verify(previous, html, day):
    values = _directory(html)
    if not previous:
        previous = json.loads((ROOT/'data'/'county_pr.json').read_text('utf8'))
    reference = previous['rows']
    if set(reference) != set(values) or any(len(v) != 1 for v in reference.values()):
        raise ValueError('Puerto Rico: invalid reference list')
    rows, changes = {}, []
    for code, fresh in sorted(values.items()):
        item = reference[code][0]
        # A dated vacancy still appears for Cataño. The October swearing-in
        # supersedes only this specific notice. A future change requires review.
        old_notice = (code == '72033' and item['name'] == 'Hiram Torres Montalvo'
                      and fresh in {'Vacante — elección especial 27 de sept. 2026',
                                    'Vacant — special election Sept 27, 2026'})
        if not old_notice and _key(fresh) != _key(item['name']):
            changes.append(code)
            continue
        rows[code] = [_entry(code, item['name'], item['title'], item['url'], day)]
    if changes:
        raise ValueError('波多黎各市长名录有变动，需核对县级代码 ' + ', '.join(changes[:10]))
    return {'rows':rows, 'sources':SOURCES, 'checked':day, 'rosterDate':'2026-07-29',
            'corrections':{'72033':'2026-10-17'}}


def refresh(previous, day):
    res = get(DIRECTORY, timeout=(7, 25),
              headers={'User-Agent':'CivicLedgerUS/1.0 (municipal directory)', 'Accept-Language':'es-PR,es;q=0.9'})
    res.raise_for_status()
    return _verify(previous, res.content.decode('utf8'), day)
