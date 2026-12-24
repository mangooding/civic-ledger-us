'use strict';
const $ = s => document.querySelector(s);
const pages = {
  home: ['管理概览','M3 3h7v8H3z M14 3h7v5h-7z M3 15h7v6H3z M14 12h7v9h-7z'],
  runs: ['采集记录','M4 10a8 8 0 0 1 14-4l2 3m0-6v6h-6 M20 14a8 8 0 0 1-14 4l-2-3m0 6v-6h6'],
  review: ['审核队列','M6 4H4v17h16V4h-2M8 2h8v5H8zM8 13l3 3 5-6'],
  people: ['人物档案','M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M4 21a8 7 0 1 1 16 0'],
  counties: ['县级档案','M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2z M9 3v16M15 5v16'],
  towns: ['市镇档案','M2 21h20M4 21V10l5-4 5 4v11M14 12h6v9M8 21v-5h2v5M9 6V2h6v3H9'],
  news: ['人事动态','M4 4h13v16H4z M17 8h4v10a2 2 0 0 1-2 2h-2M7 8h7M7 12h7M7 16h4'],
  feedback: ['用户反馈','M3 4h18v13H9l-5 4v-4H3zM7 9h10M7 13h6'],
  log: ['版本与日志','M4 6v5h5M4 10a8.5 8.5 0 1 1 1 7M12 7v6l4 2'],
  settings: ['系统设置','M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11M8 4h4v4H8zM14 10h4v4h-4zM6 16h4v4H6z']
};
const groups = {congress:'国会议员',federal:'联邦行政与司法',governors:'地区首长',committees:'国会委员会',votes:'确认表决',county_geo:'县级区域',county_names:'已配中文地名',county_people:'县级任职记录',municipal_geo:'市镇区域',municipal_people:'市镇任职记录'};
const townFeeds = {municipal_countycheck:'皮奥里亚县逐人核对',municipal_counsel:'纽约县级评估服务与镇评估员',municipal_adirondack:'纽约县级部门职务对照',municipal_prairiesky:'北达科他与堪萨斯县级乡镇名录（历史待核）',municipal_lakeside:'明尼苏达与爱荷华县级任职名录',municipal_scioto:'俄亥俄县选举委员会与乡镇名录',municipal_direct:'市镇政府网站逐人核对',municipal_bluebook:'华盛顿县市村与乡镇年鉴',municipal_nycheck:'纽约州县级人员逐项对照',municipal_northstar:'明尼苏达县级任职与任期',municipal_sunflower:'堪萨斯及南达科他县级乡镇名录',municipal_catskill:'纽约州县选举委员会及村长名录',municipal_crossroads:'伊利诺伊与俄亥俄乡镇在任资料',municipal_hawkeye:'艾奥瓦州县级乡镇名录',municipal_illini:'伊利诺伊州乡镇职务交叉核验',municipal_trustees:'伊利诺伊州各镇理事和主管',municipal_uplands:'纽约州阿勒格尼县和杰斐逊县公职名录',municipal_frontier:'大平原各县乡镇名录',municipal_cornbelt:'内布拉斯加州等县级乡镇名录',municipal_river:'明尼苏达州和艾奥瓦州县级名录',municipal_heartland:'俄亥俄州县级乡镇公职名录',municipal_plains:'大平原各县乡镇官员名录',municipal_sangamon:'伊利诺伊州乡镇在任名单',municipal_names:'市镇中文地名',municipal_council:'市镇议会名录',municipal_mayor:'市镇首长名录',municipal_al:'地方官网补采',municipal_minutes:'市镇会议记录',municipal_directory:'市镇官员名录',municipal_offices:'市镇公共部门',municipal_states:'州及县政府市镇名录',municipal_north:'北部各州地方选举及公职名录',municipal_prairie:'中部镇区名录',municipal_midwest:'印第安纳、密歇根及俄亥俄名录',municipal_empire:'纽约州地方公职',municipal_lakes:'伊利诺伊州申报及威斯康星州书记官名录',municipal_dakota:'北达科他州及堪萨斯州地方名录',municipal_hudson:'纽约州各县地方政府名单',municipal_buckeye:'俄亥俄和印第安纳县级地方名录',municipal_gopher:'明尼苏达县级公职名录',municipal_lincoln:'伊利诺伊县级公职名录和选举结果'};
const types = {notice:'公告',start:'就任',exit:'离任',renew:'连任',vote:'表决'};
const parties = {'':'未标注',R:'共和党',D:'民主党',I:'独立人士'};
const offices = {potus:'总统',vpotus:'副总统',sen:'联邦参议员',rep:'联邦众议员',delegate:'无表决权代表',gov:'州长或领地总督',mayor:'特区市长',chiefjustice:'首席大法官',justice_sc:'最高法院大法官'};
const runStates = {running:'采集中',success:'已完成',ok:'已完成',published:'已发布',preview:'试采完成',pending:'待审核',failed:'失败',error:'失败',partial:'部分完成',skipped:'已跳过',unchanged:'无变动',done:'已完成',aborted:'已中断',staged:'待审核',warning:'有提醒'};
const runModes = {manual:'手动采集',preview:'试采',daily:'每日采集',scheduled:'定时采集',auto:'自动采集',initial:'初始采集'};
const languages = ['中文','English','Español','Français'];
const esc = x => String(x ?? '').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe = s => /^https?:\/\/[^\s]+$/i.test(s || '');
const link = (url,title=url) => safe(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(title)} ↗</a>` : '';
const button = (act,title,id='',style='')=>`<button type="button" class="${style}" data-act="${act}" data-id="${esc(id)}">${esc(title)}</button>`;
const badge = (title,cls='')=>`<span class="badge ${cls}">${esc(title)}</span>`;
const panel = (title,body,right='')=>`<section class="panel"><header class="panelTop"><h2>${esc(title)}</h2>${right}</header>${body}</section>`;
const empty = s=>`<p class="empty">${esc(s)}</p>`;
const note = s=>`<p class="note">${esc(s)}</p>`;
const opts = (obj,sel)=>Object.entries(obj).map(([v,t])=>`<option value="${esc(v)}"${v===sel?' selected':''}>${esc(t)}</option>`).join('');
const stamp = t=>esc(String(t||'—').replace('T',' ').replace(/\.\d+(?=[Z+-]|$)/,'').replace(/\+08:00$/,''));
const error = err=>`<p class="dangerPanel">${esc(err)}</p>`;
const find = (rows,id)=>rows.find(r=>String(r.id)===String(id));
const table = (labels,rows)=>`<div class="scroll"><table><thead><tr>${labels.map(x=>`<th>${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
let csrf='', overview, directory, page='', pollTimer, toastTimer, epoch=0, pending=false, posting=false, editing;
const filters = {q:'',party:'all',role:'',pinned:false,index:0};
function message(s) {
  clearTimeout(toastTimer);
  $('#toast').textContent=s;
  $('#toast').hidden=false;
  toastTimer=setTimeout(()=>$('#toast').hidden=true,3400);
}
function banner(s='',bad=false) {
  $('#banner').hidden=!s;
  $('#banner').classList.toggle('error',bad);
  $('#banner').textContent=s;
}
function signOut(msg='') {
  epoch++;
  clearTimeout(pollTimer);
  csrf=''; overview=directory=editing=countyIndex=townIndex=null;
  $('#desk').hidden=true;
  $('#gate').hidden=false;
  $('#content').replaceChildren();
  $('#editor').close();
  $('#confirm').close();
  $('#editorForm').replaceChildren();
  $('#login').reset();
  $('#loginError').textContent=msg;
  $('#login button').disabled=false;
  $('#login input[type=password]').focus();
}
async function api(path,data) {
  const headers = {'Accept':'application/json'};
  if(data) {
    headers['Content-Type']='application/json';
    if(path!=='login') headers['X-CSRF-Token']=csrf;
  }
  const r=await fetch('/api/admin/'+path,{
    method:data?'POST':'GET',headers,credentials:'same-origin',cache:'no-store',
    body:data ? JSON.stringify(data) : undefined
  });
  const obj=await r.json().catch(()=>null);
  if(r.status===401 && path!=='login') signOut('登录已过期，请重新登录。');
  if(!r.ok || !obj || obj.ok===false) throw new Error(obj?.error||`请求失败（${r.status}）`);
  return obj;
}
async function enter(session) {
  if(!session.authenticated) return signOut();
  csrf=session.csrf;
  $('#login').reset();
  $('#gate').hidden=true;
  $('#desk').hidden=false;
  $('#pageTitle').textContent='正在读取…';
  await refresh();
}
$('#login').addEventListener('submit',async e=>{
  e.preventDefault();
  const btn=$('#login button');
  if(btn.disabled) return;
  btn.disabled=true;
  $('#loginError').textContent='';
  try {await enter(await api('login',Object.fromEntries(new FormData(e.target))))}
  catch(err){ $('#loginError').textContent=err.message }
  finally {btn.disabled=false}
});
const running=()=>overview?.runs?.[0]?.status==='running';
const reviews=()=>overview.candidates.length+overview.reviews.length;
const unread=()=>overview.feedback.filter(x=>!x.done).length;
function route() {
  return Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'home';
}
function drawNav() {
  $('#nav').innerHTML=Object.entries(pages).map(([k,[title,path]])=>{
    const n=k==='review'?reviews():k==='feedback'?unread():0;
    return `<a href="#${k}"${page===k?' aria-current="page"':''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>${title}${n?`<b>${n}</b>`:''}</a>`;
  }).join('');
  $('#version').textContent='发布版本 v'+overview.version;
  $('#date').textContent='数据截至 '+overview.date;
}
function controls() {
  const box=$('#pageActions');
  box.innerHTML=['home','runs'].includes(page)?button('preview','试采')+button('manual',running()?'采集中…':'一键采集','','primary'):page==='news'?button('new','新增动态','','primary'):'';
  if(running()||posting) box.querySelectorAll('button').forEach(b=>b.disabled=true);
}
async function refresh(poll=false) {
  const n=++epoch;
  clearTimeout(pollTimer);
  try {
    const next=await api('overview');
    if(n!==epoch) return;
    const wasRunning=running();
    overview=next;
    if(directory?.version!==overview.version && (!poll || !['people','news'].includes(page))) directory=null;
    if(!poll || ['home','runs','review'].includes(page)) {
      await render();
    } else {
      drawNav(); controls();
      if(!running() && wasRunning) banner('采集结束。刷新可查看最新版本。');
    }
    if(n===epoch && running()) pollTimer=setTimeout(()=>refresh(true),3500);
  } catch(err) {
    if(n===epoch) banner(err.message+'。请点击刷新重试。',true);
  }
}
async function people() {
  if(directory?.version!==overview.version) directory=await api('people');
  return directory;
}
function feedStatus(f) {
  return f.error?badge('失败','bad'):f.warnings?.length?badge(`${f.warnings.length} 条提醒`,'wait'):badge('完成');
}
function renderReport(report={}) {
  const changes=report.changes||[];
  return (report.error?error(report.error):'')+
    Object.entries(report.feeds||{}).map(([id,f])=>
      `<div class="feed"><div class="split"><strong>${esc(groups[id]||townFeeds[id]||id)}</strong><div class="actions"><span class="minor">${esc(f.asof||'')} · ${esc(f.count??'—')} 条</span>${feedStatus(f)}</div></div>
      ${f.error?error(f.error):''}${(f.warnings||[]).map(w=>`<p class="minor wrap">${esc(w)}</p>`).join('')}
      ${f.sources?.length?`<details><summary>查看 ${f.sources.length} 个来源</summary><div class="links">${f.sources.map(s=>link(s)).join('')}</div></details>`:''}</div>`).join('')+
    (changes.length?`<details><summary>${changes.length} 项变更明细</summary>`+
      table(['变动','中文名','英文名','职务','地区','编号'],changes.map(([type,zh,name,office,state,id])=>
        [esc(type),esc(zh),esc(name),esc(offices[office]||office),esc(state),esc(id)]))+'</details>':'');
}
function runBadge(status) {
  return badge(runStates[status]||status,['error','failed','aborted'].includes(status)?'bad':['running','partial','pending','staged','warning'].includes(status)?'wait':'');
}
function runList(short=false) {
  const runs=short?overview.runs.slice(0,4):overview.runs;
  if(!runs.length) return empty('还没有采集记录');
  return runs.map((r,i)=>`<details class="run" data-run="${esc(r.id)}" ${!short&&!i?'open':''}>
    <summary><span class="runTitle">${runBadge(r.status)}<strong>${esc(runModes[r.mode]||r.mode)}</strong>
      <time>${stamp(r.at)}</time><span class="minor">${r.report?.changes?.length||0} 项变更</span></span></summary>
    ${r.ended?`<p class="row minor">结束于 ${stamp(r.ended)}</p>`:''}${renderReport(r.report||{})}
    </details>`).join('');
}
function home() {
  const {counts,checked,schedule,scheduler}=overview;
  const metrics=Object.entries(groups).map(([k,t])=>`<div class="metric"><span>${t}</span><strong>${esc(counts[k]??'—')}</strong><small>核对 ${esc(checked[k]||(k==='committees'?checked.congress:'')||'—')}</small></div>`).join('');
  const next=schedule.enabled?`每天 ${schedule.time}`:'未启用';
  return `<div class="metrics">${metrics}</div><div class="duo">`+
    panel('最近采集',runList(true),'<a href="#runs">全部记录 →</a>')+
    panel('工作安排',`<div class="row"><div class="grow"><strong>每日采集 · ${esc(next)}</strong><p class="minor">${esc(scheduler)} · ${schedule.auto?'自动发布':'人工审核后发布'}</p></div><a href="#settings">设置</a></div>
      <div class="row"><div class="grow"><strong>待审核 ${reviews()} 项</strong><p class="minor">${overview.candidates.length} 个采集批次 · ${overview.reviews.length} 条人物资料</p></div><a href="#review">审核队列 →</a></div>
      <div class="row"><strong>待处理反馈 ${unread()} 条</strong><a href="#feedback">查看反馈 →</a></div>`)+
    '</div>'+panel('最近发布',versions(overview.versions.slice(0,3),true),'<a href="#log">版本与日志 →</a>');
}
function reviewList() {
  const batches=overview.candidates.map(c=>`<article class="line">
    <div class="split"><h3>${esc(c.label)}</h3>${badge(`基于 v${c.base}`,'quiet')}</div>
    <time>${stamp(c.at)}</time>${renderReport(c.summary||{})}
    <div class="actions end">${button('rejectBatch','驳回',c.id,'danger')}${button('publish','整批发布',c.id,'primary')}</div></article>`).join('');
  const persons=overview.reviews.map(r=>{
    const {oldId,person:p,reason,feed}=r.detail;
    return `<article class="line"><div class="split"><strong>${esc(p.zh)} · ${esc(p.name)}</strong>${badge(groups[feed]||feed,'quiet')}</div>
      <p>${esc(reason)}</p><p class="minor">${stamp(r.at)} · ${esc(p.state||'')} ${esc(p.label||offices[p.office]||p.office)} · 原编号 ${esc(oldId||'—')}</p>
      <div class="split">${link(p.url,'核对来源')}<div class="actions">${button('rejectReview','驳回',r.id,'danger')}${button('review','审核资料',r.id,'primary')}</div></div></article>`;
  }).join('');
  return panel('待发布批次',batches||empty('暂无待发布批次'))+panel('人员变动',persons||empty('暂无待审核人员'));
}
function directoryView() {
  const labels=[...new Set(directory.items.map(p=>p.office))].map(k=>[k,offices[k]||directory.items.find(p=>p.office===k)?.label||k]);
  return `<div class="filters">
    <input aria-label="搜索人物" type="search" id="query" placeholder="搜索中英文姓名、编号、职务或州代码" value="${esc(filters.q)}">
    <select id="role" aria-label="职务">${opts({'':'全部职务',...Object.fromEntries(labels)},filters.role)}</select>
    <select id="party" aria-label="党派">${opts({all:'全部党派',...parties},filters.party)}</select>
    <label class="check"><input id="pinned" type="checkbox"${filters.pinned?' checked':''}>仅人工修订</label></div>
    <section id="results" class="panel"></section>`;
}
const matches=(p,q)=>[p.name,p.zh,p.id,p.state,p.label,p.office].join(' ').toLowerCase().includes(q.trim().toLowerCase());
function rows() {
  const items=directory.items.filter(p=>matches(p,filters.q) && (!filters.role||p.office===filters.role) &&
    (filters.party==='all'||(p.party||'')===filters.party) && (!filters.pinned||p.pinned));
  const total=Math.ceil(items.length/20);
  filters.index=Math.max(0,Math.min(filters.index,total-1));
  const at=filters.index*20;
  const body=items.slice(at,at+20).map(p=>[
    `<strong>${esc(p.zh)}</strong> ${p.pinned?badge('已修订','wait'):''}<small>${esc(p.name)}</small>`,
    `${esc(p.label||p.office)}<small>${esc(p.id)}</small>`,
    esc(p.state||'—'),badge(parties[p.party||''],p.party==='R'?'bad':p.party==='D'?'blue':'quiet'),
    esc(p.since),link(p.url,'资料'),button('edit','编辑',p.id)
  ]);
  $('#results').innerHTML=items.length?table(['人物','职务 / 编号','州区','党派','任职日期','来源','维护'],body)+
    `<footer class="split pages"><span>共 ${items.length} 人</span><div class="actions"><button data-act="prev"${!at?' disabled':''}>上一页</button><span>${filters.index+1} / ${total}</span><button data-act="next"${filters.index+1>=total?' disabled':''}>下一页</button></div></footer>`:empty('没有符合条件的人物');
}
function newsList() {
  const items=[...overview.news].sort((a,b)=>b.date.localeCompare(a.date));
  return panel('已发布动态',items.map(x=>{
    const p=find(directory.items,x.person);
    return `<article class="line"><div class="actions">${badge(types[x.type]||x.type,'blue')} <strong>${esc(p?.zh||x.person)}</strong> <time>${esc(x.date)}</time></div>
      <p>${esc(x.titles[0])}</p><p class="minor">${esc(x.titles[1])}</p>
      <div class="split">${link(x.url,'资料来源')}<div class="actions">${button('delete','删除',x.id,'danger')}${button('editNews','编辑',x.id)}</div></div></article>`;
  }).join('')||empty('暂无人工发布的动态'));
}
function feedbackList() {
  return panel('用户反馈',overview.feedback.map(f=>`<article class="line"><div class="split"><time>${stamp(f.at)}</time>${badge(f.done?'已处理':'待处理',f.done?'quiet':'wait')}</div>
    <p>${esc(f.note)}</p><div class="actions end">${button('feedback',f.done?'标记为待处理':'标记为已处理',f.id)}</div></article>`).join('')||empty('暂无反馈'));
}
function versions(list,short=false) {
  return list.map(v=>`<div class="row compact">${badge('v'+v.id,'quiet')}<div class="grow">${esc(v.label)}<small>${stamp(v.at)}</small></div>
    ${v.id===overview.version?badge('当前版本'):short?'':button('rollback','恢复此版',v.id)}</div>`).join('')||empty('暂无历史版本');
}
function logs() {
  return `<div class="duo">`+panel('发布版本',versions(overview.versions))+
    panel('操作日志',overview.logs.map(l=>`<div class="line"><div class="split"><strong>${esc(l.op)}</strong><time>${stamp(l.at)}</time></div><p class="minor">${esc(l.info)}</p></div>`).join('')||empty('还没有操作记录'))+'</div>';
}
function settings() {
  const {schedule:s,scheduler}=overview;
  return `<div class="duo">`+panel('每日采集',`<form id="schedule" class="pad stack">
    <label class="check"><input type="checkbox" name="enabled" ${s.enabled?'checked':''}>启用每日采集</label>
    <label>每日采集时间（北京时间）<input type="time" name="time" required value="${esc(s.time)}"></label>
    <label class="check"><input type="checkbox" name="auto" ${s.auto?'checked':''}>采集通过校验后自动发布</label>
    <p class="minor">关闭自动发布后，请在审核队列中处理采集批次。</p>${note(scheduler)}
    <div><button class="primary">保存设置</button></div></form>`)+panel('修改密码',`<form id="password" class="pad stack">
    <input type="hidden" autocomplete="username" value="admin">
    <label>当前密码<input type="password" name="current" autocomplete="current-password" required maxlength="128"></label>
    <label>新密码<input type="password" name="password" autocomplete="new-password" required minlength="12" maxlength="128" placeholder="至少 12 位"></label>
    <label>确认新密码<input type="password" name="repeat" autocomplete="new-password" required minlength="12" maxlength="128"></label>
    <p class="minor">密码修改成功后将退出登录，首次登录文件会自动移除。</p>
    <div><button class="primary">修改密码</button></div></form>`)+'</div>';
}


let countyIndex
const cf={q:'',scope:'',state:'',offset:0}
function countyPage(){
  const states=[...new Set(countyIndex.items.map(c=>c.state))].sort()
  return `<div class="filters" id="countyFilters"><input aria-label="查找县级档案" type="search" id="coQuery" placeholder="中英文县名、州代码或五位 FIPS" value="${esc(cf.q)}">
    <select id="coAdminState" aria-label="州">${opts({'':'全部州与属地',...Object.fromEntries(states.map(s=>[s,s]))},cf.state)}</select>
    <select id="coScope" aria-label="覆盖范围">${opts({'':'全部区域',missing:'未收录姓名',pinned:'人工修订',website:'缺地方网站'},cf.scope)}</select></div>
    ${note('各县按 FIPS 代码关联。任职数含同一人兼任的职位。人工补录与隐藏规则在后续采集时保留。')}
    <section id="coAdminRows" class="panel"></section>`
}
function countyRows(){
  const {scope,q,state}=cf
  const list=countyIndex.items.filter(c=>matches(c,q)&&(!state||c.state===state)&&
    (!scope||scope==='missing'&&!c.count||scope==='website'&&!c.url||scope==='pinned'&&c.pinned))
  cf.offset=Math.max(0,Math.min(cf.offset,Math.ceil(list.length/25)-1))
  const at=cf.offset*25
  const body=list.slice(at,at+25).map(c=>[
    `<strong>${esc(c.zh)}</strong> ${c.pinned?badge('修订','wait'):''}<small>${esc(c.name)}</small>`,esc(c.state),esc(c.id),
    esc(c.districts.map(d=>c.state+'-'+(d||'AL')).join(' · ')),c.count?esc(c.count):badge('缺姓名','wait'),
    `<a href="/#counties?fips=${esc(c.id)}" target="_blank" rel="noopener">前台 ↗</a> `+link(c.url,'地方网站'),button('countyEdit','核对与修订',c.id)])
  $('#coAdminRows').innerHTML=`<header class="panelTop"><h2>${list.length} 个区域 · 全国已收录 ${overview.counts.counties_with_people} 个地区的姓名</h2>
    <div class="actions">${at?button('coPrev','上页'):''}<span>${cf.offset+1} / ${Math.max(1,Math.ceil(list.length/25))}</span>${at+25<list.length?button('coNext','下页'):''}</div></header>`+
    table(['县及同级区域','州','FIPS','国会选区','任职','链接','操作'],body)
}
function extraOffice(p={}){
  return `<div class="full coExtra" data-uid="${esc(p.id||'')}"><label>英文姓名<input required maxlength="200" name="officialName" value="${esc(p.name)}"></label>
    <label>中文姓名（可选）<input maxlength="200" name="officialZh" value="${esc(p.zh)}"></label>
    <label>职务原文<input required maxlength="220" name="officeTitle" value="${esc(p.title)}"></label>
    <label>任职资料来源<input required type="url" maxlength="1200" name="sourceUrl" value="${esc(p.url)}"></label>
    ${button('coRemove','移除此项','','danger')}</div>`
}
async function countyEditor(id){
  const c=find(countyIndex.items,id),data=await api('county/'+id),fix=data.edited
  if(data.version!==countyIndex.version) throw Error('版本已更新，请刷新')
  const fields=`<p class="full minor">${esc(c.state)} · ${esc(id)} · ${esc(c.name)}　${link(c.url,'地方网站')}</p>
    <label>中文地名<input name="zh" placeholder="${esc(c.zh)}" value="${esc(fix.zh)}" maxlength="200"></label>
    <label>地方网站<input name="url" type="url" placeholder="${esc(c.url)}" value="${esc(fix.url)}"></label>
    <p class="full minor">留空使用自动采集值。勾选要从前台隐藏的错误记录，正确记录可在下方补录。</p>
    <div class="full">${data.source.length?table(['隐藏','姓名','职务','核对日'],data.source.map(p=>[
      `<input type="checkbox" aria-label="隐藏 ${esc(p.name)}" name="hide" value="${esc(p.id)}" ${fix.hidden?.includes(p.id)?'checked':''}>`,
      esc(p.name),link(p.url,p.title||p.role),esc(p.checked)])):empty('此区域暂无自动采集的姓名。')}</div>
    <div class="full" id="coExtras">${(fix.added||[]).map(extraOffice).join('')}</div>${button('coAdd','补录地方官员')}`
  openEditor('县级档案 · '+(c.zh||c.name),{path:'county',id,base:data.version},fields,'保存并发布',c.pinned?button('coReset','撤销本县修订',id,'danger'):'')
}
function countyPayload(data,form,v,url){
 const added=[...form.querySelectorAll('.coExtra')].map(el=>{
  const value=k=>el.querySelector(`[name="${k}"]`).value.trim()
  return {id:el.dataset.uid,name:value('officialName'),zh:value('officialZh'),title:value('officeTitle'),url:value('sourceUrl')}
 })
 return {...data,zh:v.get('zh').trim(),url,added,hidden:v.getAll('hide')}
}

let townIndex
const tf={q:'',county:'',scope:'',state:'',offset:0}
const townOfficials={mayor:'市长或镇长',chair:'议长或主席',council:'议员',deputy:'副市长或副镇长',board:'委员会成员',supervisor:'镇主管',executive:'行政首长',manager:'行政经理',vicechair:'副主席',clerk:'书记官',treasurer:'司库',clerk_treasurer:'书记官兼司库',fiscal:'财务官',attorney:'法律顾问',judge:'市镇法院法官',finance:'财政主管',works:'公共工程主管',fire_chief:'消防局长',police_chief:'警察局长',assistant_manager:'副行政主管',deputy_clerk:'副书记官',court_clerk:'法院书记官',court_admin:'法院行政主管',engineer:'市镇工程师',planning:'规划主管',hr:'人事主管',development:'社区发展主管',parks:'公园与休闲主管',library:'图书馆馆长',planning_member:'规划委员会委员',assessor:'评估官',tax_collector:'税务官',highways:'公路主管'}
const townKinds={city:'市',town:'镇',township:'乡镇',village:'村',borough:'自治市或区',municipality:'自治市镇',plantation:'自治乡',county:'县级市镇'}
const townScopes={'':'全部市镇',missing:'无人员',leaders:'仅首长',council:'仅议员',pinned:'已修订',conflict:'首长姓名冲突'}
const townKey=s=>String(s||'').normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()
const townLink=id=>`<a href="/#towns?id=${encodeURIComponent(id)}" target="_blank" rel="noopener">前台 ↗</a>`
function townPage(){
  if(!overview.counts?.municipal_geo||!townIndex?.items.length)
    return panel('市镇档案',empty('此版本没有市镇数据。请在采集记录中查看最新采集状态。'))
  const states=[...new Set(townIndex.items.map(c=>c.state))].sort()
  const counts=overview.counts
  return `<p class="minor">全国共 ${counts.municipal_geo} 个地方辖区，已有 ${counts.towns_with_people} 份名录。收录首长的有 ${counts.towns_with_leaders} 个，收录议会成员的有 ${counts.towns_with_council} 个，两者都有的为 ${counts.towns_with_both} 个。</p><div class="filters" id="townFilters">
    <input type="search" name="q" aria-label="查找市镇" placeholder="中英文市镇名或市镇代码" value="${esc(tf.q)}">
    <select name="state" aria-label="州或属地">${opts({'':'全部州与属地',...Object.fromEntries(states.map(s=>[s,s]))},tf.state)}</select>
    <input type="search" name="county" inputmode="numeric" maxlength="5" aria-label="县级 FIPS 代码" placeholder="五位县码 FIPS" value="${esc(tf.county)}">
    <select name="scope" aria-label="市镇名录状态">${opts(townScopes,tf.scope)}</select>
    ${button('townClear','清空筛选')}</div>
    ${note('可按县码前缀查找。跨县市镇列出全部所属县。人员数以当前发布名录为准，首长姓名冲突可在档案内比对来源。')}
    <section id="townAdminRows" class="panel"></section>`
}
function townRows(){
  const box=$('#townAdminRows')
  if(!box)return
  const {scope,state,county}=tf,q=townKey(tf.q.trim())
  const list=townIndex.items.filter(c=>
    (!state||c.state===state)&&(!county||c.counties.some(code=>code.startsWith(county)))&&(!q||c.searchText.includes(q))&&
    (!scope||scope==='missing'&&!c.count||scope==='leaders'&&c.leaders&&!c.council||
      scope==='council'&&c.council&&!c.leaders||scope==='pinned'&&c.pinned||scope==='conflict'&&c.conflict))
  const total=Math.max(1,Math.ceil(list.length/25))
  tf.offset=Math.max(0,Math.min(tf.offset,total-1))
  const at=tf.offset*25
  const body=list.slice(at,at+25).map(c=>[
    `<strong>${esc(c.zh||c.name)}</strong> ${c.pinned?badge('已修订'):''} ${c.conflict?badge('首长姓名冲突','wait'):''}
      ${c.zh?`<small>${esc(c.name)}</small>`:''}`,
    `${esc(c.state)} · ${esc(townKinds[c.kind]||c.kind)}<small>${esc(c.id)}</small>`,
    c.counties.map(esc).join('<br>')||'—',c.count?esc(c.count):badge('无人员','wait'),
    `${esc(c.leaders)} / ${esc(c.council)}`,townLink(c.id),button('townEdit','核对与修订',c.id)])
  box.innerHTML=`<header class="panelTop"><h2>${list.length} 个市镇 · 全国 ${townIndex.items.length} 个</h2>
    <div class="actions">${at?button('townPrev','上页'):''}<span>${tf.offset+1} / ${total}</span>${tf.offset+1<total?button('townNext','下页'):''}</div></header>`+
    (body.length?table(['市镇','州与代码','所属县码','人员','首长 / 议员','链接','操作'],body):empty('没有匹配的市镇，请调整筛选条件。'))
}
function townExtra(p={}){
  return `<div class="coExtra townExtra" data-uid="${esc(p.id)}">
    <label>英文姓名<input required maxlength="140" name="officialName" value="${esc(p.name)}"></label>
    <label>中文姓名（可选）<input maxlength="200" name="officialZh" value="${esc(p.zh)}"></label>
    <label>角色<select name="officialRole" required>${opts({'':'选择角色',...townOfficials},p.role||'')}</select></label>
    <label>职务原文<input required maxlength="220" name="officeTitle" value="${esc(p.title)}"></label>
    <label class="full">任职资料来源<input required type="url" maxlength="1200" name="sourceUrl" value="${esc(p.url)}" placeholder="https://"></label>
    ${button('coRemove','移除此项','','danger')}</div>`
}
function townRoster(rows,hidden){
  const labels=['姓名','职务与选区','来源','核对日']
  if(hidden)labels.unshift('隐藏')
  return table(labels,rows.map(p=>{
    const feed=p.feed==='linked'?'县级关联名录':townFeeds[p.feed]||townFeeds['municipal_'+p.feed]||p.feed||'查看名录'
    const cells=[esc(p.name),`${esc(p.title||townOfficials[p.role]||p.role)}${p.district?`<small>${esc(p.district)}</small>`:''}`,
      link(p.url,feed)||esc(feed),`${esc(p.checked||'—')}${p.asOf?`<small>截至 ${esc(p.asOf)}</small>`:''}`]
    if(hidden)cells.unshift(`<input type="checkbox" aria-label="隐藏 ${esc(p.name)}" name="hide" value="${esc(p.id)}" ${hidden.includes(p.id)?'checked':''}>`)
    return cells
  }))
}
async function townEditor(id){
  const index=townIndex,c=find(index.items,id),data=await api('town/'+encodeURIComponent(id))
  if(!overview||page!=='towns'||townIndex!==index)return
  if(data.version!==index.version)throw Error('版本已更新，请刷新')
  const {edited:fix={},source=[],alternates=[]}=data,hidden=fix.hidden||[]
  const fields=`<p class="full minor">${esc(c.state)} · ${esc(id)} · ${esc(c.name)}　${townLink(id)}</p>
    <label class="full">中文地名（留空恢复自动名称）<input name="zh" value="${esc(fix.zh)}" maxlength="120" placeholder="${esc(c.zh||c.name)}"></label>
    <p class="full minor">勾选错误记录可从前台隐藏，取消勾选即可恢复。后续采集会保留人工修订。</p>
    <div class="full townRoster">${source.length?townRoster(source,hidden):empty('暂无自动采集的人员，可在下方补录。')}</div>
    ${alternates.length?`<details class="full townRoster"${c.conflict?' open':''}><summary>其他来源的首长记录 · ${alternates.length} 条</summary>
      <p class="minor">这些记录仅供核对。如需更换首长，请隐藏有误的记录，再补录确认的任职资料。</p>${townRoster(alternates)}</details>`:''}
    <div class="full" id="townExtras">${(fix.added||[]).map(townExtra).join('')}</div>${button('townAdd','补录市镇官员')}`
  openEditor('市镇档案 · '+(c.zh||c.name),{path:'town',id,base:data.version},fields,'保存并发布',c.pinned?button('townReset','撤销本市镇修订',id,'danger'):'')
}
function townPayload(data,form,v){
  const added=[...form.querySelectorAll('.townExtra')].map(el=>{
    const value=k=>el.querySelector(`[name="${k}"]`).value.trim()
    const name=value('officialName'),title=value('officeTitle'),url=value('sourceUrl'),role=value('officialRole')
    if(!name||!title||!Object.hasOwn(townOfficials,role))throw Error('请填写姓名和职务，并选择角色。')
    if(!safe(url))throw Error('请填写完整的 HTTP 或 HTTPS 任职来源网址。')
    return {id:el.dataset.uid||undefined,name,role,title,url,zh:value('officialZh')}
  })
  return {...data,zh:v.get('zh').trim(),added,hidden:v.getAll('hide')}
}

async function render() {
  if(!overview) return;
  page=route();
  const active=page;
  banner();
  drawNav();
  controls();
  $('#pageTitle').textContent=pages[page][0];
  document.title=pages[page][0]+' · 公职图谱管理后台';
  if(['people','news'].includes(page) && directory?.version!==overview.version) {
    $('#content').innerHTML=empty('正在读取名册…');
    await people();
    if(!overview || active!==page) return;
  }
  if(page==='counties'&&countyIndex?.version!==overview.version){
    $('#content').innerHTML=empty('正在读取县级档案…');
    countyIndex=await api('counties');
    if(!overview||active!==page)return;
  }
  if(page==='towns'&&overview.counts?.municipal_geo&&townIndex?.version!==overview.version){
    $('#content').innerHTML=empty('正在读取市镇档案…');
    const index=await api('towns');
    if(!overview||active!==page)return;
    if(index.version!==overview.version)throw Error('版本已更新，请刷新');
    for(const c of index.items)c.searchText=townKey([c.name,c.zh,c.id].join(' '));
    townIndex=index;
  }
  const views={home,counties:countyPage,towns:townPage,runs:()=>panel('采集历史',runList()),review:reviewList,people:directoryView,news:newsList,feedback:feedbackList,log:logs,settings};
  $('#content').innerHTML=views[page]();
  if(page==='people') rows();
  if(page==='counties') countyRows();
  if(page==='towns') townRows();
  if(running()) banner('正在采集，完成后将自动更新记录。');
}
window.addEventListener('hashchange',()=>{
  if($('#editor').open) $('#editor').close();
  render().catch(e=>banner(e.message,true));
  window.scrollTo(0,0);
});
function ask(title,description,ok) {
  const dlg=$('#confirm');
  $('#confirmTitle').textContent=title;
  $('#confirmText').textContent=description;
  $('#proceed').textContent=ok;
  dlg.returnValue='no';
  dlg.showModal();
  return new Promise(resolve=>dlg.addEventListener('close',()=>resolve(dlg.returnValue==='yes'),{once:true}));
}
function problem(err) {
  if($('#editor').open) $('#editError').textContent=err.message;
  else if(overview) banner(err.message,true);
}
function newBase() {
  if(directory && directory.version!==overview.version) throw new Error('资料已有更新，请刷新后再操作。');
  return overview.version;
}
function multi(field,values=[],required=false) {
  return languages.map((lang,i)=>`<label>${field==='titles'?'动态标题':'人物简介'} · ${lang}<textarea name="${field}" rows="${field==='titles'?2:4}" maxlength="${field==='titles'?400:2400}"${required?' required':''}>${esc(values[i])}</textarea></label>`).join('');
}
function openEditor(title,state,fields,submit,extra='') {
  editing=state;
  $('#editorTitle').textContent=title;
  $('#editorForm').innerHTML=`<div class="fields">${fields}</div><div class="dialogFoot"><p id="editError" role="alert" class="error"></p>
    <div class="actions end">${extra}${button('close','取消')}<button class="primary" type="submit">${submit}</button></div></div>`;
  $('#editor').showModal();
  $('#editor').scrollTop=0;
}
function editPerson(id,isReview=false) {
  const record=isReview?find(overview.reviews,id):null;
  const p=isReview?record.detail.person:find(directory.items,id);
  const label=[p.label||offices[p.office]||p.office,p.state,p.id].filter(Boolean).join(' · ');
  const info=isReview?record.detail.reason:'保存后的人工修订会保留。需要恢复原始资料时，可撤销修订。';
  const required=!!p.bio?.some(Boolean) || isReview;
  const fields=`<p class="full minor wrap">${esc(label)}</p><div class="full">${note(info)}</div>
    <label>中文姓名<input name="zh" value="${esc(p.zh)}" maxlength="240" required></label>
    <label>英文姓名<input name="name" value="${esc(p.name)}" maxlength="240" required></label>
    <label>党派<select name="party">${opts(parties,p.party||'')}</select></label>
    <label>任职日期<input type="date" name="since" value="${esc(p.since)}" required></label>
    <label class="full">资料链接<input type="url" name="url" value="${esc(p.url)}" maxlength="500" required></label>
    <p class="full minor">${link(p.url,'核对原始资料')} ${required?'请填写四种语言的简介。':'简介可全部留空，填写时请补齐四种语言。'}</p>
    ${multi('bio',p.bio||[],required)}`;
  openEditor(isReview?'审核人物资料':'编辑人物档案',{path:isReview?'review':'edit',base:newBase(),id:isReview?record.id:p.id},
    fields,isReview?'审核通过':'保存修订',!isReview&&p.pinned?button('reset','撤销修订',id,'danger'):'');
}
function personOptions(q='',id='') {
  const found=directory.items.filter(p=>matches(p,q));
  const old=id&&!find(directory.items,id)?`<option selected value="${esc(id)}">${esc(id)}</option>`:'';
  return '<option value="">请选择关联人物</option>'+old+found.map(p=>`<option value="${esc(p.id)}"${p.id===id?' selected':''}>${esc(p.zh)} · ${esc(p.name)} · ${esc(p.label||p.office)} ${esc(p.state)}</option>`).join('');
}
function editNews(id) {
  const x=id?find(overview.news,id):null;
  const fields=`<label class="full">查找人物<input type="search" id="personFilter" placeholder="输入中英文姓名、职务或编号以缩小下方范围"></label>
    <label class="full">关联人物<select name="person" id="personChoice" required>${personOptions('',x?.person)}</select></label>
    <label>事件日期<input type="date" name="date" required value="${esc(x?.date||overview.date)}"></label>
    <label>事件类型<select name="type">${opts(types,x?.type||'notice')}</select></label>
    ${multi('titles',x?.titles||[],true)}<label class="full">来源网址<input type="url" name="url" required value="${esc(x?.url)}"></label>`;
  openEditor(x?'编辑动态':'新增动态',{path:'news',base:newBase(),id:x?.id},fields,x?'保存修改':'发布动态');
}
function editPayload(form) {
  const {path,...data}=editing;
  const v=new FormData(form);
  if(path==='town')return townPayload(data,form,v);
  const url=v.get('url').trim();
  if(path==='county')return countyPayload(data,form,v,url);
  if(!safe(url)) throw new Error('请填写完整的 HTTP 或 HTTPS 网址。');
  if(path==='news') {
    return {...data,person:v.get('person'),type:v.get('type'),date:v.get('date'),titles:v.getAll('titles').map(x=>x.trim()),url};
  }
  const bio=v.getAll('bio').map(s=>s.trim());
  if(bio.some(Boolean)&&!bio.every(Boolean)) throw new Error('请补齐四语简介，或将可选简介全部留空。');
  const values={name:v.get('name').trim(),zh:v.get('zh').trim(),party:v.get('party'),since:v.get('since'),url,bio:bio.some(Boolean)?bio:[]};
  return {...data,values,...(path==='review'?{approve:true}:{})};
}
async function post(path,data,done,form=null) {
  if(posting) return;
  posting=true;
  controls();
  const btn=form?.querySelector('button.primary');
  if(btn) btn.disabled=true;
  try {
    await api(path,data);
    if(path==='logout'||path==='password') {
      signOut(path==='password'?'密码修改成功，请重新登录。':'');
      return;
    }
    if($('#editor').open) $('#editor').close();
    message(done);
    if(['edit','review','rollback','candidate','news'].includes(path)) directory=null;
    if(['town','rollback','candidate'].includes(path))townIndex=null;
    await refresh();
  } finally {
    posting=false;
    if(btn) btn.disabled=false;
    if(overview) controls();
  }
}
document.addEventListener('submit',async e=>{
  const form=e.target;
  if(!['editorForm','schedule','password'].includes(form.id)) return;
  e.preventDefault();
  if(posting||pending) return;
  try {
    const value=Object.fromEntries(new FormData(form));
    if(form.id==='editorForm') {
      $('#editError').textContent='';
      await post(editing.path,editPayload(form),editing.path==='review'?'审核通过':'已保存',form);
    } else if(form.id==='schedule') {
      await post('schedule',{time:value.time,enabled:!!value.enabled,auto:!!value.auto},'采集设置已保存',form);
    } else {
      if(value.password!==value.repeat) throw new Error('两次输入的新密码不一致。');
      await post('password',{current:value.current,password:value.password},'',form);
    }
  } catch(err) {problem(err)}
});
$('#editor').addEventListener('close',()=>{
  editing=null;
  $('#editorForm').replaceChildren();
});
document.addEventListener('input',e=>{
  const field=e.target;
  if(field.closest('#townFilters')){
    if(field.name==='county')field.value=field.value.replace(/\D/g,'');
    tf[field.name]=field.value;
    tf.offset=0;townRows();return;
  }
  if(field.closest('#countyFilters')){
    cf[({coQuery:'q',coAdminState:'state',coScope:'scope'})[field.id]]=field.value;
    cf.offset=0;countyRows();return;
  }
  if(field.id==='personFilter') {
    const choice=$('#personChoice');
    choice.innerHTML=personOptions(field.value,choice.value);
    if(choice.options.length===2) choice.selectedIndex=1;
    return;
  }
  if(!field.closest('.filters')) return;
  filters[field.id==='query'?'q':field.id]=field.type==='checkbox'?field.checked:field.value;
  filters.index=0;
  rows();
});
async function action(act,id) {
  if(act==='townEdit')return townEditor(id);
  if(act==='townClear'){
    Object.assign(tf,{q:'',county:'',scope:'',state:'',offset:0});
    $('#townFilters').querySelectorAll('input,select').forEach(el=>el.value='');
    townRows();return;
  }
  if(act==='townPrev'||act==='townNext'){tf.offset+=act==='townNext'?1:-1;townRows();return;}
  if(act==='townAdd'){
    $('#townExtras').insertAdjacentHTML('beforeend',townExtra());
    $('#townExtras').lastElementChild.querySelector('input').focus();return;
  }
  if(act==='townReset'){
    if(await ask('撤销本市镇的人工修订','将清除本市镇的手工中文名、补录和隐藏规则，恢复自动采集的名录。','撤销修订'))
      await post('town',{id,base:editing.base,reset:true},'已撤销市镇修订');
    return;
  }
  if(act==='countyEdit')return countyEditor(id);
  if(act==='coAdd'){
    $('#coExtras').insertAdjacentHTML('beforeend',extraOffice());
    $('#coExtras').lastElementChild.querySelector('input').focus();return;
  }
  if(act==='coReset'){
    if(await ask('撤销本县的人工修订','将清除补录和隐藏规则，恢复自动采集的名录。','撤销修订'))
      await post('county',{id,base:editing.base,reset:true},'已撤销修订');
    return;
  }
  if(act==='coPrev'||act==='coNext'){cf.offset+=act==='coNext'?1:-1;countyRows();return;}
  if(act==='close') return $('#editor').close();
  if(act==='logout') return post('logout',{},'');
  if(act==='refresh') return refresh();
  if(!overview) return;
  if(act==='manual'||act==='preview') {
    if(running()) return;
    return post('collect',{mode:act},act==='manual'?'采集任务已提交':'试采任务已提交');
  }
  if(act==='prev'||act==='next') {
    filters.index+=act==='next'?1:-1;
    rows();
    return;
  }
  if(act==='edit'||act==='review') return editPerson(id,act==='review');
  if(act==='new'||act==='editNews') return editNews(id);
  if(act==='feedback') {
    const f=find(overview.feedback,id);
    return post('feedback',{id:f.id,done:!f.done},'反馈状态已更新');
  }
  const base=overview.version;
  if(act==='reset') {
    const data={id,base:editing.base,reset:true};
    if(await ask('撤销人工修订','恢复人工编辑前的人物资料。','撤销修订')) await post('edit',data,'已撤销人工修订');
  } else if(act==='delete') {
    const n=find(overview.news,id);
    if(await ask('删除动态',n.titles[0],'确认删除')) await post('news',{base,id:n.id,remove:true},'动态已删除');
  } else if(act==='rollback') {
    const v=find(overview.versions,id);
    if(await ask(`恢复版本 v${v.id}`,`当前版本为 v${base}。恢复后将以所选版本内容重新发布，待发布批次会失效。`,'确认恢复')) {
      await post('rollback',{base,id:v.id},'已恢复所选版本');
    }
  } else if(act==='publish'||act==='rejectBatch') {
    const c=find(overview.candidates,id),approve=act==='publish';
    const title=approve?'确认整批发布':'确认驳回批次';
    if(await ask(title,`${c.label} · 基于 v${c.base}，当前 v${base}。`,approve?'发布':'驳回')) {
      await post('candidate',{base,id:c.id,approve},approve?'批次已发布':'批次已驳回');
    }
  } else if(act==='rejectReview') {
    const r=find(overview.reviews,id);
    if(await ask('驳回人员变动',r.detail.reason,'确认驳回')) {
      await post('review',{base,id:r.id,approve:false,values:{}},'人员变动已驳回');
    }
  }
}
document.addEventListener('click',async e=>{
  const btn=e.target.closest('button[data-act]');
  if(!btn || posting || pending || btn.disabled) return;
  if(btn.dataset.act==='coRemove'){btn.closest('.coExtra').remove();return;}
  pending=true;
  try {await action(btn.dataset.act,btn.dataset.id)}
  catch(err) {problem(err)}
  finally {pending=false}
});
api('session').then(enter).catch(e=>signOut(e.message));
