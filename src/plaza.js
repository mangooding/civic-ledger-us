function mountPlaza(root,focusID){
 const groups=['exec','senate','house','court','local']
 const colors={D:'#345eac',R:'#bd4049',I:'#c28c2e','':'#485765'}
 const data=Object.fromEntries(groups.map(g=>[g,people.filter(p=>p.group===g)]))
 const focus=who[focusID], region=countyById.get(focus?.county||params.fips)
 // Reused DC and territory IDs retain their original person records.
 const keepCounty=params.fips&&!params.town&&region?.members.some(p=>p.id===focusID)
 const town=keepCounty||typeof townById==='undefined'?null:
  townByPerson.get(focusID)||townById.get(focus?.town)||townById.get(params.town)
 const localZone=town||(region?.members.length?region:null)
 if(localZone)data.local=localZone.members
 const localIDs=new Set(data.local.map(p=>p.id))
 const townName=town?h(muText(town)):''
 const localName=town?townName:localZone?h(coText(localZone)):''
 const zoneLabel=g=>localZone&&g==='local'?localName:bi(g)
 const withOffice=p=>personName(p)+(town&&localIDs.has(p.id)?`<small>${h(muPosition(p))}</small>`:'')
 const emptyTown=tr('暂无核实的任职记录','No verified officeholders yet','Sin cargos verificados','Aucun titulaire vérifié')
 const party=p=>Object.hasOwn(colors,p.party)?p.party:''
 const byId=new Map(), actors=[]
 let selected=null,active='',destroyed=false
 const mode=tr('按党派着色 · 人物为示意模型','Party colors · Illustrative figures','Por partido · Figuras ilustrativas','Couleur du parti · Figurines illustratives')
 const unknown=tr('未标注','Unspecified','Sin indicar','Non précisé')
 const title=tr('国会山','Capitol Hill','Colina del Capitolio','Colline du Capitole')
 const go=tr('查看名录','Directory','Directorio','Annuaire')
 const pick=(g)=>`<button type="button" data-zone="${g}"><span>${zoneLabel(g)}</span><b>${data[g].length}</b></button>`
 const composition=g=>['D','R','I',''].map(k=>{
  const n=data[g].filter(p=>party(p)===k).length
  return n?`<span title="${k?t(k):unknown}"><i class="pz-dot" style="background:${colors[k]}"></i>${n}</span>`:''
 }).join('')
 const control=(id,key,d)=>`<button type="button" data-pz="${id}" aria-label="${t(key)}" title="${t(key)}"><svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${d}"/></svg></button>`
 root.innerHTML=`<section class="us-model" aria-label="${t('plaza')}">
 <style>
 .us-model{position:absolute;inset:0;background:radial-gradient(ellipse at 58% 38%,#fcf9eb 0%,#e4e8de 56%,#c8d8d6 100%);overflow:hidden;color:#172f4e;font:14px/1.28 system-ui,"Microsoft YaHei",sans-serif;isolation:isolate}
 .us-model *{box-sizing:border-box}
 .us-model canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab;position:absolute;inset:0}
 .us-model button{display:inline-flex;text-align:left;color:inherit;background:none;min-height:0;align-items:center;justify-content:center;gap:8px;padding:6px 11px;font:inherit;font-weight:600;cursor:pointer;border:0;border-radius:6px;transition:background-color .2s}
 .us-model small{display:block;color:inherit;opacity:.77;font:11px/1.35 system-ui,sans-serif}
 .us-model button:hover,.us-model button:focus-visible{background:#ecf0f2}
 .us-model button:focus-visible{outline:3px solid #b97a30}
 .us-model .pz-floating{position:absolute;background:#fffdf6f5;padding:6px;border:1px solid #1f35451d;border-radius:12px;box-shadow:0 4px 20px #13394e17,0 1px 2px #142e4d12}
 .us-model .pz-tools{right:20px;top:20px;display:grid;gap:2px}
 .us-model .pz-tools button{width:35px;height:35px;padding:5px}
 .us-model .pz-tools [aria-pressed=true]{background:#193653;color:#fff}
 .us-model .pz-note{left:20px;top:20px;padding:14px 17px;pointer-events:none;max-width:min(320px,70vw)}
 .us-model .pz-note strong{display:block;font:700 21px/1.1 Georgia,SimSun,serif}
 .us-model .pz-note strong,.us-model .pz-detail{overflow-wrap:anywhere}
 .us-model .pz-note .pz-town{display:flex;align-items:center;gap:7px;margin:6px 0;font-size:12px}
 .us-model .pz-note .pz-has-head::before{content:"";width:10px;height:10px;border:2px solid #be8922;border-radius:50%}
 .us-model .pz-note strong span{font:normal 12px system-ui;color:#657275;padding-left:8px}
 .us-model .pz-note p{margin:7px 0;font-size:12px;color:#455969}
 .us-model .pz-key{display:flex;flex-wrap:wrap;gap:8px;font-size:11px}
 .us-model .pz-key i,.us-model .pz-dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px}
 .us-model .pz-nav{bottom:max(18px,env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);display:flex;align-items:stretch;justify-content:center;white-space:nowrap;gap:3px}
 .us-model .pz-nav button[aria-pressed=true]{background:#142e4d;color:white}
 .us-model .pz-nav button b,.us-model .pz-label b{font:700 16px Georgia,serif;opacity:.76}
 .us-model .pz-nav button{border:1px solid #132d470a}
 .us-model [data-zone=local]>span{max-width:clamp(100px,18vw,245px);white-space:normal;overflow-wrap:anywhere}
 .us-model .pz-nav em{display:none}
 .us-model .pz-label{position:absolute;left:0;top:0;white-space:nowrap;border:1px solid #9f907647;background:#fffdf5f5;box-shadow:0 2px 5px #142e4d26;line-height:1.2;font-size:13px;padding:5px 9px;transform:translate(-50%,-100%);border-radius:6px;z-index:1}
 .us-model .pz-label:after{position:absolute;left:50%;bottom:-5px;content:"";width:10px;height:10px;background:inherit;transform:translateX(-50%) rotate(45deg);box-shadow:2px 2px 2px #142e4d19}
 .us-model .pz-label small{font-size:10px}
 .us-model .pz-label b{display:none}
 .us-model .pz-label:hover,.us-model .pz-label[aria-pressed=true]{background:#142e4d;color:#fff}
 .us-model .pz-tip{position:absolute;background:#142e4d;color:#fff;padding:8px 13px;font-size:13px;border-radius:6px;box-shadow:0 4px 15px #142e4d30;white-space:nowrap;transform:translate(-50%,-100%);pointer-events:none;z-index:2}
 .us-model .pz-tip small{margin-left:13px}
 .us-model .pz-tip{max-width:calc(100% - 10px);white-space:normal;overflow-wrap:anywhere}
 .us-model [hidden]{display:none!important}
 .us-model .pz-floating{z-index:3}
 .us-model .pz-detail{left:20px;bottom:24px;display:flex;gap:3px;align-items:center}
 .us-model .pz-detail button:first-child{padding:7px 10px;background:#142e4d;color:white}
 .us-model .pz-detail button:last-child{font-size:20px;font-weight:400}
 .us-model .pz-detail button:first-child:hover{background:#2d5071}
 .us-model .pz-detail .pz-visit{display:block;padding:7px 10px;background:#142e4d;color:white;border-radius:6px;text-decoration:none;font-weight:600}
 .us-model .pz-detail .pz-visit:hover{background:#2d5071}
 .us-model .pz-detail.pz-municipal{max-width:min(420px,calc(100% - 20px));bottom:104px}
 .us-model .pz-municipal .netQuick{white-space:normal;max-width:35%;overflow-wrap:anywhere}
 .us-model .pz-municipal .netQuick svg{flex:none}
 .us-model .pz-fallback{position:absolute;inset:0 0 90px;padding:24px;overflow:auto}
 .us-model .pz-fallback strong{display:block;margin:0 0 15px}
 .us-model .pz-fallback article{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:24px}
 .us-model .pz-fallback button{background:#fffdf5;border-bottom:3px solid var(--party);font-size:13px}
 @media(max-width:1220px){.us-model .pz-detail{bottom:99px}}
 @media(max-width:880px),(max-height:560px){
 .us-model .pz-note{left:10px;top:10px;padding:9px 12px;max-width:calc(100% - 86px)}
 .us-model .pz-note strong{font-size:16px}.us-model .pz-note strong span{font-size:10px}
 .us-model .pz-note p{font-size:10px;margin:4px 0}
 .us-model .pz-tools{right:10px;top:10px;padding:4px;gap:0}
 .us-model .pz-tools button{width:31px;height:31px}
 .us-model .pz-nav{width:calc(100% - 18px);bottom:max(10px,env(safe-area-inset-bottom));max-width:650px;gap:1px;padding:4px}
 .us-model .pz-nav button{font-size:11px;flex:1;flex-direction:column;gap:3px;text-align:center;line-height:1.2;padding:6px 0;white-space:normal;overflow-wrap:anywhere}
 .us-model .pz-nav button small{display:none}
 .us-model .pz-nav [data-zone=local]>span{max-width:100%;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
 .us-model .pz-label{font-size:11px;padding:4px 7px;gap:4px}
 .us-model .pz-label small,.us-model .pz-label b{display:none}
 .us-model .pz-detail{bottom:88px;left:10px;max-width:calc(100% - 20px)}
 .us-model .pz-detail button:first-child{overflow-wrap:anywhere}
 }
 @media(max-height:520px){.us-model .pz-note{display:none}.us-model .pz-nav{max-width:570px}.us-model .pz-nav button{flex-direction:row}.us-model .pz-detail,.us-model .pz-detail.pz-municipal{bottom:auto;top:8px;max-width:calc(100% - 90px)}}
 .us-model.pz-index .pz-nav{display:grid;grid-template-columns:1fr;gap:0;padding:5px 12px}
 .us-model.pz-index .pz-nav button{display:grid;grid-template-columns:1fr auto 36px;text-align:left;align-items:center;min-height:clamp(36px,5.6dvh,57px);font-size:13px;gap:10px;border:0;border-radius:0}
 .us-model.pz-index .pz-nav button+button{border-top:1px solid #142e4d1c}
 .us-model.pz-index .pz-nav button b{text-align:right}
 .us-model.pz-index .pz-nav em{display:flex;gap:10px;font:12px system-ui;font-variant-numeric:tabular-nums}
 .us-model.pz-index .pz-nav em span{display:flex;align-items:center}
 .us-model.pz-index .pz-nav .pz-dot{width:7px;height:7px}
 .us-model.pz-index .pz-nav button small{display:block;font-size:10px}
 </style>
 <canvas aria-label="${t('drag')}"></canvas>
 <div class="pz-marks">${groups.map(pick).join('')}</div><div class="pz-tip" hidden></div>
 <div class="pz-floating pz-note"><strong><b>${title}</b><span>${asof.replaceAll('-','.')}</span></strong><p>${t('drag')}</p>
 ${town?`<div class="pz-town${town.leaders.length?' pz-has-head':''}" hidden>${!town.members.length?emptyTown:tr('负责人','Leaders','Autoridades','Responsables')+' '+town.leaders.length+' · '+tr('议会成员','Council members','Concejales','Conseillers')+' '+town.council.length}</div>`:''}
 <div class="pz-key" title="${mode}">${['D','R','I',''].map(k=>`<span><i style="background:${colors[k]}"></i>${k?t(k):unknown}</span>`).join('')}</div></div>
 <div class="pz-floating pz-tools">
 ${control('plus','zoomIn','M5 12h14M12 5v14')}${control('minus','zoomOut','M5 12h14')}
 ${control('reset','reset','M3 4v6h6M3 10A9 9 0 1 1 4 17')}
 ${control('toggle','labels','M3 4h18v13h-7l-4 4v-4H3zM7 9h10M7 12h6')}</div>
 <div class="pz-floating pz-nav">${groups.map(pick).join('')}</div>
 <div class="pz-floating pz-detail" hidden></div></section>`
 const el=root.querySelector('.us-model'), $=s=>el.querySelector(s), canvas=$('canvas')
 const tip=$('.pz-tip'), detail=$('.pz-detail'), toggle=$('[data-pz=toggle]')
 for(const btn of el.querySelectorAll('.pz-nav [data-zone]'))btn.lastElementChild.insertAdjacentHTML('beforebegin','<em>'+composition(btn.dataset.zone)+'</em>')
 let renderer
 try{
  renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:true,powerPreference:'low-power'})
 }catch{
  // Keep the complete roster accessible in browsers without hardware acceleration.
  const roster=document.createElement('div')
  roster.className='pz-fallback'
  const order=town?['local',...groups.filter(g=>g!=='local')]:groups
  roster.innerHTML=`<strong>${tr('此设备未启用 WebGL，请按分区浏览人物。','WebGL unavailable. Explore each group below.','WebGL no disponible. Elige un grupo.','WebGL indisponible. Choisissez un groupe.')}</strong>`+order.map(g=>{
   const municipal=town&&g==='local'
   const heading=municipal?muLink(town):zoneLabel(g)
   const seats=data[g].map(p=>`<button data-pid="${p.id}" style="--party:${colors[party(p)]}"><span>${withOffice(p)}</span></button>`).join('')
   return `<h3 id="pz-${g}">${heading} · ${data[g].length}</h3><article>${seats||(municipal?emptyTown:'')}</article>`
  }).join('')
  for(const node of el.querySelectorAll('canvas,.pz-tools,.pz-note,.pz-marks'))node.remove()
  el.append(roster)
  el.onclick=e=>{
   const b=e.target.closest('button')
   if(b?.dataset.pid)showPerson(b.dataset.pid)
   if(b?.dataset.zone)roster.scrollTop=$('#pz-'+b.dataset.zone).offsetTop-6
  }
  if(focusID)for(const b of roster.querySelectorAll('button'))if(b.dataset.pid===focusID)b.focus()
  return ()=>el.remove()
 }
 const T=THREE, V=T.Vector3, scene=new T.Scene(), camera=new T.OrthographicCamera(-100,100,70,-70,.5,700)
 const controls=new OrbitControls(camera,canvas)
 controls.minZoom=.68; controls.maxZoom=18; controls.minPolarAngle=.17; controls.maxPolarAngle=1.28
 controls.zoomToCursor=true; controls.screenSpacePanning=false
 const small=innerWidth<700
 renderer.setPixelRatio(Math.min(devicePixelRatio||1,small?2.3:2))
 renderer.shadowMap.enabled=true; renderer.shadowMap.type=T.PCFSoftShadowMap
 renderer.shadowMap.autoUpdate=false; renderer.shadowMap.needsUpdate=true
 scene.add(new T.HemisphereLight(0xfffefa,0xb2ac9d,1.78))
 const sun=new T.DirectionalLight(0xffecd2,2.05)
 sun.position.set(-70,140,96);sun.castShadow=true
 const sd=small?1024:2048
 sun.shadow.mapSize.set(sd,sd)
 Object.assign(sun.shadow.camera,{left:-100,right:100,top:96,bottom:-92,near:1,far:350})
 sun.shadow.normalBias=.06;sun.shadow.bias=-.00019
 scene.add(sun)
 const cool=new T.DirectionalLight(0xbce0ff,.5)
 cool.position.set(1,1,-2);scene.add(cool)
 // Each geometry is instanced once, including miniature figures and the porticoes.
 const batches=new Map(),dummy=new T.Object3D()
 const matrix=(key,geo,x,y,z,w,h,d,c,rx=0,ry=0,rz=0)=>{
  if(!batches.has(key))batches.set(key,{geo:geo(),instances:[]})
  dummy.position.set(x,y,z);dummy.scale.set(w,h,d);dummy.rotation.set(rx,ry,rz)
  dummy.updateMatrix(); batches.get(key).instances.push([dummy.matrix.clone(),c])
 }
 const box=(x,y,z,w,h,d,c,ry=0,rz=0,rx=0)=>matrix('box',()=>new T.BoxGeometry(),x,y,z,w,h,d,c,rx,ry,rz)
 const cyl=(x,y,z,r,h,c,ratio=1,n=12,ry=0)=>matrix('c'+n+'-'+ratio,()=>new T.CylinderGeometry(ratio,1,1,n),x,y,z,r,h,r,c,0,ry)
 const ball=(x,y,z,r,h,c,d=r,n=0)=>matrix('v'+n,()=>new T.DodecahedronGeometry(1,n),x,y,z,r,h,d,c)
 const line=(a,b,r,c,n=6)=>{
  const p=new V(...a),q=new V(...b),v=q.clone().sub(p),mid=q.lerp(p,.5)
  dummy.quaternion.setFromUnitVectors(new V(0,1,0),v.clone().normalize())
  matrix('c'+n+'-1',()=>new T.CylinderGeometry(1,1,1,n),mid.x,mid.y,mid.z,r,v.length(),r,c,...dummy.rotation.toArray().slice(0,3))
 }
 const ring=(x,y,z,r,tube,c)=>matrix('r'+tube/r,()=>new T.TorusGeometry(1,tube/r,6,48),x,y,z,r,r,r,c,Math.PI/2)
 const stone='#efe7d8',trim='#fff7e6',shadow='#b7af9f',base='#cfc3af',glass='#436178',gold='#c5994f',iron='#2a4046'
 let seed=613
 const random=()=>((seed=Math.imul(1664525,seed)+1013904223>>>0)/4294967296)
 const choose=a=>a[Math.floor(random()*a.length)]
 const repeat=(n,f)=>{for(let i=0;i<n;i++)f(i)}
 const both=f=>{f(-1);f(1)}
 const grass=['#7d9e67','#91aa6e','#8da774','#83a06f']
 const turf='#739260', trees=['#355e49','#477457','#4e7f50','#769352','#578558']
 // Layered plinth, street grid, stepped garden walks.
 box(0,-3.1,0,158,1.3,108,'#8d735c')
 box(0,-1.6,0,157,2.2,107,'#ad957a')
 box(0,-.32,0,157.4,.46,107.4,'#ede0ca')
 box(0,-.105,0,157,.19,107,turf)
 box(0,.02,0,144,.08,96,'#777878')
 box(0,.08,0,134,.1,86,stone)
 box(0,.13,0,133,.11,85,'#ded5bf')
 both(s=>{
  repeat(36,i=>box(-70+i*4,.075,s*45.5,1.85,.015,.11,trim))
  repeat(21,i=>box(s*69.5,.075,-40+i*4,.11,.015,1.85,trim))
  repeat(8,i=>box(-3.5+i,.078,s*45.5,.55,.019,4.1,trim))
  box(0,.01,s*50.5,8,.08,5.8,stone)
  box(s*75.4,.015,0,5.8,.08,7,stone)
  box(s*64.5,.18,-28,3.5,.16,27,turf)
  box(s*65.1,.18,15,2.6,.16,53,turf)
  box(s*44,.2,13.65,36,.18,.55,base)
 })
 function tree(x,z,h){
  cyl(x,.27,z,1.32,.22,'#768665',1,9)
  cyl(x,h*.22,z,.31,h*.4,'#715541',.69,7)
  const shade=choose(trees)
  if(random()>.56){
   cyl(x,h*.52,z,h*.32,h*.57,shade,0,8)
   cyl(x,h*.72,z,h*.23,h*.57,shade,0,8,.4)
  }else{
   ball(x,h*.6,z,h*.35,h*.4,shade)
   ball(x+h*.13,h*.58,z-h*.16,h*.25,h*.27,choose(trees))
   ball(x-h*.15,h*.76,z,h*.23,h*.24,shade)
  }
 }
 function lamp(x,z){
  cyl(x,.5,z,.32,.62,iron,.63,8)
  cyl(x,2.3,z,.135,3.7,iron,.66,8)
  both(s=>{
   line([x,3.64,z],[x+s*.51,4.02,z],.07,iron)
   ball(x+s*.51,4.28,z,.26,.32,'#fff2c0')
  })
  ball(x,4.42,z,.31,.43,'#fff2c0')
 }
 both(s=>{
  repeat(22,i=>tree(s*75.1+(random()-.5),i<11?-50+i*4.44:6+(i-11)*4.42,5.2+random()*3.1))
  repeat(26,i=>tree(i<13?-69+i*5.23:6+(i-13)*5.22,s*50.62,(s>0?3.1:5.8)+random()*2.61))
  repeat(11,i=>tree(s*64.8,-38+i*7.7,3.9+random()*2.7))
  repeat(8,i=>lamp(s*66.3,-38+i*11))
  repeat(10,i=>lamp(-62.5+i*13.9,s*41.95))
 })
 // The Capitol, a stylized axial facade with two chamber wings.
 function column(x,z,b,h,r){
  cyl(x,b+h*.5,z,r,h,stone,.87,12)
  for(const [y,w,a] of [[.18,1.35,.36],[.51,1.13,.3],[h-.44,1.16,.36],[h-.12,1.37,.27]])cyl(x,b+y,z,r*w,a,trim,1,12)
 }
 function pediment(x,y,z,w,h){
  const shape=new T.Shape()
  shape.moveTo(-.5,0); shape.lineTo(.5,0); shape.lineTo(0,1);shape.closePath()
  matrix('ped',()=>new T.ExtrudeGeometry(shape,{depth:1,bevelEnabled:false}),x,y,z-1.5,w,h,1.55,stone)
  both(s=>box(x+s*w*.25,y+h*.5,z+.13,Math.hypot(w*.5,h)+.44,.37,.6,trim,0,-s*Math.atan2(h,w*.5)))
  box(x,y+.08,z+.08,w+.4,.36,.48,trim)
  repeat(9,i=>{
   const k=i-4,u=x+k*w/12
   const a=(1-Math.abs(k)*.176)*h*.77
   cyl(u,y+a*.4,z+.08,.4,a*.74,'#e2d4bd',.65,6)
   ball(u,y+a*.83,z+.08,.25,.29,base)
  })
 }
 function stairs(x,z,w,d,h,n){
  repeat(n,i=>{
   const dz=d/n, y=h*(1-i/n)
   box(x,.19+y*.5,z+(i+.5)*dz,w,y,dz+.05,i%2?'#e1d8c9':'#f1e7d6')
  })
  both(s=>{
   repeat(4,i=>{
    const y=h*(1-i/4)+.63
    box(x+s*w/2,.19+y*.5,z+(i+.5)*d/4,1.12,y,d/4+.04,stone)
    box(x+s*w/2,y+.18,z+(i+.5)*d/4,1.3,.24,d/4+.21,trim)
   })
  })
 }
 function block(x,z,w,d,h,n){
  box(x,1.63,z,w+1.2,2.94,d+.95,base)
  box(x,h*.5,z,w,h,d,stone)
  for(const [y,a,b,c] of [[.48,.56,1.36,base],[3.1,.38,1.37,trim],[3.49,.34,.64,shadow],[h*.62,.23,.35,base],[h-1,.33,.74,trim],[h-.61,.14,.5,shadow],[h-.23,.42,1.02,trim],[h+.17,.36,.4,base]])box(x,y,z,w+b,a,d+b,c)
  box(x,h+.37,z,w-.6,.32,d-.6,'#a9a799')
  box(x,h+.63,z,w-3.8,.42,d-3.8,'#73868a')
  both(s=>{
   for(let i=0;i<n;i++){
    const u=x+w*((i+.5)/n-.5), v=z+d*.5*s
    for(const [y,ht] of [[1.73,1.22],[h*.43,2.91],[h*.764,1.84]]){
     box(u,y,v,1.24,ht,.24,glass)
     box(u,y-ht*.51,v,1.78,.24,.4,trim)
     box(u,y+ht*.5,v,1.75,.15,.32,trim)
     box(u,y,v+.14*s,.09,ht,.07,shadow)
    }
   }
   repeat(Math.round(d/3),i=>{
    const u=x+w*.5*s, v=z+d*((i+.5)/Math.round(d/3)-.5)
    for(const y of [h*.43,h*.75]){
     box(u,y,v,.22,2.3,1.2,glass)
     box(u,y-1.17,v,.48,.17,1.61,trim)
    }
   })
  })
 }
 function flag(x,y,z,height,scale=1){
  cyl(x,y+height*.5,z,.105,height,shadow,.61,8)
  ball(x,y+height+.05,z,.19,.22,gold)
  const w=6.1*scale,h=w*.53
  repeat(13,row=>{
   const c=row%2?'#fff7e7':'#ab2035'
   repeat(8,j=>{
    const u=(j+.5)/8
    box(x+w*u,y+height-.42-h*(row+.5)/13-u*.32,z+Math.sin(u*6.28)*.25,w/8+.06,h/13+.02,.067,row<7&&j<3?'#183964':c,-Math.cos(6.28*u)*.25,-.32/w)
   })
  })
  repeat(15,i=>{
   const u=.04+i%5*.071
   both(s=>box(x+w*u,y+height-.42-h*(.103+Math.floor(i/5)*.16)-u*.32,z+Math.sin(u*6.28)*.25+s*.069,.102,.098,.065,'#fff'))
  })
 }
 both(s=>{
  block(24*s,-30,22,14.7,11.25,8)
  block(46*s,-30,29,21,13.3,11)
  box(46*s,1.78,-17.58,25.65,3.2,4.5,base)
  box(46*s,3.32,-17.58,26.2,.37,4.82,trim)
  repeat(10,i=>column(46*s-11.8+i*2.62,-16.26,3.51,8.46,.53))
  box(46*s,12.44,-17.38,26.45,.96,5.18,stone)
  box(46*s,13.09,-17.38,27,.4,5.47,trim)
  box(46*s,13.56,-17.38,26.43,.5,5.05,base)
  box(46*s,13.91,-17.38,26.6,.25,5.22,trim)
  stairs(46*s,-15.13,19,5.4,3.3,13)
  box(46*s,14.2,-30,16,1.25,10,'#839291')
  repeat(11,i=>box(46*s-7.5+i*1.5,14.94,-30,.14,.21,10,shadow))
  flag(46*s,14.85,-30,7,.9)
  repeat(6,i=>column(18*s+i*2.48*s,-21.38,3.53,6.46,.45))
  box(24*s,10.53,-22.44,17.8,1.08,4.09,trim)
 })
 block(0,-29,34,21,15.85,13)
 box(0,2.18,-16.41,32.4,4.12,5.72,base)
 box(0,4.35,-16.41,32.74,.46,5.81,trim)
 repeat(12,i=>column(-14.55+i*2.647,-14.46,4.51,10.81,.68))
 box(0,15.87,-16.65,33.54,1.13,6.74,stone)
 box(0,16.42,-16.65,33.92,.38,6.87,trim)
 pediment(0,16.55,-13.2,33,4.45)
 stairs(0,-13.47,26.6,7.54,4.3,18)
 // Layered rotunda with freestanding colonnade, ribbed dome and lantern.
 const dz=-29
 const band=(y,r,h,c=stone,top=1)=>cyl(0,y,dz,r,h,c,top,48)
 band(17.23,10.67,3.3,base)
 band(18.41,11.24,.47,trim)
 band(22.38,8.57,7.9,stone)
 repeat(32,i=>{
  const a=i*Math.PI/16
  const x=Math.cos(a),z=Math.sin(a)
  column(x*9.91,dz+z*9.91,18.52,6.84,.41)
  box(x*8.54,22.1,dz+z*8.54,.85,4.9,.22,glass,Math.PI*.5-a)
 })
 band(25.53,10.9,.77,trim)
 band(26.11,11.19,.44,stone)
 band(27.39,9.25,2.24,stone)
 repeat(32,i=>{
  const a=i*Math.PI/16
  box(Math.cos(a)*9.24,27.46,dz+Math.sin(a)*9.24,.93,1.43,.22,glass,Math.PI*.5-a)
 })
 band(28.61,9.71,.42,trim)
 const dome=(a,k=0)=>[Math.cos(a)*9.28+k,28.72+Math.sin(a)*9.55]
 repeat(10,i=>{
  const [r,y]=dome(i*.139),[q,u]=dome((i+1)*.139)
  band((u+y)*.5,r,u-y+.02,'#e5e0d5',q/r)
  repeat(24,j=>{
   const a=j*Math.PI/12
   const xx=Math.cos(a),zz=Math.sin(a)
   line([r*xx,y,dz+r*zz],[q*xx,u,dz+q*zz],.126,trim)
  })
 })
 band(38.11,2.2,.47,trim)
 band(39.4,1.55,2.33,base)
 repeat(12,j=>cyl(Math.cos(j*Math.PI/6)*1.72,39.46,dz+Math.sin(j*Math.PI/6)*1.72,.146,2.27,trim))
 band(40.77,2.15,.42,trim)
 band(41.37,1.72,.91,'#8c9b94',.55)
 band(42.04,.83,.58,iron)
 cyl(0,43.41,dz,.64,2.35,iron,.5)
 ball(0,44.84,dz,.42,.63,iron)
 line([-.64,42.57,dz],[-.4,44.52,dz],.12,iron)
 line([.7,42.46,dz],[.51,44.11,dz],.118,iron)
 // Inlaid paving and a circular fountain flanked by flowerbeds.
 function pad(x,z,w,d){
  box(x,.204,z,w,.06,d,base)
  box(x,.231,z,w-.54,.03,d-.54,trim)
  const cols=Math.round(w/2.35),rows=Math.round(d/2.35)
  repeat(rows,j=>repeat(cols,i=>{
   const a=(w-1.08)/cols,b=(d-1.08)/rows
   box(x+(i-cols*.5+.5)*a,.247,z+(j-rows*.5+.5)*b,a-.04,.025,b-.04,choose(['#e4ddc9','#dcd6c8','#e1dbcb','#e9e0ce']))
  }))
 }
 pad(-43,.8,36,18.5)
 pad(-43,29,36,16.5)
 pad(-18,-.05,10.5,9.8)
 pad(-2.1,0,19.12,10.5)
 pad(36.6,15.4,52.6,45)
 function garden(x,z,w,d){
  box(x,.219,z,w+.3,.06,d+.3,trim)
  box(x,.25,z,w,.04,d,turf)
  repeat(7,i=>box(x+(i-3)*w/7,.28,z,w/7,.04,d,grass[i%grass.length]))
  both(s=>box(x,.43,z+s*(d*.5-.32),w,.36,.64,'#55794c'))
 }
 garden(-43,15.14,36,6.78)
 garden(-7.1,24,29.8,30)
 garden(37,-11.13,52,4)
 both(s=>{
  for(const x of [-52,-34]){
   box(x,.49,15+s*.44,6.6,.43,1.62,'#5b804a')
   repeat(18,i=>ball(x-3.11+i*.37,.75,15+s*.44,.3,.18,choose(['#e4caad','#db7361','#efc568'])))
  }
  const x=s<0?-22.6:8.49
  lamp(x,6.8);lamp(x,38.15)
  tree(x-1,11.8,4.1);tree(x-1,35.9,4.3)
  for(const z of [-6,10,20,38])lamp(-43+s*18.7,z)
  for(const z of [-7.5,15.5,38.8])lamp(36.6+s*26.3,z)
 })
 for(const x of [-57,-29])tree(x,15,5.7)
 for(const x of [-19,4.5])for(const z of [12,36])tree(x,z,5.27)
 const fx=-7.1,fz=24
 cyl(fx,.33,fz,12.68,.18,trim,1,48)
 cyl(fx,.43,fz,12.1,.07,base,1,48)
 cyl(fx,.55,fz,10.63,.26,stone,1,48)
 cyl(fx,.84,fz,9.97,.64,base,1,48)
 cyl(fx,1.18,fz,9.76,.1,'#5ea4b1',1,48)
 ring(fx,1.21,fz,9.83,.37,trim)
 for(const r of [7.72,6.31,3.2])ring(fx,1.27,fz,r,.09,'#b8d9d0')
 cyl(fx,1.62,fz,1.82,.91,stone,.61)
 cyl(fx,2.97,fz,.85,2.43,stone,.75)
 cyl(fx,3.82,fz,1.1,1.01,stone,3.3,24)
 cyl(fx,4.38,fz,3.38,.16,'#73b7cb',1,24)
 cyl(fx,5.37,fz,.53,2,stone,.85)
 cyl(fx,6.19,fz,.86,.59,stone,2.6,24)
 ball(fx,6.72,fz,.48,.48,gold)
 repeat(12,i=>{
  const a=i*Math.PI/6
  const arc=u=>[fx+(2.02+5.1*u)*Math.cos(a),6.48-5.24*u*u+1.38*u*(1-u),fz+(2.02+5.1*u)*Math.sin(a)]
  repeat(6,j=>line(arc(j/6),arc((j+1)/6),.088,'#c5e7e6'))
  const point=arc(1)
  ball(point[0],1.33,point[2],.56,.18,'#d1efea')
 })
 // Miniature, non-portrait markers. Color and seat assignment come from the directory.
 const centers={
  senate:[-43,1,36,18], local:[-43,29,36,16],
  court:[-18,0,11,10],exec:[-2.1,0,19,10],house:[36.6,15.5,53,45]
 }
 const shade={D:['#305caa','#386cb5','#3259a1'],R:['#af3945','#c74950','#bd4143'],I:['#be8922'],'':['#424c5b']}
 function figure(p,x,z){
  const c=choose(shade[p.party]||shade['']), suit=p.group==='court'?'#2f3846':c
  const skin=choose(['#f1cea1','#bd926c','#dca478','#b18763','#d9ac83','#e4b990'])
  const hair=choose(['#53433b','#a89a88','#50443c','#8a6d54','#343333','#d6d3c6'])
  const y=.29, shift=random()*.12
  const boots='#272c34'
  cyl(x,.281,z,.55,.034,'#b4b19f',1,10)
  both(s=>{
   box(x+s*.146,y+.36,z,.193,.72,.26,'#334155')
   box(x+s*.146,y+.078,z+.047,.224,.16,.36,boots)
   box(x+s*.358,y+1.02+shift,z,.165,.66,.29,suit,0,s*.05)
   ball(x+s*.372,y+.684+shift,z+.04,.091,.13,skin)
  })
  box(x,y+1.016+shift*.5,z,.561,.81+shift,.385,suit)
  if(p.group==='court')box(x,y+.74,z,.655,.99,.44,suit)
  box(x,y+1.265+shift,z+.205,.21,.286,.037,'#fff8dd')
  box(x,y+1.183+shift,z+.23,.077,.34,.038,'#23354e')
  box(x,y+1.655+shift,z,.476,.523,.469,skin)
  box(x,y+1.91+shift,z-.019,.521,.174,.512,hair)
  box(x,y+1.715+shift,z-.192,.492,.344,.18,hair)
  both(s=>box(x+s*.107,y+1.67+shift,z+.235,.061,.059,.019,boots))
  const a={p,x,z,pt:new V(x,1.74,z),loc:new V()}
  byId.set(p.id,a);actors.push(a)
 }
 function rows(arr,cx,cz,cols,dx,dz,aisle=0){
  const n=Math.ceil(arr.length/cols)
  arr.forEach((p,i)=>{
   const row=Math.floor(i/cols),size=Math.min(cols,arr.length-row*cols)
   const x=cx+(i%cols-(size-1)/2)*dx
   const z=cz+(row-(n-1)/2)*dz+(row<Math.floor(n/2)?-aisle:aisle)
   figure(p,x,z)
  })
 }
 const sort=(a,b)=>('DIR'.indexOf(a.party)-'DIR'.indexOf(b.party))||(a.state||'').localeCompare(b.state||'')
 const wing=[...data.house].sort(sort)
 const split=wing.filter(p=>p.party!=='R').length
 rows(wing.slice(0,split),23.7,15.5,12,1.973,2.174,.79)
 rows(wing.slice(split),49.49,15.5,12,1.973,2.174,.79)
 rows([...data.senate].sort(sort),-43,1,15,2.21,2.3)
 if(town){
  const heads=new Set(town.leaders.map(p=>p.id))
  const leaders=data.local.filter(p=>heads.has(p.id)),team=data.local.filter(p=>!heads.has(p.id))
  const cols=Math.min(19,Math.max(6,Math.ceil(Math.sqrt(team.length*2.6))))
  const depth=Math.ceil(team.length/cols),dz=depth>5?2.05:2.65,dx=cols>15?1.75:2.15
  const separate=leaders.length&&team.length?dz:0
  const front=29+depth*dz/2
  rows(team,-43,29-separate/2,cols,dx,dz)
  rows(leaders,-43,front,Math.max(1,leaders.length),2.4,dz)
  for(const p of leaders){
   const a=byId.get(p.id)
   ring(a.x,.34,a.z,.66,.073,'#c28c2e')
  }
  centers.local=[-43,29,Math.max(9,Math.min(team.length,cols)*dx+3,leaders.length*2.4+3),Math.max(8,depth*dz+5)]
 }else if(localZone)rows(data.local,-43,29,Math.max(6,Math.min(19,Math.ceil(Math.sqrt(data.local.length*3)))),data.local.length>70?1.75:2.1,data.local.length>55?2.15:2.8)
 else rows([...data.local].sort(sort),-43,29,14,2.28,3.33)
 rows(data.exec,-2.1,.3,8,2.13,2.73)
 rows(data.court,-18,0,3,2.43,2.56)
 const mat=new T.MeshLambertMaterial()
 for(const {geo,instances} of batches.values()){
  const mesh=new T.InstancedMesh(geo,mat,instances.length)
  const color=new T.Color()
  instances.forEach(([m,c],i)=>{mesh.setMatrixAt(i,m);mesh.setColorAt(i,color.set(c))})
  mesh.receiveShadow=mesh.castShadow=true
  scene.add(mesh)
 }
 batches.clear()
 const marker=new T.Mesh(new T.TorusGeometry(.725,.101,7,26),new T.MeshBasicMaterial({color:0xffac14}))
 marker.rotation.x=Math.PI/2; marker.visible=false;scene.add(marker)
 const marks=groups.map(g=>{
  const [x,z,w,d]=centers[g],node=$('.pz-marks [data-zone="'+g+'"]')
  node.className='pz-label'
  return {node,g,pos:new V(x+(g==='court'?-1.6:g==='exec'?1.1:0),3.5,z-d/2+1)}
 })
 const screenPt=new V()
 let W=1,H=1,px=1,labels=true,frame=0,hover=null,down=null,portrait=false
 function tipAt(a){
  if(!a){tip.hidden=true;return}
  if(tip.dataset.for!==a.p.id){
   tip.dataset.for=a.p.id
   tip.innerHTML=`<i class="pz-dot" style="background:${colors[party(a.p)]}"></i>${withOffice(a.p)}`
  }
  tip.hidden=false
  const margin=tip.offsetWidth/2+4
  tip.style.left=Math.max(margin,Math.min(W-margin,a.loc.x))+'px'
  tip.style.top=Math.max(tip.offsetHeight+3,a.loc.y-7-.7*px*camera.zoom)+'px'
 }
 function drawFrame(){
  if(destroyed)return
  frame=0
  el.classList.toggle('pz-index',portrait&&!active&&camera.zoom<1.25)
  renderer.render(scene,camera)
  const project=(pt,dest)=>{
   dest.copy(pt).project(camera)
   dest.x=(1+dest.x)*W/2;dest.y=(1-dest.y)*H/2
  }
  actors.forEach(a=>project(a.pt,a.loc))
  const rects=[]
  for(const {node,g,pos} of marks){
   project(pos,screenPt)
   const tight=px*camera.zoom<3
   const x=screenPt.x,y=screenPt.y-(g==='court'&&px*camera.zoom<4.7?(tight?46:27):0)+(g==='local'&&tight?34:0)
   node.hidden=!labels||!!selected||x<0||x>W||y<16||y>H-58||(active&&active!==g&&camera.zoom>1.4)
   if(node.hidden)continue
   node.style.left=x+'px';node.style.top=y+'px'
   const hw=node.offsetWidth/2,ht=node.offsetHeight
   const l=x-hw,r=x+hw,b=y+6,top=y-ht
   if(l<1||r>W-1||rects.some(a=>l<a.r+2&&r>a.l-2&&top<a.b+2&&b>a.top-2))node.hidden=true
   else rects.push({l,r,b,top})
  }
  if(hover||selected)tipAt(hover||selected)
  else tipAt(null)
 }
 function invalidate(){if(!frame&&!destroyed)frame=requestAnimationFrame(drawFrame)}
 function resize(){
  W=Math.max(1,el.clientWidth);H=Math.max(1,el.clientHeight)
  const wasPortrait=portrait
  portrait=W<680&&H>W*1.5&&H>600
  px=Math.max(.1,Math.min((W-10)/(W>700?198:191),(H-110)/103))
  Object.assign(camera,{left:-W/(2*px),right:W/(2*px),top:H/(2*px),bottom:-H/(2*px)})
  camera.updateProjectionMatrix()
  renderer.setSize(W,H,false)
  if(wasPortrait!==portrait&&!active)chooseView()
  invalidate()
 }
 function chooseView(g='',id=''){
  selected=byId.get(id)||null;active=selected?(localIDs.has(id)?'local':selected.p.group):g
  const [cx,cz,w,d]=centers[active]||[0,0,0,0]
  const x=selected?.x??cx,z=selected?.z??cz
  const centerY=active?1.6:4-(portrait?H*.096:25)/px
  controls.target.set(x,centerY,z)
  camera.position.copy(controls.target).add(active?new V(36,137,192):new V(87,142,204))
  const fit=Math.min((W-54)/(w+.23*d),(H-140)/(.72*d+.22*w+4.5))/px
  camera.zoom=selected?Math.min(14,37/px):active?Math.min(10,Math.max(1.2,fit)):1
  camera.updateProjectionMatrix()
  marker.visible=!!selected
  if(selected)marker.position.set(x,.41,z)
  hover=null
  controls.update()
  el.querySelectorAll('[data-zone]').forEach(n=>n.setAttribute('aria-pressed',String(n.dataset.zone===active)))
  detail.hidden=!active
  const municipal=town&&active==='local'
  detail.classList.toggle('pz-municipal',!!municipal)
  if(town){
   $('.pz-note strong b').textContent=municipal?muText(town):title
   $('.pz-town').hidden=!municipal
  }
  if(active){
   const visit=municipal&&!selected?muLink(town,townName+' · '+go+' ↗','pz-visit'):
    `<button data-pz="visit"><span>${selected?withOffice(selected.p):(active==='local'&&localZone?localName:t(active))+' · '+go}</span> ↗</button>`
   const countyLabel=icon('local')+'<span>'+t('counties')+'</span>'
   const nearby=municipal?(selected?muLink(town,icon('local')+'<span>'+townName+'</span>','netQuick'):''):
    !town&&localZone?coLink(localZone,countyLabel,'netQuick'):
    active==='local'||countyForOfficial.has(selected?.p.id)?link('counties',selected?{official:selected.p.id}:{},countyLabel,'netQuick'):''
   detail.innerHTML=`${visit}${selected?netBadge(selected.p):''}${nearby}
    <button data-pz="reset" aria-label="${t('close')}">×</button>`
  }
  invalidate()
 }
 function zoom(factor){
  camera.zoom=T.MathUtils.clamp(camera.zoom*factor,controls.minZoom,controls.maxZoom)
  camera.updateProjectionMatrix();controls.update();invalidate()
 }
 function hit(e){
  const rect=canvas.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top
  let best=null,score=Infinity
  const u=px*camera.zoom
  const r=Math.max(e.pointerType==='touch'?12:5,u*.58)
  for(const a of actors){
   const dx=x-a.loc.x,dy=y-a.loc.y
   const dd=dx**2+(dy<0?dy:Math.max(.33*dy,dy-.82*u))**2
   if(dd<r*r&&dd<score){score=dd;best=a}
  }
  return best
 }
 canvas.onpointerdown=e=>{
  down=down?{skip:true}:{x:e.clientX,y:e.clientY,id:e.pointerId}
  hover=null;tipAt(null);canvas.style.cursor='grabbing'
 }
 canvas.onpointermove=e=>{
  if(down){
   if(Math.hypot(e.clientX-down.x,e.clientY-down.y)>5)down.skip=true
   return
  }
  if(e.pointerType!=='mouse')return
  hover=hit(e);canvas.style.cursor=hover?'pointer':'grab';tipAt(hover||selected)
 }
 canvas.onpointerleave=()=>{hover=null;tipAt(selected)}
 canvas.onpointerup=e=>{
  canvas.style.cursor='grab'
  const a=down&&!down.skip&&down.id===e.pointerId&&e.button===0?hit(e):null
  down=null
  if(a)showPerson(a.p.id)
 }
 canvas.onpointercancel=()=>{down=null}
 el.onclick=e=>{
  const b=e.target.closest('button')
  if(!b)return
  const {zone,pz}=b.dataset
  if(zone)chooseView(zone)
  else if(pz==='plus')zoom(1.5)
  else if(pz==='minus')zoom(1/1.5)
  else if(pz==='reset')chooseView()
  else if(pz==='toggle'){
   labels=!labels
   toggle.setAttribute('aria-pressed',String(labels))
   invalidate()
  }else if(pz==='visit'&&selected)showPerson(selected.p.id)
  else if(pz==='visit'&&active==='local'&&localZone&&!town)to('counties',{fips:localZone.id})
  else if(pz==='visit')to('people',{group:active})
 }
 controls.addEventListener('change',invalidate)
 toggle.setAttribute('aria-pressed','true')
 resize(); chooseView(localZone?'local':'',focusID)
 const observer=new ResizeObserver(resize)
 observer.observe(el)
 return ()=>{
  destroyed=true
  observer.disconnect();cancelAnimationFrame(frame);controls.dispose()
  scene.traverse(o=>{
   if(o.isInstancedMesh)o.dispose()
   if(o.geometry)o.geometry.dispose()
  })
  mat.dispose();marker.material.dispose();sun.shadow.dispose();renderer.dispose()
  renderer.forceContextLoss();el.remove()
 }
}
