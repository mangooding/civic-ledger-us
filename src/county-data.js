// County units use the five-character Census GEOID. Preserve leading zeros.
Object.assign(dict,Object.fromEntries(`counties 县级地图|Counties|Condados|Comtés
county_geo 县界与国会选区|Boundaries & districts|Límites y distritos|Limites et circonscriptions
county_names 县级地名|County names|Nombres de condados|Noms des comtés
county_people 县级职务|County offices|Cargos del condado|Fonctions du comté
countyUnits 县及同级区域|Counties and equivalents|Condados y equivalentes|Comtés et équivalents
countyTeam 地方官员|Local officials|Autoridades locales|Responsables locaux
countyRep 州与国会代表|State & Congress|Estado y Congreso|État et Congrès
coPick 选择县或同级区域|Select a county or equivalent|Elegir un condado o equivalente|Choisir un comté ou équivalent
coSearch 搜全国县名或 FIPS 代码|County name or FIPS code|Condado o código FIPS|Comté ou code FIPS
coSites 地方网站|Local website|Sitio local|Site local
coBoard 同一县级议事机构|Same county board|Misma junta del condado|Même conseil de comté
coDelegation 同一州众院选区|Same state House district|Mismo distrito estatal|Même circonscription législative
coConvention 县代表会议成员兼州众议员|County convention and state House member|Miembro de la convención del condado y representante estatal|Membre de la convention du comté et député de l’État
coSame 同县名录|Same county roster|Mismo condado|Même comté
coSeat 选区覆盖|District overlap|Distrito compartido|Circonscription concernée
coState 同州管辖范围|Statewide office|Cargo estatal|Mandat à l’échelle de l’État
coChair 主席|Chair|Presidencia|Présidence
coEnd 名录所列任期结束年|Listed end year|Año de fin indicado|Fin du mandat indiquée
coInterim 代理|Acting|En funciones|Par intérim
coMatched 涉及县级区域|Counties covered|Condados cubiertos|Comtés concernés
coMissing 暂无可核实的县级官员姓名。可查看上级代表和地方网站。|No verified names in this roster. See representatives and local sources.|Sin nombres verificados. Consulta representantes y fuentes locales.|Aucun nom vérifié. Consultez les élus et les sources locales.
coNoGov 此区域没有独立的县级政府。|No separate county government is listed.|Sin gobierno de condado independiente.|Aucune administration de comté distincte indiquée.
coMapNote 选区与县界有陆地交集，未必覆盖全县。|A district may cover only part of the county.|Un distrito puede cubrir solo parte del condado.|Une circonscription peut ne couvrir qu’une partie du comté.
coStale 新一届选区对应表待核，暂不显示众院代表。|House links paused pending the new district file.|Pendiente el nuevo mapa de distritos.|En attente des nouvelles circonscriptions.
coDisclaimer 按公开名录收录，核对日为采集日期。辖区重叠不代表私人交往。|Public rosters may lag. Dates indicate retrieval. Geography does not establish personal ties.|Fecha de consulta del registro público. La coincidencia geográfica no implica relación personal.|Date de consultation de l’annuaire public. La proximité géographique ne prouve aucun lien personnel.
coZoom 放大|Zoom in|Ampliar|Agrandir
coReduce 缩小|Zoom out|Reducir|Réduire
coLookup 搜姓名或职务|Name or office|Nombre o cargo|Nom ou fonction
coDistrict 涉及众院选区|House districts|Distritos de la Cámara|Circonscriptions de la Chambre
coFips 县级代码|County FIPS|Código FIPS|Code FIPS
coToMap 查看县级地图|Explore counties|Ver condados|Voir les comtés
coList 县名录|County directory|Lista de condados|Liste des comtés
coWhere 所属地区|Jurisdiction|Jurisdicción|Territoire
coTooMany 显示前 60 项，请继续输入筛选|First 60 matches. Refine your search.|Primeros 60 resultados. Afina la búsqueda.|60 premiers résultats. Précisez votre recherche.
co_governing_board 地方议事机构成员|Board member|Miembro de la junta|Membre du conseil
co_election_officer 选举官员|Election official|Autoridad electoral|Responsable des élections
co_prosecutor 检察官|Prosecutor|Fiscal|Procureur
co_assessor 财产估价官|Assessor|Tasador|Évaluateur
co_court_clerk 法院书记官|Court clerk|Secretario judicial|Greffier du tribunal
co_sheriff 县警长|Sheriff|Alguacil|Shérif
co_clerk 县书记官|Clerk|Secretario|Greffier
co_other 其他地方职务|Other local office|Otro cargo local|Autre fonction locale
co_treasurer 财政官|Treasurer|Tesorero|Trésorier
co_recorder 登记官|Recorder|Registrador|Officier des registres
co_judge 法官|Judge|Juez|Juge
co_coroner 验尸官|Coroner|Forense|Coroner
co_justice_of_the_peace 治安法官|Justice of the peace|Juez de paz|Juge de paix
co_auditor 审计官|Auditor|Auditor|Auditeur
co_tax_collector 税收官|Tax collector|Recaudador|Percepteur
co_county_executive 县行政长官|County executive|Ejecutivo del condado|Chef de l’exécutif
co_registrar 注册官|Registrar|Registrador|Responsable des registres
co_surveyor 测量官|Surveyor|Agrimensor|Arpenteur
co_superintendent_of_schools 教育总监|Schools superintendent|Superintendente escolar|Surintendant scolaire
co_probate_judge 遗嘱认证法官|Probate judge|Juez testamentario|Juge des successions
co_county_counsel 县法律顾问|County counsel|Asesor jurídico|Conseiller juridique
co_county_judge 县法官|County judge|Juez del condado|Juge du comté
co_administrator 行政主管|Administrator|Administrador|Administrateur
co_constable 治安官|Constable|Agente de policía|Agent de police
co_highway_superintendent 公路总监|Highway superintendent|Director de carreteras|Directeur de la voirie
co_public_administrator 公共事务管理人|Public administrator|Administrador público|Administrateur public
co_public_defender 公设辩护人|Public defender|Defensor público|Défenseur public
co_register_of_wills 遗嘱登记官|Register of wills|Registrador testamentario|Registraire des testaments
co_controller 财务监督官|Controller|Contralor|Contrôleur
co_engineer 工程师|Engineer|Ingeniero|Ingénieur
co_veterans_service_officer 退伍军人事务官|Veterans service officer|Responsable de veteranos|Responsable des anciens combattants
co_highway_commissioner 公路专员|Highway commissioner|Comisionado vial|Commissaire à la voirie
co_drain_commissioner 排水事务专员|Drain commissioner|Comisionado de drenaje|Commissaire au drainage
co_prothonotary 民事法院首席书记官|Prothonotary|Secretario judicial principal|Protonotaire
co_chief_probation_officer 缓刑事务主管|Chief probation officer|Jefe de libertad condicional|Chef de la probation
co_clerk_of_the_board 议事机构书记官|Board clerk|Secretario de la junta|Greffier du conseil
co_county_librarian 县图书馆馆长|County librarian|Bibliotecario del condado|Bibliothécaire du comté
co_high_bailiff 高级执达官|High bailiff|Alguacil mayor|Huissier en chef
co_jury_commissioner 陪审团专员|Jury commissioner|Comisionado de jurados|Commissaire aux jurys
co_license_commissioner 许可事务专员|License commissioner|Comisionado de licencias|Commissaire aux permis
co_custom 地方职务|Local office|Cargo local|Fonction locale`.split('\n').map(s=>[s.split(' ')[0],s.slice(s.indexOf(' ')+1).split('|')])))
dict.co_municipal_mayor=['市长','Mayor','Alcalde o alcaldesa','Maire']
dict.coEdition=['来源日期','Source date','Fecha de la fuente','Date de la source']
dict.coNamesNote=['地名和职务提供多语对照。无核准译名的地方官员保留原名。','Place names and office types are localized. Names without a verified translation remain in their original form.','Se traducen lugares y cargos. Los nombres sin traducción verificada se conservan en su forma original.','Les lieux et fonctions sont traduits. Les noms sans traduction vérifiée restent dans leur langue d’origine.']
dict.coRecords=['收录任职','Recorded offices','Cargos registrados','Fonctions recensées']
iconPaths.countyTeam=iconPaths.count
const countyDB=DB.counties||{},countyGeo=countyDB.geo||{},countyUnits=[],countyById=new Map(),countyByState=new Map(),countyForOfficial=new Map(),countyPeople=[]
const coDistrictOK=countyGeo.congress===period
const countyRoster=countyDB.people||{}
const coRole=r=>Object.hasOwn(dict,'co_'+r)?'co_'+r:'co_other'
const coTitle=c=>dual()?pair(c.zh||c.name,c.name):h(li()===0?c.zh||c.name:li()===2?c.es||c.name:li()===3?c.fr||c.name:c.name)
const coText=c=>li()===0?c.zh||c.name:li()===2?c.es||c.name:li()===3?c.fr||c.name:c.name
const coPart=(p)=>p.county?countyById.get(p.county):null
const coSort=p=>p.roles.some(r=>r.role==='county_executive')?0:p.roles.some(r=>r.chair)?1:p.roles.some(r=>r.role==='governing_board')?2:3
const coFind=(list,q)=>{const words=q.trim().split(/\s+/).map(normalize);return list.filter(c=>words.every(w=>c.key.includes(w)))}
function indexCounties(){
 const stateside=new Map()
 for(const p of people)if(p.state){
  if(!stateside.has(p.state))stateside.set(p.state,[])
  stateside.get(p.state).push(p)
 }
 for(const [id,g] of Object.entries(countyGeo.rows||{})){
  const m=countyDB.names?.rows[id]||{},fix=countyDB.edits?.[id]||{}
  const c={...g,id,zh:fix.zh||m.zh,es:m.es,fr:m.fr,url:fix.url||countyRoster.websites?.[id]||m.url,
   govt:countyRoster.governments?.[id],members:[],reps:[]}
  c.key=normalize([id,c.zh,c.name,c.es,c.fr,...(m.aliases||[]),c.state,...(states[c.state]||[]),aliases[c.state]].join('|'))
  countyById.set(id,c);countyUnits.push(c)
  if(!countyByState.has(c.state))countyByState.set(c.state,[])
  countyByState.get(c.state).push(c)
  for(const p of stateside.get(c.state)||[]){
   if(!['sen','mayor','gov'].includes(p.office)&&(!coDistrictOK||!c.districts.includes(p.district)))continue
   c.reps.push(p)
   if(!countyForOfficial.has(p.id))countyForOfficial.set(p.id,[])
   countyForOfficial.get(p.id).push(c)
  }
  const records=[...(countyRoster.rows?.[id]||[]).filter(r=>!fix.hidden?.includes(r.id)),...(fix.added||[])]
  const byId=new Map()
  for(const r of records){
   const pid=r.personId||r.id
   if(!byId.has(pid)){
    const p={id:pid,name:r.name,zh:r.zh||r.name,state:c.state,county:id,group:'countyTeam',party:'',office:r.nhDistrict?'coConvention':coRole(r.role),url:r.url,roles:[]}
    byId.set(pid,p)
    who[p.id]=p
    c.members.push(p)
   }
   byId.get(pid).roles.push(r)
  }
  for(const p of c.members){
   p.key=normalize([p.name,p.zh,p.id,...dict[p.office],...p.roles.flatMap(r=>[r.title,...dict[coRole(r.role)]])].join('|'))+'|'+c.key
  }
  c.members.sort((a,b)=>coSort(a)-coSort(b)||a.name.localeCompare(b.name,'en'))
  c.reps.sort((a,b)=>(['gov','mayor','sen','rep','delegate'].indexOf(a.office)-['gov','mayor','sen','rep','delegate'].indexOf(b.office))||a.district-b.district)
  countyPeople.push(...c.members)
 }
 for(const list of countyByState.values())list.sort((a,b)=>a.name.localeCompare(b.name,'en'))
 countyUnits.sort((a,b)=>a.id.localeCompare(b.id))
 for(const list of countyForOfficial.values())list.sort((a,b)=>a.name.localeCompare(b.name,'en'))
}
indexCounties()
const allProfiles=[...people,...countyPeople]
const coLink=(c,txt,cls='')=>link('counties',{fips:c.id},txt||coTitle(c),cls)
const coBadge=p=>p.county?coLink(coPart(p),icon('local')+' '+coTitle(coPart(p)),'ext'):''
const coMemberName=p=>p.zh===p.name?h(p.name):personName(p)
const coKind=(p,q)=>p.county&&q.county?'coSame':['rep','delegate'].includes((p.county?q:p).office)?'coSeat':'coState'
// Build local edges only for the requested person. National links stay indexed separately.
function countyLinks(id){
 const p=who[id]
 if(!p)return []
 const edges=[]
 for(const c of p.county?[coPart(p)]:countyForOfficial.get(id)||[]){
  for(const peer of p.county?[...c.members,...c.reps]:c.members){
   if(peer.id===id)continue
   const facts=[{kind:coKind(p,peer),county:c.id}]
   if(p.county&&peer.county){
    const a=p.roles.find(r=>r.role==='governing_board'),b=peer.roles.find(r=>r.role==='governing_board')
    if(a&&b){
     facts.unshift({kind:'coBoard',county:c.id})
     if(a.nhDistrict&&a.nhDistrict===b.nhDistrict)facts.unshift({kind:'coDelegation',county:c.id,district:a.nhDistrict})
    }
   }
   edges.push({id:peer.id,facts})
  }
 }
 return edges
}
