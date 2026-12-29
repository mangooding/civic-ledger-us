const states = Object.fromEntries(`AL 阿拉巴马 Alabama
AK 阿拉斯加 Alaska
AZ 亚利桑那 Arizona
AR 阿肯色 Arkansas
CA 加利福尼亚 California
CO 科罗拉多 Colorado
CT 康涅狄格 Connecticut
DE 特拉华 Delaware
FL 佛罗里达 Florida
GA 佐治亚 Georgia
HI 夏威夷 Hawaii
ID 爱达荷 Idaho
IL 伊利诺伊 Illinois
IN 印第安纳 Indiana
IA 艾奥瓦 Iowa
KS 堪萨斯 Kansas
KY 肯塔基 Kentucky
LA 路易斯安那 Louisiana
ME 缅因 Maine
MD 马里兰 Maryland
MA 马萨诸塞 Massachusetts
MI 密歇根 Michigan
MN 明尼苏达 Minnesota
MS 密西西比 Mississippi
MO 密苏里 Missouri
MT 蒙大拿 Montana
NE 内布拉斯加 Nebraska
NV 内华达 Nevada
NH 新罕布什尔 New Hampshire
NJ 新泽西 New Jersey
NM 新墨西哥 New Mexico
NY 纽约 New York
NC 北卡罗来纳 North Carolina
ND 北达科他 North Dakota
OH 俄亥俄 Ohio
OK 俄克拉何马 Oklahoma
OR 俄勒冈 Oregon
PA 宾夕法尼亚 Pennsylvania
RI 罗得岛 Rhode Island
SC 南卡罗来纳 South Carolina
SD 南达科他 South Dakota
TN 田纳西 Tennessee
TX 得克萨斯 Texas
UT 犹他 Utah
VT 佛蒙特 Vermont
VA 弗吉尼亚 Virginia
WA 华盛顿 Washington
WV 西弗吉尼亚 West Virginia
WI 威斯康星 Wisconsin
WY 怀俄明 Wyoming
DC 哥伦比亚特区 District of Columbia
AS 美属萨摩亚 American Samoa
GU 关岛 Guam
MP 北马里亚纳群岛 Northern Mariana Islands
PR 波多黎各 Puerto Rico
VI 美属维尔京群岛 U.S. Virgin Islands`.split('\n').map(row=>{let [k,c,...e]=row.split(' ');return [k,[c,e.join(' ')]]}))
const dict=Object.fromEntries(`home 总览|Overview|Inicio|Accueil
watch 人事观察|Transitions|Relevos|Relèves
plaza 三维广场|3D Plaza|Plaza 3D|Place 3D
people 人物名录|Directory|Directorio|Annuaire
network 关系网络|Networks|Redes|Réseaux
netChain 关系链|Chains|Cadenas|Chaînes
chainStart 起点|Start|Inicio|Départ
chainOpen 展开关系|Expand links|Desplegar vínculos|Déployer les liens
chainFold 收起分支|Collapse branch|Contraer rama|Replier la branche
chainFull 展开全部|Show all|Mostrar todo|Tout afficher
chainReset 恢复初始视图|Reset view|Restablecer vista|Vue initiale
chainTidy 精简分支|Reduce branch|Reducir rama|Réduire la branche
chainSee 查看关联|Explore links|Ver vínculos|Voir les liens
chainFollow 沿此路径展开|Explore this path|Explorar esta ruta|Explorer ce chemin
chainWeak 弱|Weak|Débil|Faible
chainMedium 中|Medium|Media|Moyen
chainStrong 强|Strong|Fuerte|Fort
chainRules 强弱说明|Link criteria|Criterios|Critères
chainRule1 强关联包含任命、记名表决、任期明确重叠的同一议会成员，或共同参加多个委员会。|Strong links reflect appointments, roll-call votes, documented overlapping council service or multiple shared committees.|Fuertes cuando hay nombramiento, votación nominal, mandatos coincidentes en el mismo concejo o varias comisiones en común.|Fort en cas de nomination, vote nominatif, mandats concomitants au même conseil ou commissions communes multiples.
chainRule2 中关联包括同一机构、同一委员会、首长与议员或同一职务的前后任。|Medium links reflect shared institutions or committees, mayor–council roles or succession in office.|Medios entre miembros del mismo órgano o comisión, alcaldía y concejo o titulares sucesivos del cargo.|Moyen pour une même instance ou commission, le maire et son conseil ou une succession à un poste.
chainRule3 弱关联包括同辖区、同名录、选举或待核记录。颜色只表示公职联系的直接程度，不代表私交或政治立场。|Weak links cover shared jurisdictions, rosters, elections or provisional records. Colors describe official links only, never personal ties or political views.|Débiles por jurisdicción, directorio, elección o datos provisionales. El color solo indica vínculos oficiales, sin inferir afinidades personales o políticas.|Faible pour un territoire, annuaire, scrutin ou dossier à confirmer. Les couleurs indiquent uniquement les liens officiels, sans présumer de relations privées ni d’opinions.
chainHint 点 ＋ 继续展开，点姓名或连线看依据|Use + to branch. Select a name or line for evidence.|Usa + para ampliar. Selecciona un nombre o enlace para ver las fuentes.|Utilisez + pour déployer et sélectionnez un nom ou un lien pour voir les sources.
chainFit 适应画布|Fit to view|Ajustar a la vista|Ajuster la vue
chainPlus 放大|Zoom in|Acercar|Agrandir
chainMinus 缩小|Zoom out|Alejar|Réduire
chainWide 大图|Enlarge|Ampliar|Agrandir
chainSmall 退出大图|Exit large view|Cerrar vista ampliada|Quitter la vue agrandie
chainEnd 所有关联人物均已在这条路径上|All connections are already on this path|Todos los contactos ya están en esta ruta|Tous les liens figurent déjà sur ce chemin
chainHere 当前路径|Current path|Ruta actual|Chemin actuel
chainDepth 层|levels|niveles|niveaux
chainPeople 人|people|personas|personnes
chainReview 查看逐段依据|Review each step|Ver cada paso|Vérifier chaque étape
chainToCounty 到县级官员|To county office|Al cargo del condado|Vers le comté
chainToCouncil 到同一议会成员|To a council peer|Al concejo|Vers le conseil
chainToState 到州长|To governor|Al gobernador|Au gouverneur
chainToNational 到总统|To president|Al presidente|Au président
chainExtend 从此人延伸到…|Extend from here to…|Extender desde aquí hasta…|Prolonger vers…
chainAvoid 跳过任职待核的中间人|Skip intermediaries with unconfirmed offices|Omitir intermediarios con cargos sin confirmar|Ignorer les intermédiaires aux fonctions non confirmées
chainBranch 改从此人另开分支|Branch off at|Abrir una rama desde|Créer une branche à partir de
chainBlocked 暂未找到符合条件且不折返的路径。可选择上游节点另开分支。|No matching path without backtracking. Select an earlier person to branch off.|No hay una ruta sin retroceder. Elige una persona anterior para crear otra rama.|Aucun chemin sans retour en arrière. Sélectionnez une personne précédente pour créer une branche.
chainDirect 全部直接关系|All direct links|Todos los vínculos directos|Tous les liens directs
chainBack 回到链上人物|Return to this person|Volver a la persona|Revenir à la personne
chainNext 载入更多|Load more|Cargar más|Afficher la suite
chainStale 部分关联已变更，仅显示仍有记录的路径。|Some links have changed. Only documented paths are displayed.|Algunos enlaces han cambiado. Solo se muestran las rutas documentadas.|Certains liens ont changé. Seuls les chemins documentés sont affichés.
chainToRoot 定位起点|Locate start|Ir al inicio|Aller au départ
chainUnfold 再展开一层|Expand one level|Abrir otro nivel|Déployer un niveau
chainMany 分支较多，请点任一人物的 ＋ 分别展开。|Many branches here. Use + on individual people to expand.|Hay muchas ramas. Usa + en cada persona.|Nombreuses branches. Utilisez + sur les personnes de votre choix.
chainNarrow 仅看当前路径|Isolate path|Aislar ruta|Isoler le chemin
chainUndo 撤销|Undo|Deshacer|Annuler
chainLinked 关系依据|Link evidence|Fuentes del vínculo|Justificatifs
netPeople 人物关系|People|Personas|Personnes
connections 关系网|Network|Red|Réseau
discover 查看关系网|View network|Ver red|Voir le réseau
focus 以此人为中心|Explore their network|Explorar su red|Explorer son réseau
center 中心人物|Focus person|Persona central|Personne centrale
findPath 查两人关系|Find a connection|Buscar conexión|Chercher un lien
choosePerson 搜索姓名、州或职务|Search names, states or offices|Buscar por nombre, estado o cargo|Nom, État ou fonction
secondPerson 输入另一个人的名字|Enter a second name|Escribe otro nombre|Saisir un autre nom
netCopy 复制链接|Copy link|Copiar enlace|Copier le lien
netCopied 已复制|Copied|Copiado|Copié
netView 关系图|Graph|Grafo|Graphe
netList 人物列表|List|Lista|Liste
netProfile 查看档案|Profile|Ver perfil|Profil
relAll 全部关系|All links|Todos los vínculos|Tous les liens
relCom 同委员会|Committee|Comité común|Même commission
relVote 确认投票|Confirmation vote|Voto de confirmación|Vote de confirmation
relRegion 同一地区|Same state or territory|Misma región|Même région
relBench 同庭任职|Supreme Court peers|Misma corte|Même cour
relCabinet 同届行政班子|Same administration|Mismo gobierno|Même gouvernement
relAppoint 大法官提名|Judicial nomination|Nominación judicial|Nomination judiciaire
relSeat 同一职位|Same office|Mismo cargo|Même fonction
netEvidence 关联依据|Evidence|Evidencia|Justificatifs
netFilter 搜索关联人物|Filter connections|Filtrar personas|Filtrer les personnes
netPath 最短关联路径|Shortest path|Camino más corto|Chemin le plus court
netShared 共同关联人物|Shared connections|Vínculos comunes|Relations communes
netVia 经由所选人物|Via selected person|Vía la persona elegida|Via la personne choisie
netCompare 查看两人关系|Compare these two|Comparar a los dos|Comparer ces personnes
netMiddle 选择一人，查看两段关联的记录|Select a person to see both links|Elige a alguien para ver ambos vínculos|Choisir une personne pour voir les deux liens
netReturn 返回关系图|Back to graph|Volver al grafo|Retour au graphe
netMore 继续查看此人的关系网|Explore this person’s network|Explorar la red de esta persona|Explorer le réseau de cette personne
netSwap 交换两人|Swap people|Intercambiar|Permuter
netReset 清除第二人|Clear second person|Quitar la segunda persona|Retirer la deuxième personne
netRecent 最近查看|Recently viewed|Vistos recientemente|Consultés récemment
netOld 历史档案|Former officeholder|Cargo anterior|Ancien titulaire
netCurrent 本期名录|Current roster|Directorio actual|Annuaire actuel
netSources 核对来源|Sources|Fuentes|Sources
netUnavailable 未找到该人物，请重新选择。|Person unavailable. Please select another name.|Persona no disponible. Elige otro nombre.|Personne introuvable. Choisissez un autre nom.
netNoPath 现有记录中未找到连接这两个人的路径。|No path found in the available records.|No hay ruta en los datos disponibles.|Aucun chemin dans les données disponibles.
netSame 已经是同一人，请选择另一位。|Same person. Choose a different name.|Es la misma persona. Elige otra.|Même personne. Sélectionnez un autre nom.
netEmpty 暂无可核实的人物关联。|No documented links available.|No hay vínculos documentados.|Aucun lien documenté.
netFoot 连线仅依据公开职务、任期与表决记录，不能据此推断私人交往或政治立场。|Links reflect public offices, terms and recorded votes. They do not establish personal ties or political alignment.|Los vínculos reflejan cargos, mandatos y votos públicos. No acreditan relaciones privadas ni afinidad política.|Les liens proviennent de mandats, fonctions et votes publics. Ils ne prouvent aucune relation privée ni affinité politique.
regions 州与选区|States|Estados|États
history 席位沿革|Seat history|Escaños|Sièges
sources 数据来源|Sources|Fuentes|Sources
book 收藏夹|Bookmarks|Guardados|Favoris
saved 已收藏|Saved|Guardado|Enregistré
save 收藏|Save|Guardar|Enregistrer
search 搜索姓名、州县、职务或 FIPS|Search people, states, counties, offices or FIPS|Nombre, estado, condado, cargo o FIPS|Nom, État, comté, poste ou FIPS
title 美国人事总览|U.S. Government Directory|Directorio del Gobierno de EE. UU.|Annuaire du gouvernement américain
snap 名单核对|Roster check|Verificación|Vérification
all 全部|All|Todo|Tous
anywhere 全部地区|All locations|Todas las regiones|Toutes les régions
anyparty 全部党派|All parties|Todos los partidos|Tous les partis
anygroup 全部机构|All institutions|Todas las instituciones|Toutes les institutions
D 民主党|Democratic|Demócrata|Démocrate
R 共和党|Republican|Republicano|Républicain
I 独立人士|Independent|Independiente|Indépendant
V 空缺|Vacant|Vacante|Vacant
exec 联邦行政|Executive|Ejecutivo|Exécutif
senate 参议院|Senate|Senado|Sénat
house 众议院|House|Cámara|Chambre
congress 美国国会|Congress|Congreso|Congrès
court 最高法院|Supreme Court|Corte Suprema|Cour suprême
local 地方首长|State & local|Estados y territorios|États et territoires
governors 五十州州长|50 governors|50 gobernadores|50 gouverneurs
count 收录人物|Profiles|Personas|Profils
potus 美国总统|President|Presidente|Président
vpotus 美国副总统|Vice President|Vicepresidente|Vice-président
state 国务卿|Secretary of State|Secretario de Estado|Secrétaire d’État
treasury 财政部长|Secretary of the Treasury|Secretario del Tesoro|Secrétaire au Trésor
defense 国防部长|Secretary of Defense|Secretario de Defensa|Secrétaire à la Défense
justice 司法部长|Attorney General|Fiscal general|Ministre de la Justice
interior 内政部长|Secretary of the Interior|Secretario del Interior|Secrétaire à l’Intérieur
agriculture 农业部长|Secretary of Agriculture|Secretaria de Agricultura|Secrétaire à l’Agriculture
commerce 商务部长|Secretary of Commerce|Secretario de Comercio|Secrétaire au Commerce
labor 劳工部长|Secretary of Labor|Secretaria de Trabajo|Secrétaire au Travail
hhs 卫生与公众服务部长|Secretary of Health and Human Services|Secretario de Salud y Servicios Humanos|Secrétaire à la Santé et aux Services sociaux
hud 住房与城市发展部长|Secretary of Housing and Urban Development|Secretario de Vivienda y Desarrollo Urbano|Secrétaire au Logement et au Développement urbain
transport 交通部长|Secretary of Transportation|Secretario de Transporte|Secrétaire aux Transports
energy 能源部长|Secretary of Energy|Secretario de Energía|Secrétaire à l’Énergie
education 教育部长|Secretary of Education|Secretaria de Educación|Secrétaire à l’Éducation
va 退伍军人事务部长|Secretary of Veterans Affairs|Secretario de Asuntos de Veteranos|Secrétaire aux Anciens Combattants
dhs 国土安全部长|Secretary of Homeland Security|Secretaria de Seguridad Nacional|Secrétaire à la Sécurité intérieure
epa 环境保护局局长|EPA Administrator|Administrador de la EPA|Administrateur de l’EPA
omb 管理和预算办公室主任|OMB Director|Director de la OMB|Directeur de l’OMB
dni 国家情报总监|Director of National Intelligence|Directora de Inteligencia Nacional|Directrice du renseignement national
cia 中央情报局局长|CIA Director|Director de la CIA|Directeur de la CIA
ustr 美国贸易代表|U.S. Trade Representative|Representante comercial|Représentant au commerce
sba 小企业管理局局长|SBA Administrator|Administradora de la SBA|Administratrice de la SBA
cos 白宫办公厅主任|White House Chief of Staff|Jefa de Gabinete de la Casa Blanca|Cheffe de cabinet de la Maison-Blanche
chiefjustice 首席大法官|Chief Justice|Presidente de la Corte Suprema|Président de la Cour suprême
justice_sc 最高法院大法官|Associate Justice|Juez de la Corte Suprema|Juge à la Cour suprême
sen 联邦参议员|U.S. Senator|Senador federal|Sénateur fédéral
rep 联邦众议员|U.S. Representative|Representante federal|Représentant fédéral
delegate 无表决权代表|Delegate|Delegado|Délégué
resident 驻地专员|Resident Commissioner|Comisionado residente|Commissaire résident
gov 州长|Governor|Gobernador|Gouverneur
territory 领地总督|Territorial Governor|Gobernador territorial|Gouverneur territorial
mayor 华盛顿特区市长|Mayor of Washington, D.C.|Alcaldesa de Washington D. C.|Maire de Washington
speaker 众议院议长|Speaker of the House|Presidente de la Cámara|Président de la Chambre
maj 参议院多数党领袖|Senate Majority Leader|Líder de la mayoría del Senado|Chef de la majorité au Sénat
smin 参议院少数党领袖|Senate Minority Leader|Líder de la minoría del Senado|Chef de la minorité au Sénat
hmin 众议院少数党领袖|House Minority Leader|Líder de la minoría de la Cámara|Chef de la minorité à la Chambre
feed 人事动态|Personnel timeline|Cronología|Chronologie
start 就任|Took office|Toma de posesión|Entrée en fonction
renew 新任期|New term|Nuevo mandato|Nouveau mandat
vote 确认表决|Confirmation|Confirmación|Confirmation
exit 离任|Departure|Salida|Départ
died 任内逝世|Died in office|Falleció en el cargo|Décès en fonction
resign 辞职|Resigned|Renunció|Démission
seat 国会席位|Balance of power|Composición|Répartition
map 州长分布|Governors by state|Gobernadores por estado|Gouverneurs par État
seats 席位|Seats|Escaños|Sièges
term 任期起点|Term began|Inicio del mandato|Début du mandat
born 出生日期|Born|Nacimiento|Naissance
years 任职记录|Terms of office|Mandatos|Mandats
record 人物档案|Profile|Perfil|Profil
source 查阅原始资料|View source|Ver fuente|Voir la source
nom 提名总统|Nominated by|Nominado por|Proposé par
com 委员会|Committees|Comités|Commissions
committee 同委员会任职|Committee service|Servicio en comités|Commissions communes
votes 内阁确认表决|Cabinet votes|Votos de gabinete|Votes du cabinet
more 查看全部|View all|Ver todo|Tout afficher
prev 上一页|Previous|Anterior|Précédent
next 下一页|Next|Siguiente|Suivant
empty 暂无匹配记录|No matching records|Sin resultados|Aucun résultat
noSave 还没有收藏。打开人物档案，点击书签即可收藏。|Open a profile and select Save to bookmark it here.|Abre un perfil y selecciona Guardar.|Ouvrez un profil et sélectionnez Enregistrer.
reset 重置|Reset|Restablecer|Réinitialiser
close 关闭|Close|Cerrar|Fermer
party 党派|Party|Partido|Parti
stateName 州及领地|State or territory|Estado o territorio|État ou territoire
open 进入三维广场|Explore in 3D|Explorar en 3D|Explorer en 3D
drag 拖动旋转 · 滚轮缩放 · 点击人物|Drag to orbit · Scroll to zoom · Select a figure|Arrastra, acerca y elige una figura|Pivotez, zoomez et choisissez une personne
labels 标注|Labels|Etiquetas|Étiquettes
zoomIn 放大|Zoom in|Acercar|Agrandir
zoomOut 缩小|Zoom out|Alejar|Réduire
here 广场定位|Locate in 3D|Localizar en 3D|Localiser en 3D
Y 赞成|Yea|A favor|Pour
N 反对|Nay|En contra|Contre
A 未投票|Not voting|Sin votar|Sans vote
tie 副总统投下决定性赞成票|Vice President broke the tie in favor|Desempate a favor del vicepresidente|Voix décisive du vice-président en faveur
change 席位换人|New occupant|Relevo|Changement
same 原席连任或留任|Same occupant|Mismo titular|Titulaire inchangé
flip 政党更替|Party change|Cambio de partido|Changement de parti
moved 转任席位|Seat moves|Traslados|Transferts
ongoing 在任|In office|En ejercicio|En poste
yearsOld 岁|years old|años|ans
district 选区|District|Distrito|Circonscription
atlarge 全州选区|At large|Distrito único|Circonscription unique
sortName 姓名排序|By name|Por nombre|Par nom
sortDate 任期由近到远|Latest terms|Más recientes|Mandats récents
sortAge 年龄由高到低|Oldest first|Mayor edad|Plus âgés
export 导出表格|Export CSV|Exportar CSV|Exporter CSV
filter 筛选|Filter|Filtrar|Filtrer
compare 两届国会席位对照|Congressional seat comparison|Comparación de escaños|Comparaison des sièges
note 资料核对日期|Last checked|Última consulta|Dernière vérification
notice 名单变更|Changes|Cambios|Changements
unlisted 名单变更核实日|Change observed|Cambio observado|Changement constaté
partial 部分待核|Under review|En revisión|À vérifier
`.trim().split('\n').map(x=>[x.slice(0,x.indexOf(' ')),x.slice(x.indexOf(' ')+1).split('|')]))
// local-only:start
dict.admin=['管理后台','Admin','Administración','Administration']
dict.feedback=['意见反馈','Feedback','Comentarios','Commentaires']
// local-only:end

