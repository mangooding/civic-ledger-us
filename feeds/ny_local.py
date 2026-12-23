"""Municipal board records checked independently of the state directory."""
import re
from .municipal_mayor import _key, _plain

SOURCES = {
    's3604501176':'https://www.townofalexandriany.gov/town-board1.html',
    's3607175781':'https://www.tuxedogov.org/1253/Town-Board',
    's3600106211': 'https://berneny.gov/town-board/',
    'p3664452': 'https://www.sagaponackvillageny.gov/m/directory',
    'p3651110': 'https://villageofnicholsny.gov/post.php?pid=3',
    'p3630675': 'https://villageofgreenwichny.gov/government/officials-staff/',
}
REVIEWED = '2026-12-23'
# Only the board seats are asserted for Barbour and McMillan. The village
# directory and August meeting minutes assign the deputy title differently.
# https://www.sagaponackvillageny.gov/AgendaCenter/ViewFile/Minutes/_08192026-240
ALEXANDRIA={'Brent Sweet':2026,'Shawn Thomas':2028,'Timothy Davidson':2027,'Dale Hunneyman':2027,'Chris Vaphiadis':2028}
ROSTERS = {
    's3604501176': [
        ('Brent Sweet','supervisor','Town Supervisor'),
        ('Shawn Thomas','deputy','Deputy Supervisor'),
        ('Timothy Davidson','council','Town Board Member / Director of Finance'),
        ('Dale Hunneyman','council','Town Board Member'),
        ('Chris Vaphiadis','council','Town Board Member'),
    ],
    's3607175781': [
        ('Dave McMillen','supervisor','Town Supervisor'),
        *((n,'council','Councilmember') for n in ('Chris Kasker','Deirdre Murphy','Adam Eirand','John Sandak')),
    ],
    's3600106211': [
        ('Joseph Giebelhaus','supervisor','Town Supervisor'),
        ('Thomas Doolin','deputy','Deputy Town Supervisor'),
        *((n,'council','Town Council Member') for n in (
            'Scott Duncan','Brian Bunzey','Melanie la Cour','Casey Miller')),
    ],
    'p3664452': [
        ('William F. Tillotson','mayor','Mayor'),
        *((n,'board','Village Trustee') for n in (
            'William Barbour','Carrie Thayer Crowley','Mark Landis','David McMillan Jr.')),
        ('Rosemarie Cary Winchell','clerk_treasurer','Clerk/Treasurer'),
        ('Abbie E. Dermody','deputy_clerk','Deputy Clerk'),
    ],
    'p3651110': [
        ('Lesley Pelotte','mayor','Mayor'),
        ('Steve Varga','board','Village Trustee / Deputy Mayor'),
        *((n,'board','Village Trustee') for n in ('Ray Thetga Jr','Bryant Myers','Ann Hill')),
    ],
    'p3630675': [
        ('Amanda Beekmann Hurley','mayor','Mayor'),
        ('Kyle Vandewater','board','Village Trustee / Deputy Mayor'),
        *((n,'board','Village Trustee') for n in ('Donna Frank Moore','Allison Esker','Willy Grimmke')),
        ('Jane Dowling','clerk','Village Clerk'),
        ('Michele Graham','deputy_clerk','Deputy Clerk'),
        ('Rachel Clothier','treasurer','Treasurer'),
        ('Andrew Kelly','attorney','Village Attorney'),
        ('Robert Danko','police_chief','Police Chief'),
    ],
}


def parse(code,raw_bytes,day):
    text=_key(_plain(re.sub(r'<(script|style|noscript)\b.*?</\1>', ' ',
                            raw_bytes.decode('utf-8-sig'),flags=re.S|re.I)))
    result=[]
    for name,role,title in ROSTERS[code]:
        token=_key(name)
        if code=='s3604501176':
            section=text.partition('membersoftheboard')[2].partition('dutiesofthetownboard')[0]
            label=_key(title.split(' / ')[-1]) if name in ('Brent Sweet','Shawn Thomas','Timothy Davidson') else ''
            ok=token+label+'termexpiresdecember31'+str(ALEXANDRIA[name]) in section
        elif code=='s3607175781':
            ok=bool(re.search(token+r'.{0,48}?'+_key(title),text))
        elif code=='s3600106211':
            prefix={'supervisor':'supervisor','deputy':'deputysupervisor','council':'councilmember'}[role]
            ok=prefix+token in text
        elif code=='p3651110':
            prefix='mayor' if role=='mayor' else 'deputymayor' if 'Deputy' in title else 'trustee'
            ok=prefix+token in text
        elif code=='p3664452' and role=='board':
            ok=token+'trustee' in text or token+'deputymayor' in text
        elif code=='p3630675' and role=='board':
            section=text.partition('villagetrustees')[2].partition('villageofgreenwich')[0]
            ok=token in section and ('Deputy' not in title or token+'deputymayor' in section)
        elif code=='p3630675' and role=='police_chief':
            ok='chief'+token+'police' in text
        else:
            ok=token+_key(title) in text
        if not ok:raise ValueError('Municipal board changed '+code)
        result.append(dict(name=name,title=title,role=role,url=SOURCES[code],checked=day))
        if code=='s3604501176':result[-1]['end']=str(ALEXANDRIA[name])+'-12-31'
    return result
