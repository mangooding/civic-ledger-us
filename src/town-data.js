// Municipalities use Census place, county subdivision or county equivalent keys.
Object.assign(dict,Object.fromEntries(`towns 市镇名录|Municipalities|Municipios|Communes
townTeam 市镇官员|Municipal officials|Autoridades municipales|Élus municipaux
municipal_geo 市镇地理|Municipal geography|Geografía municipal|Géographie communale
municipal_people 市镇公职|Municipal offices|Cargos municipales|Mandats municipaux
municipal_names 市镇地名|Place names|Topónimos|Toponymes
municipal_minutes 会议记录|Meeting records|Actas|Procès-verbaux
mu_interimMayor 临时市长|Interim mayor|Alcalde interino|Maire par intérim
mu_mayor 市长|Mayor|Alcalde o alcaldesa|Maire
mu_townMayor 镇长|Town mayor|Alcalde o alcaldesa|Maire
mu_villageMayor 村长|Village mayor|Alcalde o alcaldesa|Maire
mu_supervisor 地方行政首长|Local chief executive|Jefatura local|Responsable de l’exécutif
mu_executive 市镇行政首长|Municipal executive|Ejecutivo municipal|Exécutif municipal
mu_chair 议事机构主席|Council or board chair|Presidencia|Présidence
mu_vicechair 议会副主席|Council vice president|Vicepresidencia|Vice-présidence
mu_deputy 副市镇长|Deputy mayor|Teniente de alcalde|Maire adjoint
mu_protem 临时代行市镇长|Mayor pro tem|Alcaldía pro tempore|Maire suppléant
mu_board 委员会成员|Board member|Miembro de la junta|Membre du conseil
mu_council 市议员|City council member|Concejal municipal|Conseiller municipal
mu_townCouncil 镇议员|Town council member|Concejal|Conseiller communal
mu_manager 行政主管|Municipal manager|Gerencia municipal|Direction des services
mu_assistant_manager 副行政主管|Deputy or assistant manager|Subdirección municipal|Direction adjointe
mu_deputy_clerk 副书记官|Deputy clerk|Secretaría adjunta|Greffe adjoint
mu_court_clerk 法院书记官|Court clerk|Secretaría judicial|Greffe du tribunal
mu_court_admin 法院行政主管|Court administrator|Administración judicial|Administration du tribunal
mu_engineer 市镇工程师|Municipal engineer|Ingeniería municipal|Ingénierie municipale
mu_planning 规划主管|Planning director|Dirección de urbanismo|Direction de l’urbanisme
mu_hr 人事主管|Human resources director|Dirección de personal|Direction des ressources humaines
mu_development 社区发展主管|Community development director|Dirección de desarrollo comunitario|Direction du développement communautaire
mu_parks 公园与休闲主管|Parks and recreation director|Dirección de parques y recreación|Direction des parcs et loisirs
mu_library 图书馆馆长|Library director|Dirección de biblioteca|Direction de la bibliothèque
mu_planning_member 规划委员会委员|Planning commissioner|Miembro de la comisión de urbanismo|Membre de la commission d’urbanisme
muWithoutLeader 待补首长|Missing executive|Falta el ejecutivo|Exécutif à compléter
muWithoutBoard 待补议会|Missing council|Falta el concejo|Conseil à compléter
mu_assessor 房产评估官|Property assessor|Tasador inmobiliario|Évaluateur foncier
mu_tax_collector 税收官|Tax collector|Recaudador de impuestos|Agent de recouvrement
mu_highways 公路主管|Highway superintendent|Responsable de carreteras|Responsable de la voirie
mu_boroughPresident 行政区长|Borough president|Presidencia del distrito|Présidence de l’arrondissement
mu_trustee 镇区行政首长|Township trustee|Responsable del municipio|Administrateur du canton
mu_boardTrustee 地方理事|Trustee|Miembro de la junta|Membre du conseil
mu_boardSupervisor 镇区监事|Town supervisor|Supervisor municipal|Superviseur municipal
mu_election 选举结果|Election result|Resultado electoral|Résultat électoral
mu_evidence 公开计票结果不能单独证明已就任，当前职务仍待核实。|Vote totals alone do not confirm that a person took office. Current service is unverified.|Los resultados electorales por sí solos no confirman la toma de posesión. El cargo actual está por verificar.|Les résultats électoraux ne suffisent pas à établir une prise de fonction. Le mandat actuel reste à vérifier.
mu_termWindow 推算任期|Estimated term|Mandato estimado|Mandat estimé
mu_directoryNote 州名录可能晚于换届，仅凭这份名录无法确认在任。请按 SWIS 代码到州门户复查。|State lists can lag elections. These entries alone do not confirm current service. Use the SWIS code in the state portal.|El directorio estatal puede estar desfasado. No acredita por sí solo el ejercicio actual. Consulte el código SWIS en el portal estatal.|Le répertoire de l’État peut être en retard sur les élections. Il ne suffit pas à confirmer un mandat en cours. Vérifier le code SWIS sur le portail.
mu_manual 人工核对的县名录，核对日期见下方。|Manually checked county roster. See review date below.|Directorio del condado revisado manualmente. Fecha de revisión abajo.|Répertoire du comté vérifié manuellement. Date de vérification ci-dessous.
mu_samePublisher 同一机构的另一份材料|Another record from the same authority|Otro documento del mismo organismo|Autre document de la même autorité
mu_support 两处来源相符|Two sources agree|Coinciden dos fuentes|Deux sources concordent
mu_supportNote 第二个来源也列出相同辖区、姓名和职务。选举和申报记录仍需在任名册佐证。|Both sources list the same name, place and office. Election and filing records still require a current roster.|Ambas fuentes coinciden en el nombre, la localidad y el cargo. Los resultados y declaraciones aún requieren una lista vigente.|Le nom, la commune et la fonction concordent. Les résultats et déclarations restent à confirmer par une liste à jour.
mu_supportLink 对照来源|Second source|Segunda fuente|Seconde source
mu_other 待确认在任|Service unconfirmed|En ejercicio por confirmar|Mandat à confirmer
mu_historical 早期名录，仅作历史参照|Earlier roster, historical reference only|Directorio anterior, solo para consulta histórica|Ancien répertoire, pour référence historique uniquement
mu_conflict 名录的市级职务与乡镇标注不一致，辖区待核。|The city title conflicts with the township label. Jurisdiction is unconfirmed.|El cargo municipal no coincide con la entidad indicada. Jurisdicción por confirmar.|La fonction municipale et la localité indiquée divergent. Juridiction à confirmer.
mu_otherNote 名录列有该职务，当前任职情况待核。|The directory lists this office. Current service is unconfirmed.|El directorio indica el cargo. Falta confirmar el mandato actual.|Le répertoire indique la fonction. Le mandat actuel reste à confirmer.
mu_town_officer 乡镇理事或财政官（名录未分列）|Trustee or fiscal officer (grouped roster)|Síndico o responsable fiscal (lista conjunta)|Administrateur ou responsable financier (liste commune)
mu_officialSite 市镇政府域名|Municipal .gov domain|Dominio .gov municipal|Domaine municipal .gov
mu_countySource 县级网站|County website|Sitio del condado|Site du comté
mu_voteRoll 达切斯县交通委员会表决成员|Dutchess County Transportation Council voting members|Miembros con voto del Consejo de Transporte de Dutchess|Membres votants du Conseil des transports de Dutchess
mu_jumpPolicy 查其他地区代表|Find another delegate|Ver otro delegado|Voir un autre délégué
mu_policyList 西皮德蒙特政府理事会政策委员会正式代表|Western Piedmont Council of Governments policy board delegates|Delegados de la junta de políticas del Consejo de Gobiernos de Western Piedmont|Délégués au comité directeur du Conseil des gouvernements du Western Piedmont
mu_jumpVote 查看同一交通委员会成员|Follow a voting member|Ver otro miembro con voto|Voir un autre membre votant
mu_countyRegister 县级公职名册|County office register|Directorio de cargos del condado|Annuaire des fonctions du comté
mu_townshipBridge 沿县内乡镇延伸|Explore townships in this county|Explorar municipios del condado|Explorer les municipalités du comté
mu_localBridgeNote 按县内辖区列出。点击姓名查看公职联系，点击乡镇查看名册与出处。|Select a name to see public connections, or a township for its roster and sources.|Elija una persona para ver sus vínculos públicos o un municipio para ver su directorio y fuentes.|Choisissez un nom pour afficher les liens publics ou une municipalité pour consulter son annuaire et ses sources.
mu_areaRoll 本县其他市镇|Other municipalities in this county|Otros municipios del condado|Autres communes du comté
mu_expandOffices 展开其余人员|More officials|Más cargos|Autres responsables
mu_areaHelp 按行政辖区关联。点击姓名展开公职关系，待核记录单独标注。|Shared jurisdiction only. Select a name to explore public roles. Unconfirmed entries are marked.|Solo indica jurisdicción común. Elija un nombre para explorar sus cargos. Se señalan los registros sin confirmar.|Seul le territoire est commun. Ouvrez un nom pour voir les fonctions publiques. Les fiches à vérifier sont signalées.
mu_countyPaths 延伸至县级官员|Continue through county officials|Seguir por funcionarios del condado|Continuer par les responsables du comté
mu_countyPathsHint 选一名县级官员，可沿当前路径继续查看同县其他市镇。仅表示共同辖区。|Choose an official to continue this path to other towns in the county. This link only indicates shared jurisdiction.|Elija a un funcionario para seguir la ruta a otros municipios del condado. Solo indica jurisdicción común.|Sélectionnez un responsable pour poursuivre vers les autres communes du comté. Ce lien indique seulement un territoire commun.
mu_tallyPending 第三方计票摘要，州原始文件待复核|Third-party tally, state file pending review|Recuento externo, archivo estatal por verificar|Décompte tiers, fichier de l’État à vérifier
mu_archiveLead 县名册旧链接（本次未核实）|County directory link (not verified this run)|Directorio del condado (sin verificar esta vez)|Annuaire du comté (non vérifié cette fois)
mu_countyTally 县级计票文件（ZIP，待核原件）|County tally (ZIP, original pending review)|Recuento del condado (ZIP, original por verificar)|Résultats du comté (ZIP, original à vérifier)
mu_samePlace 延伸至同一市镇的其他职务|Explore other offices in this municipality|Otros cargos de este municipio|Autres fonctions dans cette commune
mu_samePlaceHint 按同一辖区连接。标注待核的人员尚未确认在任，不能据此认定共事或私人关系。|These links show a shared jurisdiction. A pending entry does not confirm service. The links do not establish collaboration or a personal tie.|El vínculo indica la misma jurisdicción. Las entradas pendientes no acreditan el ejercicio del cargo ni prueban colaboración o relación personal.|Ces liens indiquent un territoire commun. Les fiches à vérifier ne prouvent ni mandat en cours, ni collaboration, ni relation personnelle.
mu_reportContact 密苏里州审计署名录。请用以下编号查询。日期为财政报告提交日，名录职务是否仍在任待核。|Missouri State Auditor directory. Search by the number below. The date is the report filing date. Current service is unconfirmed.|Directorio de la Auditoría de Misuri. Busque por el número indicado. La fecha es la de presentación del informe. El cargo actual está por confirmar.|Répertoire du vérificateur du Missouri. Recherchez le numéro ci-dessous. La date est celle du dépôt. Le mandat actuel reste à vérifier.
mu_inRace 同场选举的其他胜选者，履职待核|Other winners in this race, service unconfirmed|Otros ganadores de esta elección, ejercicio sin confirmar|Autres élus de ce scrutin, prise de fonction à vérifier
mu_indianaJSON 州选举署计票原件（JSON）· 选举编号|State tally (JSON) · Race ID|Recuento estatal (JSON) · Identificador|Décompte officiel (JSON) · Identifiant du scrutin
mu_prior2022 2022 年选举档案|2022 election archive|Archivo electoral de 2022|Archives électorales de 2022
mu_priorNote 以下胜选记录仅供查档，不证明现任，也不用于建立现任关系。点击姓名查阅州计票原件，末尾为选举编号。|These results do not establish current service or create links in the current network. Open a name for the state file. The final number is the race ID.|Estos resultados no acreditan el ejercicio actual ni generan vínculos en la red actual. Abra un nombre para ver el archivo estatal. El último número identifica la elección.|Ces résultats ne prouvent pas un mandat en cours et ne créent aucun lien dans le réseau actuel. Ouvrez un nom pour consulter le fichier officiel. Le dernier numéro identifie le scrutin.
mu_voteCount 票|votes|votos|voix
mu_indexedRoll 依据已索引文献，原件待复查|Indexed document, original pending review|Documento indexado, original por revisar|Document indexé, original à vérifier
mu_writeIn 县政府补写票计票原件（PDF）|County write-in tally (PDF)|Recuento oficial de votos por escrito (PDF)|Décompte des votes par inscription (PDF)
mu_stateTally 州选委会分选区计票表（ZIP）|State precinct totals (ZIP)|Resultados estatales por precinto (ZIP)|Résultats par bureau de vote (ZIP)
mu_neBudget 内布拉斯加州预算档案（签署人任职待核）|Nebraska budget filing (signatories’ tenure unverified)|Presupuesto de Nebraska (mandatos por verificar)|Budget du Nebraska (mandats à vérifier)
mu_ksBudget 堪萨斯州预算档案（查签署人）|Kansas budget filing (signatories)|Presupuesto de Kansas (firmantes)|Budget du Kansas (signataires)
mu_verifiedFile 县级乡镇名录|County township roster|Directorio de municipios del condado|Répertoire des municipalités du comté
mu_publicOffice 已定位县级选务机关|County election office listing|Directorio electoral del condado|Répertoire électoral du comté
mu_wyBoard 怀俄明州市政协会董事会|Wyoming Association of Municipalities Board of Directors|Junta de la Asociación de Municipios de Wyoming|Conseil de l’Association des municipalités du Wyoming
mu_leagueRoll 西弗吉尼亚州市政联盟董事会|West Virginia Municipal League Board of Directors|Junta de la Liga Municipal de Virginia Occidental|Conseil de la Ligue municipale de Virginie-Occidentale
mu_leagueJump 查看联盟其他成员|Follow another board member|Ver otro miembro de la junta|Voir un autre membre du conseil
mu_backupSite 备用县政府网站|Alternate county website|Sitio alternativo del condado|Autre site officiel du comté
mu_routeDesk 县选务岗位|County election office|Oficina electoral del condado|Bureau électoral du comté
mu_otherTown 查同县其他乡镇|Find another township in this county|Ver otro municipio del condado|Voir une autre commune du comté
mu_deskTowns 本县乡镇名录|Townships in this county|Municipios del condado|Communes du comté
mu_deskHint 只表示选务辖区相同。点击乡镇查看全部人员和出处。|Shared election jurisdiction only. Open a locality for its roster and sources.|Solo indica la misma jurisdicción electoral. Abre un municipio para ver sus cargos y fuentes.|Seul le territoire électoral est commun. Ouvrez une commune pour consulter les élus et les sources.
mu_jumpDesk 查县选务岗位|Find county election office|Ver oficina electoral|Voir le bureau électoral
mu_deskNote 联邦指南列出办事岗位，人员来自县级名录。这条线只表示同一辖区。|The federal guide identifies the office. The county roster supplies the name. This link shows a shared jurisdiction only.|La guía federal identifica el cargo y el directorio del condado indica el nombre. Solo comparten jurisdicción.|Le guide fédéral indique le poste et le répertoire du comté fournit le nom. Seul le territoire est commun.
mu_reviewWhy 待核记录从哪里来|Why records await confirmation|Por qué hay fichas sin confirmar|Pourquoi ces fiches restent à confirmer
mu_reviewWhyText 新发现的选举结果、备案或联系表可能让空白市镇转为待核。只有一部分人员有在任依据时，该市镇列为部分核实。以下按全国待核人员记录统计。|Election results, filings or contact lists can move a place from empty to unconfirmed. If only some officials have evidence of current service, the place is partially verified. Counts below are unconfirmed records nationwide.|Los resultados, registros o directorios pueden hacer que una localidad sin datos pase a tener fichas por confirmar. Si solo se confirma parte del personal, la verificación es parcial. Se cuentan las fichas pendientes de todo el país.|Les résultats, déclarations ou annuaires peuvent faire passer une commune sans données dans la catégorie à confirmer. Si seuls certains mandats sont attestés, la vérification est partielle. Les chiffres portent sur les fiches à confirmer dans tout le pays.
mu_jumpPost 查看另一任职地|Follow another posting|Ver otro destino|Voir une autre affectation
mu_joint 县监督委员会成员|County board of supervisors|Junta de supervisores del condado|Conseil des superviseurs du comté
mu_contest 县选举计票表（核对参选职务）|County tally (office contested)|Escrutinio del condado (cargo disputado)|Résultats du comté (poste convoité)
mu_joinLink 查看同县委员会成员|Follow a county board colleague|Ver otro miembro del consejo del condado|Voir un autre membre du conseil du comté
mu_moreClerk 其他任职乡镇|Other township posts|Otros cargos municipales|Autres postes communaux
mu_sharedOffices 同一评估员服务的其他镇|Other towns served by this assessor|Otros municipios del mismo asesor fiscal|Autres communes desservies par cet évaluateur
mu_contract 县级服务清单|County service directory|Directorio de servicios del condado|Répertoire du comté
mu_priorRoster 往期或索引名录，现任待核|Prior or indexed roster · current service unconfirmed|Directorio anterior o indexado · cargo sin confirmar|Annuaire antérieur ou indexé · mandat à vérifier
mu_elections 县级选举机构查询|Find a county election office|Oficinas electorales del condado|Bureaux électoraux des comtés
mu_fedGuide 县选举办公室 · 联邦指南|County election office · FVAP|Oficina electoral del condado · FVAP|Bureau électoral du comté · FVAP
mu_fedFull 联邦指南完整版|Full federal guide|Guía federal completa|Guide fédéral complet
mu_areaList 县公职人员名录|County officials|Autoridades del condado|Responsables du comté
mu_localDesk 县政府与公职名录|County offices and directories|Oficinas y directorios del condado|Services et annuaires du comté
mu_countyEntry 州名录中的县级办事处|County office in state directory|Oficina del condado en el directorio estatal|Bureau du comté dans l’annuaire de l’État
mu_countyDesk 州选举部门列出的县级入口|County link from state election office|Enlace del condado según el estado|Lien du comté fourni par l’État
mu_officials 名录与选举栏目|Offices and elections|Cargos y elecciones|Mandats et élections
mu_sourceDesk 核查任职资料|Check office records|Consultar cargos|Vérifier les mandats
mu_searchGuide 可从当地政府的议会名册、书记官年鉴或近期会议记录核对任职。域名登记只提供查找入口。|Look for council rosters, clerk directories or recent minutes. Domain registration alone cannot confirm service.|Consulte los concejos, anuarios o actas recientes. El dominio por sí solo no confirma el cargo.|Consultez les annuaires, le conseil ou les procès-verbaux récents. Un domaine seul ne confirme pas le mandat.
mu_pending 待核|Unconfirmed|Por confirmar|À confirmer
mu_partial 部分核实|Partly confirmed|Confirmación parcial|Confirmation partielle
mu_listed 任职名录|Office rosters|Listas de cargos|Répertoires des fonctions
mu_pendingOnly 仅有待核资料|Unconfirmed records only|Solo sin confirmar|À confirmer uniquement
mu_filing 申报记录待核|Filing · unconfirmed|Declaración por confirmar|Déclaration à confirmer
mu_filingNote 姓名和职务来自镇区向伊利诺伊州提交的报表，可能晚于人事变动，尚未独立确认在任。|Township filings with Illinois may lag staffing changes. Current service is unconfirmed.|Los informes de los municipios a Illinois pueden estar desfasados. No se ha confirmado el ejercicio actual.|Les déclarations des communes à l’Illinois peuvent être en décalage. Le mandat actuel reste à confirmer.
mu_directory 州名录待核|State listing · unconfirmed|Directorio estatal · por confirmar|Répertoire de l’État · à confirmer
mu_consolidated 本村与同名镇合并治理，查看镇政府名录|Shared administration with the town. View town officials|Administración conjunta. Ver autoridades del municipio|Administration commune. Voir les responsables de la ville
mu_consolidation 合并依据|Consolidation record|Acta de consolidación|Document de fusion
mu_auditor 市政审计官|City auditor|Auditor municipal|Auditeur municipal
mu_recorder 市镇记录官|Municipal recorder|Responsable del registro municipal|Responsable du registre municipal
mu_clerk_recorder 书记官兼记录官|Clerk and recorder|Secretaría y registro municipal|Greffe et registre municipal
mu_clerk 市镇书记官|Municipal clerk|Secretaría municipal|Greffe municipal
mu_treasurer 司库|Treasurer|Tesorería|Trésorier
mu_clerk_treasurer 书记官兼司库|Clerk and treasurer|Secretaría y tesorería|Greffe et trésorerie
mu_fiscal 财务官|Fiscal officer|Responsable fiscal|Responsable des finances
mu_attorney 市镇法律顾问|Municipal attorney|Asesoría jurídica municipal|Conseil juridique municipal
mu_judge 市镇法院法官|Municipal judge|Juez municipal|Juge municipal
mu_flood_admin 防洪事务主管|Floodplain administrator|Responsable de zonas inundables|Responsable des zones inondables
mu_emergency_coord 应急协调员|Emergency coordinator|Coordinador de emergencias|Coordinateur des urgences
mu_placeIndex 同县地方公职索引|Local officers in this county|Cargos municipales del condado|Responsables locaux du comté
mu_letterNote 州审计署 2026 年 4 月 15 日的公函列出该职务。当前任职待查。|Listed in the state auditor’s letter dated April 15, 2026. Current service is unconfirmed.|Consta en la carta de la auditoría estatal del 15 de abril de 2026. Cargo actual sin confirmar.|Poste cité dans le courrier de l’auditeur du 15 avril 2026. Mandat actuel à vérifier.
mu_budgetNote 州审计署 2026–27 年预算档案中的职务栏或会议点名记录列出该姓名。此后可能已换届。|Named in the 2026–27 budget officer fields or meeting rolls. Service may have changed since filing.|Figura en el presupuesto 2026–27 o en las actas anexas. El titular puede haber cambiado.|Nom figurant au budget 2026–27 ou dans les procès-verbaux annexés. Le titulaire peut avoir changé.
mu_moArchive 县政府 2025 年 4 月乡镇名册，待查当前任职。|County township roll from April 2025. Current service unconfirmed.|Lista del condado de abril de 2025. Cargo actual sin confirmar.|Liste du comté d’avril 2025. Mandat actuel non confirmé.
mu_townshipIndex 同县乡镇公职索引|Township officers in this county|Autoridades locales del condado|Responsables des communes du comté
mu_indexInfo 点击地方名查看全部已收录职务，点击姓名进入关系链。标有待核的人员尚无在任确认。|Open a locality for its listed offices or select a name to follow the network. Pending entries lack confirmation of current service.|Abre un municipio para consultar cargos o selecciona un nombre para ver su red. Los registros pendientes requieren verificación.|Ouvrez une commune pour consulter les fonctions ou un nom pour explorer le réseau. Les mandats en attente restent à confirmer.
mu_moDirectory 密苏里州应急与防洪主管名录|Missouri emergency and floodplain directory|Directorio de emergencias e inundaciones de Misuri|Annuaire des urgences et inondations du Missouri
mu_registry 州政府职务名录|State directory|Directorio estatal|Annuaire de l’État
mu_registryPeers 同一主管在州名录中的其他辖区|Other communities listed for this administrator|Otras localidades que figuran para este responsable|Autres communes indiquées pour ce responsable
mu_registryNote 州名录列出的专业岗位。未确认当前任职，也不代表当选市长或议员。|The state directory lists this service role. Current tenure and elected office are unconfirmed.|El directorio estatal indica esta función técnica. No acredita el mandato actual ni un cargo electivo.|L’annuaire de l’État mentionne cette fonction technique. Il ne confirme ni le mandat actuel ni une charge élective.
mu_fire_chief 消防局长|Fire chief|Jefatura de bomberos|Chef des pompiers
mu_police_chief 警察局长|Police chief|Jefatura de policía|Chef de la police
mu_finance 财政主管|Finance director|Dirección financiera|Direction financière
mu_works 公共工程主管|Public works director|Dirección de obras públicas|Direction des travaux publics
muServices 市镇公共部门|Municipal services|Servicios municipales|Services municipaux
mu_officePresident 村镇行政首长|Village or town president|Presidencia municipal|Présidence municipale
mu_atlarge 全区议员|At-large council member|Concejal general|Conseiller élu au suffrage général
muOffices 首长及行政主管|Executive offices|Cargos ejecutivos|Exécutif
muAssembly 议会及委员会|Council & board|Concejo y junta|Conseil et commission
muSearch 搜全美市镇名或地理代码|Find a place or GEOID|Buscar municipio o GEOID|Chercher un lieu ou GEOID
muUnits 市镇及地方辖区|Municipal units|Unidades municipales|Unités municipales
muRoster 有人员名录|With officials|Con representantes|Avec élus
muBoth 首长与议会均有记录|Leader and council|Alcaldía y concejo|Exécutif et conseil
muGap 待补名录|Roster pending|Sin nombres|Liste en attente
muAbsent 暂无可核实的任职名录。可从所属县继续查找。|No verified roster yet. Explore the county above.|Sin lista verificada. Consulta el condado.|Aucune liste vérifiée. Consulter le comté.
muNote 同一名录和辖区重叠仅说明公开职务关系。未收录的席位可能仍有人任职。|Links show shared rosters or geography. Missing seats may still be occupied.|Los vínculos indican cargos o territorio común. Puede haber cargos sin registrar.|Liens fondés sur les listes et la géographie. Des mandats peuvent manquer.
muMinutesNote 只列原文出现的姓名和身份，不能据此确认现任、出席或投票。|Names and titles as recorded. This does not verify current office, attendance or votes.|Los nombres y cargos no acreditan mandato vigente, asistencia ni voto.|Noms et titres cités sans confirmation du mandat actuel, de la présence ni du vote.
muMapNote 标点为人口普查局参考位置，跨县市镇的标点可能在县界外。|Census reference points can fall outside this county for multi-county places.|Los puntos censales pueden quedar fuera del condado si hay varios.|Le point de référence peut se situer hors du comté pour une commune partagée.
muPart 隶属地区|Subordinate area|Área dependiente|Zone rattachée
mu_city 市|City|Ciudad|Ville
mu_town 镇|Town|Localidad|Ville
mu_township 镇区|Township|Municipio|Canton
mu_borough 自治市镇|Borough|Distrito|Bourg
mu_village 村|Village|Villa|Village
mu_plantation 殖民镇区|Plantation|Plantación|Plantation
mu_county 县|County|Condado|Comté
mu_municipality 自治区|Municipality|Municipio|Municipalité`.split('\n').map(s=>[s.split(' ')[0],s.slice(s.indexOf(' ')+1).split('|')])))
dict.search=['搜人名、州县、市镇、职务或代码','Names, states, counties, towns, offices or codes','Nombres, lugares, cargos o códigos','Noms, lieux, fonctions ou codes']
dict.countyTeam=['县级官员','County officials','Autoridades del condado','Élus du comté']
iconPaths.townTeam=iconPaths.local
const muDB=DB.municipal||{},townById=new Map(),townByPerson=new Map(),townsByCounty=new Map(),townUnits=[],townPeople=[]
const muText=g=>li()===0?g.zh||g.stem:li()===2?g.es||g.stem:li()===3?g.fr||g.stem:g.name
const muTitle=g=>dual()&&g.zh?pair(g.zh,g.name):h(muText(g))
const muLink=(g,txt,cls='')=>link('towns',{id:g.id},txt||muTitle(g),cls)
const muLeader=r=>['mayor','executive','supervisor'].includes(r.role)
const muNamedBoard=r=>r.role==='town_officer'&&r.currentOffice&&!r.evidence&&['Township Supervisor','Township Board Chair'].includes(r.title)
const muService=p=>!muNamedBoard(p)&&['recorder','clerk_recorder','clerk','treasurer','clerk_treasurer','fiscal','attorney','judge','fire_chief','police_chief','finance','works','assistant_manager','deputy_clerk','court_clerk','court_admin','engineer','planning','hr','development','parks','library','planning_member','assessor','tax_collector','highways','auditor','town_officer','flood_admin','emergency_coord'].includes(p.role)
const muBoardRole=r=>muNamedBoard(r)||['chair','vicechair','council','board'].includes(r.role)||r.role==='deputy'&&/pro tem|council/i.test(r.title)
const muDistrict=(p,i=li())=>p.town&&p.district?['第'+p.district+'区',(['p1714000','p1150000'].includes(p.town)?'Ward ':'District ')+p.district,'Distrito '+p.district,'District '+p.district][i]:''
const muPosition=p=>[t(office(p)),muDistrict(p)].filter(Boolean).join(' · ')
function muOfficeKey(g,r){
 if(muNamedBoard(r))return r.title==='Township Board Chair'?'mu_chair':'mu_boardSupervisor'
 const town=g.kind==='town'||g.kind==='township'
 if(r.role==='executive'&&r.title==='Borough President')return 'mu_boroughPresident'
 if(r.role==='executive'&&r.title==='Township Trustee')return 'mu_trustee'
 if(r.role==='board'&&/Trustee/i.test(r.title))return 'mu_boardTrustee'
 if(r.role==='board'&&/Town Supervisor/i.test(r.title))return 'mu_boardSupervisor'
 if(r.role==='mayor'&&r.title==='Interim Mayor')return 'mu_interimMayor'
 if(r.role==='mayor')return town?'mu_townMayor':g.kind==='village'?'mu_villageMayor':'mu_mayor'
 if(r.role==='executive'&&r.title==='President')return 'mu_officePresident'
 if(r.role==='council'&&r.title==='At-Large Councilmember')return 'mu_atlarge'
 if(r.role==='council'&&town)return 'mu_townCouncil'
 if(r.role==='deputy'&&/pro tem/i.test(r.title))return 'mu_protem'
 return 'mu_'+r.role
}
for(const [id,g] of Object.entries(muDB.rows||{})){
 g.id=id
 g.members=[];g.leaders=[];g.council=[]
 g.key=normalize([id,g.name,g.stem,g.zh,g.fr,g.es,...(g.aliases||[]),g.state,...(states[g.state]||[]),aliases[g.state],...g.counties].join('|'))
 townById.set(id,g);townUnits.push(g)
 for(const f of g.counties){
  if(!townsByCounty.has(f))townsByCounty.set(f,[])
  townsByCounty.get(f).push(g)
 }
 for(const r of g.people||[]){
  let p=who[r.id]
  if(!p){
   p=r
   p.zh=r.zh||r.name;p.town=id;p.group='townTeam';p.party='';p.office=muOfficeKey(g,r);p.state=g.state
   p.key=normalize([r.name,p.zh,p.id,p.title,muDistrict(p,0),muDistrict(p,1),muDistrict(p,2),...dict[p.office],...g.counties.flatMap(f=>{const c=countyById.get(f);return [c.name,c.zh,c.es,c.fr]})].join('|'))+'|'+g.key
   who[p.id]=p;townPeople.push(p);allProfiles.push(p)
  }
  g.members.push(p);townByPerson.set(p.id,g)
  if(muLeader(r))g.leaders.push(p)
  if(muBoardRole(r))g.council.push(p)
 }
}
const muMetroOfficials=[townById.get('p3651000'),...townUnits.filter(g=>g.parent==='p3651000'&&g.kind==='borough')].flatMap(g=>g?.leaders||[])
const muLeagueMembers=townPeople.filter(p=>['WV','WY'].includes(p.state)&&p.leagueBoard&&!p.evidence)
const muLeagueLabel=p=>p.state==='WY'?'mu_wyBoard':'mu_leagueRoll'
const muBoardPeers=p=>muLeagueMembers.filter(q=>p.state===q.state&&p.leagueBoard===q.leagueBoard)
const muDelegates=townPeople.filter(p=>p.policySource&&!p.evidence&&p.state==='NC')
const muVoters=townPeople.filter(p=>p.votingBody==='DCTC'&&p.votingSource&&!p.evidence&&townByPerson.get(p.id)?.counties.includes('36027'))
const muJointMembers=new Map()
for(const p of townPeople){
 if(!p.jointBoard||!p.jointSource||p.evidence||p.role!=='supervisor'||!townByPerson.get(p.id)?.counties.includes(p.jointBoard))continue
 const key=p.jointBoard+'|'+p.jointSource
 if(!muJointMembers.has(key))muJointMembers.set(key,[])
 muJointMembers.get(key).push(p)
}
function muColleagues(p){
 return p.jointBoard?(muJointMembers.get(p.jointBoard+'|'+p.jointSource)||[]).filter(q=>q.id!==p.id):[]
}
function muOtherPosts(p,path=[p.id]){
 const g=townByPerson.get(p.id)
 if(!g||g.members.length<2||path.length>=180)return ''
 const others=g.members.filter(q=>q.id!==p.id).sort((a,b)=>Number(!!a.evidence)-Number(!!b.evidence)||a.name.localeCompare(b.name))
 if(!others.length)return ''
 return '<details class="muSources muCountyRoll muOtherPosts"><summary>'+bi('mu_samePlace')+' · '+others.length+
  '</summary><p>'+bi('mu_samePlaceHint')+'</p><div>'+others.map(q=>'<div class="muPlaceRow">'+
    link('network',muBranch(path,q),h(q.name),'ext muOtherLink')+' <small>'+h(muPosition(q))+
    (q.evidence?' · '+bi('mu_pending'):'')+'</small> '+external(q.contest||q.url,h(q.checked))+'</div>').join('')+'</div></details>'
}
function muSharedOffices(p,path=[p.id]){
 if(p.stateResult&&p.race&&p.contest){
  const peers=(townByPerson.get(p.id)?.members||[]).filter(q=>q.id!==p.id&&q.stateResult&&q.race===p.race&&q.contest===p.contest)
  if(peers.length)return '<details class="muSources muRace"><summary>'+bi('mu_inRace')+' · '+peers.length+'</summary><div>'+
   muSupportLink(p)+peers.map(q=>link('network',muBranch(path,q),h(q.name),'ext muRacePeer')).join('')+'</div></details>'
 }
 if(muLeagueMembers.includes(p))return '<details class="muSources muLeagueRoster"><summary>'+bi(muLeagueLabel(p))+' · '+muBoardPeers(p).length+'</summary><div>'+
  external(p.leagueBoard,t(muLeagueLabel(p)))+muBoardPeers(p).filter(q=>q!==p).map(q=>link('network',{person:q.id,layout:'chain'},h(q.name)+' · '+muTitle(townById.get(q.town)),'ext')).join('')+'</div></details>'
 if(muDelegates.includes(p))return '<details class="muSources muPolicyList"><summary>'+t('mu_policyList')+' · '+muDelegates.length+'</summary><div>'+
  external(p.policySource,t('mu_policyList'))+muDelegates.filter(q=>q!==p).map(q=>link('network',{person:q.id,layout:'chain'},h(q.name)+' · '+muTitle(townById.get(q.town)),'ext')).join('')+'</div></details>'
 if(muVoters.includes(p))return '<details class="muSources"><summary>'+t('mu_voteRoll')+' · '+muVoters.length+'</summary><div>'+
  external(p.votingSource,t('mu_voteRoll'))+muVoters.filter(q=>q!==p&&p.votingSource===q.votingSource).map(q=>link('network',{person:q.id,layout:'chain'},h(q.name)+' · '+muTitle(townById.get(q.town)),'ext')).join('')+'</div></details>'
 const peers=muColleagues(p)
 if(peers.length)return '<details class="muSources"><summary>'+t('mu_joint')+' · '+peers.length+'</summary><div>'+
  external(p.jointSource,t('mu_joint'))+peers.map(q=>link('network',{person:q.id,layout:'chain'},h(q.name)+' · '+muTitle(townById.get(q.town)),'ext')).join('')+'</div></details>'

 if(p.registryOffices?.length){
  const listed=muRegistryPeers(p)
  if(listed.length)return '<details class="muSources"><summary>'+t('mu_registryPeers')+' · '+listed.length+'</summary><div>'+
   external(p.url,t('mu_registry'))+listed.map(q=>link('network',muBranch(path,q),muTitle(townById.get(q.town)),'ext muRegistryLink')).join('')+'</div></details>'
 }
 if(!p.sharedOffices?.length||!p.contractSource)return ''
 const others=p.sharedOffices.map(id=>who[id]).filter(q=>q?.town&&q.contractSource===p.contractSource)
 if(!others.length)return ''
 return '<details class="muSources"><summary>'+t(p.postingGroup?'mu_moreClerk':'mu_sharedOffices')+' · '+others.length+'</summary><div>'+
  external(p.contractSource,t('mu_contract'))+others.map(q=>link('network',muBranch(path,q),muTitle(townById.get(q.town)),'ext muPostingLink')).join('')+'</div></details>'
}
function muRegistryPeers(p){
 return (p.registryOffices||[]).map(id=>who[id]).filter(q=>q?.town&&q.town!==p.town&&
  p.feed==='resilience'&&q.feed===p.feed&&p.url===q.url&&p.role===q.role&&p.name===q.name&&q.registryOffices?.includes(p.id))
}
const muCovered=townUnits.filter(g=>g.members.length).length
for(const list of townsByCounty.values())list.sort((a,b)=>a.name.localeCompare(b.name,'en'))
const muCountyPeople=c=>c.members.length?c.members:c.reps.filter(p=>['gov','mayor','sen'].includes(p.office))
function muSupportLink(p){
 if(p?.filingContact)return '<p class="hint">'+bi('mu_reportContact')+'</p>'+external(p.url,h(p.unitCode+' · '+p.asOf))
 if(p?.indexedRoll)return external(p.url,t('mu_indexedRoll'))+(p.support?external(p.support.url,[t(p.support.evidence==='election'?'mu_election':'mu_supportLink'),p.support.asOf].filter(Boolean).join(' · ')):'')
 if(p?.feed==='jewell'&&p.contest)return external(p.contest,t('mu_writeIn'))
 if(p?.stateResult&&p.contest)return external(p.contest,t('mu_indianaJSON')+' '+h(String(p.race)))
 if(p?.contest)return external(p.contest,t(p.thirdPartyTally?'mu_countyTally':p.resultOnly?'mu_stateTally':'mu_contest'))
 const s=p?.support
 if(!s)return ''
 return external(s.url,h([t('mu_supportLink'),s.name,s.title,s.swis||s.unitCode,s.checked].filter(Boolean).join(' · ')))
}
// A third-party transcription supplies a lead to its own county file.
// It never verifies the original or another township's result.
const muCountyTally=new Map()
for(const g of townUnits){
 if(g.kind!=='township'||g.counties.length!==1)continue
 for(const p of g.members)if(p.thirdPartyTally&&p.contest&&p.asOf){
  const f=g.counties[0]
  if(!muCountyTally.has(f))muCountyTally.set(f,new Map())
  muCountyTally.get(f).set(p.contest,p.asOf)
 }
}
const muDesks=new Map()
for(const [f,role] of Object.entries(muDB.portals?.guideRoles||{})){
 const county=countyById.get(f),url=muDB.portals.electionGuides?.[f]?.[0]
 const matches=(county?.members||[]).filter(p=>!p.evidence&&p.roles.some(r=>r.role===role&&!r.evidence&&r.url))
 if(url&&matches.length===1)muDesks.set(f,{person:matches[0],url,role})
}
// Keep the selected branch intact. A link back to an ancestor selects it
// without adding a second copy or forming a cycle.
function muBranch(path,q){
 const at=path.indexOf(q.id)
 return chainRoute(at<0?[...path,q.id]:path.slice(0,at+1),true)
}
function muCountyPaths(p,path=[p.id]){
 const g=townByPerson.get(p.id)
 if(!g||path.length>=180)return ''
 return g.counties.map(f=>{
  const county=countyById.get(f)
  if(!county?.members.length)return ''
  const desk=muDesks.get(f)?.person
  const rank=q=>q===desk?0:q.evidence?2:1
  const officials=county.members.slice().sort((a,b)=>rank(a)-rank(b))
  const lines=officials.map(q=>'<div class="muPlaceRow">'+link('network',muBranch(path,q),h(q.name),'ext muCountyChain')+
     ' <small>'+h(netOffice(q))+(q.evidence?' · '+bi('mu_pending'):'')+'</small></div>')
  return '<details class="muSources muCountyRoll muCountyPaths"><summary>'+bi('mu_countyPaths')+' · '+coTitle(county)+' · '+officials.length+'</summary><p>'+bi('mu_countyPathsHint')+'</p><div>'+lines.join('')+'</div></details>'
 }).join('')
}
function muDeskTowns(p,path=[p.id]){
 const f=p.county&&coPart(p)?.id
 if(!f||path.length>=180)return ''
 const designated=muDesks.get(f)?.person.id===p.id
 const places=townsByCounty.get(f)||[]
 function section(group,label,help){
  if(!group.length)return ''
  const entries=group.map(g=>{
   const roster=muLink(g,muTitle(g)+' · '+g.members.length,'ext')
   const score=q=>(q.evidence?8:0)+(g.leaders.includes(q)?0:g.council.includes(q)?1:2)
   const list=g.members.filter(q=>!q.groupedOffice).sort((a,b)=>score(a)-score(b))
   const item=q=>link('network',muBranch(path,q),h(q.name),'ext muTownChain')
      +' <small>'+h(muPosition(q))+(q.evidence?' · '+bi('mu_pending'):'')+'</small>'
   const extra=list.length>1?'<details class="muAllPosts"><summary>'+bi('mu_expandOffices')+' · '+(list.length-1)+'</summary>'+list.slice(1).map(q=>'<div>'+item(q)+'</div>').join('')+'</details>':''
   return '<div class="muPlaceRow">'+roster+(list.length?'<div>'+item(list[0])+'</div>':'')+extra+'</div>'
  })
  return '<details class="muSources muCountyRoll"><summary>'+bi(label)+' · '+group.length+'</summary><p>'+bi(help)+'</p><div>'+entries.join('')+'</div></details>'
 }
 return section(places.filter(g=>g.kind==='township'),designated?'mu_deskTowns':'mu_townshipBridge',designated?'mu_deskHint':'mu_areaHelp')
       +section(places.filter(g=>g.kind!=='township'),'mu_areaRoll','mu_areaHelp')
}
function muAreaFact(g,q,f){
 const desk=muDesks.get(f)
 return g.kind==='township'&&desk?.person.id===q.id
  ?{kind:'muDesk',town:g.id,county:f,source:desk.url}
  :{kind:'muArea',town:g.id,county:f}
}
function townLinks(id){
 const p=who[id],g=townByPerson.get(id),links=new Map()
 function add(peer,f){
  if(peer.id===id)return
  if(!links.has(peer.id))links.set(peer.id,{id:peer.id,facts:[]})
  links.get(peer.id).facts.push(f)
 }
 if(g){
  for(const q of g.members){
   const kind=p.evidence||q.evidence||p.groupedOffice||q.groupedOffice?'muOffice':
    g.council.includes(p)&&g.council.includes(q)?'muBoard':
    (g.leaders.includes(p)&&g.council.includes(q)||g.council.includes(p)&&g.leaders.includes(q))?'muLead':
    p.role==='planning_member'&&q.role==='planning_member'?'muPlanning':
    (muService(p)||muService(q))?'muDepartment':'muOffice'
   add(q,{kind,town:g.id})
   if(!p.evidence&&!q.evidence&&p.since&&p.end&&q.since&&q.end){
    const start=p.since>q.since?p.since:q.since,end=p.end<q.end?p.end:q.end
    if(start<=end)add(q,{kind:'muTerm',town:g.id,start,end})
   }
   if(p.evidence==='election'&&q.evidence==='election'&&p.asOf===q.asOf)
    add(q,{kind:'muElection',town:g.id,date:p.asOf})
  }
  for(const q of muColleagues(p))add(q,{kind:'muJoint',county:p.jointBoard,source:p.jointSource})
  if(muLeagueMembers.includes(p))for(const q of muBoardPeers(p))if(q!==p)
   add(q,{kind:'muLeague',source:p.leagueBoard})
  if(muDelegates.includes(p))for(const q of muDelegates)if(q.town!==p.town&&q.policySource.split('#')[0]===p.policySource.split('#')[0])
   add(q,{kind:'muPolicy'})
  if(muVoters.includes(p))for(const q of muVoters)if(p.votingSource===q.votingSource)
   add(q,{kind:'muTransport',county:'36027',source:p.votingSource})
  if(p.registryOffices)for(const q of muRegistryPeers(p))add(q,{kind:'muRegistry',source:p.url})
  if(!p.evidence&&p.contractSource)for(const office of p.sharedOffices||[]){
   const q=who[office]
   if(q?.town&&q.town!==p.town&&q.contractSource===p.contractSource&&q.name===p.name&&!q.evidence&&q.sharedOffices?.includes(p.id))
    add(q,{kind:p.postingGroup?'muClerk':'muPosting',county:g.counties[0],source:p.contractSource})
  }
  if(muMetroOfficials.includes(p))for(const q of muMetroOfficials)
   add(q,{kind:'muMetro',town:'p3651000'})
  for(const f of g.counties)for(const q of muCountyPeople(countyById.get(f)))add(q,muAreaFact(g,q,f))
 }
 for(const c of p?.county?[coPart(p)]:countyForOfficial.get(id)||[]){
  if(!muCountyPeople(c).includes(p))continue
  for(const place of townsByCounty.get(c.id)||[])for(const q of place.members)add(q,muAreaFact(place,p,c.id))
 }
 return [...links.values()]
}
