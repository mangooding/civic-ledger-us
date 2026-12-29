const muCredit=()=>external('https://mytown.theboringparts.com/','MyTown · The Boring Parts')+' · '+external('https://creativecommons.org/licenses/by/4.0/','CC BY 4.0')+' · '+tr('会议记录经筛选并关联地理代码','Filtered records matched to GEOIDs','Actas filtradas y asociadas a GEOID','Extraits reliés aux codes GEOID')
function townCountyEntry(c){
 const units=townsByCounty.get(c.id)||[]
 if(c.id==='11001'&&units.length===1)return muLink(units[0],icon('local')+`<b>${units[0].members.length}</b><span>${bi('townTeam')}</span><em>${units[0].council.length} ${t('muAssembly')}</em>`+icon('arrow'),'coArea muEnter')
 return units.length?link('towns',{fips:c.id},icon('local')+`<b>${units.length}</b><span>${bi('towns')}</span><em>${units.filter(x=>x.members.length).length} ${t('muRoster')}</em>`+icon('arrow'),'coArea muEnter'):''
}
function townSearchRows(q,max=40){
 const term=normalize(q)
 if(!term||/^\d{1,5}$/.test(term))return ''
 const ranked=[[],[],[]]
 for(const g of coFind(townUnits,q)){
  const names=[g.name,g.stem,g.zh,g.es,g.fr,...(g.aliases||[])].filter(Boolean).map(normalize)
  const exact=g.id===term||g.id.slice(1)===term||names.includes(term)
  ranked[exact?0:names.some(s=>s.startsWith(term))?1:2].push(g)
 }
 const found=ranked.flatMap(a=>a.sort((a,b)=>b.members.length-a.members.length))
 return found.slice(0,max).map(g=>muLink(g,icon('local')+`<b>${muTitle(g)}</b><span>${g.state} · ${g.id.slice(1)}</span>`+icon('next'),'coResult muResult'+(ranked[0].length===1&&g===ranked[0][0]?' muExact':''))).join('')+(found.length>max?`<div class="coCount">${found.length} · ${t('muUnits')}</div>`:'')
}
function townProfile(p){
 const g=townById.get(p.town)
 return `<div class="dHead"><b>${bi('record')}</b>${button('close',icon('close'),'iconBtn',t('close'))}</div>
 <div class="body"><div class="profileTop"><h1>${personName(p)}</h1>${button('save',icon('book')+t(saved.has(p.id)?'saved':'save'),'btn'+(saved.has(p.id)?' on':''))}</div>
 <div class="coJump">${muLink(g,icon('local')+' '+muTitle(g),'ext')}${g.counties.map(f=>coLink(countyById.get(f),null,'coTag')).join('')}${link('regions',{state:g.state},st(g.state),'ext')}</div>
 ${watchProfile(p)}${muSharedOffices(p)}${muOtherPosts(p)}${muCountyPaths(p)}${summaryNetwork(p)}${link('plaza',{town:g.id,id:p.id},icon('cube')+bi('here'),'ext')}
 <div class="coPost"><b>${h(muPosition(p))}</b><span>${h(p.title)} ${h(muDistrict(p,1))}</span>
 ${p.evidence==='election'?`<span>${bi(p.thirdPartyTally?'mu_tallyPending':'mu_election')} · ${h(p.asOf)}</span>${p.resultOnly?'':'<span>'+bi('mu_termWindow')+' · '+h(p.since)+' – '+h(p.end)+'</span>'}<p class="hint">${bi('mu_evidence')}</p>`:''}
 ${(p.otherOffices||[]).map(r=>'<span>'+bi(muOfficeKey(g,r))+' · '+external(r.url,h(r.title))+'</span>').join('')}
 ${p.historical?`<span>${external(p.historical.url,h(t('mu_historical')+' · '+p.historical.edition))}</span>`:''}
 ${p.manual?'<p class="hint">'+bi('mu_manual')+'</p>':''}
 ${p.unitCode?'<span>'+h(p.unitCode)+'</span>':''}
 ${p.evidence==='directory'&&!p.swis?'<p class="hint">'+bi(p.feed==='prairievillages'&&p.url.includes('/APA_Reports/')?'mu_letterNote':p.feed==='prairievillages'?'mu_budgetNote':p.feed==='dekalbmo'?'mu_moArchive':p.feed==='resilience'?'mu_registryNote':p.filingContact?'mu_reportContact':p.feed==='prairiesky'?'mu_priorRoster':p.unitConflict?'mu_conflict':'mu_otherNote')+'</p>':''}
 ${p.evidence==='filing'?'<p class="hint">'+bi('mu_filingNote')+'</p>':''}
 ${p.swis?`<span>${bi('mu_directory')} · SWIS ${h(p.swis)}</span><p class="hint">${bi('mu_directoryNote')}</p>`:''}
 ${p.termEnd||p.endYear||(p.end&&p.evidence!=='election')?`<span>${t('coEnd')} · ${h(p.termEnd||p.endYear||p.end)}</span>`:''}
 <small>${p.asOf&&p.evidence!=='election'?t('coEdition')+' · '+h(p.asOf)+'　':''}${t('note')} · ${h(p.checked)} ET</small>
 ${external(p.url,h(new URL(p.url).hostname))}
 ${p.contest||p.indexedRoll?muSupportLink(p):''}
 ${p.otherDocument?external(p.otherDocument.url,h([t('mu_samePublisher'),p.otherDocument.asOf].filter(Boolean).join(' · '))):''}
 ${p.support&&!p.contest&&!p.indexedRoll?'<div class="muProof"><b>'+bi('mu_support')+'</b>'+muSupportLink(p)+'<p class="hint">'+bi('mu_supportNote')+'</p></div>':''}</div><p class="hint">${bi('muNote')}</p></div>`
}
function muCurrent(){
 const chosen=townById.get(params.id)
 const focus=chosen||(params.fips||params.state?null:townById.get('p3651000'))
 const fips=focus&&!focus.counties.includes(params.fips)?focus.counties[0]:params.fips
 const county=countyById.get(fips)
 const state=county?.state||(countyByState.has(params.state)?params.state:'NY')
 const choices=(countyByState.get(state)||[]).filter(c=>townsByCounty.has(c.id))
 const c=county||choices.find(c=>c.id===coStateDefault[state])||choices[0]||countyByState.get(state)[0]
 const list=townsByCounty.get(c.id)||[]
 const g=focus||[...list].sort((a,b)=>b.members.length-a.members.length)[0]
 return {g,c,list,choices,state}
}
const muURL=(g,c)=>({id:g.id,fips:c.id})
const muPartly=g=>g.members.some(p=>p.evidence)&&g.members.some(p=>!p.evidence)
function muList(list,g,c,filter=''){
 const filters={
  withoutLeader:x=>!x.leaders.length,withoutBoard:x=>!x.council.length,
  both:x=>x.leaders.length&&x.council.length,known:x=>x.members.length,gap:x=>!x.members.length,
  partial:muPartly,support:x=>x.members.some(p=>p.support),pendingOnly:x=>x.members.length&&x.members.every(p=>p.evidence),
  filing:x=>x.members.some(p=>p.evidence==='filing'),
  election:x=>x.members.some(p=>p.evidence==='election'),directory:x=>x.members.some(p=>p.swis)
 }
 const items=list.filter(x=>!filter||(Object.hasOwn(filters,filter)?filters[filter](x):x.kind===filter))
 return items.map(x=>link('towns',muURL(x,c),`<span>${muTitle(x)}</span><em>${t('mu_'+x.kind)}</em><b>${x.members.length||'—'}</b>${icon('next')}`,x===g?'muActive':'')).join('')||`<p class="empty">${t('empty')}</p>`
}
function muMap(c,list,g){
 const [west,north,aspect,scale]=muDB.projections[c.state]
 const points=list.map(x=>({unit:x,x:8+((x.lon>165?x.lon-360:x.lon)-west)*aspect*scale,y:8+(north-x.lat)*scale})).sort((a,b)=>Number(a.unit===g)-Number(b.unit===g))
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 const path=document.createElementNS(svg.namespaceURI,'path')
 const nearby=g.counties.filter(f=>f!==c.id).map(f=>countyById.get(f))
 path.setAttribute('d',[c,...nearby].map(x=>x.path).join(' '))
 svg.style.cssText='position:absolute;visibility:hidden'
 svg.append(path);document.body.append(svg)
 const box=path.getBBox();svg.remove()
 const left=Math.min(box.x,...points.map(p=>p.x)),top=Math.min(box.y,...points.map(p=>p.y))
 const w=Math.max(box.x+box.width,...points.map(p=>p.x))-left,height=Math.max(box.y+box.height,...points.map(p=>p.y))-top
 const r=Math.max(w/1.48,height,.1)/60,pad=5*r
 return `<div class="muMap">
 <svg role="group" aria-label="${h(coText(c))}" viewBox="${left-pad} ${top-pad} ${w+pad*2} ${height+pad*2}">
 ${nearby.map(x=>`<a href="${h(url('towns',{id:g.id,fips:x.id}))}"><title>${h(coText(x))}</title><path class="muNeighbour" d="${h(x.path)}" fill-rule="evenodd"/></a>`).join('')}
 <path d="${h(c.path)}" fill-rule="evenodd"/>
 ${points.map(({x,y,unit:u})=>`<a tabindex="-1" href="${h(url('towns',muURL(u,c)))}" data-mu="${u.id}" class="${u===g?'here':u.members.length?'':'gap'}">
 <title>${h(muText(u)+' · '+u.name)}</title><circle class="hit" cx="${x}" cy="${y}" r="${2.7*r}"/><circle cx="${x}" cy="${y}" r="${r*(u===g?1.6:list.length>50 ? .79 : 1.14)}"/></a>`).join('')}</svg>
 <span id="muTip">${h(muText(g))}</span><small>${muDB.vintage} · Census</small></div>`
}
function muPrior(g){
 const results=muDB.portals?.priorResults?.[g.id]
 if(!results?.length)return ''
 return '<details class="muSources muPrior"><summary>'+bi('mu_prior2022')+' · '+results.length+'</summary><p>'+bi('mu_priorNote')+'</p><div>'+
  results.map(([name,title,votes,url,race])=>external(url,h([name,title,votes+' '+t('mu_voteCount'),race].join(' · ')))).join('')+'</div></details>'
}
function muSources(g,c){
 const needs=!g.members.length||g.members.some(p=>p.evidence)
 const desk=muDB.portals||{},seen=new Set(),links=[]
 function add(url,label,detail=''){
  if(!url||seen.has(url)||!/^https?:\/\//.test(url))return
  seen.add(url)
  links.push(external(url,h(t(label)+' · '+(detail||new URL(url).hostname))))
 }
 add(g.govSite,'mu_officialSite')
 add(desk.budgetFiles?.[g.id],'mu_ksBudget',g.name)
 add(desk.nebraskaFiles?.[g.id],'mu_neBudget',g.name)
 for(const f of g.counties){
  const county=countyById.get(f)
  if(g.kind==='township'){
   const lead=desk.archiveLeads?.[f]
   if(lead?.towns.includes(g.id))add(lead.url,'mu_archiveLead',county.name)
   for(const [url,day] of muCountyTally.get(f)||[])add(url,'mu_countyTally',county.name+' · '+day)
  }
  if(f==='20089')add('https://jewellcountykansas.net/election-results'+(g.kind==='city'?'-page-2':''),'mu_election',county.name)
  if(g.state==='MO'&&f!=='29510')add('https://sema.dps.mo.gov/county/search.php?id='+f.slice(-3),'mu_moDirectory',county.name)
  const roster=desk.rosterDocuments?.[f]
  if(roster&&g.kind==='township'&&roster.towns.includes(g.id))add(roster.url,'mu_verifiedFile',county.name+' · '+roster.day)
  for(const [i,url] of (desk.officeDirectories?.[f]||[]).entries())add(url,'mu_officials',county.name+' '+(i+1))
  add(desk.secondarySites?.[f],'mu_backupSite',county.name)
  const office=desk.officeGuides?.[f]
  if(office&&county){
   const publishers=new Set()
   for(const r of countyRoster.rows?.[f]||[]){
    if(!r.url||r.evidence||!r.checked||!/^https:\/\//.test(r.url))continue
    const host=new URL(r.url).hostname
    if(publishers.has(host))continue
    publishers.add(host)
    add(r.url,'mu_countyRegister',county.name+' · '+host+' · '+r.checked)
   }
  }
  if(office)add(office.url,'mu_publicOffice',county.name+' · '+office.label+' · '+(office.located||office.checked))
  const guides=desk.electionGuides?.[f]||[]
  for(const url of guides){
   const full=url.includes('/eVAG.pdf#')
   add(url,full?'mu_fedFull':'mu_fedGuide',county.name+' · 2026–27 · p. '+url.split('#page=')[1])
  }
  const deskPerson=g.kind==='township'&&muDesks.get(f)?.person
  if(deskPerson)links.push(link('network',{person:deskPerson.id,layout:'chain'},h(t('mu_routeDesk')+' · '+county.name+' · ')+personName(deskPerson),'ext muDeskLink'))
  if(guides.length&&county.members.length)links.push(coLink(county,h(t('mu_areaList')+' · '+county.name+' ('+county.members.length+')'),'ext'))
  add(desk.localOffices?.[f],'mu_localDesk',county.name)
  add(desk.countyOffices?.[f],'mu_countyDesk',county.name)
  add(desk.countyEntries?.[f],'mu_countyEntry',county.name)
  add(desk.countySites?.[f]||county.url,'mu_countySource',county.name)
 }
 add(desk.elections?.[g.state],'mu_elections',g.state)
 if(!links.length)return ''
 return `<details class="muSources" ${!g.members.length?'open':''}><summary>${bi('mu_sourceDesk')}</summary>
  <div>${links.join('')}</div>${needs?`<p>${bi('mu_searchGuide')}</p>`:''}</details>`
}
function muCountyRoster(g){
 const township=g.kind==='township'
 return g.counties.map(f=>{
  const places=(townsByCounty.get(f)||[]).filter(v=>!township||v.kind==='township')
  const known=places.filter(v=>v.members.length)
  if(!known.length||places.length<2)return ''
  const lines=known.map(v=>{
   const members=v.members
   const p=members.find(x=>!x.evidence&&v.leaders.includes(x))||members.find(x=>!x.evidence)||members[0]
   const label=h(muPosition(p))+(p.evidence?' · '+h(t('mu_pending')):'')
   return '<div class="muPlaceRow">'+muLink(v,muTitle(v)+' · '+members.length,'ext')+' '+
    link('network',{person:p.id,layout:'chain'},personName(p),'ext muRosterPath')+' <small>'+label+'</small></div>'
  })
  return '<details class="muSources muCountyRoster"><summary>'+bi(township?'mu_townshipIndex':'mu_placeIndex')+' · '+h(countyById.get(f).name)+' · '+known.length+'/'+places.length+'</summary>'+
   '<p>'+bi('mu_indexInfo')+'</p><div>'+lines.join('')+'</div></details>'
 }).join('')
}
function muRecordTabs(g){
 const pending=g.members.filter(p=>p.evidence).length
 if(!pending)return ''
 const levels=[['',t('all'),g.members.length],['listed',t('mu_listed'),g.members.length-pending],['pending',t('mu_pending'),pending]]
 return `<div class="muRosters">${levels.filter(a=>a[2]).map(([key,label,count])=>`<button type="button" data-murole="${key}" aria-pressed="${!key}">${label} · ${count}</button>`).join('')}</div>`
}
function muRows(g,q='',scope=''){
 const a=g.members.filter(x=>!g.council.includes(x)&&!muService(x)),b=g.council,services=g.members.filter(muService)
 const sort=(x,y)=>String(x.district||'').localeCompare(String(y.district||''),'en',{numeric:true})||(x.title||'').localeCompare(y.title||'','en',{numeric:true})||x.name.localeCompare(y.name,'en')
 const district=q.trim().match(/^(?:district|ward|distrito|第|#)\s*([0-9]+[a-z]?)\s*区?$/i)
 const make=(list,label)=>{
  if(scope)list=list.filter(p=>!!p.evidence===(scope==='pending'))
  const show=district?list.filter(p=>String(p.district).toUpperCase()===district[1].toUpperCase()):q?coFind(list,q):list
  if(!show.length)return ''
  return `<div class="muSection"><h3>${bi(label)}</h3><strong>${show.length}</strong></div>${show.map(p=>row(p,`<span>${h(muPosition(p))}${p.evidence==='election'?' · '+t(p.thirdPartyTally?'mu_tallyPending':'mu_election'):p.swis?' · '+t('mu_directory'):p.evidence==='filing'?' · '+t('mu_filing'):p.evidence==='directory'?' · '+t(p.feed==='resilience'?'mu_other':p.filingContact?'mu_reportContact':p.feed==='prairiesky'?'mu_priorRoster':'mu_other'):''}${p.support?' · <b class="muAgrees">'+t('mu_support')+'</b>':''}</span>${p.title&&t(office(p))!==p.title?`<small>${h(p.title)} ${h(muDistrict(p,1))}</small>`:''}`)).join('')}`
 }
 return make(a,'muOffices')+make([...b].sort(sort),'muAssembly')+make(services.sort(sort),'muServices')||`<p class="empty">${bi(q||scope?'empty':'muAbsent')}</p>`
}
function muMinutes(m){
 return m?`<details class="muMinutes"><summary>${t('municipal_minutes')} · ${h(m.date)}　${m.names.length}</summary><p>${bi('muMinutesNote')}</p>${external(m.url,h(m.body))}${m.names.map(([n,r])=>`<div><b>${h(n)}</b><span>${h(r)}</span></div>`).join('')}<p>${muCredit()}</p></details>`:''
}
let muPendingTotals
function muReviewNote(){
 if(!muPendingTotals){
  muPendingTotals={mu_election:0,mu_filing:0,mu_directory:0,mu_other:0}
  for(const p of townPeople)if(p.evidence)
   muPendingTotals[p.evidence==='election'?'mu_election':p.evidence==='filing'?'mu_filing':p.swis?'mu_directory':'mu_other']++
 }
 return `<details class="muSources muReview"><summary>${bi('mu_reviewWhy')}</summary><p>${bi('mu_reviewWhyText')}</p><div>${Object.entries(muPendingTotals).map(([k,n])=>`<span>${t(k)} · <b>${n.toLocaleString('en-US')}</b></span>`).join('')}</div></details>`
}
function towns(){
 const {g,c,list,choices,state}=muCurrent()
 document.title=(g?muText(g):coText(c))+' · '+t('towns')+' · '+(li()?'Civic Ledger US':'公职图谱')
 const badge=`<span class="coTotal"><span class="muCoverage">${muCovered.toLocaleString('en-US')} ${t('muRoster')}　/</span>${icon('globe')}<b>${townUnits.length.toLocaleString('en-US')}</b>${t('muUnits')}</span>`
 const controls=`<div class="paper coFilters">${head('towns',badge)}
 <div class="coControls"><div class="coLookup"><label class="q">${icon('search')}<input id="findTown" type="search" autocomplete="off" maxlength="90" placeholder="${t('muSearch')}" aria-label="${t('muSearch')}"></label><div id="coMatches" hidden></div></div>
 <select id="muState" aria-label="${t('stateName')}">${opts(stateOptions().filter(([s])=>countyByState.get(s)?.some(x=>townsByCounty.has(x.id))),state)}</select>
 <select id="muCounty" aria-label="${t('coPick')}">${opts(countyChoices(choices.includes(c)?choices:[c,...choices]),c.id)}</select></div></div>`
 if(!g)return `<section class="coWrap">${controls}<section class="paper">${coLink(c)}<p class="empty">${bi('empty')}</p></section></section>`
 const dates=[...new Set((g.people||[]).map(p=>p.checked))].sort()
 const kinds=[...new Set(list.map(x=>x.kind))]
 const actions=`<div class="coLinks">${g.members.length?netLink((g.leaders[0]||g.members[0]).id,icon('network')+t('discover'),'more')+link('plaza',{town:g.id},icon('cube')+t('plaza'),'more'):''}${link('sources',{},t('sources')+icon('arrow'),'more')}</div>`
 return `<section class="coWrap">${controls}
 <div class="coGrid muGrid"><section class="paper coMapCard muPanel">
 <div class="coPlace">${coLink(c,coTitle(c)+icon('open'),'more')}<span>${state} · FIPS ${c.id}</span></div>
 ${muMap(c,list,g)}
 <div class="muBar"><b>${t('towns')} · ${list.length}</b><select id="muScope" aria-label="${t('filter')}">${opts([['',t('all')],['known',t('muRoster')],['both',t('muBoth')],['gap',t('muGap')],...(list.some(muPartly)?[['partial',t('mu_partial')]]:[]),...(list.some(x=>x.members.some(p=>p.support))?[['support',t('mu_support')]]:[]),...(list.some(x=>x.members.length&&x.members.every(p=>p.evidence))?[['pendingOnly',t('mu_pendingOnly')]]:[]),['withoutLeader',t('muWithoutLeader')],['withoutBoard',t('muWithoutBoard')],...(list.some(x=>x.members.some(p=>p.evidence==='election'))?[['election',t('mu_election')]]:[]),...(list.some(x=>x.members.some(p=>p.swis))?[['directory',t('mu_directory')]]:[]),...(list.some(x=>x.members.some(p=>p.evidence==='filing'))?[['filing',t('mu_filing')]]:[]),...kinds.map(k=>[k,t('mu_'+k)])],'')}</select></div>
 <div id="muList">${muList(list,g,c)}</div></section>
 <section class="paper coRoster muRoster">
 <div class="coHeading"><div><div class="coCode">${g.state}　/　${t('mu_'+g.kind)}　/　GEOID ${g.id.slice(1)}${g.subordinate?'　· '+t('muPart'):''}</div><h1>${muTitle(g)}</h1></div>
 <button class="btn" id="muCopy">${icon('copy')}<span>${t('netCopy')}</span></button></div>
 <div class="coJump">${link('regions',{state},st(state),'ext')}${g.counties.map(f=>coLink(countyById.get(f),null,'coTag')).join('')}${g.parent&&townById.has(g.parent)?muLink(townById.get(g.parent),null,'coTag'):''}</div>
 ${actions}
 ${muSources(g,c)}${muCountyRoster(g)}${muPrior(g)}
 ${g.members.some(p=>p.evidence)?muReviewNote():''}
 ${muRecordTabs(g)}
 ${g.members.length>9?`<label class="q coPersonQ">${icon('search')}<input id="muPerson" type="search" autocomplete="off" maxlength="80" placeholder="${t('coLookup')}" aria-label="${t('coLookup')}"></label>`:''}
 ${g.members.some(p=>p.evidence==='election')?`<p class="hint muEvidence">${bi('mu_evidence')}</p>`:''}
 ${g.members.some(p=>p.evidence==='filing')?'<p class="hint muEvidence">'+bi('mu_filingNote')+'</p>':''}
 ${g.members.some(p=>p.unitConflict)?'<p class="hint muEvidence">'+bi('mu_conflict')+'</p>':''}
 ${g.members.some(p=>p.evidence==='directory'&&!p.swis&&!p.unitConflict)?'<p class="hint muEvidence">'+bi(g.id==='p3153240'?'mu_letterNote':g.members.some(p=>p.feed==='prairievillages')?'mu_budgetNote':g.members.some(p=>p.feed==='dekalbmo')?'mu_moArchive':g.members.some(p=>p.feed==='resilience')?'mu_registryNote':'mu_otherNote')+'</p>':''}
 ${g.members.some(p=>p.swis)?`<p class="hint muEvidence">${bi('mu_directoryNote')}</p>`:''}
 <div id="muRows">${g.id==='p3675779'&&!g.members.length&&townById.has('s3607175781')?`<div class="coJump">${muLink(townById.get('s3607175781'),bi('mu_consolidated')+icon('arrow'),'more')}${external('https://www.tuxedogov.org/DocumentCenter/View/1209/1pt0144-Summary-of-Status-of-Consolida#page=2',t('mu_consolidation'))}</div>`:muRows(g)}</div>
 ${dates.length?`<p class="hint coAsOf">${t('note')} · ${dates.join(' / ')} ET</p>`:''}
 ${muMinutes(g.meeting)}
 </section></div>
 <section class="paper coNotes"><p>${bi('muMapNote')}</p><p>${bi('muNote')}</p><p>${bi('coNamesNote')}</p></section></section>`
}
document.addEventListener('click',e=>{
 const entry=e.target.closest('[data-murole]')
 if(!entry||page!=='towns')return
 for(const hint of document.querySelectorAll('.muEvidence'))hint.hidden=entry.dataset.murole==='listed'
 for(const b of entry.parentNode.children)b.setAttribute('aria-pressed',b===entry)
 $('#muRows').innerHTML=muRows(muCurrent().g,$('#muPerson')?.value.trim()||'',entry.dataset.murole)
})
function townInput(el){
 if(el.id==='muPerson'){$('#muRows').innerHTML=muRows(muCurrent().g,el.value.trim(),$('.muRosters [aria-pressed=true]')?.dataset.murole);return}
 const box=$('#coMatches')
 box.hidden=!el.value.trim()
 box.innerHTML=townSearchRows(el.value)||`<p class="empty">${t('empty')}</p>`
}
document.addEventListener('change',e=>{
 if(page!=='towns')return
 const el=e.target
 if(el.id==='muState')to('towns',{state:el.value})
 if(el.id==='muCounty')to('towns',{fips:el.value})
 if(el.id==='muScope'){
  const {list,g,c}=muCurrent()
  $('#muList').innerHTML=muList(list,g,c,el.value)
 }
})
document.addEventListener('pointerover',e=>{
 const place=townById.get(e.target.closest('[data-mu]')?.dataset.mu)
 if(place)$('#muTip').textContent=muText(place)
})
document.addEventListener('pointerout',e=>{
 if(e.target.closest('[data-mu]')&&!e.relatedTarget?.closest?.('[data-mu]'))$('#muTip').textContent=muText(muCurrent().g)
})
document.addEventListener('click',async e=>{
 if(page!=='towns')return
 if(!e.target.closest('.coLookup'))$('#coMatches').hidden=true
 const btn=e.target.closest('#muCopy')
 if(!btn)return
 const address=location.href.split('#')[0]+url('towns',{id:muCurrent().g.id})
 try{
  await navigator.clipboard.writeText(address)
  btn.querySelector('span').textContent=t('netCopied')
  setTimeout(()=>btn.querySelector('span').textContent=t('netCopy'),1700)
 }catch{prompt(t('netCopy'),address)}
})
