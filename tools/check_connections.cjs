'use strict'
const fs=require('node:fs')
const assert=require('node:assert/strict')
const path=require('node:path')
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8')
const DB=JSON.parse(read('data/current.json'))
DB.pastCommittees=JSON.parse(read('data/committees.json'))
const app=read('src/app.js')
// Load the site's own roster construction, including its historical House rows.
// Nothing is mounted in a browser; this is a pure data integrity check.
const peopleCode=app.slice(app.indexOf('const asof='),app.indexOf('const timeline='))
const init=Function('DB',peopleCode+'\n'+read('src/connections.js')+
  '\nreturn {who,people,seatKey,buildConnections,votePerson}')
const {who,people,seatKey,buildConnections,votePerson}=init(DB)
const graph=buildConnections()
const {ids,links,canonical,names}=graph
const peers=new Map(ids.map(id=>[id,new Map(links(id).map(e=>[e.id,e.facts]))]))
const facts=(a,b)=>peers.get(canonical(a))?.get(canonical(b))||[]
const active=new Set(people.map(p=>p.id))
const allFacts={},votes=new Map(DB.votes.map(v=>[v.num,v]))
let edges=0
const noLinks=[]
const historicOnly=[]
const historicMembers=new Map()
for(const [key,c] of Object.entries(DB.pastCommittees)){
 historicMembers.set(key,new Set(Object.keys(c.members).map(canonical).filter(Boolean)))
}
for(const p of people)assert.equal(canonical(p.id),p.id)
for(const id of ids){
 const other=links(id)[0]?.id
 if(!other)continue
 const shared=graph.shared(id,other)
 assert.deepEqual(shared.map(e=>e.id),links(id).filter(e=>peers.get(other).has(e.id)).map(e=>e.id))
 for(const e of shared){
  assert.equal(e.left,facts(id,e.id))
  assert.equal(e.right,facts(other,e.id))
 }
 assert.deepEqual(graph.shared(id,id),[])
}
for(const id of ids){
 const p=who[id]
 assert(p&&names(id).includes(p.name)&&names(id).includes(p.zh))
 assert.equal(links(id).length,peers.get(id).size)
 if(!links(id).length)noLinks.push(id)
 if(links(id).length&&links(id).every(e=>e.facts.every(f=>f.past)))historicOnly.push(id)
 for(const e of links(id)){
  const q=who[e.id]
  assert(q&&p!==q&&e.facts.length)
  assert.equal(e.facts,facts(e.id,id))
  assert.equal(e.facts.length,new Set(e.facts.map(f=>JSON.stringify(f))).size)
  if(id>e.id)continue
  edges++
  for(const f of e.facts){
   const pair=(a,b)=>assert((a===id&&b===e.id)||(b===id&&a===e.id))
   const name=f.past?'pastCom':f.kind
   allFacts[name]=(allFacts[name]||0)+1
   switch(f.kind){
    case 'com':
     if(f.past){
      assert(historicMembers.get(f.key).has(id)&&historicMembers.get(f.key).has(e.id))
      assert(!active.has(id)||!active.has(e.id))
     }else{
      const members=DB.committees[f.key].members
      assert(Object.hasOwn(members,id)&&Object.hasOwn(members,e.id))
     }
     break
    case 'region':
     assert(active.has(id)&&active.has(e.id)&&p.state===f.state&&q.state===f.state)
     assert(p.group!=='local'||q.group!=='local')
     break
    case 'bench':assert(p.group==='court'&&q.group==='court');break
    case 'cabinet':assert(p.group==='exec'&&q.group==='exec');break
    case 'seat':{
     const a=who[f.a],b=who[f.b]
     pair(canonical(f.a),canonical(f.b))
     assert.equal(a.office,b.office)
     assert.equal(a.state,b.state)
     assert.equal(seatKey(a),seatKey(b))
     assert(a.end<=b.since)
     break
    }
    case 'appoint':
     pair(f.president,f.justice)
     assert.equal(who[f.president].name,who[f.justice].appointedBy)
     break
    case 'vote':{
     pair(f.voter,f.nominee)
     const v=votes.get(f.num)
     assert.equal(canonical(votePerson(v)),f.nominee)
     if(f.choice==='T')assert(v.date==='2025-01-24'&&v.num===15&&f.voter==='us-vpotus')
     else assert(['Y','N'].includes(f.choice)&&Object.entries(v.ballots).some(([k,choice])=>canonical(k)===f.voter&&choice===f.choice))
     break
    }
    default:assert.fail('Unknown relation '+f.kind)
   }
  }
 }
}
assert.deepEqual(noLinks,[])
for(const id of Object.keys(who)){
 assert(ids.includes(canonical(id)))
 assert(names(id).includes(id))
}
assert.deepEqual(graph.path('nobody','us-potus'),[])
assert.deepEqual(graph.path('us-potus','us-defense','invalid'),[])
assert.deepEqual(graph.path('us-potus','us-vpotus','cabinet'),['us-potus','us-vpotus'])
assert.deepEqual(graph.path('us-defense','us-vpotus','vote'),['us-defense','us-vpotus'])
assert.deepEqual(graph.path('us-potus','us-defense','com'),[])
assert.deepEqual(graph.path('us-potus','us-barrett','appoint'),['us-potus','us-barrett'])
assert.deepEqual(graph.path('us-vpotus','us-vpotus'),['us-vpotus'])
for(const [former,person] of [['M001190','us-dhs-mullin'],['old-H001082-2025-01-03','H001082'],['S001207','gov-nj-20260120']]){
 if(!who[former]||!who[person])continue
 assert.equal(canonical(former),person)
 assert(names(person).includes(former))
 assert.deepEqual(graph.path(former,person),[person])
}
if(who['us-dhs-mullin']){
 assert(facts('us-dhs-mullin','us-state').some(f=>f.kind==='vote'&&f.voter==='us-dhs-mullin'))
 assert(facts('us-dhs-mullin','us-dhs').some(f=>f.kind==='seat'&&f.a==='us-dhs'))
}
if(who['old-H001082-2025-01-03'])assert(facts('H001082','T000493').some(f=>f.kind==='seat'&&f.a==='old-H001082-2025-01-03'))
for(const key of ['us-potus','us-state','us-jackson','B000825','gov-ca']){
 if(!who[key])continue
 const distance=new Map([[key,0]])
 const queue=[key]
 for(const id of queue)for(const {id:peer} of links(id)){
  if(!distance.has(peer)){distance.set(peer,distance.get(id)+1);queue.push(peer)}
 }
 assert.equal(distance.size,ids.length)
 for(let i=0;i<ids.length;i+=19){
  const route=graph.path(key,ids[i])
  assert.equal(route[0],key);assert.equal(route.at(-1),ids[i])
  assert.equal(route.length-1,distance.get(ids[i]))
  route.slice(1).forEach((id,j)=>assert(facts(route[j],id).length))
 }
}
console.log(JSON.stringify({active:active.size,people:ids.length,edges,allFacts,historicOnly,noLinks,
 example:graph.path('us-potus','gov-ca')}))
