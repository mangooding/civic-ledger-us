'use strict';
const $=s=>document.querySelector(s), main=$('main'), detail=$('#detail'), lookup=$('#lookup')
const h=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const languages={dual:'中英对照',zh:'简体中文',en:'English',es:'Español',fr:'Français'}
// Project sites on a shared HTTPS origin have the same localStorage.
const preferencePrefix='civicledger.us.'+(typeof location!=='undefined'&&location.protocol==='https:'?location.pathname.replace(/\/(?:index\.html)?$/,'')+'/':'')
function remember(key,d){try{return JSON.parse(localStorage.getItem(preferencePrefix+key))??d}catch{return d}}
function storeValue(key,v){try{localStorage.setItem(preferencePrefix+key,JSON.stringify(v))}catch{}}
const preferredLanguage=remember('lang','dual'),savedProfiles=remember('saved',[])
let lang=Object.hasOwn(languages,preferredLanguage)?preferredLanguage:'dual',saved=new Set(Array.isArray(savedProfiles)?savedProfiles.filter(id=>typeof id==='string'):[]),page='home',params={},cleanup,filtered=[],activeId
const li=()=>Math.max(0,['zh','en','es','fr'].indexOf(lang))
const tr=(...a)=>a[li()]??a[1]??''
const dual=()=>lang==='dual'
const t=k=>dict[k]?tr(...dict[k]):k
const pair=(a,b)=>dual()?`${h(a)}<small>${h(b)}</small>`:h(li()?b:a)
const bi=k=>dual()&&dict[k]?pair(...dict[k]):h(t(k))
const personName=p=>p.zh===p.name?h(p.name):pair(p.zh,p.name)
const stateText=k=>states[k]?tr(...states[k]):''
const st=k=>dual()&&states[k]?pair(...states[k]):h(stateText(k))
const territories=['AS','MP','PR','GU','VI']
const leaders={J000299:'speaker',T000250:'maj',S000148:'smin',J000294:'hmin'}
const groups=['exec','senate','house','court','local']
const asof=DB.meta.date,period=DB.meta.congress
const votePerson=v=>v.person||'us-'+v.office
const people=[...DB.federal,...DB.congress,...DB.governors]
const counts=k=>people.filter(p=>p.group===k).length
const govCount=k=>DB.governors.filter(p=>p.party===k&&p.office==='gov'&&!territories.includes(p.state)).length
const newsName=n=>dual()?pair(...n.titles):h(tr(...n.titles))
for(const p of [...people,...DB.archive]){
 p.group=({sen:'senate',rep:'house',delegate:'house',chiefjustice:'court',justice_sc:'court',mayor:'local',gov:'local'})[p.office]||'exec'
}
const who=Object.fromEntries([...DB.archive,...people].map(p=>[p.id,p]))
const previousById=Object.fromEntries(DB.previous.map(p=>[p.id,p]))
const seatKey=p=>p.state+'-'+(p.office==='sen'?'S'+p.seatClass:p.district)
const before=Object.fromEntries(DB.previous.map(p=>[seatKey(p),p]))
const after=Object.fromEntries(DB.congress.map(p=>[seatKey(p),p]))
const seats=[...new Set([...Object.keys(before),...Object.keys(after)])].sort((a,b)=>a.localeCompare(b,'en',{numeric:true})).map(k=>{
 const a=before[k],b=after[k],type=!a||!b?'V':a.id===b.id?'same':'change'
 return {k,a,b,p:b||a,type,flip:!!(a&&b&&a.party!==b.party)}
})
const moves=DB.congress.filter(p=>previousById[p.id]&&seatKey(p)!==seatKey(previousById[p.id])).map(p=>({p,a:previousById[p.id],b:p,type:'moved'}))
const vacantURL='https://clerk.house.gov/Members/ViewVacancies'
const departed=[
 ['2025-05-21','VA',11,'杰拉尔德·康诺利','Gerald E. Connolly','D'],
 ['2025-03-13','AZ',7,'劳尔·格里哈尔瓦','Raúl M. Grijalva','D'],
 ['2025-03-05','TX',18,'西尔维斯特·特纳','Sylvester Turner','D'],
 ['2025-01-20','FL',6,'迈克尔·沃尔茨','Michael Waltz','R']
].map(([end,state,district,zh,name,party],i)=>({end,state,district,zh,name,party,id:'past-'+state,group:'house',office:'rep',url:vacantURL,why:i===3?'resign':'died'}))
departed.push(...DB.archive)
for(const p of departed)who[p.id]=p
const timeline=[...people,...DB.archive].filter(p=>p.since>='2025-01-01').map(p=>({p,date:p.since,type:previousById[p.id]?.office===p.office && p.since===String(1789+2*(period-1))+'-01-03'?'renew':'start'}))
 .concat(DB.votes.map(v=>({p:who[votePerson(v)],date:v.date,type:'vote',v})),departed.map(p=>({p,date:p.end,type:p.why==='unlisted'?'notice':'exit'})),DB.news.map(n=>({p:who[n.person],date:n.date,type:n.type,n}))).filter(e=>e.p).sort((a,b)=>b.date.localeCompare(a.date))
