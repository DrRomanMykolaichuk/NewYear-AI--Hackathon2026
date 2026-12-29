/* S3.2 manual board presentation. No access to demo fixtures. */
(function(){
  "use strict";
  const C=globalThis.DepartmentCore,M=globalThis.ManualCore;
  const copy={
    manualTitle:["Мій план D","My plan D"],modeLabel:["Режим спроби","Run mode"],standard:["Звичайний","Standard"],human_first:["Спочатку рішення людини","Human decision first"],
    standardDesc:["A/B доступні відразу; D — приватна чернетка до фіксації.","A/B visible immediately; D stays private until publication."],humanDesc:["A/B відкриються лише після фіксації власного D.","A/B unlock only after publishing your own D."],
    conditions:["Умови сценарію","Scenario conditions"],waiting:["Завідувач готує власне рішення. Плани агентів відкриються після фіксації D.","The head is preparing a decision. Agent plans unlock after D is published."],
    private:["Приватна чернетка D","Private draft D"],fixed:["План D зафіксовано; спроба залишається відкритою.","D is fixed; the run remains open."],pending:["План D ще не зафіксовано.","Plan D has not been published."],
    pool:["Нерозподілені","Unassigned"],staff:["Працівник","Staff member"],window:["Вікно","Window"],due:["Строк","Due"],hour:["год","h"],units:["од.","units"],teaching:["Навчання","Teaching"],research:["Наука","Research"],mentoring:["Консультації","Mentoring"],priority:["Пріоритетне","Priority"],optional:["Додаткове","Optional"],
    choose:["Оберіть картку","Select a task"],selectTask:["Завдання","Task"],assign:["Призначити","Assign"],move:["Призначити / перенести","Assign / move"],back:["Повернути в пул","Return to pool"],undo:["Скасувати останню дію","Undo last action"],clear:["Очистити","Clear"],copyA:["Копія A","Copy A"],copyB:["Копія B","Copy B"],save:["Зберегти чернетку","Save draft"],finalize:["Зафіксувати D","Publish D"],retry:["Повторити читання","Retry reading"],read:["Перечитати стан","Read latest state"],keep:["Звірено: залишити мої зміни","Reviewed: keep my changes"],remote:["Відкрити серверну версію","Use server version"],discard:["Закрити локальну копію","Dismiss local copy"],
    dirty:["Є незбережені зміни","Unsaved changes"],clean:["Збережена версія","Saved version"],version:["Версія чернетки","Draft revision"],runVersion:["Версія спроби","Run revision"],source:["Джерело","Source"],blank:["Порожня дошка","Blank board"],busy:["Запит до сервера…","Requesting server…"],preview:["Перевірено сервером, не збережено","Server-checked, not saved"],saved:["Чернетку збережено","Draft saved"],rebased:["Локальні зміни звірено; збережіть явно","Local changes reviewed; save explicitly"],
    confirmClear:["Очистити чернетку?","Clear the draft?"],confirmCopy:["Замінити чернетку копією плану?","Replace the draft with a plan copy?"],confirmFinal:["Фіксація D незворотна. Підтвердити?","Publishing D is irreversible. Confirm?"],confirmRemote:["Відкинути локальні зміни та відкрити серверну версію?","Discard local changes and use the server version?"],
    risk:["Ризик зриву строку","Deadline risk"],riskDesc:["Пріоритетне завдання не має вчасного місця за поточного розподілу. Це індикатор, а не прогноз календарного часу.","No on-time slot for this priority task in the current allocation. Advisory only, not a calendar-time forecast."],riskNone:["Немає виявленого ризику за поточними призначеннями","No detected risk in the current allocation"],
    ontime:["Можна, вчасно","Allowed, on time"],late:["Можна, із запізненням","Allowed, late"],deferred:["Відкладено","Deferred"],poolLabel:["Без призначення","Unassigned"],invalid_window:["Недопустиме вікно або виконавець","Invalid window or assignee"],unknown_id:["Невідоме завдання","Unknown task"],ineligible:["Немає допуску","Not eligible"],hours_exceeded:["Недостатньо годин","Insufficient hours"],budget_exceeded:["Недостатньо бюджету","Insufficient budget"],need:["Потрібно","Required"],free:["вільно","available"],invalid_input:["Недопустимі дані або джерело","Invalid input or source"],invalid_response:["Некоректна відповідь сервера","Invalid server response"],empty_plan:["Для фіксації потрібне хоча б одне призначення","At least one assignment is required"],forbidden:["Доступ лише завідувачу","Head only"],unauthenticated:["Потрібен вхід","Sign in required"],not_found:["Спробу не знайдено","Run not found"],stale_revision:["Версія спроби змінилася","Run revision changed"],stale_draft:["Версія чернетки змінилася","Draft revision changed"],manual_fixed:["D уже зафіксовано","D already published"],manual_required:["Спочатку зафіксуйте D","Publish D first"],mcp_unavailable:["Сервер недоступний. Макет не підставлено.","Server unavailable. No demo substituted."],network:["Зв’язок перервано","Connection interrupted"],metrics_mismatch:["Показники не збігаються","Metrics mismatch"],
    conflict:["Потрібна звірка версій. Локальну копію не перезаписано.","Version review required. Local copy has not been overwritten."],remote_fixed:["На сервері D вже зафіксовано. Локальні дії не будуть записані.","D is already published remotely. Local edits will not be saved."],
    comparison:["Порівняння планів","Plan comparison"],localDraft:["D · приватний перегляд","D · private preview"],published:["Опубліковані плани","Published plans"],spent:["Витрати","Spent"],remaining:["Залишок бюджету","Budget remaining"],time:["Використано годин","Hours used"],reserve:["Залишок годин","Hours remaining"],assigned:["Пріоритетних призначено","Priorities assigned"],timely:["Пріоритетних вчасно","Priorities on time"],lateList:["Запізнення","Late"],qualified:["Допущені призначення","Qualified assignments"],overloaded:["Перевантажені","Overloaded"],spread:["Розмах, в.п.","Spread, pp"],grant:["Грант готовий","Grant ready"],yes:["Так","Yes"],no:["Ні","No"],none:["Немає","None"],task:["Завдання","Task"],difference:["Зміни відносно","Changes relative to"],same:["Без змін","Unchanged"],base:["База порівняння","Comparison baseline"],hours:["Години за вікнами","Hours by window"],next:["Наступний етап S4","Next stage S4"],reference:["Об’єктивні обмеження. Остаточні показники — відповідь API.","Objective constraints. Official metrics come from the API."]
  };
  const tr=(key,lang)=>copy[key]?.[lang==="en"?1:0]??key;
  const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const group=s=>C.groupsFor(s.id);
  const label=(v,lang)=>C.translate(v,lang);
  const fmt=(x,lang)=>new Intl.NumberFormat(lang==="en"?"en-GB":"uk-UA",{maximumFractionDigits:1}).format(x);
  function stateText(v,lang){const t=k=>tr(k,lang);return t(v.code)+(Number.isFinite(v.need)?" · "+t("need")+" "+v.need+", "+t("free")+" "+v.free:"")}
  function card(s,t,a,lang,{selected=false,editable=false,atRisk=false}={}){
    const text=k=>tr(k,lang),status=a?(a.window>t.due?"late":"ontime"):"pool";
    const state=a?(status==="late"?text("late"):text("ontime")):text("poolLabel");
    return `<article class="d-card ${status} ${atRisk?"risk":""} ${selected?"is-selected":""}" data-task-card="${esc(t.id)}">
      <button type="button" class="d-task" data-action="select" data-id="${esc(t.id)}" draggable="${editable}" aria-pressed="${selected}" ${editable?"":"disabled"}><span class="d-task-id">${esc(t.id)} · ${esc(text(t.area))}</span><strong>${esc(label(t.title,lang))}</strong><small>${esc(text(t.priority?"priority":"optional"))} · ${t.hours} ${esc(text("hour"))} · ${t.cost} ${esc(text("units"))}</small><small>${esc(text("due"))}: ${esc(text("window"))} ${t.due} · ${esc(t.eligible.join(", "))}</small><small class="d-state">${esc(state)}${a?" · "+esc(a.staff_id)+" / "+a.window:""}</small>${atRisk?`<span class="risk-label">${esc(text("risk"))}</span>`:""}</button></article>`;
  }
  function table(run,plans,lang,base="A"){
    const s=run.scenario,t=k=>tr(k,lang),title=p=>p.plan_id==="draft"?t("localDraft"):p.plan_id;
    if(!plans.length)return "";
    const rows=[["spent",p=>p.metrics.spent+"/"+s.budget],["remaining",p=>s.budget-p.metrics.spent],["time",p=>C.used(p.metrics)+"/"+C.capacity(s)],["reserve",p=>C.capacity(s)-C.used(p.metrics)],...["teaching","research","mentoring"].map(k=>[k,p=>p.metrics.completed[k]]),["assigned",p=>p.metrics.priority_assigned+"/"+p.metrics.priority_total],["timely",p=>p.metrics.priority_ontime+"/"+p.metrics.priority_total],["lateList",p=>p.metrics.late.join(", ")||t("none")],["deferred",p=>p.metrics.deferred.join(", ")||t("none")],["qualified",p=>p.metrics.qualified_count+"/"+p.assignments.length],["overloaded",p=>p.metrics.overloaded_count],["spread",p=>fmt(p.metrics.spread_pp,lang)],...group(s).map(k=>[k,p=>p.metrics.groups[k].ontime+"/"+p.metrics.groups[k].total]),...(s.id==="grant-01"?[["grant",p=>t(p.metrics.grant_ready?"yes":"no")]]:[]),...s.staff.flatMap(p=>s.windows.map(w=>[p.id+" · "+t("window")+" "+w,q=>q.metrics.hours[p.id][w]+"/"+p.capacity[w]]))];
    const b=plans.find(p=>p.plan_id===base),d=plans.find(p=>["D","draft"].includes(p.plan_id));
    const cell=(p,id)=>{const a=p.assignments.find(x=>x.task_id===id);return a?a.staff_id+" · "+t("window")+" "+a.window:t("deferred")};
    const header=`<thead><tr><th scope="col">${esc(t("task"))}</th>${plans.map(p=>`<th scope="col">${esc(title(p))}</th>`).join("")}</tr></thead>`;
    return `<div class="d-comparison"><h3>${esc(t("comparison"))}</h3><div class="d-table-wrap" tabindex="0"><table class="d-table">${header}<tbody>${rows.map(([key,val])=>`<tr><th scope="row">${esc(t(key))}</th>${plans.map(p=>`<td>${esc(val(p))}</td>`).join("")}</tr>`).join("")}</tbody></table></div><h3>${esc(t("task"))}${b&&d?" · "+esc(t("difference"))+" "+esc(b.plan_id):""}</h3>${b&&d?`<label>${esc(t("base"))} <select id="compare-base"><option value="A" ${base==="A"?"selected":""}>A</option><option value="B" ${base==="B"?"selected":""}>B</option></select></label>`:""}<div class="d-table-wrap" tabindex="0"><table class="d-table">${header}<tbody>${s.tasks.map(x=>`<tr><th scope="row" title="${esc(label(x.title,lang))}">${esc(x.id)}${x.priority?"":"*"}</th>${plans.map(p=>`<td class="${b&&d&&p===d&&cell(d,x.id)!==cell(b,x.id)?"d-difference":""}">${esc(cell(p,x.id))}</td>`).join("")}</tr>`).join("")}</tbody></table></div></div>`;
  }
  function mount(root,{run,session,lang,ui,refresh}){
    const s=run.scenario,t=k=>tr(k,lang),x=session,local=x?.local,m=x?.metrics,editing=!!x?.ready,own=run.my_role==="head",pending=run.manual.status==="pending",visible=run.plans_visible;
    const taskId=ui.task&&s.tasks.some(t=>t.id===ui.task)?ui.task:null;
    const btn=(action,key,enabled=true,cls="")=>`<button type="button" class="d-btn ${cls}" data-action="${action}" ${enabled?"":"disabled"}>${esc(t(key))}</button>`;
    const msg=x?.error?stateText(x.error,lang):x?.notice? t(x.notice):"";
    const base=ui.base==="B"?"B":"A";
    const conditions=`<div class="d-conditions"><div><small>${esc(t("time"))}</small><strong>${C.capacity(s)} ${esc(t("hour"))}</strong></div><div><small>${esc(t("remaining"))}</small><strong>${s.budget} ${esc(t("units"))}</strong></div><div><small>${esc(t("assigned"))}</small><strong>${s.tasks.filter(t=>t.priority).length}</strong></div></div>`;
    const header=`<div class="row"><div><div class="eyebrow">S3.2</div><h2>${esc(t("manualTitle"))}</h2></div><span class="chip">${esc(t(run.mode))}</span></div><p class="muted">${esc(t(run.mode==="human_first"?"humanDesc":"standardDesc"))}</p>`;
    let body="";
    if(!own||!pending){
      body+=`<p class="d-info">${esc(t(!pending?"fixed":!visible?"waiting":"pending"))}</p>`;
      if(!visible){body+=conditions+`<h3>${esc(t("conditions"))}</h3><div class="d-public-staff">${s.staff.map(p=>`<article><b>${esc(p.id)} · ${esc(label(p.name,lang))}</b><small>${s.windows.map(w=>esc(t("window"))+" "+w+": "+p.capacity[w]+" "+esc(t("hour"))).join(" · ")}</small></article>`).join("")}</div><div class="d-public-tasks">${s.tasks.map(v=>card(s,v,null,lang)).join("")}</div>`;}
      if(x?.conflict?.terminal&&own&&local)body+=`<div class="d-conflict"><p>${esc(t("remote_fixed"))}</p><pre>${esc(JSON.stringify(local.assignments,null,2))}</pre>${btn("discard","discard",!x.busy)}</div>`;
      if(visible&&run.manual.status==="fixed")body+=table(run,run.proposals,lang,base);
      root.innerHTML=header+body;
    }else if(!local){
      root.innerHTML=header+`<div class="d-info" role="status">${esc(x?.busy?t("busy"):msg||t("reference"))}</div>`+conditions+(x?.conflict?btn("recover","read",!x.busy):btn("load","retry",!x?.busy));
    }else{
      const riskIds=s.tasks.filter(v=>M.risk(s,local.assignments,v)).map(v=>v.id);
      const planned=local.assignments,cap=C.capacity(s),used=C.used(m),riskBlock=`<div class="d-risk ${riskIds.length?"active":""}" role="status"><strong>${esc(riskIds.length?t("risk")+": "+riskIds.join(", "):t("riskNone"))}</strong><small>${esc(t("riskDesc"))}</small></div>`;
      const metrics=`<div class="metrics d-metrics">${[[t("time"),used+"/"+cap,t("reserve")+" "+(cap-used)],[t("spent"),m.spent+"/"+s.budget,t("remaining")+" "+(s.budget-m.spent)],[t("timely"),m.priority_ontime+"/"+m.priority_total,t("assigned")+" "+m.priority_assigned+"/"+m.priority_total],[t("spread"),fmt(m.spread_pp,lang),t("lateList")+" "+m.late.length+" · "+t("deferred")+" "+m.deferred.length]].map(([k,v,d])=>`<div class="metric"><small>${esc(k)}</small><strong>${esc(v)}</strong><small>${esc(d)}</small></div>`).join("")}</div>`;
      const row=(v,a)=>card(s,v,a,lang,{editable:editing,selected:v.id===taskId,atRisk:riskIds.includes(v.id)});
      const targets=(id,w)=>taskId?M.target(s,planned,taskId,id,w):null;
      const cls=v=>v?(v.ok?v.code==="late"?"target-late":"target-good":"target-bad"):"";
      const desc=v=>v?stateText(v,lang):t("choose");
      const staffId=ui.staff&&s.staff.some(p=>p.id===ui.staff)?ui.staff:s.staff[0].id;
      const window=s.windows.includes(ui.window)?ui.window:s.windows[0];
      const choice=taskId?M.target(s,planned,taskId,staffId,window):null;
      const onMobile=ui.mobileStaff&&s.staff.some(p=>p.id===ui.mobileStaff)?ui.mobileStaff:s.staff[0].id;
      const pool=`<section class="d-lane d-pool" data-drop="pool"><h3>${esc(t("pool"))} · ${s.tasks.length-planned.length}</h3>${s.tasks.filter(v=>!planned.some(a=>a.task_id===v.id)).map(v=>row(v,null)).join("")}</section>`;
      const staff=s.staff.map(p=>`<section class="d-lane d-person ${onMobile===p.id?"d-mobile-active":""}" data-person="${esc(p.id)}"><h3>${esc(p.id)}</h3><small class="d-person-name">${esc(label(p.name,lang))}</small>${s.windows.map(w=>{const v=targets(p.id,w);return `<div class="d-drop ${cls(v)}" data-drop="staff" data-staff="${esc(p.id)}" data-window="${w}"><div class="d-zone-head"><b>${esc(t("window"))} ${w}</b><small>${m.hours[p.id][w]}/${p.capacity[w]} ${esc(t("hour"))}</small></div><button type="button" class="d-target" data-action="target" data-staff="${esc(p.id)}" data-window="${w}" ${editing&&taskId?"":"disabled"}>${esc(desc(v))}</button>${planned.filter(a=>a.staff_id===p.id&&a.window===w).map(a=>row(s.tasks.find(v=>v.id===a.task_id),a)).join("")}</div>`}).join("")}</section>`).join("");
      const toolbar=`<div class="d-toolbar"><label>${esc(t("selectTask"))}<select id="d-task-select" ${editing?"":"disabled"}><option value="">${esc(t("choose"))}</option>${s.tasks.map(v=>`<option value="${esc(v.id)}" ${v.id===taskId?"selected":""}>${esc(v.id+" · "+label(v.title,lang))}</option>`).join("")}</select></label><label>${esc(t("staff"))}<select id="d-staff-select" ${editing?"":"disabled"}>${s.staff.map(p=>`<option value="${esc(p.id)}" ${p.id===staffId?"selected":""}>${esc(p.id)}</option>`).join("")}</select></label><label>${esc(t("window"))}<select id="d-window-select" ${editing?"":"disabled"}>${s.windows.map(w=>`<option value="${w}" ${w===window?"selected":""}>${w}</option>`).join("")}</select></label>${btn("assign","move",editing&&!!taskId,"primary")}${btn("pool","back",editing&&!!taskId&&planned.some(a=>a.task_id===taskId))}<span class="d-target-feedback ${cls(choice)}">${esc(desc(choice))}</span></div>`;
      const controls=`<div class="d-actions">${visible&&run.mode==="standard"?btn("copyA","copyA",editing)+btn("copyB","copyB",editing):""}${btn("undo","undo",editing&&x.history.length>0)}${btn("clear","clear",editing)}${btn("save","save",x.canSave,"primary")}${btn("finalize","finalize",x.canCommit,"primary")}</div>`;
      const conflict=x.conflict?`<div class="d-conflict" role="alert"><strong>${esc(t("conflict"))}</strong>${x.conflict.remote?`<p>${esc(t("version"))}: ${x.saved.draft_revision} → ${x.conflict.remote.draft_revision}</p><div class="d-conflict-grid"><div><b>${esc(t("localDraft"))}</b><pre>${esc(JSON.stringify(local.assignments,null,2))}</pre></div><div><b>${esc(t("remote"))}</b><pre>${esc(JSON.stringify(x.conflict.remote.assignments,null,2))}</pre></div></div>${btn("keep","keep",!x.busy)}${btn("remote","remote",!x.busy)}`:`${btn("recover","read",!x.busy)}`}</div>`:"";
      const draft={plan_id:"draft",assignments:planned,metrics:m};
      body=header+`<div class="row d-version"><span class="chip ${x.dirty?"mock":""}">${esc(t(x.dirty?"dirty":"clean"))}</span><small>${esc(t("private"))} · ${esc(t("runVersion"))} ${run.revision} · ${esc(t("version"))} ${x.saved.draft_revision} · ${esc(t("source"))}: ${esc(t(local.source))}</small></div><p class="d-status ${x.error?"error":""}" role="status" aria-live="polite" id="d-status">${esc(x.busy?t("busy"):msg||t("reference"))}</p>`+metrics+riskBlock+toolbar+`<label class="d-mobile-picker">${esc(t("staff"))}<select id="d-mobile-staff">${s.staff.map(p=>`<option value="${esc(p.id)}" ${p.id===onMobile?"selected":""}>${esc(p.id+" · "+label(p.name,lang))}</option>`).join("")}</select></label><div class="d-board">${pool}${staff}</div>`+controls+conflict+(visible?table(run,[...run.proposals,draft],lang,base):"");
      root.innerHTML=body;
    }
    const selectTask=id=>{ui.task=id||null;refresh();if(id)root.querySelector('[data-action="select"][data-id="'+id+'"]')?.focus()};
    const move=async(id,p,w)=>{if(!x?.ready||!id)return;ui.task=id;await x.move(id,p,w);root.querySelector('[data-action="select"][data-id="'+id+'"]')?.focus()};
    root.onclick=async e=>{
      const b=e.target.closest("[data-action]");if(!b||b.disabled)return;const a=b.dataset.action;
      if(a==="select"){selectTask(b.dataset.id);return}
      if(a==="assign"){await move(ui.task,root.querySelector("#d-staff-select").value,Number(root.querySelector("#d-window-select").value));return}
      if(a==="target"){await move(ui.task,b.dataset.staff,Number(b.dataset.window));return}
      if(a==="pool"){await move(ui.task,null,null);return}
      if(!x)return;
      if(a==="load")await x.load();
      else if(a==="recover")await x.recover();
      else if(a==="undo")await x.undo();
      else if(a==="clear"&&confirm(t("confirmClear")))await x.reset("blank");
      else if((a==="copyA"||a==="copyB")&&confirm(t("confirmCopy")))await x.reset(a.slice(-1));
      else if(a==="save")await x.save();
      else if(a==="finalize"&&confirm(t("confirmFinal")+"\n"+t("lateList")+": "+(x.metrics.late.join(", ")||t("none"))+"\n"+t("deferred")+": "+(x.metrics.deferred.join(", ")||t("none"))))await x.finalize();
      else if(a==="keep")await x.keepLocal();
      else if(a==="remote"&&confirm(t("confirmRemote")))x.useRemote();
      else if(a==="discard")x.discardTerminal();
    };
    root.onchange=e=>{const id=e.target.id,v=e.target.value;if(id==="d-task-select"){ui.task=v||null;refresh();root.querySelector("#d-task-select")?.focus()}else if(id==="d-staff-select"){ui.staff=v;refresh();root.querySelector("#d-staff-select")?.focus()}else if(id==="d-window-select"){ui.window=Number(v);refresh();root.querySelector("#d-window-select")?.focus()}else if(id==="d-mobile-staff"){ui.mobileStaff=v;refresh();root.querySelector("#d-mobile-staff")?.focus()}else if(id==="compare-base"){ui.base=v;refresh();root.querySelector("#compare-base")?.focus()}};
    root.ondragstart=e=>{const b=e.target.closest("[data-action=select]");if(!b||!x?.ready){e.preventDefault();return}ui.drag=b.dataset.id;e.dataTransfer.setData("text/plain",ui.drag);e.dataTransfer.effectAllowed="move";root.querySelectorAll("[data-drop=staff]").forEach(z=>{const v=M.target(s,x.local.assignments,ui.drag,z.dataset.staff,Number(z.dataset.window));z.classList.remove("target-good","target-late","target-bad");z.classList.add(v.ok?v.code==="late"?"target-late":"target-good":"target-bad");z.querySelector(".d-target").textContent=stateText(v,lang)})};
    root.ondragover=e=>{if(x?.ready&&ui.drag&&e.target.closest("[data-drop]")){e.preventDefault();e.dataTransfer.dropEffect="move"}};
    root.ondrop=async e=>{const zone=e.target.closest("[data-drop]");if(!zone||!x?.ready||!ui.drag)return;e.preventDefault();const id=ui.drag;ui.drag=null;await move(id,zone.dataset.drop==="pool"?null:zone.dataset.staff,Number(zone.dataset.window));refresh()};
    root.ondragend=()=>{ui.drag=null;refresh()};
  }
  globalThis.ManualBoard={mount,tr,table};
})();