for(const [k,es,fr] of [
 ['CA','California','Californie'],['FL','Florida','Floride'],['GA','Georgia','Géorgie'],
 ['HI','Hawái','Hawaï'],['LA','Luisiana','Louisiane'],['MS','Misisipi','Mississippi'],
 ['NM','Nuevo México','Nouveau-Mexique'],['NY','Nueva York','New York'],['NJ','Nueva Jersey','New Jersey'],
 ['NH','Nuevo Hampshire','New Hampshire'],['NC','Carolina del Norte','Caroline du Nord'],['SC','Carolina del Sur','Caroline du Sud'],
 ['ND','Dakota del Norte','Dakota du Nord'],['SD','Dakota del Sur','Dakota du Sud'],['OR','Oregón','Oregon'],
 ['PA','Pensilvania','Pennsylvanie'],['WV','Virginia Occidental','Virginie-Occidentale'],['VA','Virginia','Virginie'],
 ['DC','Distrito de Columbia','District de Columbia'],['AS','Samoa Americana','Samoa américaines'],['PR','Puerto Rico','Porto Rico'],
 ['MP','Islas Marianas del Norte','Îles Mariannes du Nord'],['VI','Islas Vírgenes de EE. UU.','Îles Vierges américaines']
])states[k].push(es,fr)
const topicNames=`HSAG Agricultura|Agriculture
HSAP Asignaciones|Crédits
HSAS Fuerzas Armadas|Forces armées
HSBA Servicios financieros|Services financiers
HSBU Presupuesto|Budget
HSED Educación y trabajo|Éducation et travail
HSFA Asuntos exteriores|Affaires étrangères
HSGO Supervisión y reforma del gobierno|Contrôle et réforme du gouvernement
HSHA Administración de la Cámara|Administration de la Chambre
HSHM Seguridad nacional|Sécurité intérieure
HSIF Energía y comercio|Énergie et commerce
HSII Recursos naturales|Ressources naturelles
HLIG Inteligencia|Renseignement
HSJU Justicia|Justice
HSPW Transporte e infraestructura|Transports et infrastructures
HSRU Reglamento|Règlement
HSSM Pequeñas empresas|Petites entreprises
HSSO Ética|Éthique
HSSY Ciencia, espacio y tecnología|Sciences, espace et technologies
HSVR Asuntos de veteranos|Anciens combattants
HSWM Medios y arbitrios|Voies et moyens
JCSE Seguridad y cooperación en Europa|Sécurité et coopération en Europe
JSEC Economía|Économie
JSLC Biblioteca del Congreso|Bibliothèque du Congrès
JSPR Imprenta|Imprimerie
JSTX Tributación|Fiscalité
SCNC Control internacional de estupefacientes|Contrôle international des stupéfiants
SLET Ética|Éthique
SLIA Asuntos indígenas|Affaires indiennes
SLIN Inteligencia|Renseignement
SPAG Envejecimiento|Vieillissement
SSAF Agricultura, nutrición y silvicultura|Agriculture, nutrition et forêts
SSAP Asignaciones|Crédits
SSAS Fuerzas Armadas|Forces armées
SSBK Banca, vivienda y asuntos urbanos|Banques, logement et affaires urbaines
SSBU Presupuesto|Budget
SSCM Comercio, ciencia y transporte|Commerce, sciences et transports
SSEG Energía y recursos naturales|Énergie et ressources naturelles
SSEV Medioambiente y obras públicas|Environnement et travaux publics
SSFI Finanzas|Finances
SSFR Relaciones exteriores|Affaires étrangères
SSGA Seguridad nacional y asuntos gubernamentales|Sécurité intérieure et affaires gouvernementales
SSHR Salud, educación, trabajo y pensiones|Santé, éducation, travail et retraites
SSJU Justicia|Justice
SSRA Reglamento y administración|Règlement et administration
SSSB Pequeñas empresas y emprendimiento|Petites entreprises et entrepreneuriat
SSVA Asuntos de veteranos|Anciens combattants
HSQJ Investigación sobre el 6 de enero|Enquête sur le 6 janvier
HSZS Competencia estratégica entre EE. UU. y el PCCh|Concurrence stratégique entre les États-Unis et le PCC`
for(const row of topicNames.split('\n')){
 const id=row.slice(0,4),[es,fr]=row.slice(5).split('|'),c=DB.committees[id]
 if(!c)continue
 c.es=({H:'Cámara',S:'Senado',J:'Comisión conjunta'})[id[0]]+' · '+es
 c.fr=({H:'Chambre',S:'Sénat',J:'Commission mixte'})[id[0]]+' · '+fr
}
