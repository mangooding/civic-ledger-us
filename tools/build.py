"""Build a self-contained local page from the checked-in assets. Python 3.10+."""
import json, base64, pathlib, re, gzip
root=pathlib.Path(__file__).resolve().parents[1]
def read(f):return (root/f).read_text('utf8')
def b64(f):return base64.b64encode((root/f).read_bytes()).decode()
def seed():
    """Assemble the first public snapshot offline, without a local account export."""
    import localities, municipal
    data=json.loads(read('data/national.json'))
    data['news']=[]
    data['counties']={k:localities.load_part(k) for k in localities.PARTS}
    data['municipal']={k:municipal.load_part(k) for k in municipal.PARTS}
    checked=data['meta']['checked']
    for k,part in data['counties'].items():checked['county_'+k]=part['checked']
    checked['municipal_geo']=data['municipal']['geo']['checked']
    checked['municipal_people']=max(data['municipal'][k]['checked'] for k in municipal.SOURCES)
    return data
# Convert the Albers USA TopoJSON state polygons to reusable SVG path strings.
topo=json.loads(read('data/states-albers-10m.json'))
sx,sy=topo['transform']['scale']
ox,oy=topo['transform']['translate']
arcs=[]
for a in topo['arcs']:
    x=y=0
    pts=[]
    for dx,dy in a:
        x+=dx
        y+=dy
        pts.append(f'{ox+x*sx:.1f},{oy+y*sy:.1f}')
    arcs.append(pts)
def ring(seq):
    pts=[]
    for i in seq:
        a=arcs[i] if i>=0 else arcs[~i][::-1]
        pts.extend(a[1:] if pts else a)
    return 'M'+' '.join(pts)+'Z'
shapes={}
for z in topo['objects']['states']['geometries']:
    polys=z['arcs'] if z['type']=='MultiPolygon' else [z['arcs']]
    shapes[z['properties']['name']]=''.join(ring(r) for p in polys for r in p)
# The two local MIT-licensed r160 modules are inlined for offline file:// use.
three=read('assets/three.module.js')
body,names=three.rsplit('export {',1)
exports=','.join((x.split(' as ')[-1]+':'+x.split(' as ')[0]) for v in names.split('}')[0].split(',') if (x:=v.strip()))
orbit=read('assets/OrbitControls.js').split('export { OrbitControls')[0]
orbit=re.sub(r"import\s*{(.*?)}\s*from 'three';", r'const {\1}=THREE;', orbit, count=1, flags=re.S)
vendor='/*\n'+read('assets/THREE-LICENSE.txt')+'\n*/\nconst THREE=(()=>{'+body+'\nreturn {'+exports+'}})();\nconst OrbitControls=(()=>{'+orbit+'\nreturn OrbitControls})();'
def script(s):return '<script>\n'+s.replace('</script','<\\/script')+'\n</script>\n'
def frontend(name,public_site):
    source=read('src/'+name+'.js')
    if not public_site:return source
    source=re.sub(r'(?ms)^// local-only:start\n.*?^// local-only:end(?:\n|$)','',source)
    if '// local-only:' in source:raise ValueError('Unbalanced local code markers')
    return source

def render(data,*,public_site=False,watch=None):
    if data.get('municipal'):
        import municipal
        data=municipal.public(data)
    # The inaugural committee roster supplies dated evidence for former members.
    if watch is None:
        from feeds.office_watch import package
        watch=package(data['meta']['date'])
    data=dict(data,officeWatch=watch,pastCommittees=json.loads(read('data/committees.json')))
    # Compress local rosters for the standalone build, then parse them as data.
    regional={k:data.pop(k) for k in ('counties','municipal') if k in data}
    payload=json.dumps(regional,ensure_ascii=False,separators=(',',':')).encode()
    archive=base64.b64encode(gzip.compress(payload,compresslevel=4,mtime=0)).decode('ascii')
    del payload,regional
    loader="""(async()=>{
const packed=document.getElementById('regional')
const bytes=Uint8Array.from(atob(packed.textContent),x=>x.charCodeAt(0))
packed.remove()
const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))
Object.assign(DB,await new Response(stream).json())
"""
    after="""\n})().catch(error=>{
document.querySelector('main').textContent='无法加载名录，请用新版浏览器打开。 / Unable to load the directory. Use a recent browser.'
console.error(error)
})"""
    out='''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>公职图谱 · Civic Ledger US</title>
<link rel="icon" href="data:image/svg+xml;base64,'''+b64('assets/mark.svg')+'''">
<style>:root{--vista:url(data:image/webp;base64,'''+b64('assets/washington.webp')+''')}'''+read('src/style.css').replace('url(washington.webp)','var(--vista)')+read('src/relations.css')+read('src/chains.css')+read('src/counties.css')+read('src/towns.css')+read('src/watch.css')+'''</style></head>
<body><header id="top"></header><main><p class="empty">公职图谱　·　Civic Ledger US</p></main><script type="application/octet-stream" id="regional">'''+archive+'''</script><footer></footer>
<dialog id="detail"></dialog><dialog id="lookup"></dialog>
'''+script('const DB='+json.dumps(dict(data,shapes=shapes),ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')+';\nconst mark='+json.dumps(read('assets/mark.svg'))+';')+script(vendor)+script(loader+'\n'.join(frontend(f,public_site) for f in ['i18n','app','county-data','town-data','views','connections','relations','chains','counties','towns','watch','plaza','events'])+after)+'</body></html>'
    return out.encode("utf8")
if __name__=='__main__':
    import sys
    sys.path.insert(0,str(root))
    import portal
    portal.initialize()
    with portal.database(True) as db:
        data=portal.current(db)
        portal.publish_files(data)
    print('index.html',data['meta']['date'],sum(len(data[k]) for k in ('congress','governors','federal')))
