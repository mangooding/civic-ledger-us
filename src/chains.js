// A key is a sequence of canonical public IDs. The same person can occur on
// different branches. A repeated ancestor is navigable, never recursively copied.
const chainColor=['chainWeak','chainMedium','chainStrong']
const chainMediumKinds=new Set(['com','bench','cabinet','seat','coDelegation','coBoard','muLead','muBoard','muJoint','muPosting','muClerk','muPolicy','muLeague','muTransport','muMetro','muPlanning','muDepartment','muTerm'])
function chainWeight(a,b,facts){
 if(who[a].evidence||who[b].evidence||who[a].groupedOffice||who[b].groupedOffice)return 0
 const kinds=new Set(facts.map(f=>f.kind))
 if(kinds.has('appoint')||kinds.has('vote')||
   kinds.has('muTerm')&&kinds.has('muBoard')||
   new Set(facts.filter(f=>f.kind==='com').map(f=>f.key)).size>=2)return 2
 return facts.some(f=>chainMediumKinds.has(f.kind))?1:0
}
const chainName=key=>key.slice(key.lastIndexOf('.')+1)
const chainParent=key=>key.includes('.')?key.slice(0,key.lastIndexOf('.')):''
function chainEdges(id){
 const rows=graph.links(id).map(e=>({...e,level:chainWeight(id,e.id,e.facts)}))
 // Within a tier show a range of relation types before another of the same type.
 const kinds=new Set()
 for(const e of rows){
  const kind=e.level+e.facts[0].kind
  e.first=Number(!kinds.has(kind));kinds.add(kind)
 }
 return rows.sort((a,b)=>b.level-a.level||b.first-a.first||b.facts.length-a.facts.length)
}
function chainState(root,query){
 const open=new Map()
 let pick=root,stale=false
 // Re-validate shared branches against today's records, including the last hop.
 function valid(key){
  const tokens=key.split('.'),seen=new Set()
  if(tokens[0]!==root||tokens.length>180)return false
  for(let i=0;i<tokens.length;i++){
   const id=tokens[i]
   if(seen.has(id)||graph.canonical(id)!==id||i&&!graph.links(tokens[i-1]).some(e=>e.id===id))return false
   seen.add(id)
  }
  return true
 }
 if(query.arms!==undefined){
  const parts=query.arms.split(',').filter(Boolean)
  if(parts.length>600)stale=true
  for(const entry of parts.slice(0,600)){
   const key=entry.slice(1)
   if(!/^[sfp]/.test(entry)||!valid(key)){stale=true;continue}
   open.set(key,entry[0])
  }
  if(query.trail&&valid(query.trail))pick=query.trail
  else if(query.trail)stale=true
 }else{
  open.set(root,'s')
  const lead=chainEdges(root)[0]?.id
  if(lead){
   pick=root+'.'+lead
   if(graph.links(lead).some(e=>e.id!==root))open.set(pick,'s')
  }
 }
 return {root,open,pick,stale}
}
const chainSerialize=state=>({arms:[...state.open].map(([k,v])=>v+k).join(','),trail:state.pick})
function chainRoute(ids,extend=false){
 const open=new Map(),pick=ids.join('.')
 for(let i=1;i<ids.length;i++)open.set(ids.slice(0,i).join('.'),'p')
 if(extend)open.set(pick,'s')
 return {layout:'chain',person:ids[0],...chainSerialize({open,pick})}
}
function chainModel(state){
 const {open,root,pick}=state,pinned=new Map(),nodes=[],lookup=new Map(),people=new Set()
 let cursor=0,depth=0
 // A chosen path can pass through a neighbor outside the initial preview.
 for(let key of [...open.keys(),pick]){
  while(key!==root){
   const parent=chainParent(key)
   if(!parent)break
   if(!pinned.has(parent))pinned.set(parent,new Set())
   const set=pinned.get(parent)
   if(set.has(chainName(key)))break
   set.add(chainName(key));key=parent
  }
 }
 function visit(id,key,level,parent,edge){
  const mode=open.get(key),pins=pinned.get(key)
  const row={key,id,parent,level,edge,mode,top:cursor,children:[],active:pick===key||pick.startsWith(key+'.')}
  nodes.push(row);lookup.set(key,row);people.add(id)
  depth=Math.max(depth,level)
  if(mode||pins){
   const ancestors=new Set(key.split('.'))
   const choices=chainEdges(id).filter(e=>!ancestors.has(e.id))
   // Preview varied evidence types. The complete branch still lists every neighbor.
   if(mode==='s'){
    const siblings=parent?.preview
    choices.sort((a,b)=>Number(siblings?.has(a.id)||false)-Number(siblings?.has(b.id)||false)||Number(b.first)-Number(a.first))
   }
   const limit=mode==='f'?choices.length:mode==='s'?(parent?2:3):0
   row.preview=new Set(choices.slice(0,limit).map(e=>e.id))
   row.count=choices.length
   for(const [i,e] of choices.entries()){
    if(i<limit||pins?.has(e.id))row.children.push(visit(e.id,key+'.'+e.id,level+1,row,e))
   }
   const left=choices.length-row.children.length
   if(left>0&&mode!=='p'){
    const more={more:left,key:key+'!',parent:row,level:level+1,top:cursor,mid:cursor,bottom:cursor}
    row.children.push(more);nodes.push(more);cursor+=.61
   }
  }
  if(!row.children.length)cursor++
  row.bottom=row.children.at(-1)?.bottom??row.top
  row.mid=(row.top+row.bottom)/2
  return row
 }
 visit(root,root,0,null,null)
 return {nodes,lookup,people:people.size,depth,height:cursor}
}

