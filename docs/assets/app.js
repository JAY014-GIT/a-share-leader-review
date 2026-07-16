\
const $ = s => document.querySelector(s);
const fmt = (v,d=2) => Number(v||0).toLocaleString("zh-CN",{minimumFractionDigits:d,maximumFractionDigits:d});
const cls = v => Number(v)>=0?"up":"down";
let manifest={reports:[]}, report=null, usingDemo=false;

async function getJSON(url){
  const r=await fetch(url+"?v="+Date.now(),{cache:"no-store"});
  if(!r.ok)throw new Error(`${r.status} ${r.statusText}`);
  return r.json();
}
function demo(){return JSON.parse($("#embedded-demo").textContent)}
async function init(){
  try{
    manifest=await getJSON("data/manifest.json");
    fillDates();
    const query=new URLSearchParams(location.search).get("date");
    await load(query||manifest.latest||manifest.reports?.[0]?.date);
  }catch(e){
    usingDemo=true;manifest={latest:"2026-07-16",reports:[{date:"2026-07-16"}]};fillDates();report=demo();render();
  }
}
function fillDates(){
  const sel=$("#dateSelect");
  sel.innerHTML=(manifest.reports||[]).map(x=>`<option value="${x.date}">${x.date} · ${x.stage||x.mode||""}</option>`).join("");
}
async function load(date){
  try{
    const item=(manifest.reports||[]).find(x=>x.date===date);
    report=await getJSON("data/"+(item?.path||`reports/${date}.json`));
    usingDemo=false;
  }catch(e){report=demo();usingDemo=true}
  $("#dateSelect").value=report.date;render();
}
function metric(label,value,sub,color=""){
  return `<div class="card metric"><label>${label}</label><strong class="${color}">${value}</strong><small>${sub||""}</small></div>`
}
function render(){
  const r=report,m=r.market||{},p=r.pools||{},c=r.cycle||{},rv=r.review||{};
  $("#mode").textContent=usingDemo?"示例模式":rv.mode||"规则复盘";
  $("#generated").textContent=`报告：${r.date} · ${r.generated_at||""}`;
  $("#providers").textContent=`数据源：${(r.providers||[]).join(" / ")||"—"}`;
  $("#warnings").innerHTML=(r.warnings||[]).map(x=>`<div class="warning">${x}</div>`).join("");
  $("#metrics").innerHTML=[
    metric("涨停",p.limit_up_count||0,`炸板 ${p.broken_count||0}`,"up"),
    metric("跌停",p.limit_down_count||0,"收盘口径可能因数据源不同而变化","down"),
    metric("连板",p.consecutive_count||0,`最高 ${p.max_board||0} 板`,"gold"),
    metric("封板率",`${fmt(p.seal_rate,1)}%`,"封板质量","blue"),
    metric("连板晋级率",`${fmt(p.promotion_rate,1)}%`,"依据前一交易日报告估算"),
    metric("成交额",`${fmt(m.turnover,2)}亿`,`上涨 ${m.up||0} / 下跌 ${m.down||0}`)
  ].join("");
  $("#gauge").style.setProperty("--score",c.score||0);$("#score").textContent=fmt(c.score,0);
  $("#stage").textContent=`${c.stage||"待判断"} · ${c.transition||""}`;
  $("#summary").textContent=rv.summary||"暂无复盘";
  const total=Math.max(1,(m.up||0)+(m.flat||0)+(m.down||0));
  $("#bu").style.width=(m.up||0)/total*100+"%";$("#bf").style.width=(m.flat||0)/total*100+"%";$("#bd").style.width=(m.down||0)/total*100+"%";
  $("#breadthLegend").innerHTML=`<span class="up">上涨 ${m.up||0}</span><span>平盘 ${m.flat||0}</span><span class="down">下跌 ${m.down||0}</span>`;
  $("#evidence").innerHTML=(c.evidence||rv.sentiment_cycle?.evidence||[]).map(x=>`<div class="review" style="margin-bottom:8px"><p>${x}</p></div>`).join("")||'<div class="empty">暂无</div>';

  $("#tiers").innerHTML=(r.ladder||[]).map(t=>`<div class="tier"><div class="tier-title">${t.label}<br><small>${t.count}只</small></div><div class="stocks">${(t.stocks||[]).map(s=>`<span class="stock"><b>${s.name}</b> · ${s.reason||s.theme||s.industry||"题材待补"}</span>`).join("")}</div></div>`).join("")||'<div class="empty">暂无梯队数据</div>';

  $("#sectorCards").innerHTML=(rv.main_lines||[]).slice(0,3).map((x,i)=>`<div class="card"><div class="hint">${x.position}</div><h3>${x.name}</h3><p class="sub">${x.evidence}</p><div class="callout">${x.sustainability}</div></div>`).join("")||'<div class="card empty">暂无主线结论</div>';
  $("#sectorRows").innerHTML=(r.sectors||[]).slice(0,20).map(x=>`<tr><td><b>${x.name}</b></td><td>${fmt(x.score,1)}</td><td>${x.limit_up_count}</td><td>${x.consecutive_count}</td><td>${x.max_board}</td><td>${(x.representatives||[]).join("、")}</td></tr>`).join("")||'<tr><td colspan="6" class="empty">暂无</td></tr>';

  $("#leaderRows").innerHTML=(r.leaders||[]).slice(0,20).map(x=>`<tr><td><b>${x.name}</b><br><span class="hint">${x.theme||x.industry||""}</span></td><td>${x.role}</td><td>${x.board_count}板</td><td>${x.reason||x.theme||"待补"}</td><td><div style="display:flex;gap:7px;align-items:center">${fmt(x.leader_score,1)}<span class="score"><i style="width:${x.leader_score}%"></i></span></div></td><td>${x.risk}</td></tr>`).join("")||'<tr><td colspan="6" class="empty">暂无</td></tr>';
  const neg=rv.negative_feedback||r.negative_feedback||[];
  $("#negativeRows").innerHTML=neg.map(x=>`<tr><td><b>${x.name}</b></td><td>${x.signal||x.reason}</td><td>${x.impact||x.previous_role||"关注次日反馈"}</td></tr>`).join("")||'<tr><td colspan="3" class="empty">暂无明显负反馈</td></tr>';

  $("#reviewMode").textContent=rv.mode||"";
  const blocks=[
    ["市场环境",rv.market_environment],
    ["情绪周期",`${rv.sentiment_cycle?.stage||c.stage||""}；${rv.sentiment_cycle?.transition||c.transition||""}`],
    ...((rv.main_lines||[]).map(x=>[`主线：${x.name}`,`${x.evidence}。持续性：${x.sustainability}`])),
    ...((rv.leader_analysis||[]).map(x=>[`龙头：${x.name}`,`${x.role}；逻辑：${x.logic}；强度：${x.strength}；风险：${x.risk}；次日条件：${x.tomorrow_condition}`]))
  ];
  $("#reviewGrid").innerHTML=blocks.filter(x=>x[1]).map(x=>`<div class="review"><h3>${x[0]}</h3><p>${x[1]}</p></div>`).join("");
  const tp=rv.tomorrow_plan||{};
  $("#timeline").innerHTML=[
    ["竞价",tp.auction],["开盘",tp.open],["参与模式",tp.participation],["回避",tp.avoid],["仓位",tp.position]
  ].map(x=>`<div class="step"><b>${x[0]}</b><div>${x[1]||"暂无"}</div></div>`).join("");

  loadNotes();renderHistory();
}
function chart(items,keys,names){
  const W=760,H=260,P={l:46,r:18,t:25,b:38},vals=items.flatMap(x=>keys.map(k=>Number(k.split(".").reduce((a,b)=>a?.[b],x)||0)));
  const max=Math.max(...vals,1),colors=["#ff6474","#35d7a5","#62aaff","#ffd16b"];
  const X=i=>P.l+(W-P.l-P.r)*(items.length===1?.5:i/(items.length-1)),Y=v=>H-P.b-(H-P.t-P.b)*Number(v||0)/max;
  const grids=[0,.25,.5,.75,1].map(q=>`<line x1="${P.l}" y1="${P.t+(H-P.t-P.b)*q}" x2="${W-P.r}" y2="${P.t+(H-P.t-P.b)*q}" stroke="#223b5d"/><text x="${P.l-8}" y="${P.t+(H-P.t-P.b)*q+4}" fill="#7890ae" font-size="10" text-anchor="end">${Math.round(max*(1-q))}</text>`).join("");
  const paths=keys.map((k,j)=>{const pts=items.map((x,i)=>`${X(i)},${Y(k.split(".").reduce((a,b)=>a?.[b],x))}`).join(" ");return `<polyline points="${pts}" fill="none" stroke="${colors[j]}" stroke-width="2.4"/>`}).join("");
  const ticks=items.map((x,i)=>i%Math.ceil(items.length/6)===0||i===items.length-1?`<text x="${X(i)}" y="${H-14}" fill="#7890ae" font-size="10" text-anchor="middle">${x.date.slice(5)}</text>`:"").join("");
  const legends=names.map((n,j)=>`<circle cx="${P.l+j*130}" cy="12" r="4" fill="${colors[j]}"/><text x="${P.l+9+j*130}" y="16" fill="#9eb5d2" font-size="11">${n}</text>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${grids}${paths}${ticks}${legends}</svg>`;
}
async function renderHistory(){
  let rows=[];
  try{
    const items=(manifest.reports||[]).slice().reverse().slice(-30);
    rows=await Promise.all(items.map(async x=>{try{return await getJSON("data/"+x.path)}catch(e){return x}}));
  }catch(e){}
  if(!rows.length)rows=[report];
  $("#limitChart").innerHTML=chart(rows,["pools.limit_up_count","pools.limit_down_count"],["涨停","跌停"]);
  $("#scoreChart").innerHTML=chart(rows,["cycle.score","pools.max_board"],["情绪分","最高板"]);
}
function noteKey(){return "leader-review-note-"+report.date}
function loadNotes(){const n=JSON.parse(localStorage.getItem(noteKey())||"{}");$("#marketNote").value=n.market||"";$("#planNote").value=n.plan||""}
function saveNotes(){localStorage.setItem(noteKey(),JSON.stringify({market:$("#marketNote").value,plan:$("#planNote").value}))}
$("#dateSelect").addEventListener("change",e=>load(e.target.value));
$("#reload").addEventListener("click",()=>load($("#dateSelect").value));
$("#export").addEventListener("click",()=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));a.download=`A股龙头复盘_${report.date}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)});
$("#marketNote").addEventListener("input",saveNotes);$("#planNote").addEventListener("input",saveNotes);
init();
