'use strict'
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8')
function load(){
 if(process.argv.includes('--stdin'))return JSON.parse(fs.readFileSync(0,'utf8'))
 const html=fs.readFileSync(path.join(__dirname,'..',process.argv.includes('--pages')?'_site':'','index.html')),marker='const DB=',start=html.indexOf(marker),end=html.indexOf(';\nconst mark=',start)
 assert(start>=0&&end>start,'Expected embedded public data in index.html')
 const data=JSON.parse(html.toString('utf8',start+marker.length,end))
 const packed='id="regional">',pos=html.indexOf(packed)
 if(pos>=0){
  const raw=html.toString('ascii',pos+packed.length,html.indexOf('</script>',pos))
  Object.assign(data,JSON.parse(require('node:zlib').gunzipSync(Buffer.from(raw,'base64'))))
 }
 return data
}
const DB=load()
assert(DB.municipal?.rows,'Build index.html with municipal records before testing')
DB.pastCommittees??=JSON.parse(read('data/committees.json'))
const source=['i18n','app','county-data','town-data','views','connections','relations','chains'].map(n=>read('src/'+n+'.js')).join('\n')
const page=Function('DB','document','localStorage',source+`
 return {who,graph,townUnits,townPeople,townByPerson,townById,countyById,dict,netMatch,evidence,muSupportLink,chainModel,chainWeight,chainState,chainRoute,chainSerialize,
 setLang:k=>lang=k,showPath:netPath}`)
const {who,graph,townUnits,townPeople,townByPerson,townById,countyById,dict,netMatch,evidence,muSupportLink,chainModel,chainWeight,chainState,chainRoute,chainSerialize,setLang,showPath}=page(DB,{querySelector:()=>null,addEventListener(){}},{getItem:()=>null})
const {links,ids}=graph
const pos=new Map(ids.map((id,i)=>[id,i]))
assert.equal(pos.size,ids.length)
assert(townPeople.length)
for(const p of townPeople)assert(pos.has(p.id)&&townByPerson.get(p.id)?.id===p.town)
const kinds=['muLead','muBoard','muOffice','muDepartment','muArea']
if(townUnits.some(g=>g.members.filter(p=>p.role==='planning_member').length>1))kinds.push('muPlanning')
if(townUnits.some(g=>g.kind==='township'&&g.members.length&&g.counties.some(f=>countyById.get(f).members.filter(p=>p.roles.some(r=>r.role===DB.municipal.portals?.guideRoles?.[f])).length===1)))kinds.push('muDesk')
if(townUnits.some(g=>g.members.filter(p=>p.since&&p.end&&!p.evidence).length>=2))kinds.push('muTerm')
for(const p of townPeople)if(p.support){
 assert.notEqual(new URL(p.url).hostname,new URL(p.support.url).hostname)
 assert(muSupportLink(p).includes('target="_blank"'))
}
if(townPeople.some(p=>p.evidence==='election'))kinds.push('muElection')
if(townPeople.some(p=>p.title==='Borough President'))kinds.push('muMetro')
for(const kind of kinds)assert.equal(dict[kind].length,4)

