"""Dated checks of six village boards. A changed name or role requires review."""
import re
from .municipal_mayor import _key, _plain, _read

SOURCES = {
    'p3620698': 'https://www.dobbsferry.gov/board-trustees',
    'p3624295': 'https://www.elmsford.gov/m/directory',
    'p3632710': 'https://www.hastingsgov.org/295/Board-of-Trustees',
    'p3649506': 'https://www.villageofnassau.gov/board-of-trustees/',
    'p3673176': 'https://www.tarrytownny.gov/1681/Village-Trustees',
    'p3678465': 'https://www.washingtonville-ny.gov/elected-officials/',
}
NASSAU_MAYOR = 'https://www.villageofnassau.gov/mayor/'
# The board page still labels two seats with the old 2026 term. Both
# incumbents led the March 18 count for the two available seats.
NASSAU_ELECTION = 'https://www.villageofnassau.gov/final-results-2026-village-election/'
REVIEWED = '2026-12-23'
# Deputy mayors occupying a trustee seat count once, on the village board.
BOARDS = {
    'p3620698': ('Christy Knell', 'Jessica Galen',
                 ('Donna Assumma','Nitin Gupta','Michael Patino','Matt Rosenberg','Laura Rothrock')),
    'p3624295': ('Robert Williams','Nelson Lopez',
                 ('Robert Caralyus','Marlies Dorio','David Signor')),
    'p3632710': ('Thomas Drake',None,
                 ('Morgen Fleisig','Douglass Alligood','Samantha Merton','Malaika Sundberg')),
    'p3649506': ('Robert W. Valenty','Gaetano J. Forte, III',
                 ('Charles Collins','Richard Elder','Ryan Bush')),
    'p3673176': ('Karen G. Brown','Rebecca McGovern',
                 ('Kenny Herzog','David T. Kim','Thomas Mitchell','Effie Phillips-Staley','Paul J. Rinaldi')),
    'p3678465': ('Tom DeVinko',None,
                 ('Donna Jacaruso','Susan Walski','Steve Presser','Vernon Coleman')),
}


def _records(code,day):
    mayor,deputy,trustees=BOARDS[code]
    link=SOURCES[code]
    rows=[dict(name=mayor,role='mayor',title='Mayor',checked=day,
               url=NASSAU_MAYOR if code=='p3649506' else link)]
    if deputy:
        rows.append(dict(name=deputy,role='board',title='Village Trustee / Deputy Mayor',url=link,checked=day))
    rows.extend(dict(name=name,role='board',title='Village Trustee',url=link,checked=day) for name in trustees)
    return rows


def _visible(raw):
    html=raw.decode('utf-8-sig')
    return _key(_plain(re.sub(r'<(script|style|noscript)\b.*?</\1>', ' ',html,flags=re.S|re.I)))


def parse(code,raw_bytes,day):
    text=_visible(raw_bytes)
    rows=_records(code,day)
    for person in rows:
        name=_key(person['name'])
        if code=='p3649506':
            if person['role']=='mayor':continue
            matched='trustee'+name in text
            if 'Deputy Mayor' in person['title']:
                matched=matched and 'deputymayor' in text.split('trustee'+name,1)[1].split('trustee',1)[0][:165]
        else:
            role='mayor' if person['role']=='mayor' else 'deputymayor' if 'Deputy Mayor' in person['title'] else 'trustee'
            if role=='trustee' and code in ('p3620698','p3624295'):role='villagetrustee'
            matched=(role+name if code=='p3678465' else name+role) in text
        if not matched:raise ValueError('Village roster changed '+code)
    if code=='p3649506':
        mayor=_visible(_read(NASSAU_MAYOR))
        if 'mayor' not in mayor or 'robertwvalentytermending2027' not in mayor:
            raise ValueError('Nassau mayor requires review')
    return rows