const chainStrength=n=>`<span class="chainLevel lv${n}"><i></i>${h(t(chainColor[n]))}</span>`
function chainShell(){
 const tool=(key,symbol)=>`<button type="button" data-ct="${key}" aria-label="${h(t(key))}" title="${h(t(key))}">${symbol}</button>`
 return `<div class="chainWorkspace">
 <div class="chainTop">${netLayouts('chain')}
 <div class="chainLegend">${[2,1,0].map(chainStrength).join('')}
 <details><summary>${t('chainRules')}</summary><div>${[2,1,0].map(n=>`<p class="lv${n}">${bi('chainRule'+(3-n))}</p>`).join('')}</div></details></div>
 <div class="chainTools">${tool('chainUndo','↶')}${tool('chainReset',t('reset'))}${tool('chainWide',icon('open')+t('chainWide'))}</div></div>
 <div class="chainArea"><div class="chainMain">
 <div class="chainTrail" aria-label="${h(t('chainHere'))}"></div>
 <div class="chainWindow"><div id="chainCanvas" tabindex="0" role="region" aria-label="${h(t('netChain'))}">
 <div class="chainSize"><div class="chainStage"></div></div></div>
 <div class="chainToolbar">${tool('chainToRoot','◎')}${tool('chainMinus','−')}<output></output>${tool('chainPlus','＋')}${tool('chainFit',t('chainFit'))}</div></div>
 <div class="chainBottom"><span class="chainCount" aria-live="polite"></span>
 <button data-ct="chainUnfold">＋ ${t('chainUnfold')}</button></div>
 </div><aside class="chainAside"></aside></div>
 <p class="chainCaption">${bi('chainHint')}</p></div>`
}
function chainSteps(node){
 if(!node.parent)return ''
 const path=[]
 for(let r=node;r;r=r.parent)path.unshift(r)
 const steps=path.map((r,i)=>{
  const p=who[r.id],tier=r.edge?.level
  const connection=i?`<div class="stepRule lv${tier}">${chainStrength(tier)}<span>${r.edge.facts.map(f=>t(relationKinds[f.kind])+(f.kind==='muTerm'?' · '+f.start+' – '+f.end:'')).join(' · ')}</span></div>`:''
  return `${connection}<div class="stepPerson">
    <button type="button" data-cjump="${r.key}">${i+1}. ${h(nfName(p))}</button>
    ${p.evidence?`<b class="chainPending">${t('mu_pending')}</b>`:''}
    <small>${h(netOffice(p))}</small><div class="factLinks">${namedSource(p)}${muSupportLink(p)}</div>
   </div>`
 }).join('')
 return `<details class="chainSteps"><summary>${t('chainReview')} · ${path.length-1}</summary>${steps}</details>`
}
function chainInspector(node){
 const {id,key,parent,edge,mode}=node,p=who[id],edges=chainEdges(id)
 const stateID='gov-'+(p.state||'').toLowerCase()
 const visited=new Set(key.split('.'))
 const nextLocal=types=>edges.find(e=>!visited.has(e.id)&&!who[e.id].evidence&&e.facts.some(f=>types.includes(f.kind)))?.id
 const county=p.town&&nextLocal(['muArea'])
 const council=p.town&&nextLocal(['muBoard'])
 const partner=p.town&&nextLocal(['muJoint'])
 const seenTowns=new Set([...visited].map(k=>who[k]?.town).filter(Boolean))
 const across=p.county&&edges.find(e=>!visited.has(e.id)&&!who[e.id].evidence&&e.facts.some(f=>f.kind==='muDesk'&&!seenTowns.has(f.town)))?.id
 const targets=[[across,'mu_otherTown'],[partner,'mu_joinLink'],[p.town&&nextLocal(['muLeague']),'mu_leagueJump'],[p.town&&nextLocal(['muPolicy']),'mu_jumpPolicy'],[p.town&&nextLocal(['muPosting','muClerk','muRegistry']),'mu_jumpPost'],[p.town&&nextLocal(['muTransport']),'mu_jumpVote'],[council,'chainToCouncil'],[p.town&&nextLocal(['muDesk']),'mu_jumpDesk'],[county,'chainToCounty'],[stateID,'chainToState'],['us-potus','chainToNational']].filter(([next])=>next&&who[next]&&!visited.has(next))
 const jumps=targets.length?`<div class="chainJumps">${targets.map(([next,label])=>`<button type="button" data-ct="chainQuick" data-cgoal="${next}">${t(label)} ${icon('next')}</button>`).join('')}</div>`:''
 const summary=edge?`<div class="chainOrigin">${chainStrength(edge.level)}<button data-cjump="${parent.key}">${h(nfName(who[parent.id]))}</button>${icon('arrow')}</div>`:`<div class="chainOrigin">${bi('chainStart')}</div>`
 const tools=edges.length&&node.count!==0?`<button class="btn dark" data-ca="${key}">${mode==='f'?t('chainTidy'):t('chainFull')} · ${edges.length}</button>`:''
 const related=edges.length?`<div class="chainDirect">
 <div><b>${t('chainDirect')}</b><span>${edges.length}</span></div>
 <label class="q">${icon('search')}<input type="search" id="chainFind" maxlength="80" aria-label="${h(t('netFilter'))}" placeholder="${h(t('netFilter'))}"></label>
 <div class="chainMatches"></div></div>`:`<p>${t('netEmpty')}</p>`
 const facts=edge?`<div class="chainProof">${edge.facts.map(f=>evidence(f,parent.id,id)).join('')}</div>`:`<div class="factLinks">${namedSource(p)}${muSupportLink(p)}</div>`
 return `${summary}<h3>${personName(p)}</h3><p>${h(netOffice(p))}</p>${muSharedOffices(p,key.split('.'))}${muOtherPosts(p,key.split('.'))}${muCountyPaths(p,key.split('.'))}${muDeskTowns(p,key.split('.'))}
 ${p.evidence?`<span class="chainPending">${bi('mu_pending')} · ${t(p.evidence==='filing'?'mu_filing':p.thirdPartyTally?'mu_tallyPending':p.evidence==='election'?'mu_election':p.swis?'mu_directory':'mu_other')}</span>`:''}
 <div class="chainActs">${tools}<button class="btn" data-person="${id}">${t('netProfile')}</button></div>
 <button type="button" class="chainExtend" data-ct="chainExtend">${icon('search')}${t('chainExtend')}</button>
 ${jumps}${chainSteps(node)}
 ${edge?`<button class="chainOnly" data-ct="chainNarrow">${icon('filter')}${t('chainNarrow')}</button>`:''}
 ${node.count===0?`<p>${t('chainEnd')}</p>`:''}${related}${facts}
 ${edge?`<div class="chainFooter">${netLink(id,h(t('focus'))+icon('next'))}${link('network',{person:parent.id,to:id},t('netShared')+icon('next'))}</div>`:''}`
}
function chainMatches(node,term,limit){
 const words=term.trim().split(/\s+/).filter(Boolean).map(normalize)
 const matches=chainEdges(node.id).filter(e=>words.every(w=>graphSearchKey(who[e.id]).includes(w)))
 const ancestors=node.key.split('.')
 return matches.slice(0,limit).map(e=>{
  const p=who[e.id],at=ancestors.indexOf(e.id)
  const action=at<0?`data-cadd="${e.id}"`:`data-cjump="${ancestors.slice(0,at+1).join('.')}"`
  return `<button class="lv${e.level}" ${action} title="${h(netOffice(p))}">
   <span><strong>${personName(p)}</strong><small>${p.evidence?t('mu_pending')+' · ':''}${t(relationKinds[e.facts[0].kind])} · ${t(chainColor[e.level])}</small></span>
   <b aria-label="${t(at<0?'chainOpen':'chainBack')}">${at<0?'+':'↩'}</b></button>`
 }).join('')+(matches.length>limit?`<button data-ct="chainNext">${t('chainNext')} · ${matches.length-limit}</button>`:'')+(!matches.length?`<p>${t('empty')}</p>`:'')
}
function chainCard(node,x,y,chosen){
 const {id,key,edge,parent,more,mode}=node
 if(more)return `<button class="chainMore" style="left:${x}px;top:${y}px" data-ca="${parent.key}">＋ ${more} · ${t('chainFull')}</button>`
 const p=who[id],expanded=!!node.children.length&&mode!=='p'
 const label=edge?`<i></i>${t(relationKinds[edge.facts[0].kind])}${edge.facts.length>1?' +'+(edge.facts.length-1):''}`:`${icon('network')}${t('chainStart')}`
 const terminal=node.count===0,caption=terminal?'chainEnd':expanded?'chainFold':'chainOpen',title=[nfName(p),netOffice(p),edge&&t(chainColor[edge.level])].filter(Boolean).join(' · ')
 return `<div class="chainCard ${parent?'lv'+edge.level:'chainRoot'} ${node.active?'onTrail':''}" style="left:${x}px;top:${y}px">
 <button data-cpick="${key}" title="${h(title)}" aria-pressed="${key===chosen}">
 <span class="chainKind">${p.evidence?`<b class="chainPending">${t('mu_pending')}</b>`:''}${label}</span><strong>${personName(p)}</strong><span class="chainOffice">${h(netOffice(p))}</span></button>
 <button class="chainToggle" data-copen="${key}" ${terminal?'disabled':''} aria-expanded="${expanded}" title="${h(t(caption))}" aria-label="${h(t(caption)+' · '+nfName(p))}">${terminal?'✓':expanded?'−':'+'}</button>
 </div>`
}

