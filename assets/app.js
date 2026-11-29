/* Gut–Lung Literature Radar — offline-first, static, read-only web interface. */
(() => {
'use strict';
const D = window.GUTLUNG_DATA;
if (!D || !Array.isArray(D.articles)) {
  document.body.innerHTML = '<p style="padding:30px">文献数据文件未加载。请保持 index.html 与 assets/data.js 在同一项目目录。</p>';
  return;
}
const $ = q => document.querySelector(q);
const $$ = q => [...document.querySelectorAll(q)];
const esc = v => String(v ?? '').replace(/[&<>"']/g, x => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const modName = k => D.meta.modules[k]?.title || '其他方向';
const hrefDOI = doi => /^10\.\d{4,9}\//i.test(doi||'') ? `https://doi.org/${encodeURIComponent(doi).replace('%2F','/')}` : '';
const latest = D.reports[0];
const dt = s => (/^\d{4}-\d{2}-\d{2}$/.test(s||'')) ? new Date(`${s}T12:00:00Z`) : null;
const fmt = (s) => s && /^\d{4}-/.test(s) ? s.replaceAll('-','.') : '待核实';
const nameCase = v => (v ? v[0].toUpperCase()+v.slice(1) : '').replace(/\bakkermansia\b/gi,'Akkermansia').replace(/\bpd l1\b/gi,'PD-L1').replace(/\bpd 1\b/gi,'PD-1').replace(/\bnsclc\b/gi,'NSCLC').replace(/\bomv\b/gi,'OMV').replace(/\bev(s)?\b/gi, x=>x.toUpperCase());
const byDOI = new Map(D.articles.filter(a=>a.doi).map(a=>[a.doi.toLowerCase(),a]));
const priority = [
 {doi:'10.1016/j.xcrm.2026.103049',label:'AKK · 关键机制',cn:'AKK-EV携带HXS蛋白，连接IGF2BP3降解、铁死亡与免疫治疗增敏',note:'天然囊泡功能蛋白的因果验证思路，是当前AKK-EV课题最值得精读的证据。'},
 {doi:'10.1158/2326-6066.CIR-26-0438',label:'肺癌 · 微生物免疫',cn:'肺部微生物和代谢物改变Treg与记忆T细胞状态，影响抗PD-1治疗',note:'区分小鼠实验因果与人组织关联证据；不等于临床建议雾化抗生素。'},
 {doi:'10.1016/j.ymthe.2026.11.033',label:'细菌EV · 抗肿瘤',cn:'工程化大肠杆菌OMV通过线粒体凋亡预激活和免疫桥接增强NK细胞杀伤',note:'借鉴肿瘤直接效应与免疫细胞杀伤的分层评价。'},
 {doi:'10.1111/omi.70044',label:'细菌EV · 跨器官',cn:'唾液链球菌K12与其EV制剂减轻5-FU相关口腔黏膜损伤',note:'整菌与EV并非等效剂量，进行功能比较时需注意剂量归一化。'}
];
let view='overview', libPage=1, pageSize=12, filtered=[], searchDebounce;
let saved;
try { saved = new Set(JSON.parse(localStorage.getItem('gutlung_bookmarks')||'[]')); } catch {saved=new Set();}
function toast(msg){const e=$('#toast');e.textContent=msg;e.classList.add('show');clearTimeout(toast.t);toast.t=setTimeout(()=>e.classList.remove('show'),2300)}
function persistSaved(){try {localStorage.setItem('gutlung_bookmarks',JSON.stringify([...saved]));}catch{} }
function setView(v) {
 if(!document.getElementById('view-'+v))return;
 view=v;
 $$('.view').forEach(el=>el.classList.toggle('active',el.id==='view-'+v));
 $$('.nav-link').forEach(el=>el.classList.toggle('active',el.dataset.view===v));
 $('#breadcrumb').textContent=({overview:'概览首页',reports:'每日文献报告',library:'历史文献索引',quality:'检索质量审计',strategy:'搜索策略'})[v]||v;
 $('#sidebar').classList.remove('open');
 window.scrollTo({top:0,behavior:'instant'});
 if(v==='library')renderLibrary();
 try{history.replaceState(null,'','#'+v)}catch{}
}
function badge(a){const key=a.module||'C';return `<span class="pill ${key==='D'?'violet':key==='E'?'amber':''}">${esc(key)} · ${esc(modName(key))}</span>`}
function statusBadge(s){const map={done:['已完成','done'],partial:['部分完成','partial'],failed:['未完成','failed']};const x=map[s]||map.partial;return `<span class="status ${x[1]}">${x[0]}</span>`}
function itemCard(a){return `<article class="recent-card" data-row="${a.sheet_row}"><span class="pill">${esc(a.module)}</span><h3>${esc(nameCase(a.title))}</h3><div class="recent-meta">${esc(a.journal)}<br/><span class="date">收录 ${fmt(a.first_seen)}</span></div></article>`}
function renderOverview(){
 $('#sidebar-index-date').textContent=D.meta.index_last_seen;
 $('#masterSheetLink').href=D.meta.spreadsheet_url;
 $('#todayText').textContent='页面数据快照 · '+fmt(D.meta.snapshot_date);
 const n=D.articles.length, maxDate=dt(D.meta.snapshot_date), cutoff=new Date(maxDate.getTime()-7*86400000);
 const recent=D.articles.filter(a=>dt(a.online)&&dt(a.online)>=cutoff).length;
 $('#snapshot-note').innerHTML=`<strong>数据透明：</strong>历史索引共 <b>${n}</b> 篇，最后一次记录收录日为 <b>${esc(D.meta.index_last_seen)}</b>；最近日报为 ${esc(latest.date)}（<b>${esc(latest.state==='done'?'完整':latest.state==='failed'?'未完成':'部分完成')}</b>）。这是一份可离线查看的网站快照，不代表已在后台自动联网检索。`;
 const qualityLabel=latest.state==='done'?'完整':latest.state==='failed'?'未完成':'部分';
 const metrics=[['历史索引文献',n,'篇已登记记录','▤'],['近7日首发',recent,'基于已收录文献的日期','◷'],['核心研究模块',5,'A–E 五模块检索框架','⌘'],['最新日报状态',qualityLabel,latest.date+' · '+(latest.state==='done'?'已完成验收':'检索未完全验收'),'◩']];
 $('#metrics').innerHTML=metrics.map(x=>`<div class="metric"><div class="metric-head"><span>${esc(x[0])}</span><span class="metric-icon">${x[3]}</span></div><div class="metric-number">${esc(x[1])}</div><div class="metric-sub">${esc(x[2])}</div></div>`).join('');
 $('#priority-list').innerHTML=priority.map((p,i)=>{let a=byDOI.get(p.doi.toLowerCase());return `<div class="priority-item"><div class="priority-num">${String(i+1).padStart(2,'0')}</div><div class="priority-body"><span class="pill">${esc(p.label)}</span><h3 ${a?`data-doi="${esc(a.doi)}"`:''}>${esc(p.cn)}</h3><div class="priority-meta"><span>${esc(a?.journal||'待查')}</span><span>在线 ${fmt(a?.online)}</span></div><p class="priority-snippet">${esc(p.note)}</p></div></div>`}).join('');
 $('#quality-intro').textContent=`${latest.date} 的自动日报完成了主要检索，但出版商与RSS交叉核对存在缺口。这里按真实报告标记状态。`;
 $('#module-audit').innerHTML=Object.keys(D.meta.modules).map(k=>`<div class="audit-mini-row"><span class="module-letter">${k}</span><div class="audit-mini-name">${esc(modName(k))}</div>${statusBadge(latest.audit[k]?.status)}</div>`).join('');
 const rec=[...D.articles].sort((a,b)=>(b.first_seen||'').localeCompare(a.first_seen||'')||(b.online||'').localeCompare(a.online||''));
 $('#recent-indexed').innerHTML=rec.slice(0,6).map(itemCard).join('');
}
function filteredArticles(){
 const q=$('#searchInput').value.trim().toLocaleLowerCase(), m=$('#moduleFilter').value, per=$('#periodFilter').value;
 const cut=per?new Date(dt(D.meta.snapshot_date).getTime()-Number(per)*86400000):null;
 const sort=$('#sortFilter').value;
 const arr=D.articles.filter(a=> {
  if(m&&a.module!==m)return false;
  if(cut&&(!dt(a.online)||dt(a.online)<cut))return false;
  if(q&&!([a.title,a.doi,a.pmid,a.journal,a.track,a.online,a.first_seen].join(' ').toLowerCase().includes(q)))return false;
  return true;
 });
 arr.sort((a,b)=>sort==='journal'?(a.journal||'').localeCompare(b.journal||''):(sort==='seen'?b.first_seen.localeCompare(a.first_seen):b.online.localeCompare(a.online))||b.first_seen.localeCompare(a.first_seen));
 return arr;
}
function renderLibrary(){
 filtered=filteredArticles();const pages=Math.max(1,Math.ceil(filtered.length/pageSize));libPage=Math.min(libPage,pages);
 const slice=filtered.slice((libPage-1)*pageSize,libPage*pageSize);
 $('#resultsCount').textContent=`找到 ${filtered.length} 篇文献 · 总库 ${D.articles.length} 篇 · 第 ${libPage} / ${pages} 页`;
 $('#library-list').innerHTML=slice.length?slice.map(a=>`<article class="library-item"><div class="library-main"><div class="library-labels">${badge(a)}<span class="pill ${a.doi?'':'amber'}">${a.doi?'DOI 已登记':'DOI 待核'}</span>${a.status.includes('historical')?'<span class="pill amber">历史记录</span>':''}</div><h3 data-doi="${esc(a.doi)}" data-row="${a.sheet_row}">${esc(nameCase(a.title))}</h3><div class="library-details"><span>${esc(a.journal||'期刊待核')}</span><span>首次在线 ${fmt(a.online)}</span><span>收录 ${fmt(a.first_seen)}</span>${a.jif?`<span>2025 JIF ${esc(a.jif)}（注意核查年份和来源）</span>`:''}</div>${a.doi?`<div class="library-doi">${esc(a.doi)}</div>`:''}</div><div class="library-actions"><button class="icon-btn ${saved.has(a.doi)?'saved':''}" title="${saved.has(a.doi)?'取消收藏':'收藏'}" data-save="${esc(a.doi)}">${saved.has(a.doi)?'★':'☆'}</button><button class="icon-btn" data-row="${a.sheet_row}" title="查看详细信息">↗</button></div></article>`).join(''):'<div class="empty">没有符合条件的记录。可以尝试清空筛选，或扩大首次发表日期范围。</div>';
 $('#pagination').innerHTML=`<button ${libPage===1?'disabled':''} data-pg="prev">← 上一页</button><span>${libPage} / ${pages}</span><button ${libPage===pages?'disabled':''} data-pg="next">下一页 →</button>`;
}
function renderReports(){
 const select=$('#reportSelect'); select.innerHTML=D.reports.map(r=>`<option value="${esc(r.date)}">${esc(r.date)} · ${esc(r.type)}</option>`).join('');
 select.value=D.reports[0].date;
 renderReport(select.value);
}
function renderReport(day){
 const r=D.reports.find(x=>x.date===day)||D.reports[0];
 const h=r.highlights.map((p,i)=>`<article class="report-article"><div class="report-rank">${String(i+1).padStart(2,'0')}</div><div><div class="library-labels"><span class="pill">${esc(p.module)} · ${esc(modName(p.module))}</span><span class="pill amber">${esc(p.journal)}</span></div><h3>${esc(p.title)}</h3><p>${esc(p.note)}</p><div class="meta">DOI：<a href="${esc(hrefDOI(p.doi))}" target="_blank" rel="noopener" class="library-doi">${esc(p.doi)}</a>　|　首次在线：${fmt(p.online)}</div></div><div class="report-score">${p.score??'—'}<small>${p.score?'分 / 100':'待独立评分'}</small></div></article>`).join('');
 const fullText=r.full_markdown?`<details class="full-report"><summary>查看已发布的完整四章日报正文</summary><pre>${esc(r.full_markdown)}</pre></details>`:'';
 const aud=Object.keys(D.meta.modules).map(k=>`<tr><td>${k}</td><td>${esc(modName(k))}</td><td>${statusBadge(r.audit[k]?.status)}</td><td>${esc(r.audit[k]?.note||'无详细记录')}</td></tr>`).join('');
 $('#report-content').innerHTML=`<div class="report-hero"><div><span class="report-date">${esc(r.date)} · DAILY DIGEST</span><h2>肠肺轴医学文献日报 ${statusBadge(r.state)}</h2><p>${esc(r.intro)}</p></div><div class="report-kpis"><div class="report-kpi"><strong>${r.count}</strong><span>本次报告入选</span></div><div class="report-kpi"><strong>${r.index_updated?'已同步':'未同步'}</strong><span>主索引状态</span></div></div></div><div class="report-subheading"><h2>一、今日速览</h2><span class="muted small">${esc(r.type)}</span></div><section class="panel"><p style="margin:0;font-size:12px;color:#667f8d">${esc(r.intro)}</p></section><div class="report-subheading"><h2>二、入选文献</h2><span class="muted small">${r.highlights.length} 篇展示条目</span></div><div class="report-list">${h}</div><div class="report-footnote">${r.full_markdown?'下面包含经批准发布的日报正文；重要结论仍须核对原文。':'这是该日已保存日报的结构化摘要，不是自动任务的完整逐字全文。正式方法学判断请打开出版社/DOI核验。'}</div>${fullText}<section class="panel report-summary"><div class="report-subheading"><h2>三、综合总结</h2></div><p class="muted small">${esc(r.intro)}</p><h3>历史高相关及去重</h3><ul>${r.historical.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></section><section class="panel"><div class="report-subheading"><h2>四、检索与质量审计</h2>${statusBadge(r.state)}</div><div class="audit-table-wrap"><table class="audit-table"><thead><tr><th>模块</th><th>方向</th><th>状态</th><th>核查说明</th></tr></thead><tbody>${aud}</tbody></table></div><p class="report-footnote">${esc(r.quality_note)}</p></section>`;
}
function renderQuality(){
 $('#audit-state').innerHTML=`<span class="q-icon">◷</span><div><h2>${latest.date} 自动日报：${statusBadge(latest.state)}，不是完整质量验收</h2><p>${esc(latest.quality_note)} 本站通过明确标注延迟、未回写和未完成模块来避免误导。</p></div>`;
 $('#fullAudit').innerHTML=`<table class="audit-table"><thead><tr><th>模块</th><th>检索重点</th><th>验收状态</th><th>当日执行记录</th></tr></thead><tbody>${Object.keys(D.meta.modules).map(k=>`<tr><td>${k}</td><td>${esc(modName(k))}</td><td>${statusBadge(latest.audit[k]?.status)}</td><td>${esc(latest.audit[k]?.note)}</td></tr>`).join('')}</tbody></table>`;
 const gates=[['先读主历史索引','按DOI、PMID、标准化题名、预印本/正式版关系去重。'],['五模块真实执行','A模块中的天然/工程化AKK-EV与整菌检索不能互相替代。'],['核实首次在线日期','优先出版社和PubMed，不能把卷期日期或数据库重新索引算作新发表。'],['独立100分评分','不为凑Top10或候选数牺牲真实性和证据质量。'],['先交付，再尝试写回','Google Sheets写入失败不应阻断实际文献检索。']];
 $('#qaGates').innerHTML=gates.map(g=>`<div class="checkline"><span class="check-symbol">✓</span><div><strong>${esc(g[0])}</strong><p>${esc(g[1])}</p></div></div>`).join('');
}
function renderStrategy(){
 $('#strategyModules').innerHTML=Object.entries(D.meta.modules).map(([k,m])=>`<article class="module-card"><div class="module-head"><span class="big-letter">${k}</span><h3>${esc(m.title)}</h3></div><p>${esc(m.subtitle)}</p><div>${m.queries.map(q=>`<code class="query-chip">${esc(q)}</code>`).join('')}</div></article>`).join('');
 $('#scoringChart').innerHTML=D.meta.scoring.map(s=>`<div class="score-row"><span>${esc(s.name)}</span><div class="score-bar"><i style="width:${s.max}%"></i></div><b>${s.max}分</b></div>`).join('');
}
function openDetail(a){
 if(!a)return;
 const doi=hrefDOI(a.doi), pubmed=a.pmid&&/^\d+$/.test(a.pmid)?`https://pubmed.ncbi.nlm.nih.gov/${a.pmid}/`:'';
 const info=[['刊物',a.journal],['在线首发',fmt(a.online)],['历史收录',fmt(a.first_seen)],['原始轨道',a.track],['DOI',a.doi||'待核实'],['PMID',a.pmid||'待核实'],['2025 JIF',a.jif?(a.jif+' · '+a.jif_year):'未核实'],['JCR分区',a.jcr||'未核实'],['中科院分区',a.cas||'未核实'],['分区版本',a.cas_version||'未核实'],['指标来源状态',a.metric_source||'未核实']];
 $('#detailDrawer').innerHTML=`<div class="drawer-top"><span>INDEX RECORD · #${a.sheet_row}</span><button class="drawer-close" id="closeDrawer" aria-label="关闭">×</button></div><div class="library-labels">${badge(a)}<span class="pill amber">${esc(a.status||'状态待核')}</span></div><h2>${esc(nameCase(a.title))}</h2><dl class="drawer-info">${info.map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl><div class="drawer-warning">数据来自主索引快照。题名为历史索引的规范化版本；IF及分区可能来自不同来源、年份，实际使用前须点击来源核对。</div>${doi?`<a class="drawer-action" href="${esc(doi)}" target="_blank" rel="noopener">打开DOI原始页面 ↗</a>`:''}${pubmed?`<a class="drawer-action secondary" href="${esc(pubmed)}" target="_blank" rel="noopener">打开PubMed ↗</a>`:''}`;
 $('#drawerOverlay').hidden=false;$('#detailDrawer').hidden=false;document.body.style.overflow='hidden';
}
function closeDetail(){$('#drawerOverlay').hidden=true;$('#detailDrawer').hidden=true;document.body.style.overflow='';}
function exportCSV(){
 const cols=['title','doi','pmid','online','first_seen','module','track','journal','jif','jcr','cas'];
 const text=[cols.join(','),...filtered.map(a=>cols.map(k=>'"'+String(a[k]??'').replaceAll('"','""')+'"').join(','))].join('\r\n');
 const blob=new Blob(['\ufeff'+text],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='gutlung-literature-index.csv';document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);toast(`已导出 ${filtered.length} 条记录`);
}
function bind(){
 document.addEventListener('click',e=>{
  const go=e.target.closest('[data-go]'),nav=e.target.closest('[data-view]');if(go||nav){setView((go||nav).dataset.go||(go||nav).dataset.view);return}
  const save=e.target.closest('[data-save]');if(save){const key=save.dataset.save;if(saved.has(key))saved.delete(key);else saved.add(key);persistSaved();renderLibrary();toast(saved.has(key)?'已在本浏览器收藏':'已取消收藏');return}
  const pg=e.target.closest('[data-pg]');if(pg){libPage+=pg.dataset.pg==='next'?1:-1;renderLibrary();return}
  const card=e.target.closest('[data-doi], [data-row]');if(card){const a=card.dataset.row?D.articles.find(x=>x.sheet_row===Number(card.dataset.row)):byDOI.get((card.dataset.doi||'').toLowerCase());if(a)openDetail(a)}
 });
 $('#drawerOverlay').addEventListener('click',closeDetail);
 $('#detailDrawer').addEventListener('click',e=>{if(e.target.closest('#closeDrawer'))closeDetail()});
 document.addEventListener('keydown',e=>{if(e.key==='Escape')closeDetail()});
 $('#mobileMenu').addEventListener('click',()=>$('#sidebar').classList.toggle('open'));
 $('#searchInput').addEventListener('input',()=>{clearTimeout(searchDebounce);searchDebounce=setTimeout(()=>{libPage=1;renderLibrary()},130)});
 for(const x of ['moduleFilter','periodFilter','sortFilter'])$('#'+x).addEventListener('change',()=>{libPage=1;renderLibrary()});
 $('#clearFilters').addEventListener('click',()=>{$('#searchInput').value='';$('#moduleFilter').value='';$('#periodFilter').value='';$('#sortFilter').value='online';libPage=1;renderLibrary()});
 $('#reportSelect').addEventListener('change',e=>renderReport(e.target.value));
 $('#exportCsv').addEventListener('click',exportCSV);
}
renderOverview();renderReports();renderLibrary();renderQuality();renderStrategy();bind();
const hash=(location.hash||'').slice(1);if(['overview','reports','library','quality','strategy'].includes(hash))setView(hash);
})();