// The oracle enumerates every published edge without applying path() pruning.
// Keep only numeric peer indices, not a second graph of objects and evidence.
let undirected=0,joint=0,transport=0,policy=0,league=0,postings=0
const examples=new Map()
const neighbors=ids.map((id,i)=>{
 const edges=links(id)
 const peers=Int32Array.from(edges,e=>{
  const j=pos.get(e.id)
  assert(j!==undefined&&i!==j&&e.facts.length,`invalid edge ${id} -> ${e.id}`)
  const a=who[id],b=who[e.id]
  for(const f of e.facts)if(f.kind==='muDesk'){
   const county=a.county?a:b,town=townById.get(f.town)
   assert(town.kind==='township'&&town.counties.includes(county.county))
   assert(county.county===f.county&&county.roles.some(r=>r.role===DB.municipal.portals.guideRoles[f.county]))
   assert(DB.municipal.portals.electionGuides[f.county].includes(f.source))
   assert.equal(chainWeight(a.id,b.id,e.facts),0)
  }else if(f.kind==='muClerk'){
   assert(a.town!==b.town&&a.name===b.name&&a.postingGroup&&a.postingGroup===b.postingGroup)
   assert(a.sharedOffices.includes(b.id)&&b.sharedOffices.includes(a.id))
   assert(a.contractSource===f.source&&b.contractSource===f.source&&!a.evidence&&!b.evidence)
   assert.equal(chainWeight(a.id,b.id,e.facts),1)
  }else if(f.kind==='muPosting'){
   assert(a.town!==b.town&&a.role==='assessor'&&b.role==='assessor'&&a.name===b.name)
   assert(a.sharedOffices.includes(b.id)&&b.sharedOffices.includes(a.id))
   assert(a.contractSource===f.source&&b.contractSource===f.source&&!a.evidence&&!b.evidence)
   if(i<j)postings++
  }else if(f.kind==='muLeague'){
   assert(a.state===b.state&&['WV','WY'].includes(a.state)&&!a.evidence&&!b.evidence)
   assert(a.leagueBoard===f.source&&b.leagueBoard===f.source)
   assert.equal(chainWeight(a.id,b.id,e.facts),1)
   if(i<j)league++
  }else if(f.kind==='muPolicy'){
   assert(a.town!==b.town&&a.state==='NC'&&b.state==='NC'&&!a.evidence&&!b.evidence)
   assert(a.policySource.split('#')[0]===b.policySource.split('#')[0])
   assert.equal(chainWeight(a.id,b.id,e.facts),1)
   if(i<j)policy++
  }else if(f.kind==='muTransport'){
   assert(a.town!==b.town&&a.votingBody==='DCTC'&&b.votingBody==='DCTC')
   assert(a.votingSource===f.source&&b.votingSource===f.source&&!a.evidence&&!b.evidence)
   if(i<j)transport++
  }else if(f.kind==='muJoint'){
   assert(a.town!==b.town&&a.jointBoard===b.jointBoard&&a.jointBoard===f.county)
   assert(!a.evidence&&!b.evidence&&a.role==='supervisor'&&b.role==='supervisor')
   assert(a.jointSource===f.source&&b.jointSource===f.source)
   if(i<j)joint++
  }
  for(const f of e.facts)if(f.town){
   assert(townById.has(f.town)&&kinds.includes(f.kind))
   if(f.county)assert(townById.get(f.town).counties.includes(f.county)&&countyById.has(f.county))
   if(!examples.has(f.kind))examples.set(f.kind,[f,id,e.id])
  }
  if(i<j)undirected++
  return j
 })
 assert.equal(new Set(peers).size,peers.length,'duplicate neighbor of '+id)
 return peers
})
assert.equal(neighbors.reduce((sum,peers)=>sum+peers.length,0),undirected*2)
for(let i=0;i<ids.length;i++)for(const j of neighbors[i]){
 if(i<j)assert(neighbors[j].includes(i),`missing reverse edge ${ids[j]} -> ${ids[i]}`)
}
function distances(start){
 const d=new Int32Array(ids.length).fill(-1)
 const q=[pos.get(start)]
 d[q[0]]=0
 for(const i of q)for(const j of neighbors[i]){
  if(d[j]!==-1)continue
  d[j]=d[i]+1;q.push(j)
 }
 return d
}
for(const kind of kinds){
 assert(examples.has(kind),'missing '+kind)
 const [f,a,b]=examples.get(kind)
 assert.deepEqual(graph.path(a,b,kind),[a,b])
 const reverse=links(b).find(e=>e.id===a)
 assert(reverse.facts.some(r=>r.kind===kind&&r.town===f.town))
 for(const lang of ['zh','en','es','fr','dual']){
  setLang(lang)
  const html=evidence(f,a,b)
  assert(html.includes('#towns?id='+f.town)&&html.includes('target="_blank"'))
  assert(!html.includes('undefined'))
 }
}
// NH co-membership must reflect an exact shared state House district.
const delegation=[...countyById.values()].flatMap(c=>c.members.filter(p=>p.roles.some(r=>r.nhDistrict)))
if(delegation.length){
 assert.equal(delegation.length,400)
 const byDistrict=new Map()
 for(const p of delegation){
  const d=p.roles.find(r=>r.nhDistrict).nhDistrict
  if(!byDistrict.has(d))byDistrict.set(d,[])
  byDistrict.get(d).push(p.id)
 }
 assert.equal(byDistrict.size,203)
 for(const [district,members] of byDistrict)for(const a of members){
  const peers=links(a).filter(e=>e.facts.some(f=>f.kind==='coDelegation'&&f.district===district))
  assert.equal(peers.length,members.length-1)
  assert(peers.every(e=>members.includes(e.id)&&e.facts.some(f=>f.kind==='coBoard')))
 }
 const [a,b]=[...byDistrict.values()].find(list=>list.length>1)
 for(const k of ['coDelegation','coBoard'])assert.deepEqual(graph.path(a,b,k),[a,b])
}
const occupied=townUnits.filter(g=>g.members.length)
const samples=['p3651000','p0644000','p1714000','p1150000'].map(k=>townById.get(k))
samples.push(occupied.find(g=>g.state==='PR'),occupied.find(g=>g.counties.includes('01021')),
 occupied.find(g=>g.counties.length>1&&g.counties.every(f=>countyById.get(f).members.length)),
 occupied.find(g=>g.state!=='DC'&&g.counties.some(f=>!countyById.get(f).members.length)),
 occupied.find(g=>g.kind==='township'&&g.council.length))