function mountChains(){
 const host=$('.chainWorkspace'),canvas=$('#chainCanvas'),stage=$('.chainStage'),size=$('.chainSize')
 const aside=$('.chainAside'),trail=$('.chainTrail'),undo=[]
 let state=chainState(netCenter(),params),model,zoom,frame=0,limit=12,drag,closed=false
 let width=192,dx=258,margin=27
 const dy=104
 let left=0,top=0,displayWidth=0,displayHeight=0
 const selected=()=>model.lookup.get(state.pick)||model.nodes[0]
 function layout(){
  const phone=canvas.clientWidth<515
  width=phone?158:192;dx=phone?206:258;margin=phone?20:27
  stage.style.setProperty('--nodeWidth',width+'px')
 }
 function initialZoom(){
  layout()
  const phone=canvas.clientWidth<515
  return Math.min(1,Math.max(phone ? .72 : .8,Math.min((canvas.clientWidth-5)/((phone?1:2)*dx+width+2*margin),canvas.clientHeight/(model.height*dy+24))))
 }
 const xOf=r=>left+r.level*dx,yOf=r=>top+r.mid*dy
 function measure(){
  layout()
  const w=canvas.clientWidth/zoom,ht=canvas.clientHeight/zoom
  const contentWidth=model.depth*dx+width+margin*2,contentHeight=model.height*dy+24
  left=margin+Math.max(0,(w-contentWidth)/2)
  top=64+Math.max(0,(ht-contentHeight)/2)
  displayWidth=Math.max(w,contentWidth);displayHeight=Math.max(ht,contentHeight)
  size.style.width=Math.floor(displayWidth*zoom)+'px';size.style.height=Math.floor(displayHeight*zoom)+'px'
  stage.style.transform=`scale(${zoom})`
  host.querySelector('output').textContent=Math.round(zoom*100)+'%'
 }
 // Keep expanded parents in view. Only mount cards and connectors inside
 // the scroll window, even when a governor has thousands of direct links.
 function paint(){
  if(closed)return
  const sx=canvas.scrollLeft/zoom,sy=canvas.scrollTop/zoom,w=canvas.clientWidth/zoom,ht=canvas.clientHeight/zoom
  const mid=sy+ht/2,cards=[],wires=[]
  function at(r){
   return r.children?.length&&r.bottom-r.top>ht/dy-1?
    Math.max(top+r.top*dy,Math.min(top+r.bottom*dy,mid)):yOf(r)
  }
  const x0=Math.max(0,sx-300),y0=Math.max(0,sy-150)
  const ww=Math.min(displayWidth-x0,w+600),hh=Math.min(displayHeight-y0,ht+300)
  for(const row of model.nodes){
   const x=xOf(row),y=at(row)
   if(x<sx-width-40||x>sx+w+dx)continue
   const visible=y>=sy-100&&y<sy+ht+100
   if(visible)cards.push(chainCard(row,x,y,state.pick))
   if(!row.parent||!visible)continue
   const px=xOf(row.parent)+width+12,py=at(row.parent)
   const color=row.more?'spare':'lv'+row.edge.level
   const d=`M${px} ${py} C${px+26} ${py} ${x-29} ${y} ${x} ${y}`
   wires.push(`<g class="${color} ${row.active?'active':''}" ${row.more?'':`data-cpick="${row.key}"`}><path d="${d}"/><path class="chainHit" d="${d}"/></g>`)
  }
  const old=document.activeElement
  const ref=stage.contains(old)?old.dataset.copen||old.dataset.cpick:null
  stage.innerHTML=`<svg aria-hidden="true" class="chainWires" width="${ww}" height="${hh}" style="left:${x0}px;top:${y0}px" viewBox="${x0} ${y0} ${ww} ${hh}">${wires.join('')}</svg>${cards.join('')}`
  if(ref)stage.querySelector(old.dataset.copen?`[data-copen="${ref}"]`:`button[data-cpick="${ref}"]`)?.focus({preventScroll:true})
 }
 function schedule(){
  if(!frame)frame=requestAnimationFrame(()=>{frame=0;paint()})
 }
 function reveal(row,children=false){
  const isLarge=row.children.length>10
  const offset=children?Math.max((width/2+margin)*zoom,(canvas.clientWidth-dx*zoom)/2):canvas.clientWidth/2
  const x=(xOf(row)+width/2)*zoom-offset
  const y=(isLarge?top+row.top*dy+dy*1.6:yOf(row))*zoom-canvas.clientHeight/2
  canvas.scrollLeft=Math.max(0,x);canvas.scrollTop=Math.max(0,y)
 }
 function resize(next){
  const mx=(canvas.scrollLeft+canvas.clientWidth/2)/zoom-left,my=(canvas.scrollTop+canvas.clientHeight/2)/zoom-top
  zoom=Math.min(1.65,Math.max(.4,next))
  measure();canvas.scrollLeft=(mx+left)*zoom-canvas.clientWidth/2;canvas.scrollTop=(my+top)*zoom-canvas.clientHeight/2
  paint()
 }
 function matches(){
  const input=aside.querySelector('input')
  if(input)aside.querySelector('.chainMatches').innerHTML=chainMatches(selected(),input.value,limit)
 }
 function update(recenter=true,children=false){
  model=chainModel(state)
  if(!model.lookup.has(state.pick))state.pick=state.root
  const row=selected(),ids=state.pick.split('.')
  if(!zoom)zoom=initialZoom()
  measure()
  if(recenter)reveal(row,children)
  paint()
  host.querySelector('.chainCount').textContent=state.stale?t('chainStale'):`${model.people.toLocaleString()} ${t('chainPeople')} · ${model.depth} ${t('chainDepth')}`
  host.querySelector('[data-ct="chainUndo"]').disabled=!undo.length
  const trailName=(id,i)=>{
   const p=who[id]
   const adjacent=[ids[i-1],ids[i+1]].some(x=>p.sharedOffices?.includes(x)||p.registryOffices?.includes(x))
   return adjacent&&p.town?nfName(p)+' · '+muText(townById.get(p.town)):nfName(p)
  }
  trail.innerHTML=ids.map((id,i)=>`<button data-cjump="${ids.slice(0,i+1).join('.')}">${h(trailName(id,i))}</button>`).join(icon('next'))
  trail.scrollLeft=trail.scrollWidth
  aside.innerHTML=chainInspector(row)
  limit=12;matches();aside.scrollTop=0
 }
 function save(){
  params={...params,person:state.root,layout:'chain',...chainSerialize(state)}
  history.replaceState(null,'',url('network',params))
 }
 function rememberChange(){
  undo.push({...state,open:new Map(state.open)})
  if(undo.length>40)undo.shift()
  state.stale=false
 }
 function fold(key){
  for(const k of state.open.keys())if(k===key||k.startsWith(key+'.'))state.open.delete(k)
 }
 function wide(){
  const active=host.classList.toggle('chainWide')
  host.querySelector('[data-ct="chainWide"]').innerHTML=icon(active?'close':'open')+t(active?'chainSmall':'chainWide')
  host.querySelector('[data-ct="chainWide"]').setAttribute('aria-label',t(active?'chainSmall':'chainWide'))
  measure();reveal(selected());paint()
 }
 function extend(e){
  const goal=e.target.closest('[data-cgoal]')?.dataset.cgoal
  const quick=!!e.target.closest('[data-ct="chainQuick"]')
  if(!goal||(!lookup.open&&!quick))return
  const from=e.target.closest('[data-cgoal]').dataset.cvia||state.pick
  const previous=from.split('.'),ix=previous.indexOf(goal)
  const avoid=quick||$('#chainAvoid').checked,seen=new Set(previous)
  const path=ix<0?graph.path(chainName(from),goal,'all',id=>seen.has(id)||avoid&&who[id].evidence):[]
  if(ix<0&&!path.length){
   if(quick){
    netPick('extend',selected().id)
    $('#relFind').value=who[goal].name
    netSuggestions(who[goal].name,'extend')
   }
   const reason=$('#chainReason')
   reason.textContent=t('chainBlocked')
   const route=graph.path(chainName(from),goal,'all',id=>avoid&&who[id].evidence)
   const joint=route.slice(1).reverse().find(id=>seen.has(id))
   if(joint){
    const key=previous.slice(0,previous.indexOf(joint)+1).join('.')
    reason.insertAdjacentHTML('beforeend',`<button type="button" class="chainExtend" data-cgoal="${goal}" data-cvia="${key}">${icon('network')}${t('chainBranch')} · ${h(nfName(who[joint]))}</button>`)
   }
   return
  }
  const ids=ix<0?[...previous,...path.slice(1)]:previous.slice(0,ix+1)
  if(ids.length>180||state.open.size+path.length>600){(quick?host.querySelector('.chainCount'):$('#chainReason')).textContent=t('chainMany');return}
  rememberChange()
  // Pinned steps do not close siblings, even when the target lies on
  // an already open branch. Keep this extension atomic for Undo.
  for(let i=previous.length;i<ids.length;i++){
   const key=ids.slice(0,i).join('.')
   if(!state.open.has(key))state.open.set(key,'p')
  }
  state.pick=ids.join('.')
  if(!state.open.has(state.pick))state.open.set(state.pick,'s')
  lookup.close()
  save();update(true,true)
  if(quick&&canvas.clientWidth>850&&model.depth<7&&model.height*dy<canvas.clientHeight*1.45)
   host.querySelector('[data-ct="chainFit"]').click()
  if(matchMedia('(max-width:850px)').matches)canvas.scrollIntoView({block:'center'})
 }
 function clearRoute(){
  const reason=$('#chainReason')
  if(reason)reason.replaceChildren()
 }
 lookup.addEventListener('input',clearRoute)
 lookup.addEventListener('click',extend)
 function act(e){
  const el=e.target.closest('[data-copen],[data-cpick],[data-cjump],[data-ct],[data-ca],[data-cadd]')
  if(!el)return
  const {copen,cpick,cjump,ct,ca,cadd}=el.dataset
  if(ct==='chainQuick')return extend(e)
  if(ct==='chainExtend')return netPick('extend',selected().id)
  if(ct==='chainWide')return wide()
  if(ct==='chainNext'){limit+=40;matches();return}
  if(ct==='chainToRoot'){reveal(model.nodes[0]);paint();return}
  if(ct==='chainFit'){
   zoom=Math.max(.4,Math.min(1.2,canvas.clientWidth/(model.depth*dx+width+margin*2),canvas.clientHeight/(model.height*dy+24)))
   measure();reveal(selected());paint();return
  }
  if(ct==='chainPlus'||ct==='chainMinus')return resize(zoom*(ct==='chainPlus'?1.15:1/1.15))
  if(ct==='chainUndo'){
   if(!undo.length)return
   state=undo.pop()
  }else{
   if(ct==='chainUnfold'){
    const leaves=model.nodes.filter(r=>!r.more&&!r.children.length&&!state.open.has(r.key))
    if(leaves.length>80){host.querySelector('.chainCount').textContent=t('chainMany');return}
    if(!leaves.length)return
    rememberChange()
    for(const r of leaves)state.open.set(r.key,'s')
   }else{
    rememberChange()
    if(ct==='chainNarrow'){
     state=chainState(state.root,chainRoute(state.pick.split('.')))
     zoom=0
    }
    if(ct==='chainReset'){state=chainState(state.root,{});zoom=0}
    if(copen){
     if(state.open.get(copen)==='p')state.open.set(copen,'s')
     else if(model.lookup.get(copen).children.length)fold(copen)
     else state.open.set(copen,'s')
     state.pick=copen
    }
    if(ca){
     state.open.set(ca,state.open.get(ca)==='f'?'s':'f')
     state.pick=ca
    }
    if(cpick||cjump)state.pick=cpick||cjump
    if(cadd){
     state.pick+='.'+cadd
     if(!state.open.has(state.pick))state.open.set(state.pick,'s')
    }
   }
  }
  save();update(!cpick,!!(cadd||ca||copen))
  if(e.detail===0)stage.querySelector(`button[${copen?'data-copen':'data-cpick'}="${state.pick}"]`)?.focus({preventScroll:true})
  if((cadd||ca)&&el.closest('.chainAside')&&matchMedia('(max-width:850px)').matches)canvas.scrollIntoView({block:'center'})
  if(cpick&&matchMedia('(max-width:850px)').matches&&!host.classList.contains('chainWide'))aside.scrollIntoView({block:'nearest'})
 }
 canvas.addEventListener('pointerdown',e=>{
  if(e.pointerType!=='mouse'||e.button!==0||e.target.closest('button,[data-cpick]'))return
  drag={x:e.clientX,y:e.clientY,left:canvas.scrollLeft,top:canvas.scrollTop}
  canvas.setPointerCapture(e.pointerId);canvas.classList.add('grabbing')
 })
 canvas.addEventListener('pointermove',e=>{
  if(!drag)return
  canvas.scrollLeft=drag.left+drag.x-e.clientX;canvas.scrollTop=drag.top+drag.y-e.clientY
 })
 canvas.addEventListener('lostpointercapture',()=>{drag=null;canvas.classList.remove('grabbing')})
 canvas.addEventListener('scroll',schedule,{passive:true})
 host.addEventListener('click',act)
 host.addEventListener('input',e=>{if(e.target.id==='chainFind'){limit=12;matches();aside.querySelector('.chainMatches').scrollTop=0}})
 function escape(e){if(e.key==='Escape'&&host.classList.contains('chainWide')&&!detail.open&&!lookup.open)wide()}
 document.addEventListener('keydown',escape)
 update(!!params.trail)
 const resizeObserver=new ResizeObserver(()=>{measure();schedule()})
 resizeObserver.observe(canvas)
 return ()=>{closed=true;lookup.removeEventListener('input',clearRoute);lookup.removeEventListener('click',extend);resizeObserver.disconnect();cancelAnimationFrame(frame);document.removeEventListener('keydown',escape)}
}
