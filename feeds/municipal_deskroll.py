"""Individual second sources in official municipal staff directories.

Only an exact, role-specific match in the right locality can renew a record.
A search miss is not a vacancy. A known page failing is always reported.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from urllib.parse import urlsplit, urljoin
from html import unescape
import time
import json
import re

from .municipal_mayor import ROOT, _plain, _key, _read, _package
from .http_client import issue

TITLES={
    'mayor':r'mayor',
    'tax_collector':r'(?:(?:town|village|city) )?(?:tax collector|receiver of taxes)',
    'board':r'(?:(?:town|township) )?(?:board member|supervisor)',
    'deputy_clerk':r'deputy (?:(?:town|village|city) )?clerk',
    'supervisor':r'(?:town(?:ship)? )?supervisor',
    'clerk':r'(?:(?:city|town|village|township) )?clerk(?![ /\u2013-]*(?:treas|of courts))',
    'treasurer':r'(?:(?:city|town|village|township) )?treasurer',
    'clerk_treasurer':r'(?:(?:city|town|village) )?clerk[ ,/&\u2013-]+(?:and )?treasurer',
    'assessor':r'(?:(?:sole|town|village|city) )?assessor',
    'attorney':r'(?:(?:town|village|city) )?attorney',
    'council':r'(?:(?:town|city) )?(?:council(?: ?(?:member|man|woman|or|person))?|alder(?:man|woman))',
}
BAD=r'\b(?:former|deputy|assistant|retired|interim|candidate|elect|resigned|acting|vacant|vice|late|past|historical|pro tem|previous)\b'

def clean(body):
    if body.startswith(b'%PDF'):return ''
    text=body.decode('utf8','replace')
    return _plain(re.sub(r'(?is)<(script|style|nav|noscript|footer)\b.*?</\1>', ' ',text)).replace('’',"'")


def reviewed_section(text,edition):
    """Scope an edition hash to one reviewed office block, excluding live widgets.

    Fail closed on ambiguous boundaries. Keep the page title, intervening
    role qualifiers, ward labels, and the entire block in the fingerprint.
    """
    if not edition or 'section' not in edition:return text
    heading,start,stop=edition['section']
    if not text.startswith(heading) or text.count(start)!=1:return ''
    tail=text.partition(start)[2]
    if not tail or tail.count(stop)!=1:return ''
    return heading+' '+start+tail.partition(stop)[0]+stop

def locate(text,unit,p,day=None):
    if p.get('district') or p['role'] not in TITLES or len(text)>230000:return ''
    if not re.search(r'(?<!\w)'+re.escape(unit)+r'(?!\w)',text,re.I):return ''
    name=p['name'].replace('’',"'")
    pieces=name.split()
    if len(pieces)<2:return ''
    variants=[name]
    if len(pieces)==3 and re.fullmatch(r'[A-Z]\.?',pieces[1]):
        variants+=[' '.join([pieces[0],i,pieces[2]]).replace('  ',' ') for i in ['',pieces[1][0],pieces[1][0]+'.']]
    pattern=r'(?<![\w-])(?:'+'|'.join(re.escape(v) for v in variants)+r')(?![\w-])'
    role=r'\b'+TITLES[p['role']]+r'\b'
    for hit in re.finditer(pattern,text,re.I):
        left=text[max(0,hit.start()-74):hit.start()]
        right=text[hit.end():hit.end()+72]
        bad=BAD.replace('deputy|','') if p['role']=='deputy_clerk' else BAD
        if p['role']=='clerk' and re.search(r'(?i)\b(?:senior|junior|court|records|account|billing|office) clerk\W*$',left):continue
        if re.search(bad,left[-31:]+' '+right[:22],re.I):continue
        if p['role']=='board' and re.search(r'(?i)(?:road|highway|parks|water|sewer|public works) supervisor\W*$',left):continue
        # Some councils keep previous terms on the same page as a newer roster.
        tail=text[hit.end():hit.end()+235]
        term=re.search(r'(?i)term expires[: ]+[^\n]{0,24}?\b(20\d{2})\b',tail)
        if term and int(term[1])<int(day[:4] if day else date.today().year):continue
        if p['role']=='clerk' and re.search(r'(?i)(?:court|justice|deputy|assistant) (?:town |village )?clerk\W*$',left):continue
        if p['role']=='supervisor' and re.search(r'(?i)(?:highway|water|sewer|park|maintenance) supervisor\W*$',left):continue
        if re.match(r'^[ ,]*(?:jr|sr|II|III|IV)\b',right,re.I):continue
        if re.search(r'(?:19\d\d|20(?:0\d|1\d|2[0-5]))\s*[-–]\s*202[0-5]\b',left+right):continue
        if re.search(role+r'(?: \(elected\))?[\s,:–-]*$',left,re.I) or re.match(r'[\s,:–-]*(?:title: )?'+role,right,re.I):
            return left[-33:]+hit[0]+right[:30]
    return ''

def subpages(url,body):
    host=urlsplit(url).hostname
    links={}
    for href,title in re.findall(r'(?is)<a\s[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',body.decode('utf8','replace')):
        title=_plain(title)
        if len(title)>65 or not re.search(r'\b(?:elected officials|directory|town board|board of trustees|town clerk|village clerk|mayor|supervisor|assessor|city council|city officials|town officials)\b',title,re.I):continue
        target=urljoin(url,unescape(href)).partition('#')[0]
        if not re.fullmatch(r'https://[a-zA-Z0-9./_?+%=&~-]{2,360}',target):continue
        if urlsplit(target).netloc!=host or url.rstrip('/')==target.rstrip('/'):continue
        if re.search('minute|planning|meeting|election|archive|elected-officials-20|calendar|news|event|agenda|histor|pdf|20[12][0-9]',target+' '+title,re.I):continue
        links[target]=0 if re.search(r'elected|directory|officials',title,re.I) else 1
    return sorted(links,key=lambda x:(links[x],len(x)))[:2]


def discover(day,previous,geo,until,reader):
    # Bound exploratory requests, keep failures separate from existing feeds.
    candidates=json.loads((ROOT/'data/desk_backlog.json').read_bytes())
    held={p['existing'] for group in previous['rows'].values() for p in group}
    ordered=sorted(candidates)
    limit=min(50,len(ordered))
    if not limit:return [],{}
    offset=(date.fromisoformat(day).toordinal()*50)%len(ordered)
    plan=(ordered+ordered)[offset:offset+limit]
    def scan(c):
        row=candidates[c]
        url=row['site']
        names=[p for p in row['records'] if p['existing'] not in held]
        if not names or not re.fullmatch(r'https://[a-z0-9.-]+\.gov/[\w./-]*',url,re.I):return [],'skipped'
        hits={}
        status='no_match'
        try:
            body=reader(url)
            for link in [url]+subpages(url,body):
                if link!=url:
                    time.sleep(.4)
                    body=reader(link)
                text=clean(body)
                for p in names:
                    if p['existing'] in hits:continue
                    passage=locate(text,geo[c]['stem'],p,day)
                    if (p['name'].casefold() in passage.casefold()
                            and not re.search(r'\b(?:deputy|interim|former|assistant|acting|vacancy|20[01]\d|202[0-5])\b',passage,re.I)):
                        hits[p['existing']]=dict(p,checked=day,reviewBy=until,url=link,currentOffice=True,corroborationOnly=True)
        except Exception as exc:status=issue(exc)
        return [(c,p)for p in hits.values()],('matched' if hits else status)
    from collections import Counter
    new=[]
    stats=Counter()
    with ThreadPoolExecutor(5)as pool:
        for people,result in pool.map(scan,plan):
            new+=people
            stats[result]+=1
    return new,dict(stats)


def review_hosts(old, seed, day):
    # A reordered source list is not a new edition. Revisit only flagged
    # hosts on another same-day build. Do not turn a refusal into a retry.
    if old.get('checked')!=day or set(old.get('sources',()))!=set(seed['sources']):
        return None
    if old.get('officeRetry')==day:
        return set()
    issues=defaultdict(list)
    for note in old.get('warnings',[]):
        issues[note.split(' ')[0]].append(note)
    return {host for host,notes in issues.items()
            if all(note.endswith(' (office review)') for note in notes)}


def refresh(previous,day,reader=_read):
    seed=json.loads((ROOT/'data/municipal_deskroll.json').read_bytes())
    if day==seed['checked']:return seed
    old=previous or seed
    retry=review_hosts(old,seed,day)
    if retry==set():return old
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    until=(date.fromisoformat(day)+timedelta(days=30)).isoformat()
    buckets=defaultdict(lambda:defaultdict(list))
    for c,g in seed['rows'].items():
        for p in g:buckets[urlsplit(p['url']).hostname][p['url']].append((c,p))
    last={(c,x['existing']):x for c,ps in old['rows'].items() for x in ps if x['reviewBy']>=day}
    for c,g in old['rows'].items():
        for p in g:
            if p.get('extra') and p['reviewBy']>=day:
                buckets[urlsplit(p['url']).hostname][p['url']].append((c,p))
    def worker(job):
        host,urls=job
        problems=[]
        output=[]
        blocked=False
        for url,group in urls.items():
            text=''
            reason='retained after host failure'
            if not blocked:
                try:
                    text=clean(reader(url))
                    reason='office review'
                except Exception as exc:
                    reason=issue(exc)
                    blocked=reason in ('HTTP 401','HTTP 403','HTTP 429','DirectoryAccessError')
            missing=False
            for c,p in group:
                if text and locate(text,geo[c]['stem'],p,day):
                    output.append((c,dict(p,checked=day,reviewBy=until)))
                else:
                    missing=True
                    if (c,p['existing']) in last:output.append((c,last[c,p['existing']]))
            if missing:problems.append(host+' '+group[0][0]+' ('+reason+')')
        return output,problems
    rows=defaultdict(list)
    warnings=[]
    if retry:
        retry.intersection_update(buckets)
        if not retry:return old
        for c,group in old['rows'].items():
            for p in group:
                if urlsplit(p['url']).hostname not in retry and p['reviewBy']>=day:
                    rows[c].append(p)
        warnings=[w for w in old.get('warnings',[]) if w.split(' ')[0] not in retry]
        buckets={host:urls for host,urls in buckets.items() if host in retry}
    with ThreadPoolExecutor(7) as pool:
        for output,problems in pool.map(worker,buckets.items()):
            for c,p in output:rows[c].append(p)
            warnings+=problems
    from .county_documents import download
    if retry:
        additions,exploration=[],old.get('exploration',{})
    else:
        additions,exploration=discover(day,old,geo,until,download if reader is _read else reader)
    for c,p in additions:rows[c].append(dict(p,extra=True))
    result=dict(_package(rows,day,warnings),sources=seed['sources'],exploration=exploration)
    if retry:result['officeRetry']=day
    if not rows:result['expired']=True
    return result
