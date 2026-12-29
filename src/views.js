const groupSelect=()=>select('group',[['',t('anygroup')],...['congress',...groups,...(page!=='home'&&countyPeople.length?['countyTeam']:[]),...(page!=='home'&&townPeople.length?['townTeam']:[])].map(k=>[k,t(k)])],params.group,'anygroup')
const stateSelect=()=>select('state',[['',t('anywhere')],...stateOptions()],params.state,'stateName')
const badge=k=>`<span class="badge ${k}">${t(k)}</span>`
const isGov=p=>p.office==='gov'&&!territories.includes(p.state)
const partySelect=()=>select('party',[['',t('anyparty')],...['R','D','I'].map(k=>[k,t(k)])],params.party,'party')
function directory(){
 const {q,group,state,party,order}=params
 filtered=(q?coFind(allProfiles,q):allProfiles).filter(p=>(page!=='book'||saved.has(p.id))&&(!group||p.group===group||group==='congress'&&p.seatClass!=null)&&(!params.voting||p.office!=='delegate')&&(!params.statesOnly||isGov(p))&&(!state||p.state===state)&&(!party||p.party===party))
 if(order==='sortDate')filtered.sort((a,b)=>(b.since||'').localeCompare(a.since||''))
 if(order==='sortName')filtered.sort((a,b)=>a.name.localeCompare(b.name))
 if(order==='sortAge')filtered.sort((a,b)=>(a.birth||'z').localeCompare(b.birth||'z'))
 const note=params.voting?tr('仅计有表决权的席位','Voting seats only','Solo escaños con voto','Sièges avec droit de vote'):params.statesOnly?t('governors'):order==='sortAge'?tr('仅国会议员有出生日期，其余列在末尾。','Dates of birth are available for Congress only. Others appear last.','Fechas de nacimiento solo para congresistas.','Dates de naissance disponibles uniquement pour le Congrès.'):''
 return `<section class="paper">${head(page,`<div class="right"><b>${filtered.length}</b>${button('export',icon('export')+t('export'),'btn')}</div>`)}
 <div class="filters">${lookupInput(q)}${groupSelect()}${stateSelect()}${partySelect()}${select('order',[['',tr('按机构','Institution','Institución','Institution')],...['sortDate','sortName','sortAge'].map(k=>[k,t(k)])],order,'filter')}${button('reset',t('reset'),'btn')}</div>
 ${note?`<p class="hint">${note}</p>`:''}
 <div class="directory">${paginate(filtered,p=>withNetwork(p,`<button class="dirRow" data-person="${p.id}"><strong>${personName(p)}</strong><span>${bi(leaders[p.id]||office(p))}</span><span>${h(loc(p)||t(p.group))}</span>${p.town?'<span>GEOID '+p.town.slice(1)+'</span>':p.county?'<span>FIPS '+p.county+'</span>':tags(p)}<time>${order==='sortAge'?p.birth||'—':p.since||p.checked||p.roles?.[0].checked||'—'}<small>${t(order==='sortAge'?'born':p.county||p.town?'note':'term')}</small></time>${icon('next')}</button>`),18)}</div></section>`
}
function regions(){
 const key=states[params.state]?params.state:'CA'
 const group=people.filter(p=>p.state===key).sort((a,b)=>(a.district||0)-(b.district||0))
 return `<div class="split"><section class="paper">${head('regions',select('state',stateOptions(),key,'stateName'))}
 ${mapSvg()}<div class="legend">${['D','R','I'].filter(govCount).map(k=>`<span>${partyDot(k)}${t(k)} <b>${govCount(k)}</b></span>`).join('')}</div>
 <p class="hint">${tr('地图按五十州州长党派着色。特区和领地可从下方选择。','Colors reflect the 50 governors. Select territories or D.C. below.','Colores según los 50 gobernadores. Selecciona los territorios o D. C. abajo.','Les couleurs indiquent le parti des 50 gouverneurs. Sélectionnez les territoires ou D.C. ci-dessous.')}</p>
 <div class="stateGrid">${stateOptions().map(([k])=>`<button title="${h(stateText(k))}" data-region="${k}" class="${k===key?'dark':''}">${k}</button>`).join('')}</div></section>
 <section class="paper"><div class="sectionHead"><h2>${st(key)}</h2>${link('people',{state:key},t('people')+icon('next'),'more')}</div>
 ${coArea(key)}
 ${paginate(group,p=>row(p,bi(office(p))+(p.district?' · '+p.district:'')),10)}
 ${seats.filter(x=>x.p.state===key&&!x.b).map(x=>link('history',{state:key,type:'V'},t('V')+' · '+x.k+icon('next'),'more')).join('')}</section></div>`
}
function seatView(){
 const {state,type='change',group}=params
 const moving=type==='moved'
 const list=(moving?moves:seats).filter(x=>(!state||x.p.state===state)&&(!group||(group==='senate')===(x.p.office==='sen'))&&(type==='all'||(type==='V'?!x.b:type===x.type)||type==='flip'&&x.flip))
 function side(p,old){
  if(!p)return `<span>${badge('V')}</span>`
  const inside=`${partyDot(p.party)}<strong>${personName(p)}${moving?'<small>'+t(office(p))+' · '+shortSeat(p)+'</small>':''}</strong>`
  return old?external(p.url,inside):`<button data-person="${p.id}">${inside}${icon('next')}</button>`
 }
 return `<section class="paper">${head('history',`<b>${list.length} / ${moving?moves.length:541}</b>`)}
 <p>${bi('compare')}</p>
 ${tabs('type',['change','flip','moved','V','same','all'],type)}
 <div class="filters">${select('group',[['',t('congress')],['senate',t('senate')],['house',t('house')]],group,'congress')}${stateSelect()}${button('reset',t('reset'),'btn')}</div>
 <p class="hint">${tr('按州、众院选区编号或参院席位类别 S1–S3 对照。选区边界可能变化，两期之间也可能另有人任职。','Seats match by state and district number or Senate class S1–S3. District boundaries and interim occupants can change.','Comparación por estado y distrito o clase S1–S3. Los límites y los titulares intermedios pueden variar.','Comparaison par État et numéro de district ou classe S1–S3. Les limites et occupants intermédiaires peuvent changer.')}</p>
 <div class="seatRow heading"><span>${t('seats')}</span><span>${period-1} · ${DB.meta.previousDate}</span><span></span><span>${period} · ${DB.meta.checked.congress}</span></div>
 ${paginate(list,x=>`<div class="seatRow"><b>${moving||x.p.office==='delegate'?x.p.state:x.p.office==='sen'?x.k:x.p.district?x.k:x.p.state+'-AL'}</b>${side(x.a,true)}${icon('arrow')}${side(x.b,false)}</div>`,15)}</section>`
}
const ballotURL=v=>v.url||'https://www.senate.gov/legislative/LIS/roll_call_votes/vote1191/vote_119_1_'+String(v.num).padStart(5,'0')+'.htm'
const countVote=(v,k)=>Object.values(v.ballots).filter(code=>code===k).length
const score=v=>`${countVote(v,'Y')+(v.num===15?1:0)} – ${countVote(v,'N')}`
const voteLink=(v,txt)=>link('network',{mode:'votes',num:v.num},txt+icon('next'),'action')
const committeeName=c=>dual()?pair(c.zh,c.name):h(tr(c.zh,c.name,c.es,c.fr))
const committees=Object.entries(DB.committees)
const memberRole=(role,p)=>{
 const r=role?.toLowerCase()
 if(!r)return loc(p)
 if(['chair','chairman','chairwoman'].includes(r))return tr('主席',role,'Presidencia','Présidence')
 if(r.includes('ranking'))return tr('少数党首席成员',role,'Líder de la minoría','Chef de la minorité')
 if(r.includes('vice'))return tr('副主席',role,'Vicepresidencia','Vice-présidence')
 if(r==='cochairman')return tr('联席主席',role,'Copresidencia','Coprésidence')
 if(r==='ex officio')return tr('当然成员',role,'Miembro nato','Membre de droit')
 return h(role)
}
function network(){
 if(!params.id&&!['com','votes'].includes(params.mode))return relationshipView()
 const votes=params.mode==='votes',v=DB.votes.find(v=>v.num===+params.num)||DB.votes[2],id=Object.hasOwn(DB.committees,params.id)?params.id:'SSFR',c=DB.committees[id]
 const pool=votes?v.ballots:c.members
 const members=Object.keys(pool).map(id=>who[id]).filter(Boolean)
 const pick=votes?select('num',DB.votes.map(v=>[v.num,`${v.date.slice(0,4)} #${v.number||v.num} · ${t(v.office)} · ${li()?who[votePerson(v)].name:who[votePerson(v)].zh}`]),v.num,'votes'):select('id',committees.map(([k,v])=>[k,tr(v.zh,v.name,v.es,v.fr)]),id,'com')
 const shown=members.filter(p=>(!params.party||p.party===params.party)&&(!votes||!params.choice||pool[p.id]===params.choice)&&match(p,params.q))
 const target=who[votePerson(v)]
 return `<section class="paper">${head('network',netTabs(votes?'votes':'com'))}
 <div class="split network"><div>${pick}
 <div class="netHeader">${votes?`<button data-person="${target.id}"><b>${personName(target)}</b></button>${netBadge(target)}<p>${v.date}　${t(v.office)}　${score(v)}</p>`:`<b>${committeeName(c)}</b>`}</div>
 ${nodeGraph(members,pool,votes,votes?'#'+(v.number||v.num):id,shown)}
 <div class="legend">${(votes?['Y','N','A']:['D','R','I']).map(k=>[k,members.filter(p=>(votes?pool[p.id]:p.party)===k).length]).filter(x=>x[1]).map(([k,n])=>`<button data-key="${votes?'choice':'party'}" data-val="${k}">${partyDot(k)}${t(k)} <b>${n}</b></button>`).join('')}</div>
 ${votes&&v.num===15?`<p class="hint">${t('tie')} (+1)</p>`:''}
 <div class="notes">${votes?external(ballotURL(v)):external(c.url||'https://github.com/unitedstates/congress-legislators/tree/65259e46abc0b11f9e643f06a021b1d5dd5dbdc2')}
 <p>${votes?tr('每个圆点表示一名参与该次唱名表决的参议员。','Dots show individual Senate voting records.','Cada punto muestra el voto de un senador.','Chaque point représente le vote d’un sénateur.'):tr('连线表示同属该委员会，不代表私人关系。','Links indicate committee membership only.','Los enlaces indican pertenencia al comité.','Les liens indiquent une appartenance à la commission.')}</p></div></div>
 <div><div class="filters">${lookupInput(params.q)}${partySelect()}${votes?select('choice',[['',t('all')],...['Y','N','A'].map(k=>[k,t(k)])],params.choice,'vote'):''}${button('clear',t('reset'),'btn')}</div>
 <b>${shown.length} / ${members.length}</b>${paginate(shown,p=>row(p,votes?badge(pool[p.id])+' '+(p.state||'FL'):memberRole(pool[p.id],p)),9)}</div></div></section>`
}
function nodeGraph(members,pool,votes,title,shown){
 const m=[...members].sort((a,b)=>(votes?pool[a.id]:a.party).localeCompare(votes?pool[b.id]:b.party))
 const levels=m.length>65?[42,m.length-42]:m.length>29?[Math.floor(m.length*.39),Math.ceil(m.length*.61)]:[m.length]
 let lines='',dots='',ix=0
 levels.forEach((n,j)=>{for(let i=0;i<n;i++){
  const p=m[ix++],a=(i+j/2)*Math.PI*2/n,r=levels.length===1?133:j===0?107:157,x=180+Math.sin(a)*r,y=180-Math.cos(a)*r
  const c=votes?pool[p.id]:p.party
  lines+=`<line x1="180" y1="180" x2="${x}" y2="${y}" stroke="#ccd4df"/>`
  dots+=`<g data-person="${p.id}" opacity="${shown.includes(p)?1:.17}"><title>${h(p.zh+' · '+p.name)}</title><circle cx="${x}" cy="${y}" r="${Math.min(17,r*2.82/n)}" class="${c}"/>${r*2.82/n>10?`<text x="${x}" y="${y+3.5}" text-anchor="middle" fill="white" font-size="10">${p.state||'FL'}</text>`:''}</g>`
 }})
 return `<svg viewBox="0 0 360 360" class="networkFig">${lines}${dots}<circle cx="180" cy="180" r="46" fill="#142e4d"/><text x="180" y="187" text-anchor="middle" fill="white" font-size="19" font-family="Georgia">${h(title)}</text></svg>`
}
function showPerson(id){
 const p=who[id];if(!p)return
 lookup.close();activeId=id
 if(p.county||p.town){
  detail.innerHTML=p.town?townProfile(p):coProfile(p)
  if(!detail.open)detail.showModal()
  detail.scrollTop=0
  return
 }
 const v=DB.votes.find(v=>votePerson(v)===id)
 const links=committees.filter(([,c])=>Object.hasOwn(c.members,id))
 const prev=before[seatKey(p)]
 const about=p.bio?(dual()?`<p>${h(p.bio[0])}</p><p lang="en">${h(p.bio[1])}</p>`:`<p>${h(tr(...p.bio))}</p>`):''
 const roles=[...(p.terms||[])].reverse()
 if(!p.end&&!p.seatClass&&p.seatClass!==0)roles.unshift({...p,start:p.since})
 const terms=roles.map(r=>`<li><time>${r.start} — ${!r.end||r.end>asof?t('ongoing'):r.end}</time><div>${bi(office(r))}${r.state?' · '+loc(r):''}</div></li>`).join('')
 const recorded=DB.votes.filter(v=>v.ballots[id])
 detail.innerHTML=`<div class="dHead"><b>${bi('record')}</b>${button('close',icon('close'),'iconBtn',t('close'))}</div>
 <div class="body"><div class="profileTop"><h1>${personName(p)}</h1>${button('save',icon('book')+t(saved.has(id)?'saved':'save'),'btn'+(saved.has(id)?' on':''))}</div>
 <h3>${bi(office(p))}</h3>${leaders[p.id]?`<p>${bi(leaders[p.id])}</p>`:''}
 <div class="facts">${p.party?tags(p):''}${p.state?link('regions',{state:p.state},st(p.state)+(p.district?' · '+p.district:'')):''}${p.birth?`<span>${t('born')} ${p.birth} · ${Number(asof.slice(0,4))-Number(p.birth.slice(0,4))-(p.birth.slice(5)>asof.slice(5)?1:0)} ${t('yearsOld')}</span>`:''}</div>
 ${summaryNetwork(p)}
 ${coProfileLinks(p)}
 ${p.end?`<p>${p.end} · ${bi(p.why)}</p>`:`<p>${t('term')}　${p.since}</p>`}
 ${p.appointedBy?`<p>${t('nom')}　${h(p.appointedBy)}</p>`:''}${about}
 ${watchProfile(p)}<div class="links">${external(p.url)}${p.end?'':link('plaza',{id:p.id},icon('cube')+bi('here'),'ext')}</div>
 ${prev&&!p.end?`<div class="recordBox"><b>${period-1} · ${DB.meta.previousDate} · ${shortSeat(p)}</b>${external(prev.url,personName(prev))}${link('history',{state:p.state,type:'all',group:p.group},t('history')+icon('next'),'more')}</div>`:''}
${DB.news.filter(n=>n.person===id).map(n=>external(n.url,'<span>'+n.date+' · '+newsName(n)+'</span>')).join('')}
 ${v?`<h3>${bi('vote')}</h3>${voteLink(v,`${v.date}　${score(v)}　#${v.number||v.num}`)}`:''}
 ${links.length?`<h3>${bi('com')}</h3>`+links.map(([k,c])=>link('network',{id:k},`<span>${committeeName(c)}</span>${icon('next')}`,'action')).join(''):''}
 ${recorded.length?`<details><summary>${t('votes')} · ${recorded.length}</summary>`+recorded.map(v=>voteLink(v,`<span>${bi(v.office)}</span>${badge(v.ballots[p.id])}`)).join('')+'</details>':''}
 ${terms?`<h3>${bi('years')}</h3><ol class="terms">${terms}</ol>`:''}</div>`
 if(!detail.open)detail.showModal()
 detail.scrollTop=0
}
function suggestions(q){
 const units=countySearchRows(q,3)+townSearchRows(q,4)
 const list=q?coFind(allProfiles,q):people.filter(p=>p.office==='potus'||p.office==='vpotus'||leaders[p.id]||p.office==='chiefjustice')
 const archived=q.trim()?[...new Set(departed.map(p=>who[graph.canonical(p.id)]))].filter(p=>p?.end&&netMatch(p,q)).slice(0,4):[]
 const oldRows=archived.map(p=>row(p,bi('netOld')+' · '+t(office(p)))).join('')
 $('#matches').innerHTML=units+list.slice(0,8).map(p=>row(p,bi(leaders[p.id]||office(p))+(p.town?'<small>'+h(muText(townById.get(p.town))+' · '+p.state)+'</small>':p.county?'<small>'+h(coText(coPart(p))+' · '+p.state)+'</small>':''))).join('')+oldRows+
  (list.length?link('people',{q},t('more')+' · '+(q?list.length:allProfiles.length)+icon('arrow'),'action'):oldRows||units?'':`<p class="empty">${t('empty')}</p>`)
}
function searchDialog(){
 lookup.innerHTML=`<div class="dHead">${lookupInput()}${button('close',icon('close'),'iconBtn',t('close'))}</div><div id="matches"></div>`
 suggestions('');lookup.showModal();$('#lookup input').focus()
}
function sources(){
 const sourceList=[
 ['congress','Congress Legislators · '+period,DB.meta.sources.congress?.find(u=>u.endsWith('/legislators-current.yaml'))||'https://github.com/unitedstates/congress-legislators'],
 ['history','Congress Legislators · '+(period-1),DB.meta.previousSource||'https://github.com/unitedstates/congress-legislators/tree/9b024af66e478fb77aa29f01b6558f88ebd0f65b'],
 ['senate','U.S. Senate','https://www.senate.gov/about/parties-leadership/party-division.shtml'],
 ['house','Clerk of the House',vacantURL],
 ['exec','Cabinet Nominations','https://www.senate.gov/legislative/nominations/Trump_47_cabinet.htm'],
 ['votes','UCLA Voteview','https://voteview.com/data'],
 ['court','Supreme Court of the United States','https://www.supremecourt.gov/about/oath/oathsofthecurrentcourt.aspx'],
 ['local','National Governors Association','https://www.nga.org/governors/'],
 ['map','U.S. Census Bureau · US Atlas','https://github.com/topojson/us-atlas'],
 ...(townUnits.length?[
  ['municipal_geo','U.S. Census Bureau · '+muDB.vintage,'https://www.census.gov/geographies/reference-files/2025/geo/gazetteer-file.html'],
  ['municipal_names','Wikidata · P774','https://www.wikidata.org/wiki/Property:P774'],
  ['municipal_people','Council of the District of Columbia','https://dccouncil.gov/councilmembers/'],
  ['municipal_people','Kentucky Department for Local Government','https://kydlgweb.ky.gov/Cities/16_CityHome.cfm'],
  ['municipal_people','New York · Municipal Profiles','https://www.tax.ny.gov/pit/property/munidataportal.htm'],
  ['municipal_people','Minnesota · Election Results','https://www.sos.mn.gov/elections-voting/election-results/'],
  ['municipal_people','Iowa · Township government','https://www.legis.iowa.gov/docs/code/2026/359.html'],
  ['municipal_people','Indiana Township Association','https://www.ita-in.org/site_page.cfm?pk_association_webpage_menu=10936&pk_association_webpage=29098'],
  ['municipal_people','Municipal Directory','https://www.municipaldirectory.org/positions/'],
  ['municipal_people','CivicPatch · Open Data','https://github.com/CivicPatch/open-data'],
  ['municipal_people','Pennsylvania DCED','https://apps.dced.pa.gov/munstats-public/ReportInformation2.aspx?report=LocalOfficial_Excel'],
  ['municipal_minutes','MyTown · The Boring Parts','https://mytown.theboringparts.com/'],
  ['municipal_minutes','CC BY 4.0','https://creativecommons.org/licenses/by/4.0/']
 ]:[]),
 ...(countyUnits.length?[
  ['county_geo','U.S. Census Bureau · '+countyGeo.vintage+' · CD'+countyGeo.congress,'https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.'+countyGeo.vintage+'.html'],
  ['county_names','Wikidata · P882','https://www.wikidata.org/wiki/Property:P882'],
  ['county_people','Open States · New Hampshire','https://github.com/openstates/people/tree/main/data/nh/legislature'],
  ['county_people','NH RSA 24 · County Conventions','https://gc.nh.gov/rsa/html/II/24/24-mrg.htm'],
  ['county_people','WhoGoverns · CC0','https://whogoverns.org/data']
 ]:[])
 ]
 return `<section class="paper sources">${head('sources')}
 <p>${bi('note')} · ${asof} ET</p>
 ${countyUnits.length?`<p>${t("countyTeam")} · ${countyPeople.length}　${countyUnits.filter(c=>c.members.length).length} / ${countyUnits.length} ${t("countyUnits")}</p><p>${bi("coDisclaimer")}</p>`:""}
 ${townUnits.length?`<p>${bi('townTeam')} · ${townPeople.length}　${townUnits.filter(g=>g.members.length).length} / ${townUnits.length} ${t('muUnits')}</p><p>${bi('muNote')}</p><p>${bi('mu_support')} · ${townPeople.filter(p=>p.support).length.toLocaleString('en-US')}　${bi('mu_supportNote')}</p><p>${bi('mu_other')} · ${townPeople.filter(p=>p.evidence==='directory'&&!p.swis).length.toLocaleString('en-US')}　${bi('mu_otherNote')}</p><p>${bi('mu_election')} · ${townPeople.filter(p=>p.evidence==='election').length.toLocaleString('en-US')}　${bi('mu_evidence')}</p><p>${bi('mu_directory')} · ${townPeople.filter(p=>p.swis).length.toLocaleString('en-US')}　${bi('mu_directoryNote')}</p><p>${bi('mu_filing')} · ${townPeople.filter(p=>p.evidence==='filing').length.toLocaleString('en-US')}　${bi('mu_filingNote')}</p><p>${muCredit()}</p>`:''}
 ${muDB.retry?.length?`<p class="hint">${tr('以下官网未能自动核对，人员卡保留上次核验日期，次日重试。','Automatic checks are pending for these sources. Profile dates reflect the last verification. Daily retries continue.','Fuentes pendientes de comprobación automática. Se conservan las fechas de verificación y se reintenta cada día.','Sources en attente de vérification automatique. Les dates de contrôle sont conservées et un nouvel essai a lieu chaque jour.')} ${muDB.retry.map(u=>external(u,h(new URL(u).hostname))).join(' · ')}</p>`:''}
 ${(DB.meta.sources?.congress||[]).filter(u=>u.includes('lauren-boebert-resigns-congress')).map(u=>external(u,'CO-04 · '+tr('席位空缺','Vacant seat','Escaño vacante','Siège vacant')+' · 2026-12-21')).join('')}
 <div class="stateGrid checks">${Object.entries(DB.meta.checked).map(([k,d])=>`<div>${bi(k==='federal'?'exec':k==='governors'?'local':k)}<b>${d}</b>${DB.meta.stale?.includes(k)||DB.meta.review?.includes(k)?t('partial'):''}</div>`).join('')}</div>
 <p>${tr('国会图表按有表决权的席位统计。众院另列无表决权代表。委员会和内阁确认表决为选录。中文姓名含参考音译。','Chamber charts show voting seats. Non-voting delegates are listed separately. Committees and confirmation votes are selected. Chinese names include transliterations.','Los gráficos muestran escaños con voto. Se indican aparte los delegados sin voto. Se incluyen comités y votaciones seleccionados.','Les graphiques montrent les sièges avec droit de vote. Les délégués sans vote sont comptés séparément. Sélection de commissions et de votes.')}</p>
 <p>${tr('日期为美东核对日。原始名册可能滞后，出现来源冲突或缺少任职日期时保留已核实资料，等待复核。','Dates are Eastern Time checks. Published directories can lag. Conflicts and unverified dates require review.','Fechas de consulta en hora del Este. Los directorios pueden tener retrasos. Las discrepancias requieren revisión.','Dates de consultation en heure de l’Est. Les listes peuvent être en retard. Les divergences nécessitent un examen.')}</p>
 ${sourceList.map(([k,n,u])=>external(u,`<span>${bi(k)}</span><b>${n}</b>`)).join('')}</section>`
}
