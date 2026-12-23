'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs'), path=require('node:path')
const read=k=>fs.readFileSync(path.join(__dirname,'..',k),'utf8')
const DB=JSON.parse(read('data/current.json'))
DB.pastCommittees=JSON.parse(read('data/committees.json'))
const init=Function('DB','document',['i18n','app','county-data','connections'].map(n=>read('src/'+n+'.js')).join('\n')+
 '\nreturn {countyUnits,countyPeople,coFind,countyByState,countyForOfficial,who,graph:buildConnections(countyPeople,countyLinks),dict}')
const {countyUnits,countyPeople,coFind,countyByState,countyForOfficial,who,graph,dict}=init(DB,{querySelector:()=>null})
assert.equal(countyUnits.length,3235)
assert.equal(countyByState.size,56)
assert.equal(countyByState.get('CT').length,9)
assert.equal(coFind(countyUnits,'洛杉矶')[0].id,'06037')
assert.equal(coFind(countyUnits,'01001')[0].state,'AL')
assert.equal(new Set(graph.ids).size,graph.ids.length)
assert.equal(graph.ids.filter(k=>who[k].county).length,countyPeople.length)
const seats=new Set()
let persons=0,edges=0,offices=0
for(const c of countyUnits){
 assert(c.zh&&c.es&&c.fr&&c.name&&c.path&&/^\d{5}$/.test(c.id))
 assert(c.reps.every(p=>p.state===c.state&&(['sen','gov','mayor'].includes(p.office)||c.districts.includes(p.district))))
 for(const d of c.districts)seats.add(c.state+'-'+d)
 for(const p of c.members){
  assert.equal(who[p.id],p)
  assert.equal(p.county,c.id)
  assert(p.roles.every(r=>dict['co_'+r.role]?.length===4),JSON.stringify(p.roles.map(r=>r.role)))
  assert.equal(new Set(graph.links(p.id).map(e=>e.id)).size,c.members.length-1+c.reps.length)
  assert(graph.links(p.id).every(e=>e.id!==p.id&&e.facts[0].county===c.id))
  persons++
  offices+=p.roles.length
 }
 edges+=c.members.length*(c.members.length-1)/2+c.members.length*c.reps.length
}
assert.equal(seats.size,441)
for(const [pid,units] of countyForOfficial){
 const links=graph.links(pid).filter(e=>e.facts[0].county)
 assert.equal(links.length,units.reduce((n,c)=>n+c.members.length,0))
 assert(links.every(e=>who[e.id].county===e.facts[0].county))
}
const la=countyUnits.find(c=>c.id==='06037')
const tx=countyUnits.find(c=>c.id==='48113')
assert.equal(graph.path(la.members[0].id,la.members[1].id).length,2)
for(const end of ['gov-ca','us-potus',tx.members[0].id]){
 const route=graph.path(la.members[0].id,end)
 assert(route.length>=2&&route.at(-1)===end)
 assert.equal(route.length,graph.path(end,la.members[0].id).length)
 for(let i=1;i<route.length;i++)assert(graph.links(route[i-1]).some(e=>e.id===route[i]))
}
console.log(JSON.stringify({units:countyUnits.length,withNames:countyUnits.filter(c=>c.members.length).length,persons,offices,edges,seats:seats.size,
 multi:countyUnits.filter(c=>c.districts.length>1).length,uncovered:countyUnits.filter(c=>!c.members.length).reduce((o,c)=>({...o,[c.state]:(o[c.state]||0)+1}),{}),la:la.members[0].id}))