const roots=new Set(['us-potus','gov-ca','us-defense'])
for(const g of samples.filter(Boolean)){
 assert(g.members.length,g.id)
 roots.add((g.council[0]||g.members[0]).id)
 if(g.leaders.length)roots.add(g.leaders[0].id)
 const c=countyById.get(g.counties[0])
 if(c?.members.length)roots.add(c.members[0].id)
}
const targets=new Set(roots)
for(let i=0;i<ids.length;i+=Math.ceil(ids.length/12))targets.add(ids[i])
for(const id of roots)assert(pos.has(id),id)
const nyc=townById.get('p3651000')
assert(netMatch(nyc.council[0],nyc.council[0].name)&&netMatch(nyc.council[0],'New York'))
// Exercise the very same shared-URL and expansion logic as the public page.
const route=graph.path(nyc.council[0].id,townById.get('p0644000').council[0].id)
assert(route.length>2)
// An extension can exclude already visited people without dropping either endpoint.
const destination=route.at(-1)
const detour=graph.path(route[0],destination,'all',id=>id===route[1]||!!who[id].evidence)
assert(detour.length>2&&detour[0]===route[0]&&detour.at(-1)===destination)
assert(!detour.slice(1,-1).some(id=>id===route[1]||who[id].evidence))
assert.deepEqual(graph.path(route[0],destination,'all',()=>true),[])
const seed=chainRoute(route,true)
const state=chainState(route[0],seed)
assert.equal(state.pick,route.join('.'))
assert(chainModel(state).lookup.has(state.pick))
const root=route[0]
state.open.set(root,'f')
for(const peer of links(root).slice(0,3))state.open.set(root+'.'+peer.id,'s')
const expanded=chainModel(chainState(root,chainSerialize(state)))
assert.equal(expanded.nodes[0].children.length,links(root).length)
for(const r of expanded.nodes.filter(n=>!n.more)){
 const path=r.key.split('.')
 assert.equal(new Set(path).size,path.length,'cycle in a branch')
 if(r.parent){
  assert(links(r.parent.id).some(e=>e.id===r.id))
  assert([0,1,2].includes(r.edge.level))
  if(who[r.parent.id].evidence||who[r.id].evidence)assert.equal(r.edge.level,0)
 }
}
assert(chainState(root,{arms:'f'+root+'.'+root}).stale)
assert(chainState(root,{arms:'s'+root+'.unknown',trail:root+'.bad'}).stale)
assert.equal(chainWeight('us-potus','us-vpotus',[{kind:'cabinet'}]),1)
assert.equal(chainWeight('us-potus','us-vpotus',[{kind:'region'}]),0)
assert.equal(chainWeight('us-potus','us-vpotus',[{kind:'vote'}]),2)
for(const k of ['netChain','chainStrong','chainMedium','chainWeak','chainRules','chainHint'])assert.equal(dict[k].length,4)
const pathHtml=showPath(nyc.council[0].id,townById.get('p0644000').council[0].id)
assert(pathHtml.includes('#towns?id=p3651000')&&pathHtml.includes('#towns?id=p0644000'))
assert(!pathHtml.includes('undefined'))
let checked=0,maxDistance=0
const times=[]
for(const a of roots){
 const d=distances(a)
 for(const b of targets){
  const before=performance.now()
  const chain=graph.path(a,b)
  times.push(performance.now()-before)
  checked++
  const distance=d[pos.get(b)]
  assert.equal(chain.length-1,distance,`${a} -> ${b} via ${chain.join(' > ')}`)
  if(distance===-1)continue
  assert.equal(chain[0],a);assert.equal(chain.at(-1),b)
  for(let i=1;i<chain.length;i++)assert(neighbors[pos.get(chain[i-1])].includes(pos.get(chain[i])))
  maxDistance=Math.max(maxDistance,distance)
 }
}
times.sort((a,b)=>a-b)
console.log(JSON.stringify({people:ids.length,municipal:townPeople.length,undirected,joint,transport,policy,league,postings,roots:roots.size,checked,maxDistance,
 p95ms:+times[Math.floor(times.length*.95)].toFixed(2),maxMs:+times.at(-1).toFixed(2)}))
