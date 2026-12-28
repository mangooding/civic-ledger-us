// Person links are derived at page load from exactly the same records as the directory.
const haveTownGraph=typeof townPeople!=='undefined'
const graph=haveTownGraph?buildConnections(countyPeople.concat(townPeople),id=>countyLinks(id).concat(townLinks(id))):buildConnections(countyPeople,countyLinks)
const graphTown=p=>haveTownGraph?townByPerson.get(p.id):null
const federalOrder=new Map(DB.federal.map((p,i)=>[p.id,i]))
// Local records already carry normalized office and place aliases in p.key.
const namesForGraph=new Map()
for(const id of graph.ids)if(!who[id].town&&!who[id].county)namesForGraph.set(id,normalize(graph.names(id)))
const graphSearchKey=p=>p.town||p.county?p.key:namesForGraph.get(p.id)||p.key||''
const netMatch=(p,q)=>q.trim().split(/\s+/).every(w=>graphSearchKey(p).includes(normalize(w)))
const relationKinds={com:'relCom',vote:'relVote',appoint:'relAppoint',seat:'relSeat',region:'relRegion',cabinet:'relCabinet',bench:'relBench'}
Object.assign(dict,{
 muLead:['首长与议员','Mayor and council','Alcaldía y concejo','Maire et conseil'],
 muBoard:['同一议会','Same council','Mismo concejo','Même conseil'],
 muDepartment:['市镇部门关联','Municipal staff','Personal municipal','Personnel communal'],
 muTerm:['任期重叠','Overlapping terms','Mandatos coincidentes','Mandats concomitants'],
 muElection:['同地同届选举','Same local election','Misma elección local','Même scrutin local'],
 muRegistry:['同一州名录列为两地主管','Listed for both communities','Figura para ambas localidades','Figure pour les deux communes'],
 muClerk:['同一人跨镇担任书记官或副职','Clerk or deputy in another township','Secretaría o suplencia en otro municipio','Greffier ou adjoint dans une autre commune'],
 muPosting:['同一评估员跨镇任职','Same assessor in another town','Mismo asesor en otra localidad','Même évaluateur dans une autre commune'],
 muLeague:['同为市政联盟董事会成员','Municipal League board members','Miembros de la junta municipal regional','Membres du conseil de la ligue municipale'],
 muPolicy:['同为区域政策委员会代表','Regional policy board delegates','Delegados de la junta regional','Délégués au comité régional'],
 muTransport:['同为交通委员会表决成员','Transportation council voting members','Con voto en el consejo de transporte','Membres votants du conseil des transports'],
 muJoint:['同县监督委员会','Same county board of supervisors','Misma junta de supervisores del condado','Même conseil de superviseurs du comté'],
 muMetro:['纽约市及区级首长','NYC and borough leaders','Autoridades de Nueva York y sus distritos','Responsables de New York et des arrondissements'],
 muPlanning:['同一规划委员会','Same planning commission','Misma comisión de urbanismo','Même commission d’urbanisme'],
 muOffice:['同一市镇','Same municipality','Mismo municipio','Même commune'],
 muDesk:['县选务岗位 · 同辖区','County election office · same jurisdiction','Oficina electoral · misma jurisdicción','Bureau électoral · même territoire'],
 muArea:['辖区关联','Shared jurisdiction','Jurisdicción común','Territoire commun']
})
for(const k of ['coDelegation','coBoard','coSame','coSeat','coState','muLead','muBoard','muPlanning','muElection','muTerm','muJoint','muPosting','muClerk','muRegistry','muTransport','muLeague','muPolicy','muMetro','muDepartment','muOffice','muArea','muDesk'])relationKinds[k]=k
const nfName=(p)=>li()?p.name:p.zh||p.name
const netOffice=p=>{
 const town=graphTown(p)
 return [p.town?muPosition(p):t(leaders[p.id]||office(p)),town&&muText(town),p.county&&coText(coPart(p)),p.state&&shortSeat(p),p.evidence==='election'&&t('mu_election'),p.swis&&t('mu_directory'),p.evidence==='directory'&&!p.swis&&t('mu_other'),p.evidence==='filing'&&t('mu_filing'),p.end&&!p.town&&t('netOld')].filter(Boolean).join(' · ')
}
const connectionCount=n=>tr(`${n} 位关联人物`,`${n} ${n===1?'connection':'connections'}`,`${n} conexiones`,`${n} relations`)
const networkTarget=id=>({person:graph.canonical(id)||id})
const netBadge=(p)=>`<a class="netQuick" href="${h(url('network',networkTarget(p.id)))}" aria-label="${h(nfName(p)+' · '+t('discover'))}" title="${h(nfName(p)+' · '+t('discover'))}">${icon('network')}<span>${t('connections')}</span></a>`
const withNetwork=(p,code)=>`<div class="netRow">${code}${netBadge(p)}</div>`
const netLink=(id,txt,cls='')=>link('network',networkTarget(id),txt,cls)
const netCenter=()=>graph.canonical(params.person)||people.find(p=>p.office==='potus')?.id||graph.ids[0]
const relationTag=(kind)=>`<span class="netTag rel-${kind}"><i></i>${t(relationKinds[kind])}</span>`
const netFactKind=(edge,k)=>edge.facts.find(f=>f.kind===k)?.kind||edge.facts[0].kind
const namedSource=(p)=>{
 const day=p.checked||p.roles?.find(r=>r.url===p.url)?.checked
 return external(p.url,h(nfName(p)+(day?' · '+day:'')))
}
function netCounts(edges){
 const counts={}
 for(const {facts} of edges){
  const kinds=facts.length===1?[facts[0].kind]:new Set(facts.map(f=>f.kind))
  for(const kind of kinds)counts[kind]=(counts[kind]||0)+1
 }
 return Object.entries(relationKinds).filter(([k])=>counts[k]).map(([k,v])=>[k,v,counts[k]])
}
function summaryNetwork(p){
 const id=graph.canonical(p.id),items=graph.links(id)
 const chips=netCounts(items).sort((x,y)=>y[2]-x[2])
 const comparing=page==='network'&&!params.mode&&!params.id&&id!==netCenter()
 const count=items.length?connectionCount(items.length):t('netEmpty')
 return `<section class="profileNet">
 ${netLink(id,`${icon('network')}<b>${bi('discover')}</b><span>${h(count)}</span>${icon('arrow')}`,'toNet')}
 <div>${chips.map(([k,v,n])=>link('network',{person:id,rel:k},relationTag(k)+' '+n)).join('')}
 ${comparing?link('network',{person:netCenter(),to:id},t('findPath')+icon('arrow'),'pairLink'):''}</div>
 </section>`
}
function netTabs(active){
 const person=netCenter()
 const last=params.person?person:lastCenters[0]
 return `<div class="tabs compact netTabs">${[['netPeople',last?{person:last}:{}],['com',{mode:'com'}],['votes',{mode:'votes'}]].map(([k,o])=>link('network',o,bi(k),active===k?'netActive':'')).join('')}</div>`
}
const lastCenters=[]
function netPickButton(p,asTarget=false){
 const mode=asTarget?'target':'focus'
 return `<button type="button" class="netPick ${!p?'emptyPick':''}" data-net-pick="${mode}">
 ${icon(asTarget?'search':'count')}<span><small>${t(asTarget?'findPath':'center')}</small><strong>${p?personName(p):bi('secondPerson')}</strong></span>${icon(asTarget?'arrow':'down')}</button>`
}
function netControls(center,target){
 return `<div class="netPickers">${netPickButton(center)}
 ${target?link('network',{person:target.id,to:center.id,...(params.via?{via:params.via}:{})},icon('swap')+`<span class="hiddenText">${t('netSwap')}</span>`,'swapNet'):`<span class="netBridge">${icon('network')}</span>`}
 ${netPickButton(target,true)}
 ${target?netLink(center.id,icon('close')+`<span class="hiddenText">${t('netReset')}</span>`,'clearPair'):''}
 <button type="button" class="btn copyNet" data-net-copy>${icon('copy')}<span>${t('netCopy')}</span></button></div>`
}
function netPick(mode,source=netCenter()){
 const title=mode==='focus'?'center':mode==='extend'?'chainExtend':'findPath'
 lookup.innerHTML=`<div class="dHead"><b>${bi(title)}</b>${button('close',icon('close'),'iconBtn',t('close'))}</div>
 <div class="netLookup">${mode!=='focus'?`<p>${t('center')} · ${h(nfName(who[source]))}</p>`:''}
 ${mode==='extend'?`<label class="chainAvoid"><input type="checkbox" id="chainAvoid" checked>${t('chainAvoid')}</label><div role="status" id="chainReason"></div>`:''}
 <label class="q">${icon('search')}<input type="search" id="relFind" autocomplete="off" maxlength="80" data-source="${source}" data-pick="${mode}" aria-label="${t('choosePerson')}" placeholder="${t('choosePerson')}"></label>
 <div id="netMatches"></div></div>`
 netSuggestions('',mode)
 lookup.showModal();$('#relFind').focus()
}
function netSuggestions(q,mode){
 const root=mode==='extend'?$('#relFind').dataset.source:netCenter(),term=normalize(q)
 const first=[...lastCenters,...saved,'us-potus','us-vpotus','us-state','us-roberts','gov-ca','S000033','J000299','T000250','gov-tx','us-defense']
 const ordered=term?graph.ids:[...new Set(first.map(id=>graph.canonical(id)).filter(Boolean))]
 const words=q.trim().split(/\s+/).map(normalize)
 function quality(p){
  const fields=[normalize(p.name),normalize(p.zh),normalize(p.id)]
  if(fields.includes(term))return 0
  if(fields.some(s=>s.startsWith(term)))return 1
  return fields.some(s=>s.includes(term))?2:3
 }
 // Keep only the first screen of each rank even for broad place searches.
 const buckets=Array.from({length:8},()=>[])
 for(const id of ordered){
  if(id===root)continue
  const p=who[id]
  if(term){
   const key=graphSearchKey(p)
   if(!words.every(w=>key.includes(w)))continue
  }
  const rank=term?quality(p)*2+Number(!!p.end&&!p.town):0
  if(buckets[rank].length<60)buckets[rank].push(p)
  if(buckets[0].length===60)break
 }
 const matches=buckets.flat()
 $('#netMatches').innerHTML=matches.slice(0,60).map(p=>{
  const content=`${partyDot(p.party)}<b>${personName(p)}</b><span>${h(netOffice(p))}${p.evidence?' · '+t('mu_pending'):''}</span>${icon('next')}`
  if(mode==='extend')return `<button type="button" class="chooseNet" data-cgoal="${p.id}">${content}</button>`
  return link('network',mode==='target'?{person:root,to:p.id}:networkTarget(p.id),content,'chooseNet')
 }).join('')+(!matches.length?`<p class="empty">${term&&[who[root].zh,who[root].name].map(normalize).includes(term)?t('netSame'):t('empty')}</p>`:'')
}
function evidence(f,left,right){
 const a=who[left],b=who[right]
 let headline='',context='',refs=''
 if(f.kind==='muRegistry'){
  headline=bi('mu_registryPeers')
  context=[a,b].map(x=>muText(graphTown(x))+' · '+muPosition(x)).join(' / ')
  refs=external(f.source,t('mu_registry'))
 }else if(['muJoint','muPosting','muClerk','muTransport'].includes(f.kind)){
  const county=countyById.get(f.county)
  headline=coLink(county)
  context=[a,b].map(x=>muText(graphTown(x))+' · '+muPosition(x)).join(' / ')
  refs=external(f.source,t(['muPosting','muClerk'].includes(f.kind)?'mu_contract':f.kind==='muTransport'?'mu_voteRoll':'mu_joint'))+namedSource(a)+namedSource(b)
 }else if(f.kind==='muLeague'){
  headline=bi(muLeagueLabel(a))
  context=[a,b].map(x=>muText(graphTown(x))+' · '+muPosition(x)).join(' / ')
  refs=external(f.source,t(muLeagueLabel(a)))+namedSource(a)+namedSource(b)
 }else if(f.kind==='muPolicy'){
  headline=bi('mu_policyList')
  context=[a,b].map(x=>muText(graphTown(x))+' · '+muPosition(x)).join(' / ')
  refs=[a,b].map(x=>external(x.policySource,h(x.name)+' · '+muTitle(graphTown(x)))).join('')
 }else if(f.kind==='muDesk'){
  const county=countyById.get(f.county),g=townById.get(f.town),desk=muDesks.get(f.county)
  const record=desk.person.roles.find(r=>r.role===desk.role&&!r.evidence&&r.url)
  headline=muLink(g)+' · '+coLink(county)
  context=h(record.title)+' · '+t('mu_deskNote')
  refs=external(f.source,t('mu_fedGuide'))+external(record.url,t('mu_areaList'))+namedSource(a.town?a:b)
 }else if(f.town){
  const town=townById.get(f.town),c=countyById.get(f.county)
  headline=muLink(town)
  context=[muPosition(a),muPosition(b),town.state,c&&'FIPS '+c.id].filter(Boolean).join(' · ')
  if(f.kind==='muMetro')context=[a,b].map(x=>muText(graphTown(x))+' · '+muPosition(x)).join(' / ')
  if(a.evidence==='filing'||b.evidence==='filing')context+=' · '+(a.unitCode||b.unitCode)+' · '+t('mu_filingNote')
  if(a.swis||b.swis)context+=' · SWIS '+[...new Set([a.swis,b.swis].filter(Boolean))].join(' / ')+' · '+t('mu_directoryNote')
  if(f.kind==='muTerm')context+=' · '+f.start+' – '+f.end
  if(a.unitConflict||b.unitConflict)context+=' · '+t('mu_conflict')
  if([a,b].some(p=>p.evidence==='directory'&&!p.swis&&!p.unitConflict))context+=' · '+t('mu_otherNote')
  if(f.date)context+=' · '+f.date
  if(a.evidence==='election'||b.evidence==='election')context+=' · '+t('mu_evidence')
  refs=(c?coLink(c):'')+namedSource(a)+muSupportLink(a)+namedSource(b)+muSupportLink(b)
 }else if(f.county){
  const c=countyById.get(f.county)
  headline=coTitle(c)
  context=[t(office(a)),t(office(b))].join(' · ')+' · '+c.state+' · FIPS '+c.id
  if(f.kind==='coDelegation')context+=' · '+f.district
  if(f.kind==='coSeat')context+=' · '+shortSeat(a.county?b:a)+' · '+t('coMapNote')
  refs=coLink(c,t('counties')+icon('next'))+namedSource(a)+namedSource(b)
 }else if(f.kind==='com'){
  const c=(f.past?DB.pastCommittees:DB.committees)[f.key]
  const dataset=f.past?'https://github.com/unitedstates/congress-legislators/blob/65259e46abc0b11f9e643f06a021b1d5dd5dbdc2/committee-membership-current.yaml':DB.meta.sources.congress?.find(x=>x.includes('committee-membership-current'))||'https://github.com/unitedstates/congress-legislators'
  headline=committeeName(c)
  context=(f.past?'2025-07-01':DB.meta.checked.congress)+' · '+h(f.key)
  refs=(f.past?'':link('network',{mode:'com',id:f.key},t('com')+icon('next')))+external(dataset,t('source'))
 }else if(f.kind==='vote'){
  const v=DB.votes.find(v=>v.num===f.num)
  const voter=who[f.voter],nominee=who[f.nominee]
  headline=`${h(nfName(voter))} → ${h(nfName(nominee))} · ${bi(f.choice==='T'?'tie':f.choice)}`
  context=`${v.date} · #${v.number||v.num} · ${t(v.office)} · ${score(v)}`
  refs=link('network',{mode:'votes',num:v.num},t('vote')+icon('next'))+external(ballotURL(v),t('source'))
 }else if(f.kind==='appoint'){
  headline=h(nfName(who[f.president]))+' → '+h(nfName(who[f.justice]))
  context=t('nom')+' → '+t('justice_sc')
  refs=external(who[f.justice].url,t('source'))
 }else if(f.kind==='seat'){
  const x=who[f.a],y=who[f.b]
  headline=`${h(nfName(x))} → ${h(nfName(y))}`
  context=`${t(office(x))} ${x.state?shortSeat(x):''} · ${x.end} / ${y.since}`
  if(x.why==='unlisted')context=`${t(office(x))} · ${t('unlisted')} ${x.end} · ${t('term')} ${y.since}`
  refs=namedSource(x)+namedSource(y)
 }else if(f.kind==='region'){
  headline=st(f.state)
  context=[a,b].map(p=>t(office(p))+(p.district?' #'+p.district:'')).join(' · ')
  refs=link('regions',{state:f.state},t('regions')+icon('next'))+namedSource(a)+namedSource(b)
 }else{
  headline=bi(f.kind==='bench'?'court':'exec')
  context=t(office(a))+' · '+t(office(b))
  refs=namedSource(a)+namedSource(b)
 }
 return `<div class="netFact rel-${f.kind}">${relationTag(f.kind)}<b>${headline}</b><p>${h(context)}</p><div class="factLinks">${refs}</div></div>`
}
function netSide(id,edge,filter){
 if(!edge)return ''
 const shared=graph.shared(id,edge.id).length
 const p=who[edge.id],ordered=[...edge.facts].sort((a,b)=>Number(b.kind===filter)-Number(a.kind===filter))
 return `<section class="netInfo" id="netInfo" aria-live="polite">
 <div class="netSmallHead"><span>${bi('netEvidence')}</span>${partyDot(p.party)}${h(p.party?t(p.party):'')}</div>
 <h3>${personName(p)}</h3><p>${h(netOffice(p))}</p>
 <div class="netActions">${netLink(p.id,icon('network')+`<span>${bi('focus')}</span>`+icon('arrow'),'btn dark')}<button class="btn" data-person="${p.id}">${bi('netProfile')}</button></div>
 ${link('network',chainRoute([id,p.id],true),icon('network')+t('chainFollow'),'btn chainFollow')}
 <div class="netCompare">${link('network',{person:id,to:p.id},'<span>'+bi(shared?'netShared':'netCompare')+'</span>'+(shared?'<b>'+shared+'</b>':'')+icon('arrow'))}</div>
 <div class="netFacts">${ordered.map(f=>evidence(f,id,p.id)).join('')}</div></section>`
}
function orbit(id,items,peer,filter,asList){
 const p=who[id]
 const center=`<button class="orbCenter" data-person="${id}"><span class="orbSeal">${icon('network')}</span><b>${personName(p)}</b><span>${h(netOffice(p))}</span></button>`
 const slots=[[1,1],[3,1],[1,3],[3,3],[1,2],[3,2]]
 const lines=[],nodes=[]
 // Name cards stay in fixed lanes, with a matching, individually selectable spoke.
 items.forEach((e,i)=>{
  const n=who[e.id],active=e.id===peer,kind=netFactKind(e,filter)
  const grade=chainWeight(id,e.id,e.facts),tone='rel-'+kind+' lv'+grade,extra=e.facts.length-1
  const label=`${relationTag(kind)}${extra?`<i class="extraRel">+${extra}</i>`:''}`
  const [x,y]=slots[items.length===1?5:items.length===2?i+4:items.length===3?[0,5,2][i]:i]
  const d=`M 50 50 Q ${x===1?30:70} 50 ${x===1?16:84} ${y===1?16:y===3?84:50}`
  lines.push(`<g class="${tone} ${active?'selected':''}" data-net-peer="${e.id}"><path d="${d}"/><path d="${d}" class="wireHit"/></g>`)
  nodes.push(`<button type="button" class="orbNode ${tone}" aria-pressed="${active}" data-net-peer="${e.id}" style="grid-column:${x};grid-row:${y}" title="${h(n.name+' · '+n.zh)}">
   <strong>${personName(n)}</strong>${asList?`<span class="netOffice">${h(netOffice(n))}</span>`:''}
   <span class="orbLabel">${label}<span class="orbTier">${t(chainColor[grade])}</span></span>${asList?icon('next'):''}</button>`)
 })
 if(asList)return `<div class="netRows">${nodes.join('')}</div>`
 return `<div class="netOrbit"><svg class="wires" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${lines.join('')}</svg>${center}${nodes.join('')}</div>`
}
const graphMode=()=>params.layout==='list'?'netList':'netView'
function netLayouts(value){
 return `<div class="netSwitch">${[['chain','netChain','network'],['graph','netView','local'],['list','netList','menu']].map(([mode,label,glyph])=>`<button data-layout="${mode}" aria-pressed="${value===mode}">${icon(glyph)}${t(label)}</button>`).join('')}</div>`
}
const showChain=()=>params.layout==='chain'||(!params.layout&&!params.rel&&!params.filterName&&!params.peer&&!params.pg)
function gallery(){
 const id=netCenter(),p=who[id],all=graph.links(id)
 const kind=Object.hasOwn(relationKinds,params.rel)?params.rel:'all',q=params.filterName||''
 const words=q.trim().split(/\s+/).map(normalize).filter(Boolean)
 const list=all.filter(e=>(kind==='all'||e.facts.some(f=>f.kind===kind))&&words.every(w=>graphSearchKey(who[e.id]).includes(w)))
 // Within federal categories follow the order used in the directory.
 list.sort((a,b)=>a.facts[0].kind===b.facts[0].kind&&['cabinet','bench','appoint'].includes(a.facts[0].kind)?
  (federalOrder.get(a.id)??999)-(federalOrder.get(b.id)??999):0)
 // Give a first impression of the range of records before paging through a large group.
 if(kind==='all'&&list.length>6){
  const kinds=new Set(),first=new Set()
  for(const edge of list){
   const k=edge.facts[0].kind
   if(!kinds.has(k)){kinds.add(k);first.add(edge)}
  }
  list.sort((a,b)=>Number(first.has(b))-Number(first.has(a)))
 }
 const per=6,last=Math.ceil(list.length/per)
 const peer=graph.canonical(params.peer),selectedIndex=list.findIndex(e=>e.id===peer)
 const pg=selectedIndex>=0?Math.floor(selectedIndex/per)+1:Math.max(1,Math.min(last,parseInt(params.pg,10)||1))
 const items=list.slice((pg-1)*per,pg*per)
 const selected=items.find(e=>e.id===peer)||items[0]
 const counts=[['all','relAll',all.length],...netCounts(all)]
 const filters=counts.map(([k,key,n])=>`<button data-net-kind="${k}" class="rel-${k}" aria-pressed="${k===kind}">${k==='all'?'':'<i></i>'}${t(key)} <b>${n}</b></button>`).join('')
 const switcher=netLayouts(params.layout==='list'?'list':'graph')
 const pages=last<=1?'':`<div class="pager netPager"><button data-net-page="${pg-1}" aria-label="${t('prev')}" ${pg===1?'disabled':''}>${icon('prev')}</button><span>${1+(pg-1)*per}–${Math.min(list.length,pg*per)} / ${list.length}</span><button data-net-page="${pg+1}" aria-label="${t('next')}" ${pg===last?'disabled':''}>${icon('next')}</button></div>`
 const missing=`<div class="empty">${all.length?t('empty'):t('netEmpty')}<br>${p.state?link('regions',{state:p.state},t('regions')+icon('arrow'),'ext'):''}${all.length?netLink(id,t('reset'),'btn'):''}</div>`
 return `<div class="netKinds">${filters}</div><div class="netColumns">
 <section class="netField"><div class="netTools">${switcher}<label class="q">${icon('search')}<input type="search" id="filterNet" aria-label="${t('netFilter')}" placeholder="${t('netFilter')}" value="${h(q)}" maxlength="80"></label></div>
 ${items.length?orbit(id,items,selected.id,kind,graphMode()==='netList'):missing}
 <div class="netFieldBottom"><span>${tr('选择人物或连线查看依据','Select a person or link for evidence','Selecciona una persona o un enlace','Choisissez une personne ou un lien')}</span>${pages}</div></section>
 ${netSide(id,selected,kind)}</div>`
}
function netPath(id,target){
 const shared=graph.shared(id,target)
 const via=shared.find(e=>e.id===graph.canonical(params.via))
 const chain=via?[id,via.id,target]:graph.path(id,target)
 const choices=shared.map(e=>{
  const p=who[e.id],name=dual()&&p.zh&&p.zh!==p.name?p.zh+' · '+p.name:nfName(p)
  return [e.id,name+'  —  '+t(relationKinds[e.left[0].kind])+' / '+t(relationKinds[e.right[0].kind])]
 })
 const chooseVia=shared.length?`<div class="netShared">
  <label for="netVia"><span>${bi('netShared')}</span> <b>${shared.length}</b></label>
  <select id="netVia" data-set="via">${opts([['',t('netMiddle')],...choices],via?.id||'')}</select>
  ${via?link('network',{person:id,to:target},t('netPath'),'ext'):''}</div>`:''
 const length=chain.length-1
 const count=tr(`${length} 步关联`,`${length} ${length===1?'step':'steps'}`,`${length} ${length===1?'paso':'pasos'}`,`${length} ${length===1?'étape':'étapes'}`)
 const rows=chain.map((key,i)=>{
  const p=who[key],prev=chain[i-1]
  const edge=prev&&graph.links(prev).find(e=>e.id===key)
  return `${edge?`<div class="netStep lv${chainWeight(prev,key,edge.facts)}">${chainStrength(chainWeight(prev,key,edge.facts))}${edge.facts.map(f=>evidence(f,prev,key)).join('')}</div>`:''}
  <div class="pathPerson"><span>${String(i+1).padStart(2,'0')}</span>
  <button data-person="${key}"><strong>${personName(p)}</strong><span>${h(netOffice(p))}</span></button>
  ${link('network',chainRoute(chain.slice(0,i+1),true),'+ '+t('chainOpen'),'netQuick')}</div>`
 }).join('')
 return `<div class="pathSection"><div class="pathHeading"><h3>${bi(via?'netVia':'netPath')}</h3>${length>0?`<b>${count}</b>`:''}${netLink(id,t('netReturn')+icon('arrow'),'more')}</div>
 ${length>0?link('network',chainRoute(chain,true),icon('network')+bi('chainFollow'),'btn dark chainFollow'):''}
 ${chooseVia}
 ${length>0?rows:`<p class="empty">${t(length===0?'netSame':'netNoPath')}</p>`}</div>`
}
function relationshipView(){
 const id=netCenter(),target=graph.canonical(params.to),p=who[id]
 if(lastCenters[0]!==id){
  const i=lastCenters.indexOf(id)
  if(i>-1)lastCenters.splice(i,1)
  lastCenters.unshift(id);lastCenters.length=Math.min(lastCenters.length,7)
 }
 const recap=lastCenters.slice(1,5).map(k=>netLink(k,h(nfName(who[k])))).join('')
 return `<section class="paper netScene">
 ${head('network',netTabs('netPeople'))}
 ${params.person&&!graph.canonical(params.person)||params.to&&!target?`<p role="alert">${t('netUnavailable')}</p>`:''}
 ${netControls(p,target?who[target]:null)}
 ${!target&&graphTown(p)?`<div class="coJump">${muLink(graphTown(p))}${namedSource(p)}${muSupportLink(p)}</div>`:''}
 ${!target?coProfileLinks(p,true):''}
 <div id="netPanel">${target?netPath(id,target):showChain()?chainShell():gallery()}</div>
 ${recap?`<div class="netRecent">${t('netRecent')}${recap}</div>`:''}
 <p class="netNote">${bi('netFoot')}</p></section>`
}
function netSet(fields,scroll=false){
 const n={...params,...fields,person:netCenter()}
 for(const k of Object.keys(n))if(!n[k])delete n[k]
 history.replaceState(null,'',url('network',n))
 params=n
 const panel=$('#netPanel'),input=$('#filterNet')
 const retain=input&&document.activeElement===input&&'filterName' in fields
 const node=document.createElement('div')
 node.innerHTML=gallery()
 if(retain){
  // Leave the composing input attached so a Chinese IME keeps its selection.
  const field=panel.querySelector('.netField'),fresh=node.querySelector('.netField')
  while(field.children.length>1)field.lastElementChild.remove()
  field.append(...Array.from(fresh.children).slice(1))
  panel.querySelector('.netInfo')?.remove()
  const info=node.querySelector('.netInfo')
  if(info)field.after(info)
 }else panel.replaceChildren(...node.childNodes)
 if(scroll&&matchMedia('(max-width:850px)').matches)$('#netInfo')?.scrollIntoView({block:'nearest'})
}
document.addEventListener('click',async e=>{
 const a=e.target.closest('[data-net-pick],[data-net-copy],[data-net-kind],[data-layout],[data-net-page],[data-net-peer]')
 if(!a)return
 const d=a.dataset
 if(d.netPick)netPick(d.netPick)
 if(d.netKind)netSet({rel:d.netKind==='all'?'':d.netKind,pg:'',peer:'',filterName:''})
 if(d.layout){
  if(showChain()||d.layout==='chain'){
   const n={person:netCenter(),layout:d.layout}
   for(const key of ['arms','trail'])if(params[key]!==undefined)n[key]=params[key]
   history.replaceState(null,'',url('network',n));render()
  }else netSet({layout:d.layout})
 }
 if(d.netPage)netSet({pg:d.netPage,peer:''})
 if(d.netPeer){
  netSet({peer:d.netPeer},true)
  if(e.detail===0)$(`button[data-net-peer="${d.netPeer}"]`)?.focus({preventScroll:true})
 }
 if('netCopy' in d){
  const address=location.href.split('#')[0]+url('network',{...params,person:netCenter()})
  try{
   await navigator.clipboard.writeText(address)
   a.classList.add('copied');a.querySelector('span').textContent=t('netCopied')
   setTimeout(()=>{a.classList.remove('copied');a.querySelector('span').textContent=t('netCopy')},1700)
  }catch{prompt(t('netCopy'),address)}
 }
})
function netInput(el){
 if(el.id==='relFind')netSuggestions(el.value,el.dataset.pick)
 if(el.id==='filterNet'){
  netSet({filterName:el.value,pg:'',peer:''})
 }
}
