"""Dated governing-body records. These do not certify current office.

MyTown (https://mytown.theboringparts.com, CC BY 4.0). Derived from the two
public tables, filtered for US city governing bodies with an attributable
source document. Attendance is not inferred from an entry in the document.
"""
import sys, re, unicodedata, json, tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from .http_client import get

ROOT=Path(__file__).resolve().parents[1]
BASE='https://huggingface.co/datasets/jazzypajamas/mytown-local-gov-meetings'
SITE='https://mytown.theboringparts.com'
FILES=['municipalities','officials']
ROLES={'Mayor':'mayor','Councilmember':'council','Commissioner':'council',
       'Alderman':'council','Trustee':'council','Selectman':'council','Board Member':'council',
       'Supervisor':'council','Vice Mayor':'deputy','Mayor Pro Tem':'deputy'}
BODY=re.compile(r'\b(?:(?:city|village|town(?:ship)?|borough|common|municipal) (?:council|commission|board)|board of (?:aldermen|selectmen|trustees|supervisors)|select ?board|council meeting)\b',re.I)
EXCLUDE=re.compile(r'\b(?:committee|joint|planning|development|school|library|education|zoning|housing|water|utility|utilities|airport|parks|fire|youth|retirement|hospital|advisory|trust fund|appeals|pension|sports|licens\w*|budget)\b',re.I)
BAD=re.compile(r'\b(?:vacant|interim vacancy|council|member|commission|city|county|resolution|office|department|action|board|motion|mayor|alderman|clerk|county|excused|unknown|session|regular|appointed|town|manager|staff|trustee|meeting|president|minutes|councilmember|absent|present|motion|vote|approved|second|consent|chief|district)\b',re.I)

def key(s):
    return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s.casefold().replace('saint ','st ')))

def extract(paths,day,geo):
    sys.path.insert(0,str(ROOT/'var'/'municipal_lib'))
    import duckdb
    cutoff=str(date.fromisoformat(day)-timedelta(days=365))
    with duckdb.connect(config={'threads':'2','memory_limit':'512MB','autoinstall_known_extensions':'false','autoload_known_extensions':'false'}) as con:
        items=con.execute("""SELECT a.name,a.state,o.name,o.role,o.body_name,o.last_seen_date,o.source_url
          FROM read_parquet(?) o JOIN read_parquet(?) a ON o.muni_id=a.id
          WHERE a.country='US' AND a.kind IN ('city','town') AND o.last_seen_date BETWEEN ? AND ?
            AND o.source_url LIKE 'https://%' AND o.role IS NOT NULL AND o.meeting_count>=2
          ORDER BY o.last_seen_date DESC, o.source_url,o.name""",
            [str(paths['officials']),str(paths['municipalities']),cutoff,day]).fetchall()
    lookup=defaultdict(set)
    for code,c in geo.items():
        if c.get('subordinate'):continue
        for name in (c['stem'],c['name'],*c.get('aliases',[])):
            lookup[(c['state'],key(name))].add(code)
    buckets=defaultdict(lambda:defaultdict(dict))
    for town,state,name,title,body,stamp,url in items:
        if not name or not body or not town or title not in ROLES:continue
        if not BODY.search(body) or EXCLUDE.search(body):continue
        if not urlsplit(url).hostname or re.search(r'[\s<>"\\]',url) or len(url)>1600:continue
        name=re.sub(r'\s+',' ',name.strip())
        if not re.fullmatch(r"[\w.'’\- ]{4,76}",name) or BAD.search(name) or any(s.isdigit() for s in name):continue
        if not 2<=len([s for s in name.split() if len(key(s))>1])<=5:continue
        muni=re.sub(r'^(?:City|Village|Town|Borough|Township) of ','',town,flags=re.I)
        ids=lookup[(state,key(muni))]
        if len(ids)!=1:continue
        code=next(iter(ids))
        if not re.fullmatch(r"[^<>\x00-\x1f]{1,110}",body):continue
        buckets[code][(stamp,url,body)][key(name)]=dict(name=name,role=ROLES[title],title=title,body=body,
            url=url,asOf=stamp,checked=day)
    rows={}
    for code,sessions in sorted(buckets.items()):
        # The latest one identifiable record per municipality, not a union
        # across election cycles. Do not pick one of two conflicting mayors.
        for group in sessions.values():
            if not 2<=len(group)<=60 or sum(r['role']=='mayor' for r in group.values())>1:continue
            rows[code]=list(group.values())
            break
    if len(rows)<120:raise ValueError('市镇会议数据覆盖异常')
    return {'checked':day,'sources':[SITE,BASE,'https://creativecommons.org/licenses/by/4.0/'],'rows':rows}

def refresh(previous,day):
    if previous and previous['checked']==day:return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    with tempfile.TemporaryDirectory(dir=ROOT/'var') as folder:
        paths={}
        for keyname in FILES:
            path=Path(folder)/(keyname+'.parquet')
            res=get(BASE+'/resolve/main/data/'+keyname+'.parquet',timeout=(10,55))
            res.raise_for_status()
            if not (res.content[:4]==b'PAR1' and res.content[-4:]==b'PAR1' and len(res.content)<50_000_000):
                raise ValueError('市镇会议数据文件格式异常')
            path.write_bytes(res.content)
            paths[keyname]=path
        return extract(paths,day,geo)
