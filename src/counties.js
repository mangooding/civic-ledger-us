const countyChoices=by=>by.map(c=>[c.id,dual()?`${c.zh||''} · ${c.name}`:coText(c)])
function coProfileLinks(p,compact=false){
 if(p.county)return `<div class="coJump">${coBadge(p)}</div>`
 const units=countyForOfficial.get(p.id)||[]
 if(!units.length)return ''
 const first=units[0]
 return `<div class="coJump">${link('counties',{official:p.id,fips:first.id},icon('local')+t('coMatched')+` <b>${units.length}</b>`+icon('arrow'),'more')}
 ${!compact&&units.length<=6?units.map(c=>coLink(c,h(coText(c)),'coTag')).join(''):''}</div>`
}
function coProfile(p){
 const c=coPart(p)
 const roles=p.roles.map(r=>`<div class="coPost"><b>${bi(r.nhDistrict?'coConvention':coRole(r.role))}</b><span>${h(r.title||'')}${r.chair?' · '+t('coChair'):''}${r.interim?' · '+t('coInterim'):''}</span>
 ${r.endYear?`<span>${t('coEnd')} · ${h(r.endYear)}</span>`:''}<small>${r.asOf?t('coEdition')+' · '+h(r.asOf)+'　':''}${t('note')} · ${h(r.checked||countyRoster.checked)}</small>${external(r.url)}</div>`).join('')
 return `<div class="dHead"><b>${bi('record')}</b>${button('close',icon('close'),'iconBtn',t('close'))}</div>
 <div class="body"><div class="profileTop"><h1>${personName(p)}</h1>${button('save',icon('book')+t(saved.has(p.id)?'saved':'save'),'btn'+(saved.has(p.id)?' on':''))}</div>
 <div class="coJump">${coBadge(p)}${link('regions',{state:c.state},st(c.state),'ext')}<small>FIPS ${c.id}</small></div>
 ${summaryNetwork(p)}${link('plaza',{fips:p.county,id:p.id},icon('cube')+bi('here'),'ext')}${roles}<p class="hint">${bi('coDisclaimer')}</p></div>`
}
function countySearchRows(q,max=5){
 if(!q.trim()||!countyUnits.length)return ''
 const found=coFind(countyUnits,q)
 const term=normalize(q)
 const score=c=>c.id===term?0:[c.name,c.zh,c.es,c.fr].some(n=>n&&normalize(n).startsWith(term))?1:2
 found.sort((a,b)=>score(a)-score(b))
 return found.slice(0,max).map(c=>coLink(c,`${icon('local')}<b>${coTitle(c)}</b><span>${h(c.state)} · ${c.id}</span>${icon('next')}`,'coResult')).join('')+
  (found.length>max?`<div class="coCount">${found.length} · ${t('countyUnits')}</div>`:'')
}
function coArea(p){
 const n=countyByState.get(p)?.length
 return n?link('counties',{state:p},icon('local')+'<b>'+n+'</b><span>'+bi('countyUnits')+'</span>'+icon('arrow'),'coArea'):''
}
const countyTab=()=>params.tab==='reps'?'reps':'local'
function coRows(c,q=''){
 const rep=countyTab()==='reps'||!c.members.length
 const roster=rep?c.reps:c.members
 const found=q.trim()?coFind(roster,q):roster
 const empty=!c.members.length?`<div class="coWarn">${bi(c.govt?.hasGov===false?'coNoGov':'coMissing')}</div>`:''
 const missing=coDistrictOK?c.districts.filter(d=>!c.reps.some(p=>p.district===d)):[]
 const line=p=>{
  const extra=p.county?(p.roles.length>1?` <em>+${p.roles.length-1}</em>`:p.roles[0].chair?' · '+h(t('coChair')):''):['rep','delegate'].includes(p.office)?' · '+shortSeat(p):''
  const label=p.county&&['co_custom','co_other'].includes(p.office)?h(p.roles[0].title||t(p.office)):bi(office(p))
  return row(p,label+extra)
 }
 return empty+(rep&&!coDistrictOK?`<div class="coWarn">${bi('coStale')}</div>`:'')+
  (found.length?found.map(line).join(''):`<p class="empty">${bi('empty')}</p>`)+
  (rep&&!q?missing.map(d=>link('history',{state:c.state,group:'house',type:'V'},`${c.state}-${d||'AL'} · ${t('V')}${icon('arrow')}`,'action')).join(''):'')
}
const coStateDefault={CA:'06037',NY:'36061',TX:'48201',IL:'17031',FL:'12086',WA:'53033',AZ:'04013',MA:'25025',PA:'42101',GA:'13121',NJ:'34003',MI:'26163',NV:'32003',PR:'72127',OR:'41051'}
function coCurrent(){
 const official=countyForOfficial.has(params.official)?params.official:null
 const selected=countyById.get(params.fips)
 const state=official?who[official].state:selected?.state||(countyByState.has(params.state)?params.state:'CA')
 const units=countyByState.get(state)||[]
 const choices=official?countyForOfficial.get(official):units
 const c=choices.includes(selected)?selected:choices.find(x=>x.id===coStateDefault[state])||choices[0]
 return {official,state,units,choices,c}
}
function countyMap(c,units,official,choices){
 const view=countyGeo.views[c.state]
 const relevant=new Set(choices.map(x=>x.id))
 const paths=units.map(x=>`<a href="${h(url('counties',{fips:x.id,...(official&&relevant.has(x.id)?{official}:{})}))}" tabindex="-1" aria-label="${h(coText(x))}" data-unit="${x.id}" class="${x.id===c.id?'picked':official&&relevant.has(x.id)?'inDistrict':''}">
 <path d="${h(x.path)}" fill-rule="evenodd"><title>${h(coText(x)+' · '+x.name+' · '+x.id)}</title></path></a>`).join('')
 return `<div class="coMap">
 <svg id="coSvg" role="group" aria-label="${h(stateText(c.state)+' · '+t('counties'))}" viewBox="${h(view)}" data-box="${h(view)}">${paths}</svg>
 <div class="coMapActions"><button data-scale="1" aria-label="${t('coZoom')}">+</button><button data-scale="-1" aria-label="${t('coReduce')}">−</button><button data-scale="0" aria-label="${t('reset')}">↺</button></div>
 <div class="coMapTip" aria-live="polite">${h(coText(c))} · ${c.id}</div></div>`
}
function counties(){
 if(!countyUnits.length)return `<section class="paper">${head('counties')}<p class="empty">${bi('empty')}</p></section>`
 const {c,state,units,choices,official}=coCurrent()
 const rep=countyTab()==='reps'||!c.members.length
 const savedFilter=official?{official}:{}
 const labels=[['local','countyTeam',c.members.length],['reps','countyRep',c.reps.length]]
 const tabbar=labels.map(([k,title,n])=>link('counties',{...savedFilter,fips:c.id,tab:k},`<span>${bi(title)}</span><b>${n}</b>`,(rep?k==='reps':k==='local')?'on':'')).join('')
 const code=coDistrictOK?c.districts.map(d=>`${state}-${d||'AL'}`):[]
 const badge=`<span class="coTotal">${icon('globe')}<b>${countyUnits.length.toLocaleString('en-US')}</b>${t('countyUnits')}</span>`
 document.title=coText(c)+' · '+t('counties')+' · '+(li()?'Civic Ledger US':'公职图谱')
 return `<section class="coWrap">
 <div class="paper coFilters">${head('counties',badge)}
 <div class="coControls">
 <div class="coLookup"><label class="q">${icon('search')}<input type="search" autocomplete="off" maxlength="65" id="findCounty" placeholder="${h(t('coSearch'))}" aria-label="${h(t('coSearch'))}"></label><div id="coMatches" hidden></div></div>
 <select id="coState" aria-label="${h(t('stateName'))}">${opts(stateOptions(),state)}</select>
 <select id="coUnit" aria-label="${h(t('coPick'))}">${opts(countyChoices(choices),c.id)}</select></div>
 ${official?`<div class="coScope"><button data-person="${h(official)}">${h(nfName(who[official]))} · ${h(shortSeat(who[official]))}</button>${t('coMatched')} ${choices.length} ${link('counties',{fips:c.id},icon('close')+t('reset'),'more')}</div>`:''}</div>
 <div class="coGrid"><section class="paper coMapCard">
 <div class="coPlace">${link('regions',{state},st(state),'more')}<span>${units.length} ${t('countyUnits')}</span></div>
 ${countyMap(c,units,official,choices)}
 <div class="coLegend"><span><i></i>${h(coText(c))}</span>${official?`<span class="lit"><i></i>${h(shortSeat(who[official]))}</span>`:''}<span>${countyGeo.vintage||''} · U.S. Census Bureau</span></div>
 <details class="coDirectory"><summary>${t('coList')} · ${units.length}</summary><div>${units.map(x=>coLink(x,coTitle(x),x.id===c.id?'coActive':'')).join('')}</div></details>
 </section>
 <section class="paper coRoster">
 <div class="coHeading"><div><div class="coCode">${state}　/　FIPS ${c.id}</div><h1>${coTitle(c)}</h1></div>
 <button class="btn" data-co-copy>${icon('copy')}<span>${t('netCopy')}</span></button></div>
 ${townCountyEntry(c)}<div class="coLinks">${c.members.length?link('plaza',{fips:c.id},icon('cube')+t('plaza'),'more'):''}${c.url?external(c.url,t('coSites')):''}${link('sources',{},t('sources')+icon('arrow'),'more')}</div>
 ${DB.meta.heldCountyStates?.includes(c.id.slice(0,2))?`<p class="hint">${tr('本州县级名录变动较大，复核期间沿用上次核验记录。','A large roster change is under review. The previous county records are shown.','Cambios importantes en revisión. Se conserva la lista de condado anterior.','Changements importants en cours de vérification. Liste précédente conservée.')}</p>`:''}
 <div class="coTabs">${tabbar}</div>
 <label class="q coPersonQ">${icon('search')}<input id="coPerson" autocomplete="off" type="search" maxlength="80" aria-label="${t('coLookup')}" placeholder="${t('coLookup')}"></label>
 <div id="coRows">${coRows(c)}</div>
 <p class="hint coAsOf">${!rep?t('coRecords')+' '+c.members.reduce((n,p)=>n+p.roles.length,0)+'　':''}${t('note')} · ${h(rep?DB.meta.checked.congress:[...new Set(c.members.flatMap(p=>p.roles.map(r=>r.checked||countyRoster.checked)))].sort().join(' / '))} ET</p></section></div>
 <section class="paper coNotes">${code.length?`<div><b>${bi('coDistrict')}</b><span>${code.join('　')}</span></div>`:''}
 <p>${bi('coMapNote')}</p><p>${bi('coDisclaimer')}</p><p>${bi('coNamesNote')}</p></section></section>`
}
function countyInput(el){
 if(el.id==='findCounty'){
  const root=$('#coMatches'),q=el.value.trim()
  root.innerHTML=countySearchRows(q,60)||`<p class="empty">${t('empty')}</p>`
  root.hidden=!q
 }else if(el.id==='coPerson')$('#coRows').innerHTML=coRows(coCurrent().c,el.value)
}
document.addEventListener('change',e=>{
 if(e.target.id==='coState')to('counties',{state:e.target.value})
 if(e.target.id==='coUnit')to('counties',{fips:e.target.value,...(params.official?{official:params.official}:{})})
})
document.addEventListener('keydown',e=>{
 if(e.isComposing||!['counties','towns'].includes(page)||!e.target.closest('.coLookup'))return
 const menu=$('#coMatches'),search=page==='towns'?$('#findTown'):$('#findCounty')
 if(e.key==='Escape'){menu.hidden=true;search.focus();return}
 if(menu.hidden)return
 if(e.target===search&&e.key==='Enter'){e.preventDefault();$('#coMatches a')?.click();return}
 if(['ArrowDown','ArrowUp'].includes(e.key)){
  e.preventDefault()
  const next=e.target===search?$('#coMatches a'):e.key==='ArrowDown'?e.target.nextElementSibling:e.target.previousElementSibling||search
  next?.focus()
 }
})
document.addEventListener('pointerover',e=>{
 const a=e.target.closest('[data-unit]')
 if(!a)return
 const unit=countyById.get(a.dataset.unit)
 $('.coMapTip').textContent=coText(unit)+' · '+unit.id
})
document.addEventListener('pointerout',e=>{
 if(e.target.closest('[data-unit]')&&!e.relatedTarget?.closest?.('[data-unit]')){
  const unit=coCurrent().c
  $('.coMapTip').textContent=coText(unit)+' · '+unit.id
 }
})
document.addEventListener('click',async e=>{
 if(page!=='counties')return
 if(!e.target.closest('.coLookup')&&$('#coMatches'))$('#coMatches').hidden=true
 const copy=e.target.closest('[data-co-copy]')
 if(copy){
  const address=location.href.split('#')[0]+url('counties',{...params,fips:coCurrent().c.id})
  try{
   await navigator.clipboard.writeText(address)
   copy.querySelector('span').textContent=t('netCopied')
   setTimeout(()=>copy.querySelector('span').textContent=t('netCopy'),1700)
  }catch{prompt(t('netCopy'),address)}
 }
 const scale=e.target.closest('[data-scale]')
 if(scale){
  const svg=$('#coSvg'),delta=+scale.dataset.scale
  const zoom=delta?Math.max(0,Math.min(5,+(svg.dataset.zoom||0)+delta)):0
  svg.dataset.zoom=zoom
  if(!zoom){svg.setAttribute('viewBox',svg.dataset.box);return}
  const a=svg.querySelector('.picked path').getBBox()
  const [, ,w,h]=svg.dataset.box.split(' ').map(Number),x=w/(1.7**zoom),y=h/(1.7**zoom)
  svg.setAttribute('viewBox',[a.x+a.width/2-x/2,a.y+a.height/2-y/2,x,y].join(' '))
 }
})
