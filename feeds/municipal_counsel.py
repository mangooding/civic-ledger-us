"""New York assessors with a reviewed state record and current local evidence."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
import re
from .municipal_mayor import Directory,_plain,_key,_package,_read
from .municipal_direct import page

COUNTY='https://www.cattco.gov/real-property-and-gis'
LIST='https://maps.cattco.org/taxes/assessors.php'
DIRECT={
 's3603711572':('https://townofbyronny.gov/assessors-office/','Louise Passarell','Louise Passarell Town Assessor'),
 's3603719719':('https://www.townofdarienny.gov/departments/assessor','Deborah Conti','Deborah Conti Assessor'),
 's3606539804':('https://townofkirkland.gov/assessor-receiver-of-taxes/','Nina Wallace','Nina Wallace Assessor'),
 's3608732765':('https://townofhaverstraw.gov/assessor.html','Harley McNally','Harley McNally Assessor'),
 's3609130444':('https://greenfieldny.gov/departments/assessor/','Lorraine Fiorino','Lorraine Fiorino Assessor'),
}
URL={'Cattaraugus':COUNTY,**{k:v[0]for k,v in DIRECT.items()}}

def text(raw):
    return _key(_plain(re.sub(r'(?is)<(script|style|nav|header|footer|noscript|iframe|form|svg)\b.*?</\1>|<!--.*?-->',' ',raw.decode('utf-8','replace'))))

def shared(d,raw,contracts):
    doc=text(raw)
    intro='thecountyprovidesassessingservicesforthetownsof'
    staff=doc.partition('realpropertygisstaff')[2]
    members=doc.partition(intro)[2].partition('viewourhoursinthesetowns')[0]
    if 'elizabethlerowassessor' not in staff or not members:raise ValueError('staff or contract changed')
    # Only the shared service explicitly listed on both county pages. The
    # assessment roll can end in 89 for a town which includes a village.
    group=[]
    for section in re.split(r'<h2[^>]*>',contracts.decode('utf-8','replace'),flags=re.I):
        if '>County Assessor<' not in section:continue
        head=_plain(section.split('</h2>')[0])
        label=re.sub(r'(?: \(Town\))? \d{6}$','',head)
        code=d.match('NY',label,'town','Cattaraugus')
        if code and _key(label)in members:group.append((label,code))
    if len(group)!=21 or len(set(c for _,c in group))!=21:raise ValueError('review contract')
    if ''.join(_key(label)for label,_ in group)!=members.replace('townof','').replace('andsalamanca','salamanca').replace('andyorkshire','yorkshire'):
        raise ValueError('service list changed')
    return [(code,'Elizabeth Lerow','County Assessor — shared assessment service')for _,code in group]

def refresh(previous,day,reader=None):
    old=previous or {}
    if old.get('checked')==day:return old
    d=Directory(day)
    warnings=[]
    cutoff=(date.fromisoformat(day)-timedelta(days=30)).isoformat()
    def fetch(key):
        if key=='Cattaraugus':
            service=reader or _read
            return shared(d,service(COUNTY),service(LIST))
        url,name,witness=DIRECT[key]
        if _key(witness) not in text((reader or page)(url)):return []
        return [(key,name,'Town Assessor')]
    with ThreadPoolExecutor(4)as pool:
        jobs={k:pool.submit(fetch,k)for k in URL}
        for label,job in jobs.items():
            try:
                group=job.result()
                if not group:warnings.append(label+' roster changed')
                for code,name,title in group:
                    p=d.add(code,name,'assessor',title,URL[label])
                    if p:p.update(corroborationOnly=True,currentOffice=True)
            except Exception as exc:
                warnings.append(label+' ('+type(exc).__name__+')')
                for c,ps in old.get('rows',{}).items():
                    for p in ps:
                        if p['url']==URL[label] and p['checked']>=cutoff:d.rows[c].append(p)
    result=dict(_package(d.rows,day,warnings),sources=[*URL.values(),LIST])
    if not d.rows:result['expired']=True
    return result
