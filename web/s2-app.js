/* S2: UI, bilingual calendar and illustrative roster */
(function boot(){
  "use strict";
  const C=globalThis.DepartmentCore,$=id=>document.getElementById(id);
  const copy={
    brand:["Віртуальна кафедра","Virtual Department"],subtitle:["Спільна дошка управлінських рішень","Shared decision-making board"],
    demo:["Макет · без збереження","Demo · no persistence"],live:["Режим HTTP API","HTTP API mode"],openDemo:["Відкрити макет","Open demo"],openLive:["Перейти до API","Open API mode"],
    language:["Мова","Language"],loading:["Завантаження даних…","Loading data…"],scenario:["Сценарій","Scenario"],choose:["Оберіть сценарій","Choose a scenario"],start:["Почати тиждень","Start week"],askHead:["Відкрийте посилання на спробу від завідувача.","Open a run link shared by the head."],
    error:["Не вдалося отримати дані","Unable to retrieve data"],retry:["Повторити читання","Retry reading"],checkCreate:["Статус створення невідомий. Не створюйте повторну спробу без перевірки у завідувача.","Creation status is unknown. Check with the head before creating another run."],login:["Потрібен вхід до спільної системи.","Sign in to the shared system."],forbidden:["Ваша роль не має дозволу на цю дію.","Your role does not permit this action."],notFound:["Спробу не знайдено. Перевірте посилання.","Run not found. Check the link."],unavailable:["Сервер недоступний. Реальні дані не замінено макетом.","Server unavailable. Live data has not been replaced by demo data."],invalid:["Сервер повернув дані не за контрактом v2.","Server response does not match the v2 contract."],generic:["Запит не виконано.","Request failed."],
    role:["Роль","Role"],head:["Завідувач","Department head"],education:["Навчальна робота","Education"],researchRole:["Наукова робота","Research"],run:["Спроба","Run"],revision:["Версія","Revision"],status:["Стан","Status"],open:["Відкрита","Open"],approved:["Затверджена","Approved"],presence:["Присутність","Presence"],none:["Немає","None"],notConnected:["Не підключено","Not connected"],deadline:["Найближчий строк: вікно","Earliest deadline: window"],priority:["Пріоритетні роботи","Priority tasks"],
    team:["Команда","Team"],people:["працівників","staff"],time:["Час","Time"],budget:["Бюджет","Budget"],ontime:["Вчасно","On time"],reserve:["резерв","remaining"],need:["потреба","required"],hour:["год","h"],unit:["од.","units"],deferred:["Відкладено","Deferred"],late:["Запізнення","Late"],teaching:["Навчання","Teaching"],research:["Наука","Research"],mentoring:["Консультації","Mentoring"],plans:["01 · Порівняйте стратегії","01 · Compare strategies"],board:["02 · Дошка завдань","02 · Task board"],staff:["03 · Команда кафедри","03 · Department team"],selected:["Обрано","Selected"],preview:["Переглянути","Preview"],plan:["План","Plan"],window:["Вікно","Window"],noTasks:["Без завдань","No tasks"],spread:["Розмах навантаження","Workload spread"],pp:["в.п.","pp"],competence:["Допустимі виконавці","Eligible staff"],source:["Пояснення сервера (оригінал)","Server explanation (original)"],noPlan:["Немає плану для перегляду.","No plan to preview."],
    negotiations:["04 · Переговори","04 · Negotiations"],chat:["Переговори зі співробітниками","Staff negotiations"],chatLater:["Перехід до чату — S4; приватні репліки тут не відображаються.","Chat link — S4; private messages are not displayed here."],recommend:["05 · Рекомендації та рішення","05 · Recommendations and decision"],positionsLater:["Зміна рекомендацій та затвердження — S6.","Editing recommendations and approval — S6."],notSubmitted:["Рекомендацію не подано.","No recommendation submitted."],final:["Остаточне рішення","Final decision"],notApproved:["Не затверджено","Not approved"],
    calendar:["06 · Академічний календар","06 · Academic calendar"],calendarDesc:["2026–2028 · інформаційний календар; модельні вікна не прив’язані до дат.","2026–2028 · reference calendar; model windows are not mapped to dates."],year:["Рік","Year"],month:["Місяць","Month"],day:["Обрана дата","Selected date"],duty:["07 · Графік нарядів","07 · Duty roster"],dutyDesc:["Синтетичний приклад · не фактичний графік. Не впливає на години, бюджет чи БД.","Synthetic example · not a real roster. Does not affect hours, budget or database."],dutyKind:["Адміністративне чергування (приклад)","Administrative duty (example)"],noDuty:["На обрану дату приклад наряду не заплановано.","No sample duty scheduled on the selected date."],showAll:["Графік на місяць","Monthly roster"],footer:["Academic Strategy Board · S2 · синтетичний календар і наряди. Дані спроби — лише з API у робочому режимі.","Academic Strategy Board · S2 · synthetic calendar and roster. In live mode, run data comes only from the API."]
  };
  let lang="uk";try{if(localStorage.getItem("department-language")==="en")lang="en"}catch{}
  const q=new URLSearchParams(location.search);
  const mock=!q.has("run")&&(location.protocol==="file:"||q.get("mode")==="mock");
  const api=C.api(fetch.bind(globalThis));
  let run=mock?C.fixture():null,selected="A",role=run?.my_role??null,catalog=[],busy=false,err=null,uncertain=false;
  let year=2027,month=0,day=1;
  const t=k=>copy[k]?.[lang==="en"?1:0]??k;
  const pair=p=>p?.[lang==="en"?1:0];
  const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const roleName=r=>t(r==="research"?"researchRole":r??"none");
  const fmt=n=>new Intl.NumberFormat(lang==="en"?"en-GB":"uk-UA",{maximumFractionDigits:1}).format(n);
  const localizedDate=(y,m,d)=>new Intl.DateTimeFormat(lang==="en"?"en-GB":"uk-UA",{dateStyle:"long",timeZone:"UTC"}).format(new Date(Date.UTC(y,m,d)));
  const monthName=(y,m)=>new Intl.DateTimeFormat(lang==="en"?"en-GB":"uk-UA",{month:"long",timeZone:"UTC"}).format(new Date(Date.UTC(y,m,1)));
  const text=(id,value)=>{$(id).textContent=value};
  const translateExact=(value,entry)=>lang==="en"&&entry&&value===entry[0]?entry[1]:value;
  const scName=s=>translateExact(s.title,C.scenarios[s.id]);
  const staffName=(p,known=true)=>known?translateExact(p.name,C.staffNames.find(x=>x[0]===p.id)?.slice(1,3)):p.name;
  const taskName=(p,known)=>known?translateExact(p.title,C.rows.find(x=>x[0]===p.id)?.slice(1,3)):p.title;
  const statusKey=s=>s==="approved"?"approved":"open";
  const areas=[["teaching","#275fb6"],["research","#7952a1"],["mentoring","#207656"]];
  const chip=s=>`<span class="chip">${esc(s)}</span>`;
  function planName(p){return run?.scenario.id==="week-01"?translateExact(p.title,C.names[p.plan_id]):p.title}
  function planReason(p){return run?.scenario.id==="week-01"?translateExact(p.reason,C.reasons[p.plan_id]):p.reason}
  function note(n){
    if(lang==="uk")return n.text;
    const tr={"Бюджет вичерпано.":"Budget exhausted.","P1 і P2 не мають вільних годин.":"P1 and P2 have no hours remaining.","P2: 0 год, P3: 2 год; потрібно 6.":"P2: 0 h, P3: 2 h; 6 h required.","P4: 2 год резерву; потрібно 4. Приймає P5.":"P4: 2 h remaining; 4 h required. P5 accepts."};
    const extra={"P4: 2 год резерву; потрібно 4. На відмові бюджет не списано.":"P4: 2 h remaining; 4 h required. No budget deducted on refusal.","P5 приймає R3: 4 год, 3 із 5 доступних од. Залишок бюджету 2.":"P5 accepts R3: 4 h, 3 of 5 available units. Budget remaining: 2."};return tr[n.text]??extra[n.text]??`${t("source")}: ${n.text}`;
  }
  function renderStatic(){
    document.documentElement.lang=lang;document.title=t("brand")+" — S2";
    document.querySelectorAll("[data-i18n]").forEach(el=>el.textContent=t(el.dataset.i18n));
    document.querySelectorAll("[data-lang]").forEach(el=>el.setAttribute("aria-pressed",String(el.dataset.lang===lang)));
    text("mode",t(mock?"demo":"live"));$("mode").classList.toggle("mock",mock);
    $("switch-mode").textContent=t(mock?"openLive":"openDemo");$("switch-mode").hidden=location.protocol==="file:"||q.has("run")||new URLSearchParams(location.search).has("run");
    $("switch-mode").href=mock?"?mode=live":"?mode=mock";
  }
  function renderGate(){
    $("gate").hidden=mock||(!busy&&!err&&!!run);
    $("dashboard").hidden=!run||(!mock&&(!!err||busy));
    if($("gate").hidden)return;
    $("gate-body").replaceChildren();
    const msg=document.createElement("p");
    if(busy)msg.textContent=t("loading");
    else if(err){
      const key=err.status===401?"login":err.status===403?"forbidden":err.status===404?"notFound":err.status===503||err.code==="network"?"unavailable":err.code==="invalid_response"?"invalid":"generic";
      msg.textContent=t("error")+(err.status?" · HTTP "+err.status:"")+": "+t(key)+(uncertain?" "+t("checkCreate"):"");
    }else if(role!=="head")msg.textContent=t("askHead");
    else msg.textContent=t("choose");
    $("gate-body").append(msg);
    if(err&&!busy&&!uncertain){const b=document.createElement("button");b.type="button";b.className="primary";b.textContent=t("retry");b.onclick=load;$("gate-body").append(b)}
    if(!busy&&!err&&role==="head"&&!run){
      const select=document.createElement("select");select.id="scenario-select";select.setAttribute("aria-label",t("scenario"));
      const allowed=catalog.filter(s=>s.id==="week-01");
      if(!allowed.length)msg.textContent=lang==="en"?"Control week is not available in the server catalogue.":"Контрольний тиждень відсутній у каталозі сервера.";
      for(const s of allowed){const o=document.createElement("option");o.value=s.id;o.textContent=scName(s);select.append(o)}
      const b=document.createElement("button");b.className="primary";b.type="button";b.textContent=t("start");b.disabled=!allowed.length;b.onclick=()=>create(select.value);$("gate-body").append(select,b);
    }
  }
  function renderBoard(){
    if(!run)return;
    const s=run.scenario,known=s.id==="week-01",p=run.proposals.find(p=>p.plan_id===selected)??run.proposals[0];
    if(!p){text("summary",t("noPlan"));return}
    selected=p.plan_id;
    const m=p.metrics,cap=C.capacity(s),used=C.used(m),totalHours=s.tasks.reduce((n,x)=>n+x.hours,0),totalCost=s.tasks.reduce((n,x)=>n+x.cost,0);
    text("scenario-id",s.id+" · "+scName(s));text("scenario-title",known?translateExact(s.event,C.event):s.event);
    text("scenario-info",`${t("deadline")} ${Math.min(...s.tasks.map(x=>x.due))} · ${t("priority")}: ${s.tasks.filter(x=>x.priority).length}`);
    text("role",`${t("role")}: ${roleName(run.my_role)} (${run.my_role})`);
    text("run-info",`${t("run")}: ${run.run_id} · ${t("revision")}: ${run.revision} · ${t("status")}: ${t(statusKey(run.status))}`);
    text("presence",`${t("presence")}: ${mock?t("notConnected"):((run.active_roles??[]).map(roleName).join(", ")||t("none"))}`);
    $("metrics").innerHTML=[[t("team"),s.staff.length,t("people")],[t("time"),`${used}/${cap}`,`${t("reserve")} ${cap-used} ${t("hour")} · ${t("need")} ${totalHours}`],[t("budget"),`${m.spent}/${s.budget}`,`${t("reserve")} ${s.budget-m.spent} ${t("unit")} · ${t("need")} ${totalCost}`],[t("ontime"),`${m.priority_ontime}/${m.priority_total}`,`${t("deferred")} ${m.deferred.length} · ${t("late")} ${m.late.length}`]].map(([n,v,d])=>`<div class="metric"><small>${esc(n)}</small><strong>${esc(v)}</strong><small>${esc(d)}</small></div>`).join("");
    $("plans").innerHTML=run.proposals.map(o=>{
      const a=o.metrics;
      return `<button type="button" class="plan" data-plan="${esc(o.plan_id)}" aria-pressed="${o.plan_id===selected}"><div class="row"><span class="name">${esc(o.plan_id+" · "+planName(o))}</span><span class="sel">${esc(o.plan_id===selected?"✓ "+t("selected"):t("preview"))}</span></div><small>${esc(planReason(o))}</small><div class="plan-stats">${areas.map(([k])=>`<div><span>${esc(t(k))}</span><b>${esc(a.completed[k]??0)}/${s.tasks.filter(x=>x.area===k).length}</b></div>`).join("")}</div><div class="cost">${C.used(a)}/${cap} ${esc(t("hour"))} · ${a.spent}/${s.budget} ${esc(t("unit"))} · ${esc(t("deferred"))} ${a.deferred.length} · ${esc(t("late"))} ${a.late.length}</div></button>`;
    }).join("");
    $("plans").querySelectorAll("button").forEach(b=>b.onclick=()=>{selected=b.dataset.plan;renderBoard();$("plans").querySelector(`[data-plan="${selected}"]`)?.focus()});
    text("summary",`${t("plan")} ${selected} · ${m.priority_ontime} ${t("ontime")} · ${m.deferred.length} ${t("deferred")}`);
    $("board").innerHTML=areas.map(([k,c])=>`<section class="lane" style="--category:${c}"><div class="row lane-header"><h3>${esc(t(k))}</h3>${chip(`${m.completed[k]??0}/${s.tasks.filter(x=>x.area===k).length}`)}</div>${s.tasks.filter(x=>x.area===k).map(x=>{
      const a=p.assignments.find(a=>a.task_id===x.id),late=m.late.includes(x.id),deferred=m.deferred.includes(x.id),state=deferred?t("deferred"):late?t("late"):t("ontime");
      return `<article class="task ${deferred||late?"deferred":""}" data-task="${esc(x.id)}"><div class="row"><small>${esc(x.id)}</small><span class="status">${esc(state+(a?" · "+a.staff_id:""))}</span></div><h3>${esc(taskName(x,known))}</h3><small>${esc(x.hours)} ${esc(t("hour"))} · ${esc(x.cost)} ${esc(t("unit"))} · ${esc(t("window"))} ${esc(x.due)}</small><div class="muted">${esc(t("competence"))}: ${esc(x.eligible.join(", "))}</div>${(p.notes??[]).filter(n=>n.task_id===x.id).map(n=>`<p class="why">${esc(note(n))}</p>`).join("")}</article>`;
    }).join("")}</section>`).join("");
    $("team").innerHTML=s.staff.map(x=>{
      const limit=C.total(x.capacity),h=C.total(m.hours[x.id]),percent=limit?100*h/limit:0;
      return `<article class="person" data-staff="${esc(x.id)}"><small>${esc(x.id)}</small><h3>${esc(staffName(x,known))}</h3><div class="assignment">${esc(p.assignments.filter(a=>a.staff_id===x.id).map(a=>a.task_id).join(" · ")||t("noTasks"))}</div><strong>${h}/${limit} ${esc(t("hour"))}</strong><div class="bar" aria-hidden="true"><i style="width:${Math.max(0,Math.min(100,percent))}%"></i></div>${s.windows.map(w=>`<small class="window">${esc(t("window"))} ${esc(w)}: ${esc(m.hours[x.id][w])}/${esc(x.capacity[w])} ${esc(t("hour"))}</small>`).join("")}<small>${fmt(percent)}%</small></article>`;
    }).join("");
    text("balance",`${t("spread")}: ${fmt(m.spread_pp)} ${t("pp")}`);
    const negotiationLabels={explain_only:["Лише пояснення","Explanations only"],ready:["Готові","Ready"],discussing:["Обговорення","Discussing"],awaiting_confirmation:["Очікують підтвердження","Awaiting confirmation"],agreed:["Погоджено","Agreed"],no_agreement:["Без угоди","No agreement"]};
    text("negotiation-status",mock?t("notConnected"):(run.negotiation?.summary||pair(negotiationLabels[run.negotiation?.status])||t("none")));
    for(const r of ["education","research"]){
      const rec=Array.isArray(run.recommendations)?run.recommendations.find(x=>x.role===r):run.recommendations?.[r];
      text("rec-"+r,rec?`${rec.plan_id} · ${rec.reason}`:t("notSubmitted"));
    }
    text("final",run.result?`${t("final")}: ${run.result.plan_id} · ${run.result.reason}`:`${t("final")}: ${t("notApproved")}`);
  }
  function renderCalendar(){
    $("year").innerHTML=[2026,2027,2028].map(y=>`<option value="${y}">${y}</option>`).join("");$("year").value=String(year);
    $("month").innerHTML=Array.from({length:12},(_,m)=>`<option value="${m}">${esc(monthName(year,m))}</option>`).join("");$("month").value=String(month);
    const {days,offset}=C.monthInfo(year,month),schedule=C.roster(year,month);
    day=Math.max(1,Math.min(day,days));
    const weekdays=lang==="en"?["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]:["Пн","Вт","Ср","Чт","Пт","Сб","Нд"];
    $("calendar-grid").innerHTML=weekdays.map(w=>`<span class="weekday">${w}</span>`).join("")+"<span></span>".repeat(offset)+Array.from({length:days},(_,i)=>{
      const d=i+1,has=schedule.some(a=>a.day===d);
      return `<button type="button" class="date ${has?"has-duty":""}" data-day="${d}" aria-pressed="${d===day}" aria-label="${esc(localizedDate(year,month,d)+(has?", "+t("dutyKind"):""))}">${d}${has?'<i aria-hidden="true"></i>':""}</button>`;
    }).join("");
    $("calendar-grid").querySelectorAll("button").forEach(b=>b.onclick=()=>{day=Number(b.dataset.day);renderCalendar();$("calendar-grid").querySelector(`[data-day="${day}"]`)?.focus()});
    text("selected-date",`${t("day")}: ${localizedDate(year,month,day)}`);
    const current=schedule.find(a=>a.day===day);
    const name=id=>{const a=C.staffNames.find(x=>x[0]===id);return lang==="en"?a[2]:a[1]};
    text("day-duty",current?`${name(current.id)} · ${t("dutyKind")}`:t("noDuty"));
    $("roster").innerHTML=schedule.map(a=>`<div class="roster-row ${a.day===day?"active":""}"><div><strong>${esc(localizedDate(year,month,a.day))}</strong><small>${esc(t("dutyKind"))}</small></div><span>${esc(a.id+" · "+name(a.id))}</span></div>`).join("");
  }
  function render(){renderStatic();renderGate();if(run&&!err)renderBoard();renderCalendar()}
  async function load(){
    if(mock||busy)return;busy=true;err=null;renderGate();
    try{const x=await api.initial(new URLSearchParams(location.search).get("run"));run=x.run??null;role=run?.my_role??x.role;catalog=x.scenarios??[];selected=run?.result?.plan_id??run?.proposals[0]?.plan_id??"A"}
    catch(e){err=e;run=null}finally{busy=false;render()}
  }
  async function create(id){
    if(mock||busy||role!=="head"||id!=="week-01"||uncertain)return;busy=true;err=null;renderGate();
    try{const r=await api.create(id);const u=new URL(location.href);u.searchParams.set("run",r.run_id);u.searchParams.delete("mode");history.replaceState(null,"",u);run=r;role=r.my_role;selected=r.proposals[0].plan_id}
    catch(e){err=e;uncertain=!e.status||e.status>=500}finally{busy=false;render()}
  }
  document.querySelectorAll("[data-lang]").forEach(b=>b.onclick=()=>{lang=b.dataset.lang;try{localStorage.setItem("department-language",lang)}catch{}render()});
  $("year").onchange=e=>{year=Number(e.target.value);renderCalendar()};
  $("month").onchange=e=>{month=Number(e.target.value);renderCalendar()};
  render();if(!mock)load();
})();
