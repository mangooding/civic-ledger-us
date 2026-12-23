"""Localize reference names by state + place/county subdivision code.
Never attach officials to a jurisdiction by its translated label.
"""
from pathlib import Path
from datetime import date
from collections import defaultdict,Counter
import json,re
from xml.etree import ElementTree
from .county_names import WD, _simplify
from .municipal_minutes import key
from .http_client import get

ROOT=Path(__file__).resolve().parents[1]
SOURCES=['https://www.wikidata.org/wiki/Property:P774','https://www.wikidata.org/wiki/Wikidata:Licensing']
LABELS={'p3651000':'纽约市','p0644000':'洛杉矶市','p1714000':'芝加哥市','p1150000':'华盛顿特区','c15003':'檀香山市',
        'p0115136':'克兰顿市','p0111416':'卡莱拉市','p0138608':'杰米森市','p0146504':'梅普尔斯维尔镇','p0176080':'索斯比市',
        'p0667000':'旧金山市','p4260000':'费城市','p2507000':'波士顿市','p4865000':'圣安东尼奥市','p4835000':'休斯敦市',
        'p5363000':'西雅图市','p4819000':'达拉斯市','p0820000':'丹佛市','p0455000':'菲尼克斯市',
        'p5553000':'密尔沃基市','p1304000':'亚特兰大市','p1245000':'迈阿密市','p2622000':'底特律市','p4159000':'波特兰市',
        'p3601000':'奥尔巴尼市'}
def parse(content):
    # A SPARQL timeout can leave completed rows followed by a Java error.
    # Partial responses must not replace a published language table.
    root=ElementTree.fromstring(content)
    labels=defaultdict(list)
    for row in root[1]:
        code,name=[c[0].text for c in row]
        if code and name:labels[re.sub('[^0-9]','',code)].append(name)
    return labels

def build(geo,labels,day,previous=None):
    def get_label(lang,code):
        found=labels.get(lang,{}).get(code,[])
        return found[0].strip().replace('_',' ') if len(found)==1 else ''
    rows={}
    old=(previous or {}).get('rows',{})
    common=defaultdict(Counter)
    for tag,g in geo.items():
        code=tag[1:3]+tag[-5:]
        name=g['stem']
        valid={key(v) for v in [name,g['name'],*g.get('aliases',[])]}
        item=dict(old.get(tag,{}))
        en=get_label('en',code)
        if tag[0]!='c' and ((not en and not item) or key(re.split('[,(]',en)[0]) in valid):
            zh=_simplify(get_label('zh-hans',code) or get_label('zh',code))
            if zh and re.fullmatch(r'[\u3400-\u9fff·‧・\-\s]{1,36}',zh):
                item['zh']=zh
                common[key(name)][re.sub('镇区$|市$|镇$|村$','',zh)]+=1
            for lang in ['es','fr']:
                s=re.split(r' \(',get_label(lang,code))[0]
                if s and s!=name and len(s)<=95 and not re.search('[<>]',s):item[lang]=s
        if tag in LABELS:item['zh']=LABELS[tag]
        if item:rows[tag]=item
    for tag,g in geo.items():
        if 'zh' in rows.get(tag,{}):continue
        choices=common.get(key(g['stem']),{})
        if len(choices)==1 and sum(choices.values())>=2:
            label=next(iter(choices))
            if label:rows.setdefault(tag,{})['zh']=label
    if len(rows)<25000:raise ValueError('市镇多语地名出现异常缺失')
    return dict(checked=day,sources=SOURCES,rows=rows)

def refresh(previous,day):
    if previous and (date.fromisoformat(day)-date.fromisoformat(previous['checked'])).days<28:return previous
    geo=json.loads((ROOT/'data/municipal_geo.json').read_bytes())['rows']
    labels={}
    for lang in ('zh','zh-hans','fr','es','en'):
        q='SELECT ?fips ?label WHERE { ?item wdt:P774 ?fips ; rdfs:label ?label . FILTER(LANG(?label)="'+lang+'") }'
        try:
            r=get(WD,params={'query':q,'format':'xml'},timeout=(10,85),headers={'User-Agent':'CivicLedgerUS/1.0 (municipal labels)'})
            r.raise_for_status()
            labels[lang]=parse(r.content)
        except (ElementTree.ParseError,OSError,ValueError,IndexError):
            continue
    if not (labels.get('zh') or labels.get('zh-hans')):raise ValueError('中文地名表未刷新，保留原记录')
    data=build(geo,labels,day,previous)
    if len(labels)<5:data['warnings']=['部分语言地名表未刷新，保留已收录译名']
    return data
