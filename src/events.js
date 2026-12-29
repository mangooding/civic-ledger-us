function render(){
 if(cleanup){cleanup();cleanup=null}
 if(detail.open)detail.close()
 if(lookup.open)lookup.close()
 const [route,q]=location.hash.slice(1).split('?')
 page=[...pages,'book','sources'].includes(route)?route:'home'
 params=Object.fromEntries(new URLSearchParams(q))
 nav()
 document.body.classList.toggle('scene',page==='plaza')
 if(page==='plaza'){
  main.innerHTML='<div id="plaza"></div>'
  cleanup=mountPlaza($('#plaza'),params.id)
 }else if(page==='home')main.innerHTML=overview()
 else main.innerHTML=`<div class="wrap inner">${({people:directory,book:directory,watch:watchPage,network,regions,counties,towns,history:seatView,sources})[page]()}</div>`
 if(page==='network'&&$('#chainCanvas'))cleanup=mountChains()
}
function update(key,value){
 const next={...params}
 if(key!=='pg')delete next.pg
 if(key==='mode')for(const k of ['choice','party','q'])delete next[k]
 if(key==='group')for(const k of ['statesOnly','voting'])delete next[k]
 if(key==='ch'&&page==='home'){
  params.ch=value
  history.replaceState(null,'',url(page,params));$('.chamber').innerHTML=chamber()
  return
 }
 if(value)next[key]=value;else delete next[key]
 history.replaceState(null,'',url(page,next))
 const y=scrollY
 render()
 scrollTo(0,y)
 if(key==='pg')document.querySelector(page==='home'?'.feed':'.inner')?.scrollIntoView({block:'start'})
}
function exportCSV(){
 const rows=[['中文名','Name','职务','Office','State','District','County FIPS','County','Party','Term start','Source','Snapshot','Municipal GEOID','Municipality'],...filtered.map(p=>[p.zh,p.name,p.roles?.map(r=>dict[coRole(r.role)][0]).join(' / ')||dict[office(p)][0],p.title||p.roles?.map(r=>r.title||r.role).join(' / ')||dict[office(p)][1],p.state,p.office==='rep'||p.town?p.district:'',p.town?townById.get(p.town).counties.join(' / '):p.county,p.town?townById.get(p.town).counties.map(f=>countyById.get(f).name).join(' / '):coPart(p)?.name,p.party,p.since,p.url,p.county?countyRoster.checked:p.checked||asof,p.town?.slice(1),townById.get(p.town)?.name])]
 const s=rows.map(row=>row.map(v=>'"'+String(v??'').replace(/^\s*[=+@-]/,"'$&").replace(/"/g,'""')+'"').join(',')).join('\r\n')
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\uFEFF',s],{type:'text/csv;charset=utf-8;'}))
 a.download='Civic-Ledger-US-'+asof+'.csv';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
document.addEventListener('click',e=>{
 const a=e.target.closest('a,button,[data-person],[data-region]')
 if(e.target.matches('dialog')){const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)e.target.close()}
 if(!e.target.closest('.menuBtn'))$('nav')?.classList.remove('show')
 if(!a)return
 const d=a.dataset
 if(a.matches('a[href^="#"]')){lookup.close();detail.close();if(a.hash===location.hash){e.preventDefault();render();scrollTo(0,0)}return}
 if(d.pinwatch)return toggleWatch(a)
 if(d.person)return showPerson(d.person)
 if(d.region)return page==='regions'?update('state',d.region):to('regions',{state:d.region})
 if(d.key)return update(d.key,d.val)
 if(d.pg)return update('pg',d.pg)
 switch(d.act){
  case 'menu':$('nav').classList.toggle('show');break
  case 'search':searchDialog();break
  case 'reset':to(page);break
  case 'clear':for(const k of ['q','party','choice'])delete params[k];update('pg','');break
  case 'export':exportCSV();break
// local-only:start
  case 'feedback':sendFeedback();break
// local-only:end
  case 'filter':
   if(params.filter||params.group||params.state){delete params.group;delete params.state;update('filter','')}
   else update('filter','1')
   break
  case 'close':a.closest('dialog')?.close();break
  case 'save':
   if(saved.has(activeId))saved.delete(activeId);else saved.add(activeId)
   storeValue('saved',[...saved])
   nav();a.classList.toggle('on',saved.has(activeId));a.innerHTML=icon('book')+t(saved.has(activeId)?'saved':'save')
   if(page==='book')$('.inner').innerHTML=directory()
   break
 }
})
document.addEventListener('change',e=>{
 const el=e.target
 if(el.id==='lang'){lang=el.value;storeValue('lang',lang);render()}
 else if(el.dataset.set)update(el.dataset.set,el.value)
})
function runQuery(el){
 if(el.id==='findTown'||el.id==='muPerson')return townInput(el)
 if(el.id==='findCounty'||el.id==='coPerson')return countyInput(el)
 if(el.id==='relFind'||el.id==='filterNet')return netInput(el)
 if(el.closest('#lookup'))return suggestions(el.value)
 if(!el.closest('.filters'))return
 const n=el.selectionStart
 update('q',el.value)
 const input=$('.filters input')
 input?.focus({preventScroll:true});input?.setSelectionRange(n,n)
}
document.addEventListener('input',e=>{if(e.target.matches('.q input')&&!e.isComposing)runQuery(e.target)})
document.addEventListener('compositionend',e=>{if(e.target.matches('.q input'))runQuery(e.target)})
document.addEventListener('keydown',e=>{
 if(e.key==='/'&&!detail.open&&!lookup.open&&!e.target.matches('input,select,textarea')){e.preventDefault();searchDialog()}
 if(e.key==='ArrowDown'&&e.target.id==='relFind') {e.preventDefault();$('#netMatches .chooseNet')?.focus();return}
 if(e.target.matches('#netMatches .chooseNet')&&['ArrowUp','ArrowDown'].includes(e.key)){
  e.preventDefault();const item=e.key==='ArrowDown'?e.target.nextElementSibling:e.target.previousElementSibling||$('#relFind')
  item?.focus();return
 }
 if(e.key==='Escape')$('nav')?.classList.remove('show')
 if(e.key==='Enter'&&e.target.id==='relFind'&&!e.isComposing){e.preventDefault();$('#netMatches .chooseNet')?.click();return}
 if(e.key==='Enter'&&e.target.matches('#lookup input')&&!e.isComposing){
  e.preventDefault()
  if($('#matches .muExact')&&!/^\d{5}$/.test(e.target.value.trim())){$('#matches .muExact').click();return}
  if($('#matches .coResult')&&(!$('#matches .pRow')||/^\d{5}$/.test(e.target.value.trim()))){$('#matches .coResult').click();return}
  lookup.close();to('people',{q:e.target.value})
 }
})
window.addEventListener('hashchange',()=>{
 const county=page==='counties'&&countyUnits.length?coCurrent().c.id:null,tab=countyTab()
 render()
 if(page==='towns'&&params.id&&matchMedia('(max-width:850px)').matches){
  $('.muRoster')?.scrollIntoView({block:'start'})
 }else if(county&&page==='counties'&&county===coCurrent().c.id&&tab!==countyTab()&&matchMedia('(max-width:850px)').matches){
  $('.coRoster')?.scrollIntoView({block:'start'})
 }else scrollTo(0,0)
})
// local-only:start
async function sendFeedback(){
 const note=prompt(t('feedback'))
 if(!note?.trim())return
 try{
  const r=await fetch('/api/feedback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({note})})
  if(!r.ok)throw Error()
  alert(tr('反馈已保存','Feedback saved','Comentario guardado','Commentaire enregistré'))
 }catch{alert(tr('未保存。请检查服务，反馈限 2000 字。','Not saved. Check the service and the 2,000 character limit.','No se pudo guardar. Máximo 2000 caracteres.','Échec de l’enregistrement. Maximum 2 000 caractères.'))}
}
// local-only:end
render()