const iconPaths={
 network:'<circle cx="12" cy="5" r="3"/><circle cx="5" cy="18" r="3"/><circle cx="19" cy="18" r="3"/><path d="M10.4 7.6 6.6 15.4M8 18h8m-2.4-10.4 3.8 7.8"/>',
 copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M4 16H3V5q0-2 2-2h10v1"/>',
 swap:'<path d="M3 8h17l-4-4m5 12H4l4 4"/>',
 search:'<circle cx="10" cy="10" r="7"/><path d="m15.5 15.5 5 5"/>',
 globe:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c-5 4-5 14 0 18 5-4 5-14 0-18"/>',
 book:'<path d="M5 21V5q0-2 2-2h10q2 0 2 2v16l-7-4z"/>',
 next:'<path d="m9 5 7 7-7 7"/>', prev:'<path d="m15 5-7 7 7 7"/>',
 open:'<path d="M5 19 19 5M8 5h11v11"/>',close:'<path d="M5 5l14 14M19 5 5 19"/>',
 arrow:'<path d="M3 12h17m-7-7 7 7-7 7"/>',down:'<path d="m6 9 6 6 6-6"/>',
 cube:'<path d="m12 2 9 5v10l-9 5-9-5V7zm0 10-9-5m9 5 9-5m-9 5v10"/>',
 count:'<circle cx="9" cy="8" r="4"/><path d="M2 20v-2c0-6 14-6 14 0v2M16 5a3 3 0 0 1 0 6m2 3q5 1 4 6"/>',
 congress:'<path d="m2 9 10-6 10 6H2Zm3 3v6m5-6v6m4-6v6m5-6v6M2 21h20"/>',
 exec:'<path d="M3 20h18V9l-9-6-9 6ZM8 20v-9h8v9m-4-9v9"/>',
 court:'<path d="M12 3v18m-6 0h12M2 7l20-2M5 7l-4 8q4 5 8 0Zm14-1-4 8q4 5 8 0Z"/>',
 local:'<path d="M19 10c0 5-7 12-7 12S5 15 5 10a7 7 0 0 1 14 0Z"/><circle cx="12" cy="10" r="2"/>',
 filter:'<path d="M3 7h8m4 0h6M3 17h3m4 0h11"/><circle cx="13" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
 menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
 export:'<path d="M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5"/>'
}
const icon=k=>`<svg class="icon" aria-hidden="true" viewBox="0 0 24 24">${iconPaths[k]||''}</svg>`
const url=(p,values={})=>'#'+p+(Object.keys(values).length?'?'+new URLSearchParams(values):'')
function to(p,v={}){const next=url(p,v);if(next===location.hash)render();else location.hash=next}
const link=(k,v,html,cl='')=>`<a class="${cl}" href="${h(url(k,v))}">${html}</a>`
const external=(u,txt=bi('source'))=>`<a class="ext" target="_blank" rel="noopener noreferrer" href="${h(u)}">${txt}${icon('open')}</a>`
const office=p=>p.office==='delegate'&&p.state==='PR'?'resident':p.office==='gov'&&territories.includes(p.state)?'territory':p.office
const loc=p=>p.state?stateText(p.state)+(p.town?' · '+muText(townById.get(p.town)):p.county?' · '+coText(coPart(p)):p.office==='rep'?' · '+(p.district?'#'+p.district:t('atlarge')):''):''
const shortSeat=p=>p.state+(p.office==='rep'?'-'+(p.district||'AL'):p.office==='sen'?' · S'+p.seatClass:'')
const partyDot=k=>k?`<span class="dot ${k}" title="${h(t(k))}"></span>`:''
const tags=p=>`<span class="party">${partyDot(p.party)}${h(p.party?t(p.party):'')}</span>`
const normalize=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f\s.·'’\-]/g,'').toLowerCase()
const aliases={'us-potus':'川普','us-vpotus':'万斯 JD','us-state':'卢比奥 鲁比欧',S000148:'Chuck Schumer',S000033:'Bernie Sanders','gov-ca':'纽森',CA:'加州',TX:'德州 德克萨斯',MA:'麻省',NY:'纽约州',FL:'佛州',PA:'宾州',IA:'爱荷华'}
for(const p of [...people,...departed]){
 p.key=normalize([p.zh,p.name,p.id,aliases[p.id],aliases[p.state],p.state,...(states[p.state]||[]),...dict[office(p)],...(dict[leaders[p.id]]||[]),...(dict[p.group]||[]),shortSeat(p)].join(' '))
}
const match=(p,q)=>!q||q.trim().split(/\s+/).every(s=>p.key.includes(normalize(s)))
const opts=(values,val)=>values.map(([k,label])=>`<option value="${h(k)}"${String(val)===String(k)?' selected':''}>${h(label)}</option>`).join('')
const select=(key,arr,val,label=key)=>`<select aria-label="${h(t(label))}" data-set="${key}">${opts(arr,val)}</select>`
const stateOptions=()=>Object.keys(states).map(k=>[k,k+' · '+stateText(k)])
const button=(a,txt,cl='',title='')=>`<button type="button" class="${cl}" data-act="${a}"${title?` title="${h(title)}" aria-label="${h(title)}"`:''}>${txt}</button>`
const row=(p,sub,extra='')=>withNetwork(p,`<button class="pRow" data-person="${p.id}">${partyDot(p.party)||'<span class="dot coDot"></span>'}<strong>${personName(p)}</strong><span>${sub??bi(office(p))}</span>${extra}${icon('next')}</button>`)
const head=(k,action='')=>`<div class="sectionHead"><h2>${bi(k)}</h2>${action}</div>`
function tabs(key,keys,chosen,cls=''){
 return `<div class="tabs ${cls}">${keys.map(k=>`<button data-key="${key}" data-val="${k}" aria-pressed="${chosen===k}">${bi(k)}</button>`).join('')}</div>`
}
function paginate(list,fn,size=12){
 const max=Math.ceil(list.length/size),p=Math.min(max,Math.max(1,Number(params.pg)||1))
 if(!max)return `<p class="empty">${t(page==='book'&&saved.size===0?'noSave':'empty')}</p>`
 return list.slice((p-1)*size,p*size).map(fn).join('')+(max>1?`<div class="pager"><button data-pg="${p-1}" ${p===1?'disabled':''} aria-label="${t('prev')}">${icon('prev')}</button><span>${p} / ${max}</span><button data-pg="${p+1}" ${p===max?'disabled':''} aria-label="${t('next')}">${icon('next')}</button></div>`:'')
}
const pages=['home','plaza','watch','people','network','regions',...(DB.counties?['counties']:[]),...(DB.municipal?['towns']:[]),'history']
function nav(){
 document.documentElement.lang=['zh-CN','en','es','fr'][li()]
 document.documentElement.classList.toggle('dual',dual())
 document.title=t(page)+' · '+(li()?'Civic Ledger US':'公职图谱')
 $('#top').innerHTML=`<div class="wrap mast">
 ${link('home',{},mark+`<span>${li()?'Civic Ledger':'公职图谱'}<small>${li()?'UNITED STATES':'CIVIC LEDGER US'}</small></span>`,'brand')}
 <nav>${pages.map(k=>link(k,{},bi(k),k===page?'active':'')).join('')}</nav>
 <div class="tools">${button('search',icon('search')+`<span>${tr('搜人名、州县','Search','Buscar','Chercher')}</span><kbd>/</kbd>`,'searchBtn',t('search'))}
 <label class="lang">${icon('globe')}<span>${languages[lang]}</span>${icon('down')}<select aria-label="Language / 语言" id="lang">${opts(Object.entries(languages),lang)}</select></label>
 ${link('book',{},icon('book')+(saved.size?`<sup>${saved.size}</sup>`:''),'bookmark'+(page==='book'?' on':''))}
 ${button('menu',icon('menu'),'menuBtn',t('people'))}</div></div>`
 $('.bookmark').setAttribute('aria-label',t('book'))
 let extraLinks=''
// local-only:start
 if(location.protocol==='http:'&&['localhost','127.0.0.1'].includes(location.hostname)){
  extraLinks=button('feedback',t('feedback'),'more')+'<a href="/admin/">'+t('admin')+'</a>'
 }
// local-only:end
 $('footer').innerHTML=`<div class="wrap"><span>Civic Ledger US · ${t('snap')} ${asof}</span>${extraLinks}${link('sources',{},bi('sources')+icon('next'))}</div>`
}
const lookupInput=(q='')=>`<label class="q">${icon('search')}<input type="search" value="${h(q)}" autocomplete="off" maxlength="80" placeholder="${t('search')}" aria-label="${t('search')}"></label>`
const ch=()=>params.ch==='house'?'house':'senate'
function hero(){
 const metrics=[['count',allProfiles.length],['congress',DB.congress.length],...['exec','court','local'].map(k=>[k,counts(k)]),...(countyPeople.length?[['countyTeam',countyPeople.length]]:[])]
 return `<section class="hero"><div class="wrap">
 <div class="dateline"><i></i>${link('sources',{},t('snap')+' · '+asof.replaceAll('-','.')+' ET'+(DB.meta.stale?.length||DB.meta.review?.length?' · '+t('partial'):''))}</div>
 <div class="heroTitle"><h1>${bi('title')}</h1>${link('plaza',{},icon('cube')+`<span>${bi('open')}</span>`+icon('arrow'),'enter')}</div>
 <div class="stats">${metrics.map(([k,n])=>link('people',k==='count'?{}:{group:k},`<span>${icon(k)}<span>${bi(k)}</span></span><b>${n}</b>`)).join('')}</div></div></section>`
}
function chamber(){
 const isHouse=ch()==='house',office=isHouse?'rep':'sen',length=isHouse?435:100
 const data=DB.congress.filter(p=>p.office===office)
 const arr=['D','I','V','R'].map(k=>[k,k==='V'?length-data.length:data.filter(p=>p.party===k).length]).filter(([k,v])=>v)
 const seats=arr.flatMap(([k,v])=>k==='V'?Array(v).fill({party:k}):data.filter(p=>p.party===k))
 const rings=isHouse?[24,28,32,37,41,46,50,55,59,63]:[12,16,20,24,28]
 const pts=[]
 rings.forEach((n,i)=>{const r=70+i*106/(rings.length-1);for(let j=0;j<n;j++){let a=(j+.5)/n*Math.PI;pts.push({a,x:186-r*Math.cos(a),y:184-r*Math.sin(a)})}})
 pts.sort((a,b)=>a.a-b.a)
 return `${head('seat',tabs('ch',['senate','house'],ch(),'compact'))}
 <div class="arc"><svg viewBox="0 0 372 188" aria-label="${t(ch())}">${pts.map(({x,y},i)=>{let p=seats[i];return `<circle cx="${x}" cy="${y}" r="${isHouse?3.97:8.2}" class="${p.party}" ${p.id?`data-person="${p.id}"`:''}><title>${p.id?`${h(p.zh)} · ${h(p.name)} (${p.state})`:t('V')}</title></circle>`}).join('')}</svg>
 <div><strong>${length}</strong><span>${t('seats')}</span></div></div>
 <div class="legend">${arr.map(([k,n])=>link(k==='V'?'history':'people',k==='V'?{type:'V'}:{group:ch(),party:k,voting:1},partyDot(k)+`<span>${bi(k)}</span><b>${n}</b>`)).join('')}</div>`
}
function mapSvg(){
 const gov=Object.fromEntries(DB.governors.map(p=>[states[p.state][1],p]))
 const selected=page==='regions'?(params.state||'CA'):''
 return `<svg class="atlas" viewBox="-62 8 1030 610" aria-label="${t('map')}">${Object.entries(DB.shapes).map(([name,d])=>{
 const p=gov[name]
 return `<path fill-rule="evenodd" class="${p.party} ${selected===p.state?'selected':''}" data-region="${p.state}" d="${d}"><title>${h(stateText(p.state))} · ${h(li()?p.name:p.zh)} (${p.party})</title></path>`
 }).join('')}</svg>`
}
function eventRow({p,date,type,v,n}){
 return withNetwork(p,`<button class="event" data-person="${p.id}"><time>${date.slice(5).replace('-','.')}<small>${date.slice(0,4)}</small></time>
 <span class="badge ${type}">${bi(type)}</span><strong>${personName(p)}</strong>
 <span class="eventRole">${n?newsName(n):bi(office(p))}${n?'':p.state?`<em>${loc(p)}</em>`:v?`<em>${score(v)}</em>`:''}</span>${icon('next')}</button>`)
}
function feed(){
 const list=timeline.filter(e=>(!params.type||params.type==='all'||params.type===e.type)&&(!params.group||params.group===e.p.group||params.group==='congress'&&['senate','house'].includes(e.p.group))&&(!params.state||params.state===e.p.state))
 return `${head('feed',button('filter',icon('filter')+t('filter'),'btn'+(params.group||params.state?' dark':'')))}
 ${params.filter||params.group||params.state?`<div class="filters">${groupSelect()}${stateSelect()}${button('reset',t('reset'),'btn')}</div>`:''}
 ${tabs('type',['all','start','renew','vote','exit',...(timeline.some(e=>e.type==='notice')?['notice']:[])],params.type||'all')}
 <div>${paginate(list,eventRow,9)}</div>`
}
function overview(){
 return hero()+watchTeaser()+`<div class="wrap layout"><section class="paper feed">${feed()}</section>
 <aside><section class="paper chamber">${chamber()}</section>
 <section class="paper">${head('map',link('regions',{},t('more')+icon('next'),'more'))}${mapSvg()}<div class="legend">${['D','R','I'].filter(govCount).map(k=>link('people',{group:'local',party:k,statesOnly:1},partyDot(k)+t(k)+' <b>'+govCount(k)+'</b>')).join('')}</div>
 ${countyUnits.length?link('counties',{},icon('local')+'<b>'+countyUnits.length+'</b><span>'+bi('countyUnits')+'</span>'+icon('arrow'),'coArea'):''}
 ${townUnits.length?link('towns',{},icon('local')+'<b>'+townUnits.length+'</b><span>'+bi('towns')+'</span>'+icon('arrow'),'coArea'):''}</section></aside></div>`
}
