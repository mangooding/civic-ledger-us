// Upcoming transitions have no effect on the office roster or relationship graph.
Object.assign(dict,Object.fromEntries(`wtTitle 谁将接任，谁将离开现职|Who takes office next?|¿Quién asumirá el cargo?|Qui prendra ses fonctions ?
wtFeature 重点关注|Spotlight|Destacados|À suivre
wtAll 预计交接|Expected changes|Relevos previstos|Relèves prévues
wtTerms 任期将满|Terms ending|Fin de mandato|Fins de mandat
wtPinned 我的关注|Following|Seguimiento|Mon suivi
wtPast 已交接与到期复核|Past dates & review|Relevos y revisión|Relèves et vérification
wtSworn 已宣誓|Sworn in|Juramento prestado|Prestation de serment
wtResign 辞职决议|Resignation vote|Acuerdo de renuncia|Vote sur la démission
wtOath 宣誓记录|Oath record|Acta del juramento|Procès-verbal
wtH 市议会接受原市长辞呈后，议员伊斯基当场宣誓接任市长，空出议员席位。会议记录见第 15–16 页。|The council accepted the mayor’s resignation. Council member Iske took the oath as mayor and vacated his council seat. See minutes, pp. 15–16.|El concejo aceptó la renuncia de la alcaldesa. Iske juró como alcalde y dejó su escaño. Acta, págs. 15–16.|Le conseil a accepté la démission de la maire. Iske a prêté serment et quitté son siège de conseiller. Voir les pages 15–16.
wtIn 预计上任|Expected to take office|Próxima toma de posesión|Entrée prévue
wtOut 预计离开现职|Expected to leave this seat|Salida prevista del cargo|Départ prévu de ce siège
wtInc 现任|Incumbent|Titular|Titulaire
wtUnknown 接任人未确认|Successor unconfirmed|Sucesión sin confirmar|Succession à confirmer
wtOpen 现名册席位空缺|Vacant in current roster|Vacante en el registro|Siège vacant au registre
wtMove 转任其他席位|Moving to another seat|Cambio de escaño|Changement de siège
wtBack 交接名单所列|Listed successor|Sucesión anunciada|Succession annoncée
wtOld 交接前记录|Prior record|Registro previo|Fiche précédente
wtVery 很高|Very high|Muy alta|Très élevée
wtHigh 高|High|Alta|Élevée
wtUnclear 待定|Uncertain|Incierta|Incertaine
wtVerify 待复核|Review due|Por verificar|À vérifier
wtDone 已核实上任|In office|En funciones|En poste
wtOdds 变动可能性|Likelihood|Probabilidad|Probabilité
wtWhy 判断依据|Why|Fundamento|Justification
wtHow 如何判断可能性|How likelihood is assessed|Cómo se estima la probabilidad|Comment évaluer la probabilité
wtAny 所有职务|All offices|Todos los cargos|Tous les postes
wtLevels 所有可能性|All levels|Todos los niveles|Tous les niveaux
wtMore 全部交接|All changes|Ver relevos|Toutes les relèves
wtPin 关注|Follow|Seguir|Suivre
wtUnpin 已关注|Following|Siguiendo|Suivi
wtOfficial 就职安排|Inauguration schedule|Acto de toma de posesión|Cérémonie
wtList 参院当选名单|Senators-elect|Senado electo|Sénateurs élus
wtSeat 届满席位|Expiring seats|Escaños salientes|Sièges sortants
wtRoster 众院预备名册|House preliminary list|Lista preliminar|Liste provisoire
wtCurrent 现职来源|Current office|Cargo actual|Mandat actuel
wtNetwork 关系链|Connections|Conexiones|Liens
wtAsOf 资料核对|Source checked|Verificación|Vérification
wtReturn 返回列表|Back to list|Volver a la lista|Retour à la liste
wtLink 查看此席位|Seat details|Ver cargo|Voir le siège
wtNoPin 点击席位旁的书签即可关注，保存在当前浏览器。|Use the bookmark on a seat to follow it in this browser.|Guarda un cargo con el marcador de este navegador.|Ajoutez un siège aux favoris de ce navigateur.
wtNotice 按官方材料判断交接可能性。任期届满不代表离职，仍须核实就任。|Based on public records. Term expiry alone does not establish departure. Taking office requires confirmation.|El fin del mandato no confirma una salida. La toma de posesión requiere verificación.|Une fin de mandat ne confirme pas le départ. La prise de fonctions reste à vérifier.
wtA 参院列出当选人，第二组席位任期于该日届满。|The Senate lists the incoming member for a Class II seat whose term ends that day.|El Senado identifica al electo para un escaño de clase II que vence ese día.|Le Sénat désigne la personne élue pour un siège de classe II dont le mandat expire ce jour-là.
wtB 政府已公布继任人和就职典礼日期。|The government named the successor and scheduled the inauguration.|El gobierno anunció la sucesión y la fecha de investidura.|Les autorités ont annoncé le nom et la date d’investiture.
wtC 众院书记官的第 120 届预备名册与本届同编号席位人选不同。选区边界可能调整。|The House Clerk’s preliminary 120th Congress list differs from the current seat of the same number. Boundaries may have changed.|La lista provisional de la Cámara difiere para el mismo distrito. Los límites pueden cambiar.|La liste provisoire de la Chambre diffère pour le même numéro. Le découpage peut avoir changé.
wtD 当前名册空缺，众院预备名册已列出人选。|The House Clerk lists a member for a currently vacant seat.|La lista de la Cámara indica un nombre para el escaño vacante.|La liste de la Chambre propose un nom pour le siège vacant.
wtE 地方名册仅列出未来 90 天内的任期结束日期。仍可能续任。|Only the end date is known. Renewal is possible and departure is uncertain.|Solo consta la fecha final. Es posible la renovación.|Seule la date de fin est connue. Un renouvellement reste possible.
wtF 计划日期已到或来源有变化，尚需查验新任名册。|The date has arrived or the source has changed. Check the new roster.|Llegó la fecha o cambió la fuente. Hay que verificar la lista actual.|Date atteinte ou source modifiée. La nouvelle liste reste à vérifier.
wtG 在任名册已列出该席位的新任人员。|The current roster names this successor in the office.|El registro actual confirma la sucesión.|Le registre confirme la prise de fonctions.
wtHold 本次未能重读原文，保留上次核对日期。|Source unavailable on refresh. Last check shown.|Fuente no disponible. Figura la última verificación.|Source indisponible. Dernière vérification affichée.
wtScope 预测该人能否在计划日期所在月结束前接任。若列有前任，百分比同时指前任离开这个席位。转任者可能继续担任其他公职。|The estimate covers the named successor taking the seat by the end of the scheduled month and, where applicable, the predecessor leaving that seat. A move can mean continued public service.|Se estima el relevo al cierre del mes previsto, incluida la salida del anterior titular si lo hay. Este puede ocupar otro cargo.|L’estimation vise la prise de fonction avant la fin du mois prévu et, le cas échéant, le départ du titulaire de ce poste. Il peut exercer ailleurs.
wtRate 这是按证据等级设定的主观估计，同等级同值。官方已公布就任安排或参院已列为当选人，给 99%，仍可能延迟或放弃。众院名单尚属预备版，留出更正余地，给 95%。仅任期届满、未能重读、来源有变或已到期时不估算。|These are judgment calls by evidence tier. An announced ceremony or a Senate listing earns 99%, allowing for delay or withdrawal. A preliminary House list earns 95% because it may be revised. No estimate for term dates alone, failed checks, changes or due dates already reached.|Son estimaciones subjetivas por nivel. Una ceremonia anunciada o la lista del Senado recibe 99% por posibles demoras o renuncias. La lista provisional de la Cámara recibe 95% por posibles revisiones. Sin estimación por mero vencimiento, fallos, cambios o fechas cumplidas.|Estimations subjectives par niveau. Cérémonie annoncée ou liste du Sénat, 99% en raison des reports ou retraits possibles. Liste provisoire de la Chambre, 95% car elle peut changer. Pas de chiffre en cas de simple fin de mandat, d’échec, de changement ou de date atteinte.
wtHistory 历史对照|Historical check|Referencia histórica|Repères historiques
wtSample 六届众院开院点名共 2,607 人次，其中 2,604 人次在同州有当年 1 月 3 至 31 日起始的众议员任期。点名晚于预备名册，且包括连任者。此样本仅作背景，未用于校准个人或其他职位的概率。|Of 2,607 entries on six opening House rolls, 2,604 matched a same-state House term starting January 3–31. Those rolls come later and include returning members. This context does not calibrate individual or other offices’ odds.|De 2.607 registros en seis aperturas de la Cámara, 2.604 coinciden con un mandato en el mismo estado iniciado del 3 al 31 de enero. Son listas posteriores que incluyen reelecciones. No calibran las probabilidades individuales ni de otros cargos.|Sur 2 607 inscriptions à six appels de la Chambre, 2 604 correspondent à un mandat dans le même État débutant du 3 au 31 janvier. Ces listes ultérieures incluent les réélus et ne calibrent aucune probabilité individuelle ni les autres postes.
wtRecords 任期记录|Term records|Mandatos|Mandats
wtFrom 查看原席位|Previous seat|Escaño anterior|Siège précédent
wtEst 交接估计|Estimated handover|Estimación de relevo|Relève estimée
wtCalc 主观估计 · 查看依据|Judgment estimate · Method|Estimación subjetiva · Método|Estimation subjective · Méthode
wtFocus 优先展示堪萨斯、艾奥瓦、南达科他，以及州长、市长和跨院转任。|Spotlight on KS, IA and SD, governors, mayors and moves between chambers.|Prioridad a KS, IA y SD, gobernadores, alcaldes y cambios de cámara.|Priorité au KS, à l’IA et au SD, aux gouverneurs, aux maires et aux changements de chambre.
wtSchedule 预计变动日期|Expected date|Fecha prevista|Date prévue
wtMunicipal 地方职务|Local offices|Cargos locales|Postes locaux`.split('\n').map(line=>{const n=line.indexOf(' ');return [line.slice(0,n),line.slice(n+1).split('|')]})))
const watchSaved=remember('followOffice',[])
const followed=new Set(Array.isArray(watchSaved)?watchSaved.filter(x=>typeof x==='string'):[])
const watchNames=DB.officeWatch?.rows||[]
const watchMap=new Map(watchNames.map(p=>[p.id,p]))
const watchOffice={senator:'sen',rep:'rep',governor:'gov',mayor:'mu_mayor',local:'wtMunicipal'}
function watchStatus(p){
 if(p.reason==='oath'&&p.status==='recorded')return 'wtSworn'
 if(p.reason==='term')return 'wtUnclear'
 if(p.date<=asof){
  const matchName=q=>q&&q.name&&normalize(q.name)===normalize(p.incoming)&&q.state===p.state
  const ok=p.office==='mayor'?townById.get(p.townId||'p0412000')?.members.some(q=>q.role==='mayor'&&matchName(q)&&q.checked>=p.date&&!q.evidence)
   :people.some(q=>matchName(q)&&q.office===watchOffice[p.office]&&q.since>=p.date&&
     (p.office!=='rep'||Number(q.district)===p.district)&&(p.office!=='senator'||Number(q.seatClass)===2))
  return ok?'wtDone':'wtVerify'
 }
 if(p.recheck)return 'wtVerify'
 return p.status==='scheduled'?'wtVery':'wtHigh'
}
function watchFocus(p){
 return ['KS','IA','SD'].includes(p.state)||['governor','mayor'].includes(p.office)||p.office==='senator'&&p.inId
}
let termList
function watchTerms(){
 if(!termList){
  const cutoff=new Date(Date.parse(asof+'T00:00:00Z')+90*86400000).toISOString().slice(0,10)
  termList=townPeople.filter(q=>q.end>asof&&q.end<=cutoff&&!q.evidence&&q.url).map(q=>({
   id:'term-'+q.id+'-'+q.end,office:'local',date:q.end,state:q.state,reason:'term',outId:q.id,outgoing:q.name,outgoingZh:q.zh,observed:q.checked,sources:[q.url]
  })).sort((a,b)=>a.date.localeCompare(b.date)||a.state.localeCompare(b.state))
 }
 return termList
}
function watchSeat(p){
 if(!p)return ''
 if(p.office==='local')return h(muText(townByPerson.get(p.outId)))+' · '+h(muPosition(who[p.outId]))
 return h(t(watchOffice[p.office]))+(p.office==='rep'?' · '+p.state+'–'+(p.district||'AL'):p.city?' · '+h(p.city):'')
}
function watchPin(p){
 const on=followed.has(p.id)
 return `<button type="button" class="wtPin" data-pinwatch="${h(p.id)}" aria-pressed="${on}" aria-label="${h(t(on?'wtUnpin':'wtPin')+' · '+(p.incoming||p.outgoing))}">${icon('book')} ${t(on?'wtUnpin':'wtPin')}</button>`
}
function toggleWatch(el){
 const id=el.dataset.pinwatch
 if(followed.has(id))followed.delete(id);else followed.add(id)
 storeValue('followOffice',[...followed])
 const y=scrollY
 render();scrollTo(0,y)
 const target=[...document.querySelectorAll('[data-pinwatch]')].find(n=>n.dataset.pinwatch===id)
 target?.focus({preventScroll:true})
}
function watchPerson(p,arriving,status){
 const name=arriving?p.incoming:p.outgoing,zh=arriving?p.incomingZh:p.outgoingZh
 const q=who[arriving?p.inId:p.outId]
 const known=q&&normalize(q.name)===normalize(name)
 const due=['wtVerify','wtDone','wtSworn'].includes(status)
 const caption=arriving?(due?'wtBack':'wtIn'):p.reason==='term'?'wtInc':due?'wtOld':'wtOut'
 if(!name)return `<div class="wtSide"><span>${bi(arriving?'wtUnknown':'wtOpen')}</span></div>`
 const label=zh&&zh!==name?pair(zh,name):h(name)
 const move=arriving?p.fromSeat:p.nextSeat
 const extra=move?link('watch',{seat:move},t(arriving?'wtFrom':'wtMove')+' · '+watchSeat(watchMap.get(move))+icon('arrow'),'wtGoto'):''
 return `<div class="wtSide"><span>${bi(caption)}</span>${known?'<button class="wtPerson" data-person="'+h(q.id)+'">'+label+'</button>':'<strong>'+label+'</strong>'}${extra}
 ${known?link('network',{person:q.id,layout:'chain'},icon('network')+t('wtNetwork'),'wtGo'):''}</div>`
}
function wtProbability(p,status){
 return p.estimatePct&&['wtHigh','wtVery'].includes(status)?p.estimatePct+'%':''
}
document.addEventListener('click',e=>{
 if(!e.target.closest('.wtEstimate'))return
 const box=document.querySelector('.wtMethod')
 box.open=true
 box.querySelector('summary').focus()
 box.scrollIntoView({block:'center'})
})
function watchCard(p){
 const status=watchStatus(p),q=who[p.outId]
 const pct=wtProbability(p,status)
 const why=status==='wtSworn'?'wtH':status==='wtVerify'?'wtF':status==='wtDone'?'wtG':p.reason==='term'?'wtE':p.reason==='senate'?'wtA':p.reason==='house'?(p.outgoing?'wtC':'wtD'):'wtB'
 const labels=p.reason==='oath'?['wtResign','wtOath','wtCurrent']:p.reason==='term'?['wtCurrent']:p.reason==='house'?['wtRoster']:p.reason==='senate'?['wtList','wtSeat','wtCurrent']:['wtOfficial','source']
 const refs=p.sources.slice(0,labels.length).map((u,i)=>external(u,h(t(labels[i])))).join('')
 const prior=p.office==='rep'&&q?.url&&normalize(q.name)===normalize(p.outgoing)?external(q.url,t('wtCurrent')):''
 return `<article class="wtCard ${status}">
 <div class="wtTop"><div>${link('watch',{seat:p.id},'<b>'+h(stateText(p.state))+'</b> · '+watchSeat(p),'wtSeat')}</div>
 <time datetime="${h(p.date)}">${h(p.date)}</time>${watchPin(p)}</div>
 <div class="wtPeople">${watchPerson(p,false,status)}<div class="wtArrow">${icon('arrow')}</div>${watchPerson(p,true,status)}
 <div class="wtGrade">${pct?'<button type="button" class="wtEstimate" aria-label="'+h(pct+' · '+t('wtCalc'))+'"><span>'+bi('wtEst')+'</span><strong>'+pct+'</strong><u>'+bi('wtCalc')+'</u></button>':'<span>'+bi('wtOdds')+'</span><b>'+bi(status)+'</b>'}</div></div>
 <div class="wtReason"><b>${t('wtWhy')}</b><div>${bi(why)}${p.retained?'<small>'+h(t('wtHold'))+'</small>':''}</div></div>
 <div class="wtRefs">${refs+prior}<span>${t('wtAsOf')} · ${h(p.observed||'—')}</span></div></article>`
}
function watchPage(){
 const upcoming=watchNames.filter(p=>['wtVery','wtHigh'].includes(watchStatus(p)))
 const focus=upcoming.filter(watchFocus)
 const terms=watchTerms()
 const past=watchNames.filter(p=>!upcoming.includes(p))
 const pinned=watchNames.concat(terms).filter(p=>followed.has(p.id))
 const sections={wtFeature:focus,wtAll:upcoming,wtTerms:terms,wtPinned:pinned,wtPast:past}
 const single=params.seat&&(watchMap.get(params.seat)||terms.find(p=>p.id===params.seat))
 const tab=Object.hasOwn(sections,params.tab)?params.tab:focus.length?'wtFeature':upcoming.length?'wtAll':past.length?'wtPast':'wtTerms'
 const list=single?[single]:sections[tab].filter(p=> (!params.state||p.state===params.state)&&(!params.level||watchStatus(p)===params.level)&&(!params.kind||params.kind===p.office)&&(!params.q||match({key:normalize([p.incoming,p.outgoing,p.incomingZh,p.outgoingZh,p.state,...(states[p.state]||[]),p.city,who[p.outId]?.key,p.id,p.date].join(' '))},params.q)))
 const tabs=Object.keys(sections).filter(k=>k!=='wtPast'||past.length).map(k=>link('watch',{tab:k},bi(k)+'<b>'+sections[k].length+'</b>',k===tab?'active':'')).join('')
 const choices=(k,key,values,fn=x=>x)=>select(k,[['',t(key)],...values.map(v=>[v,t(fn(v))])],params[k],key)
 return `<section class="watchBoard">
 <div class="wtBanner"><div><h1>${bi('wtTitle')}</h1><p>${bi('wtNotice')}</p></div>
 <div class="wtStamp"><span>${t('snap')}</span><b>${h(asof)} ET</b></div></div>
 <details class="wtMethod"><summary>${t('wtHow')}</summary><p>${bi('wtScope')}</p><p>${bi('wtRate')}</p>
 <div><b>${bi('wtHistory')}</b><span>${bi('wtSample')}<span class="wtRolls">${[2015,2017,2019,2021,2023,2025].map(y=>external('https://clerk.house.gov/evs/'+y+'/roll001.xml',String(y))).join('')}${external('https://unitedstates.github.io/congress-legislators/',h(t('wtRecords')))}</span></span></div>
 ${[['wtVery','wtA'],['wtVery','wtB'],['wtHigh','wtC'],['wtUnclear','wtE']].map(([a,b])=>'<div><b>'+t(a)+'</b><span>'+bi(b)+'</span></div>').join('')}</details>
 ${single?link('watch',{tab:past.includes(single)?'wtPast':single.reason==='term'?'wtTerms':'wtAll'},icon('prev')+bi('wtReturn'),'wtReturn'):`<div class="wtTabs">${tabs}</div>
 <div class="filters">${lookupInput(params.q)}${stateSelect()}${choices('kind','wtAny',Object.keys(watchOffice),k=>watchOffice[k])}${choices('level','wtLevels',['wtVery','wtHigh','wtUnclear','wtVerify','wtDone','wtSworn'])}${link('watch',{tab},t('reset'),'btn')}</div>
 <div class="wtCaption"><span>${tab==='wtFeature'?bi('wtFocus'):tab==='wtTerms'?bi('wtE'):tab==='wtPinned'?bi('wtNoPin'):bi(tab)}</span><b>${list.length} / ${sections[tab].length}</b></div>`}
 ${!single&&tab==='wtPinned'&&!pinned.length?'<p class="empty">'+bi('wtNoPin')+'</p>':paginate(list,watchCard,10)}</section>`
}
function watchTeaser(){
 const list=watchNames.filter(p=>['wtVery','wtHigh'].includes(watchStatus(p)))
 if(!list.length)return ''
 const p=list[0]
 return '<div class="wrap">'+link('watch',{},'<b>'+bi('wtFeature')+'</b><span>'+h(stateText(p.state))+' · '+watchSeat(p)+'</span><strong>'+pair(p.outgoingZh,p.outgoing)+'</strong>'+icon('arrow')+'<strong>'+pair(p.incomingZh,p.incoming)+'</strong><em>'+h(p.date)+'</em><span>'+t('wtAll')+' · '+list.length+icon('next')+'</span>','wtTeaser')+'</div>'
}
function watchProfile(p){
 const events=watchNames.filter(x=>x.outId===p.id&&normalize(x.outgoing)===normalize(p.name)||x.inId===p.id&&normalize(x.incoming)===normalize(p.name))
 if(events.length)return events.map(event=>link('watch',{seat:event.id},bi('watch')+' · '+watchSeat(event)+' · '+h(event.date)+' '+wtProbability(event,watchStatus(event))+icon('next'),'action')).join('')
 if(p.town&&p.end&&p.end>asof&&!p.evidence){
  const term=watchTerms().find(x=>x.outId===p.id)
  if(term)return link('watch',{seat:term.id},bi('wtTerms')+' · '+h(term.date)+icon('next'),'action')
 }
 return ''
}
