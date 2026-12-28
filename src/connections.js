function buildConnections(locals=[],extraLinks=()=>[]){
 // These office records and Bioguide IDs describe the same people. Never join names.
 const alias=new Map()
 const known=id=>Object.hasOwn(who,id)
 const active=new Set(people.map(p=>p.id))
 function merge(left,right){
  if(!known(left)||!known(right))return
  if(active.has(left)&&!active.has(right))alias.set(right,left)
  else alias.set(left,right)
 }
 merge('M001190','us-dhs-mullin')
 merge('S001207','gov-nj-20260120')
 for(const p of departed){
  const prior=/^old-([A-Z]\d{6})-\d{4}-\d{2}-\d{2}$/.exec(p.id)
  if(prior)merge(p.id,prior[1])
 }
 function canonical(id){
  if(typeof id!=='string'||!known(id))return null
  if(!alias.has(id))return id
  const seen=new Set()
  while(alias.has(id)){
   if(seen.has(id))return null
   seen.add(id)
   id=alias.get(id)
  }
  return id
 }
 const ids=[...new Set([...people,...departed].map(p=>canonical(p.id)).filter(Boolean))]
 const index=new Map(ids.map(id=>[id,new Map()]))
 const labels=new Map(ids.map(id=>[id,[]]))
 for(const p of [...people,...departed]){
  labels.get(canonical(p.id))?.push(p.name,p.zh,p.id,p.key||'')
 }
 const names=id=>who[id]?.county||who[id]?.town?who[id].key:labels.get(canonical(id))?.join(' ')||''
 function add(a,b,fact){
  const x=canonical(a),y=canonical(b)
  if(!x||!y||x===y)return
  const r=index.get(x),s=index.get(y)
  if(!r.has(y)){
   const facts=[]
   r.set(y,facts)
   s.set(x,facts)
  }
  r.get(y).push(fact)
 }
 function connect(group,fact){
  const unique=[...new Set(group.map(canonical).filter(Boolean))]
  for(let i=0;i<unique.length;i++)for(let j=0;j<i;j++)add(unique[i],unique[j],fact)
 }
 function bucket(map,key,value){
  if(!map.has(key))map.set(key,[])
  map.get(key).push(value)
 }

 const pres=people.find(p=>p.office==='potus')
 const bench=people.filter(p=>p.office==='chiefjustice'||p.office==='justice_sc')
 if(pres)for(const p of bench){
  if(p.appointedBy===pres.name)add(pres.id,p.id,{kind:'appoint',president:pres.id,justice:p.id})
 }
 // Scope the vice president's deciding vote to the exact roll call. Do not
 // create an edge for a senator absent from a vote or voting for themself.
 for(const v of DB.votes){
  const nominee=canonical(votePerson(v))
  for(const [raw,choice] of Object.entries(v.ballots)){
   if(choice!=='Y'&&choice!=='N')continue
   const voter=canonical(raw)
   add(voter,nominee,{kind:'vote',num:v.num,voter,nominee,choice})
  }
  if(v.date==='2025-01-24'&&v.num===15&&nominee==='us-defense'){
   const voter=canonical('us-vpotus')
   add(voter,nominee,{kind:'vote',num:v.num,voter,nominee,choice:'T'})
  }
 }
 // Use the IDs of the original *office* records here so that the display can
 // explain a former representative's district even after a move to the Senate.
 const seats=new Map()
 for(const p of [...people,...departed]){
  let key
  if(['sen','rep','delegate'].includes(p.office))key='congress:'+seatKey(p)
  else if(['gov','mayor'].includes(p.office))key=p.office+':'+p.state
  else if(p.office!=='justice_sc')key='office:'+p.office
  if(key)bucket(seats,key,p)
 }
 for(const group of seats.values()){
  group.sort((a,b)=>(a.since||a.end||'').localeCompare(b.since||b.end||''))
  for(let i=1;i<group.length;i++){
   const a=group[i-1],b=group[i]
   if(a.end&&b.since&&a.end<=b.since)add(a.id,b.id,{kind:'seat',a:a.id,b:b.id})
  }
 }
 for(const key of Object.keys(DB.committees).sort()){
  connect(Object.keys(DB.committees[key].members).filter(id=>active.has(id)),{kind:'com',key})
 }
 connect(bench.map(p=>p.id),{kind:'bench'})
 connect(people.filter(p=>p.group==='exec').map(p=>p.id),{kind:'cabinet'})
 const areas=new Map()
 for(const p of people)if(p.state&&['sen','rep','delegate','gov','mayor'].includes(p.office))bucket(areas,p.state,p.id)
 for(const [state,group] of areas)connect(group,{kind:'region',state})
 // Only fill gaps for otherwise isolated former members. Never treat a
 // current member as a 2025 colleague unless both appear in that roster.
 const isolated=new Set(ids.filter(id=>!active.has(id)&&!index.get(id).size))
 for(const key of Object.keys(DB.pastCommittees||{}).sort()){
  const group=[...new Set(Object.keys(DB.pastCommittees[key].members).map(canonical).filter(Boolean))]
  const fact={kind:'com',key,past:true}
  for(const id of group)if(isolated.has(id)){
   for(const peer of group)if(!isolated.has(peer)||id<peer)add(id,peer,fact)
  }
 }

 // Specific records first. A regional link is only a fallback when two
 // equally short chains exist, even if the regional link occurs later.
 const priority={appoint:0,seat:1,vote:2,com:3,bench:4,cabinet:5,region:6,coDelegation:1,coBoard:2,coSame:3,coSeat:4,coState:6,muLead:3,muBoard:3,muJoint:2,muPosting:1,muClerk:1,muRegistry:2,muTransport:2,muPolicy:2,muLeague:2,muElection:3,muTerm:2,muMetro:3,muPlanning:3,muDepartment:4,muOffice:4,muArea:6,muDesk:6}
 const ordered=new Map()
 for(const id of ids){
  const edges=[]
  for(const [neighbor,facts] of index.get(id)){
   facts.sort((a,b)=>priority[a.kind]-priority[b.kind])
   edges.push({id:neighbor,facts})
  }
  edges.sort((a,b)=>priority[a.facts[0].kind]-priority[b.facts[0].kind]||
     b.facts.length-a.facts.length||a.id.localeCompare(b.id,'en'))
  ordered.set(id,edges)
 }
 index.clear()
 for(const p of locals)ids.push(p.id)
 // A reused office (e.g. DC mayor) can have both county and town evidence
 // for the same neighbor. Keep one edge and leave the core index immutable.
 function combined(id){
  const core=ordered.get(id)||[],extra=extraLinks(id)
  if(!extra.length)return core
  const edges=core.slice(),positions=new Map(core.map((edge,i)=>[edge.id,i]))
  for(const edge of extra){
   if(edge.id===id)continue
   const i=positions.get(edge.id)
   if(i===undefined){
    positions.set(edge.id,edges.length)
    edges.push(edge)
   }else{
    const facts=[...edges[i].facts,...edge.facts].sort((a,b)=>priority[a.kind]-priority[b.kind])
    edges[i]={id:edge.id,facts}
   }
  }
  return edges
 }
 // Keep a limited working set even for state offices with thousands of local links.
 const cache=new Map()
 function links(raw){
  const id=canonical(raw)
  if(!id)return []
  if(!cache.has(id)){
   if(cache.size>=32)cache.delete(cache.keys().next().value)
   cache.set(id,combined(id))
  }
  return cache.get(id)
 }
 function shared(a,b){
  const x=canonical(a),y=canonical(b)
  if(!x||!y||x===y)return []
  const right=new Map(links(y).map(e=>[e.id,e]))
  return links(x).filter(e=>right.has(e.id)).map(e=>({
   id:e.id,left:e.facts,right:right.get(e.id).facts
  }))
 }
 function path(from,to,kind='all',skip=null){
  const start=canonical(from),end=canonical(to)
  if(!start||!end||!(kind==='all'||Object.hasOwn(priority,kind)))return []
  if(start===end)return [start]
  // Exclude previous steps and optionally provisional intermediaries.
  // Keep the chosen endpoints and apply the same rule in both searches.
  const blocked=id=>skip&&id!==start&&id!==end&&skip(id)
  // Every route from a local office into the core lands in its own state
  // delegation, which is a clique. A shortest path never leaves and re-enters
  // that clique. If the nearest delegate is d hops away, the first core hop
  // cannot be farther than d+1. Keep both endpoints' local neighborhoods to
  // depth d, including the last layer for equal-length cross-county routes.
  // Without any delegate, scan the local component to exhaustion.
  const near=new Set(),enter=new Map(),local=new Map()
  function localEdges(id){
   if(!local.has(id))local.set(id,links(id))
   return local.get(id)
  }
  function explore(root){
   if(ordered.has(root))return
   let layer=[root],reached=false
   const seen=new Set(layer)
   while(layer.length&&!reached){
    const next=[]
    for(const u of layer)for(const {id} of localEdges(u)){
     if(blocked(id))continue
     if(ordered.has(id))reached=true
     else if(!seen.has(id)){seen.add(id);next.push(id)}
    }
    layer=next
   }
   for(const u of seen)near.add(u)
  }
  if(kind==='all'){
   const direct=ordered.has(start)?ordered.has(end)?ordered.get(start):localEdges(end):localEdges(start)
   if(direct.some(e=>e.id===end||e.id===start))return [start,end]
   explore(start);explore(end)
   // Build only the needed reverse links. Expanding a governor during BFS
   // would otherwise enumerate thousands of unrelated local offices.
   for(const u of near){
    const edges=[]
    for(const e of localEdges(u)){
     if(ordered.has(e.id))bucket(enter,e.id,{id:u,facts:e.facts})
     else if(!near.has(e.id))continue
     edges.push(e)
    }
    local.set(u,edges)
   }
  }
  function outgoing(u){
   if(kind!=='all')return links(u)
   if(near.has(u))return local.get(u)
   const core=ordered.get(u)||[]
   return enter.has(u)?core.concat(enter.get(u)):core
  }
  const previous=new Map([[start,null]])
  let frontier=new Map([[start,0]])
  while(frontier.size){
   const next=new Map(),parents=new Map()
   for(const [u,cost] of frontier){
    for(const {id:v,facts} of outgoing(u)){
     if(previous.has(v)||blocked(v))continue
     const f=kind==='all'?facts[0]:facts.find(x=>x.kind===kind)
     if(!f)continue
     const total=cost+(f.kind==='region'?ids.length*10:priority[f.kind])
     if(!next.has(v)||total<next.get(v)){
      next.set(v,total)
      parents.set(v,u)
     }
    }
   }
   for(const [v,u] of parents)previous.set(v,u)
   if(previous.has(end)){
    const chain=[]
    for(let n=end;n!==null;n=previous.get(n))chain.push(n)
    return chain.reverse()
   }
   frontier=next
  }
  return []
 }
 return {ids,canonical,links,path,names,shared}
}
