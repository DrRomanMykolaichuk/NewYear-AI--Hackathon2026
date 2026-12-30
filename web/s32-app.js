/* S3.2 live board: public run and private manual session, no demo fixtures. */
(function boot(){
  "use strict";
  const C=globalThis.DepartmentCore,M=globalThis.ManualCore,B=globalThis.ManualBoard,A=globalThis.DepartmentAccess,$=id=>document.getElementById(id);
  const copy={
    signIn:["Увійти через GitHub","Sign in with GitHub"],signOut:["Вийти","Sign out"],signOutRetry:["Повторити вихід","Retry sign out"],signedOut:["Ви вийшли із системи. Для продовження увійдіть через GitHub.","You have signed out. Sign in with GitHub to continue."],logoutUnknown:["Вихід не підтверджено сервером. Дані приховано; повторіть вихід.","Sign-out was not confirmed by the server. Data is hidden; retry sign out."],sessionChecking:["Перевірка сесії…","Checking session…"],confirmLogout:["Незбережені дії буде втрачено. Вийти?","Unsaved edits will be lost. Sign out?"],switchAccount:["Увійти іншим акаунтом","Sign in with another account"],heroKicker:["Єдиний простір управління","Shared management workspace"],heroTitle:["Віртуальна кафедра","Virtual Department"],heroText:["Ресурси · рішення · переговори","Resources · decisions · negotiations"],agreements:["Підтверджені угоди","Confirmed agreements"],changed:["Зміни відносно основи","Changes from baseline"],publishedC:["План C опубліковано","Plan C published"],unchanged:["Розподіл без змін","No allocation changes"],manualNav:["Мій план D","My plan D"],manualMode:["Режим спроби","Run mode"],standard:["Звичайний","Standard"],human_first:["Спочатку рішення людини","Human decision first"],standardDesc:["Плани A/B відкрито від початку. D — приватний до фіксації.","A/B visible initially. D remains private until publication."],humanDesc:["Спочатку власний D. A/B приховано до фіксації.","Create your D first. A/B stay hidden until publication."],readLatest:["Перечитати спільний стан","Read latest public state"],deadlineRisk:["Ризик зриву строку","Deadline risk"],overview:["Огляд","Overview"],catalogNav:["Сценарії","Scenarios"],analytics:["Аналітика планів","Plan analytics"],timeline:["Хронологія завдань","Task timeline"],matrix:["Матриця компетентностей","Competency matrix"],calendarNav:["Календар і наряди","Calendar & duty"],teamNav:["Команда","Team"],taskNav:["Завдання","Tasks"],negNav:["Переговори","Negotiations"],nav:["Навігація","Navigation"],startRun:["Створити спробу","Create run"],newRun:["Нова спроба","New run"],demoScenario:["Сценарій макета","Demo scenario"],demoDescription:["Еталонні знімки · без API та збереження","Reference snapshots · no API or persistence"],mockS2:["Макет S2","S2 demo"],catalogEmpty:["Каталог доступний, але підтримуваних сценаріїв немає.","Catalogue is available, but has no supported scenarios."],sourceMetrics:["Показники сервера · без перерахунку стратегій","Server metrics · no strategy recalculation"],sourceDemo:["Еталонні показники · синтетичний макет","Reference metrics · synthetic demo"],optional:["Додаткове","Optional"],required:["Пріоритетне","Priority"],due:["Строк","Due"],assigned:["Призначено","Assigned"],notAssigned:["Не призначено","Not assigned"],grantReady:["Грант готовий","Grant ready"],grantNotReady:["Грант не готовий","Grant not ready"],exams:["Екзамени E1–E3","Exams E1–E3"],grant:["Заявка G1–G3","Grant G1–G3"],course:["Дисципліна N1–N3","Course N1–N3"],science:["Дослідження S1–S3","Research S1–S3"],qualified:["Відповідність компетентностей","Qualified assignments"],overloaded:["Перевантажено","Overloaded"],eligibleYes:["Допуск","Eligible"],eligibleNo:["Немає допуску","Not eligible"],timelineDesc:["Строки й фактичні вікна призначень за знімком. Це не календарні дати.","Deadlines and assigned windows from the snapshot. These are not calendar dates."],matrixDesc:["Допуски з каталогу. ✓ — дозволено, — — не дозволено.","Catalogue eligibility. ✓ allowed, — not allowed."],selectedPlan:["Обраний план","Selected plan"],onTimePriority:["Пріоритетні вчасно","Priorities on time"],brand:["Віртуальна кафедра","Virtual Department"],subtitle:["Спільна дошка управлінських рішень","Shared decision-making board"],
    demo:["Макет · без збереження","Demo · no persistence"],live:["Режим HTTP API","HTTP API mode"],openDemo:["Відкрити макет","Open demo"],openLive:["Перейти до API","Open API mode"],
    language:["Мова","Language"],loading:["Завантаження даних…","Loading data…"],scenario:["Сценарій","Scenario"],choose:["Оберіть сценарій","Choose a scenario"],start:["Почати тиждень","Start week"],askHead:["Відкрийте посилання на спробу від завідувача.","Open a run link shared by the head."],
    error:["Не вдалося отримати дані","Unable to retrieve data"],retry:["Повторити читання","Retry reading"],checkCreate:["Статус створення невідомий. Не створюйте повторну спробу без перевірки у завідувача.","Creation status is unknown. Check with the head before creating another run."],login:["Потрібен вхід до спільної системи.","Sign in to the shared system."],forbidden:["Ваша роль не має дозволу на цю дію.","Your role does not permit this action."],notFound:["Спробу не знайдено. Перевірте посилання.","Run not found. Check the link."],unavailable:["Сервер недоступний. Реальні дані не замінено макетом.","Server unavailable. Live data has not been replaced by demo data."],invalid:["Сервер повернув дані не за контрактом v2.","Server response does not match the v2 contract."],generic:["Запит не виконано.","Request failed."],
    role:["Роль","Role"],head:["Начальник кафедри","Department head"],education:["Заступник начальника кафедри","Deputy department head"],researchRole:["Професор кафедри (експерт з наукової роботи)","Professor (research expert)"],run:["Спроба","Run"],revision:["Версія","Revision"],status:["Стан","Status"],open:["Відкрита","Open"],approved:["Затверджена","Approved"],presence:["Присутність","Presence"],none:["Немає","None"],notConnected:["Не підключено","Not connected"],deadline:["Найближчий строк: вікно","Earliest deadline: window"],priority:["Пріоритетні роботи","Priority tasks"],
    team:["Команда","Team"],people:["працівників","staff"],time:["Час","Time"],budget:["Бюджет","Budget"],ontime:["Вчасно","On time"],reserve:["резерв","remaining"],need:["потреба","required"],hour:["год","h"],unit:["од.","units"],deferred:["Відкладено","Deferred"],late:["Запізнення","Late"],teaching:["Навчання","Teaching"],research:["Наука","Research"],mentoring:["Консультації","Mentoring"],plans:["01 · Порівняйте стратегії","01 · Compare strategies"],board:["02 · Дошка завдань","02 · Task board"],staff:["03 · Команда кафедри","03 · Department team"],selected:["Обрано","Selected"],preview:["Переглянути","Preview"],plan:["План","Plan"],window:["Вікно","Window"],noTasks:["Без завдань","No tasks"],spread:["Розмах навантаження","Workload spread"],pp:["в.п.","pp"],competence:["Допустимі виконавці","Eligible staff"],source:["Пояснення сервера (оригінал)","Server explanation (original)"],noPlan:["Немає плану для перегляду.","No plan to preview."],
    negotiations:["04 · Переговори","04 · Negotiations"],chat:["Переговори зі співробітниками","Staff negotiations"],chatLater:["Приватна переговорна кімната начальника кафедри. На дошці — лише підсумок.","Private meeting room for the department head. Only the summary appears on the board."],recommend:["05 · Рекомендації та рішення","05 · Recommendations and decision"],positionsLater:["Заступниці рекомендують плани. Начальник кафедри затверджує один із них.","Deputies recommend plans. The head approves one of them."],notSubmitted:["Рекомендацію не подано.","No recommendation submitted."],final:["Остаточне рішення","Final decision"],notApproved:["Не затверджено","Not approved"],
    calendar:["06 · Академічний календар","06 · Academic calendar"],calendarDesc:["2026–2028 · інформаційний календар; модельні вікна не прив’язані до дат.","2026–2028 · reference calendar; model windows are not mapped to dates."],year:["Рік","Year"],month:["Місяць","Month"],day:["Обрана дата","Selected date"],duty:["07 · Графік нарядів","07 · Duty roster"],dutyDesc:["Синтетичний приклад · не фактичний графік. Не впливає на години, бюджет чи БД.","Synthetic example · not a real roster. Does not affect hours, budget or database."],dutyKind:["Адміністративне чергування (приклад)","Administrative duty (example)"],noDuty:["На обрану дату приклад наряду не заплановано.","No sample duty scheduled on the selected date."],showAll:["Графік на місяць","Monthly roster"],footer:["Academic Strategy Board · S7 · синтетичний календар і наряди. Дані спроби — лише з API у робочому режимі.","Academic Strategy Board · S7 · synthetic calendar and roster. In live mode, run data comes only from the API."]
  };
  let lang="uk";try{if(localStorage.getItem("department-language")==="en")lang="en"}catch{}
  const q=new URLSearchParams(location.search);
  if(!q.has("run")&&(location.protocol==="file:"||q.get("mode")==="mock")){const scenario=q.get("scenario");location.replace("./s3.1/index.html?mode=mock"+(C.ids.includes(scenario)?"&scenario="+encodeURIComponent(scenario):""));return}
  const api=C.api(fetch.bind(globalThis),{onDenied:denyAccess});
  let run=null,selected="A",role=null,catalog=[],busy=false,err=null,uncertain=false,chosenScenario="week-01",chosenMode="standard",session=null,generation=0,signedOut=false,logoutUnknown=false,loggingOut=false;
  let ui={task:null,staff:null,window:null,mobileStaff:null,base:"A",drag:null};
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
  const scName=s=>C.translate(s.title,lang);
  const staffName=p=>C.translate(p.name,lang);
  const taskName=p=>C.translate(p.title,lang);
  const statusKey=s=>s==="approved"?"approved":"open";
  const areas=[["teaching","#275fb6"],["research","#7952a1"],["mentoring","#207656"]];
  const chip=s=>`<span class="chip">${esc(s)}</span>`;
  const lab=globalThis.DecisionLab,L=globalThis.DecisionLabCore;
  const labLink=document.createElement("a");
  labLink.href="#decision-lab";labLink.dataset.needsRun="";
  $("nav").querySelector('[href="#negotiations"]').before(labLink);
  const decision=createDecisionPanel($("decision-form"),api,next=>{
    if(run?.run_id!==next.run_id||role!==next.my_role||run.revision>next.revision)return;
    if(session?.editable&&next.status==="open"){
      run=next;
      session.poll().catch(e=>denyAccess(e));
    }else if(session?.dirty&&next.status==="approved"){
      session.reconcileFixed(next);run=next;
    }else installRun(next);
    render();
  });
  function planName(p){if(lang==="en"&&p.plan_id==="D")return "My plan D";return C.translate(p.title,lang)}
  function planReason(p){
    if(lang==="en"&&p.plan_id==="D")return `Started from ${run.manual.source==="blank"?"an empty board":"a copy of "+run.manual.source}. Assigned ${p.assignments.length} of ${run.scenario.tasks.length} tasks.`;
    return C.translate(p.reason,lang)}
  function note(n){
    if(lang==="uk")return n.text;
    if(n.text==="Завідувач залишив завдання без виконавця.")return "The department head left this task unassigned.";
    if(n.text.startsWith("Завідувач призначив "))return n.text.replace("Завідувач призначив ","Assigned to ").replace("вікно ","window ").replace("Вчасно.","On time.").replace("Пізніше строку","Past the deadline");
    const tr={"Бюджет вичерпано.":"Budget exhausted.","P1 і P2 не мають вільних годин.":"P1 and P2 have no hours remaining.","P2: 0 год, P3: 2 год; потрібно 6.":"P2: 0 h, P3: 2 h; 6 h required.","P4: 2 год резерву; потрібно 4. Приймає P5.":"P4: 2 h remaining; 4 h required. P5 accepts."};
    const extra={"P4: 2 год резерву; потрібно 4. На відмові бюджет не списано.":"P4: 2 h remaining; 4 h required. No budget deducted on refusal.","P5 приймає R3: 4 год, 3 із 5 доступних од. Залишок бюджету 2.":"P5 accepts R3: 4 h, 3 of 5 available units. Budget remaining: 2."};return tr[n.text]??extra[n.text]??`${t("source")}: ${n.text}`;
  }
  function renderStatic(){
    if(!run||err||busy)DecisionGuide.reset();
    labLink.textContent=lang==="en"?"Decision Lab":"Лабораторія рішень";
    document.querySelector(".brand .eyebrow").textContent="Academic Strategy Board · S7";
    document.documentElement.lang=lang;document.title=t("brand")+" — S7";
    document.querySelectorAll("[data-i18n]").forEach(el=>el.textContent=t(el.dataset.i18n));
    document.querySelectorAll("[data-lang]").forEach(el=>el.setAttribute("aria-pressed",String(el.dataset.lang===lang)));
    text("mode",t("live"));$("switch-mode").textContent=t("openDemo");$("switch-mode").href="./s3.1/index.html?mode=mock";
    $("switch-mode").hidden=!A.permissions(role,run).authenticated||!!run||!!new URLSearchParams(location.search).get("run");
    const access=A.permissions(role,run),login=A.loginUrl(new URLSearchParams(location.search).get("run"));
    $("login-link").href=login;$("login-link").hidden=!!access.authenticated||busy||logoutUnknown;
    $("login-link").textContent=t(err?.status===403?"switchAccount":"signIn");
    $("logout-button").hidden=!(access.logout||logoutUnknown);$("logout-button").disabled=loggingOut||busy||!!session?.busy;
    $("logout-button").textContent=t(logoutUnknown?"signOutRetry":"signOut");
    $("account-role").hidden=!access.authenticated;$("account-role").textContent=access.authenticated?t("role")+": "+roleName(role):"";
    $("calendar-section").hidden=!access.authenticated;
    $("nav").hidden=!access.authenticated;
    $("platform-cover").classList.toggle("compact",!!run);
    $("new-run").hidden=!run||!access.authenticated||role!=="head";
    $("new-run").href=location.pathname;
    $("refresh-run").hidden=!run;
    $("refresh-run").disabled=busy||!!session?.busy;
    $("nav").querySelectorAll("[data-needs-run]").forEach(a=>a.hidden=!run||!!err||busy||(!run.plans_visible&&a.dataset.needsRun!=="manual"));
  }
  const storageKey="department.s61.pending";
  function pendingCreation(){
    try{return JSON.parse(sessionStorage.getItem(storageKey))}catch{return null}
  }
  function renderGate(){
    $("gate").hidden=!busy&&!err&&!!run&&!signedOut&&!logoutUnknown;
    $("dashboard").hidden=!A.permissions(role,run).authenticated||!run||!!err||busy||signedOut||logoutUnknown;
    if($("gate").hidden)return;
    $("gate-body").replaceChildren();
    const msg=document.createElement("p");
    if(busy)msg.textContent=t("sessionChecking");
    else if(logoutUnknown)msg.textContent=t("logoutUnknown");
    else if(signedOut)msg.textContent=t("signedOut");
    else if(err){
      const key=err.status===401?"login":err.status===403?"forbidden":err.status===404?"notFound":err.status===503||err.code==="network"?"unavailable":err.code==="invalid_response"?"invalid":"generic";
      msg.textContent=t("error")+(err.status?" · HTTP "+err.status:"")+": "+t(key)+(uncertain?" "+t("checkCreate"):"");
      if(err.code==="exercise_locked")msg.textContent=lang==="en"?"Exercise locked. Check the assigned mode, scenario and existing attempt.":"Вправу заблоковано. Перевірте призначений режим, сценарій та наявну спробу.";
      if(err.code==="invalid_weights")msg.textContent=lang==="en"?"Check the weights.":"Перевірте ваги оцінювання.";else if(err.status===422)msg.textContent=lang==="en"?"Check the request and exercise UUID.":"Перевірте параметри запиту та UUID вправи.";
    }else if(role!=="head")msg.textContent=t("askHead");
    else msg.textContent=t("choose");
    $("gate-body").append(msg);
    const op=pendingCreation();
    if(op&&!busy&&!run&&role==="head"&&!signedOut&&!logoutUnknown){
      const en=lang==="en";
      msg.textContent=[op.id,op.mode,err?.status?"HTTP "+err.status:"",
        en?"Check the previous attempt before starting again.":"Перевірте попередню спробу перед повторним створенням."].filter(Boolean).join(" · ");
      function button(label,fn){
        const btn=document.createElement("button");
        btn.type="button";btn.textContent=label;btn.onclick=fn;$("gate-body").append(btn);
      }
      button(en?"Recover attempt":"Відновити спробу",()=>create(op.id,op.mode,op,true));
      if(err?.status===404)button(en?"Retry same request":"Повторити той самий запит",()=>create(op.id,op.mode,op));
      button(en?"Forget request":"Забути запит",()=>{
        if(confirm(en?"The previous attempt may already exist. Continue?":"Попередня спроба вже може існувати. Забути ключ відновлення?")){
          sessionStorage.removeItem(storageKey);uncertain=false;err=null;render();
        }
      });
      return;
    }
    if(err&&!busy&&!uncertain&&!signedOut&&!logoutUnknown&&err.status!==401){const b=document.createElement("button");b.type="button";b.className="primary";b.textContent=t("retry");b.onclick=load;$("gate-body").append(b)}
    if(!busy&&!err&&!signedOut&&!logoutUnknown&&A.permissions(role,run).create){
      const select=document.createElement("select");select.id="scenario-select";select.setAttribute("aria-label",t("scenario"));
      const allowed=catalog.filter(s=>C.ids.includes(s.id));
      if(!allowed.length)msg.textContent=t("catalogEmpty");
      if(!allowed.some(s=>s.id===chosenScenario))chosenScenario=allowed[0]?.id??"";
      const list=document.createElement("div");list.className="catalog-grid";
      for(const s of allowed){const o=document.createElement("option");o.value=s.id;o.textContent=scName(s);select.append(o);const card=document.createElement("button");card.type="button";card.className="catalog-card";card.dataset.scenario=s.id;card.setAttribute("aria-pressed",String(s.id===chosenScenario));card.innerHTML=`<small>${esc(s.id)}</small><strong>${esc(scName(s))}</strong><span>${esc(C.translate(s.event,lang))}</span>`;card.onclick=()=>{chosenScenario=s.id;renderGate();$("gate-body").querySelector(`[data-scenario="${s.id}"]`)?.focus()};list.append(card)}
      select.value=chosenScenario;select.onchange=()=>{chosenScenario=select.value;renderGate();$("scenario-select")?.focus()};
      const b=document.createElement("button");b.className="primary";b.id="start-run";b.type="button";b.textContent=t("startRun");b.disabled=!allowed.length;b.onclick=()=>create(chosenScenario,chosenMode);
      const modeBox=document.createElement("fieldset");modeBox.className="run-modes";modeBox.innerHTML=`<legend>${esc(t("manualMode"))}</legend>${["standard","human_first"].map(m=>`<label class="mode-option"><input type="radio" name="run-mode" value="${m}" ${m===chosenMode?"checked":""}><span><strong>${esc(t(m))}</strong><small>${esc(t(m==="standard"?"standardDesc":"humanDesc"))}</small></span></label>`).join("")}`;
      modeBox.querySelectorAll("input").forEach(el=>el.onchange=()=>{if(el.checked)chosenMode=el.value});
      const exercise=document.createElement("input");
      exercise.id="exercise-id";exercise.placeholder=lang==="en"?"Exercise UUID (optional)":"UUID призначеної вправи (за наявності)";
      exercise.setAttribute("aria-label",exercise.placeholder);
      exercise.value=exerciseId;exercise.oninput=()=>{exerciseId=exercise.value.trim()};
      const weights=document.createElement("details");
      weights.hidden=!!exerciseId;
      weights.innerHTML=`<summary>${lang==="en"?"Custom weights":"Змінити ваги оцінювання"} · 45/25/15/15</summary>
        <div id="profile-fields">${L.keys.map((key,i)=>`<label>${(lang==="en"?["On time","Coverage","Budget reserve","Balance"]:["Своєчасність","Охоплення","Резерв бюджету","Баланс"])[i]}<input type="number" min="0" step="any" data-profile="${key}"></label>`).join("")}</div>`;
      weights.querySelectorAll("input").forEach(input=>{
        const k=input.dataset.profile;input.value=(profile??L.defaults)[k];
        input.oninput=()=>{profile={...(profile??L.defaults),[k]:input.value}};
      });
      exercise.addEventListener("input",()=>{weights.hidden=!!exerciseId});
      $("gate-body").append(list,select,modeBox,exercise,weights,b);
    }
  }
  function renderBoard(){
    globalThis.EventBoard?.mount(run,lang,denyAccess);
    if(!run)return;
    const s=run.scenario,known=s.id==="week-01";
    text("scenario-id",s.id+" · "+scName(s));text("scenario-title",C.translate(s.event,lang));
    text("scenario-info",`${t("deadline")} ${Math.min(...s.tasks.map(x=>x.due))} · ${t("priority")}: ${s.tasks.filter(x=>x.priority).length}`);
    text("role",`${t("role")}: ${roleName(run.my_role)} (${run.my_role})`);
    text("run-info",`${t("run")}: ${run.run_id} · ${t("revision")}: ${run.revision} · ${t("status")}: ${t(statusKey(run.status))}`);
    text("presence",`${t("presence")}: ${((run.active_roles??[]).map(roleName).join(", ")||t("none"))}`);
    B.mount($("manual-board"),{run,session,lang,ui,refresh:render});
    DecisionGuide.mount(run,lang,selected);
    $("published-board").hidden=!run.plans_visible;
    $("chat-link").hidden=!A.permissions(role,run).chat;
    if(!$("chat-link").hidden)$("chat-link").href="/chat?run="+encodeURIComponent(run.run_id);else $("chat-link").removeAttribute("href");
    if(!run.plans_visible){globalThis.BoardPolish?.apply(document,{run,session,plan:null,lang});}
    if(!run.plans_visible){clearPublished();return}
    const p=run.proposals.find(p=>p.plan_id===selected)??run.proposals[0];
    if(!p)return;
    selected=p.plan_id;
    const m=p.metrics,cap=C.capacity(s),used=C.used(m),totalHours=s.tasks.reduce((n,x)=>n+x.hours,0),totalCost=s.tasks.reduce((n,x)=>n+x.cost,0);
    $("metrics").innerHTML=[[t("team"),s.staff.length,t("people")],[t("time"),`${used}/${cap}`,`${t("reserve")} ${cap-used} ${t("hour")} · ${t("need")} ${totalHours}`],[t("budget"),`${m.spent}/${s.budget}`,`${t("reserve")} ${s.budget-m.spent} ${t("unit")} · ${t("need")} ${totalCost}`],[t("ontime"),`${m.priority_ontime}/${m.priority_total}`,`${t("deferred")} ${m.deferred.length} · ${t("late")} ${m.late.length}`]].map(([n,v,d])=>`<div class="metric"><small>${esc(n)}</small><strong>${esc(v)}</strong><small>${esc(d)}</small></div>`).join("");
    $("plans").innerHTML=run.proposals.map(o=>{
      const a=o.metrics;
      return `<button type="button" class="plan" data-plan="${esc(o.plan_id)}" aria-pressed="${o.plan_id===selected}"><div class="row"><span class="name">${esc(o.plan_id+" · "+planName(o))}</span><span class="sel">${esc(o.plan_id===selected?"✓ "+t("selected"):t("preview"))}</span></div><small>${esc(planReason(o))}</small><div class="plan-stats">${areas.map(([k])=>`<div><span>${esc(t(k))}</span><b>${esc(a.completed[k]??0)}/${s.tasks.filter(x=>x.area===k).length}</b></div>`).join("")}</div><div class="cost">${C.used(a)}/${cap} ${esc(t("hour"))} · ${a.spent}/${s.budget} ${esc(t("unit"))} · ${esc(t("deferred"))} ${a.deferred.length} · ${esc(t("late"))} ${a.late.length}</div><div class="plan-groups">${C.groupsFor(s.id).map(k=>`<span>${k}: ${esc(a.groups[k].ontime)}/${esc(a.groups[k].total)}</span>`).join("")}${s.id==="grant-01"?`<span class="${a.grant_ready?"good":"warn"}">${esc(t(a.grant_ready?"grantReady":"grantNotReady"))}</span>`:""}</div></button>`;
    }).join("");
    $("plans").querySelectorAll("button").forEach(b=>b.onclick=()=>{selected=b.dataset.plan;renderBoard();$("plans").querySelector(`[data-plan="${selected}"]`)?.focus()});
    text("summary",`${t("plan")} ${selected} · ${m.priority_ontime} ${t("ontime")} · ${m.deferred.length} ${t("deferred")}`);
    $("board").innerHTML=areas.map(([k,c])=>`<section class="lane" style="--category:${c}"><div class="row lane-header"><h3>${esc(t(k))}</h3>${chip(`${m.completed[k]??0}/${s.tasks.filter(x=>x.area===k).length}`)}</div>${s.tasks.filter(x=>x.area===k).map(x=>{
      const a=p.assignments.find(a=>a.task_id===x.id),late=m.late.includes(x.id),deferred=m.deferred.includes(x.id),state=deferred?t("deferred"):late?t("late"):t("ontime");
      return `<article class="task ${deferred?"deferred":late?"late":""} ${M.risk(s,p.assignments,x)?"task-risk":""}" data-task-status="${deferred?"deferred":late?"late":"ontime"}" data-task="${esc(x.id)}"><div class="row"><small>${esc(x.id)}</small><span class="status">${esc(state+(a?" · "+a.staff_id+" / "+t("window")+" "+a.window:""))}</span></div><h3>${esc(taskName(x,known))}</h3>${M.risk(s,p.assignments,x)?`<span class="risk-label">${esc(t("deadlineRisk"))}</span>`:""}<span class="task-priority ${x.priority?"":"optional"}">${esc(t(x.priority?"required":"optional"))}</span><small>${esc(x.hours)} ${esc(t("hour"))} · ${esc(x.cost)} ${esc(t("unit"))} · ${esc(t("due"))}: ${esc(t("window"))} ${esc(x.due)}</small><div class="muted">${esc(t("competence"))}: ${esc(x.eligible.join(", "))}</div>${(p.notes??[]).filter(n=>n.task_id===x.id).map(n=>`<p class="why">${n.staff_id?esc(n.staff_id)+" · ":""}${esc(note(n))}</p>`).join("")}</article>`;
    }).join("")}</section>`).join("");
    $("team").innerHTML=s.staff.map(x=>{
      const limit=C.total(x.capacity),h=C.total(m.hours[x.id]),percent=limit?100*h/limit:0;
      return `<article class="person" data-staff="${esc(x.id)}"><div class="staff-avatar"><img src="/assets/avatars/${esc(x.id)}.webp" width="44" height="44" alt="" loading="lazy"><small>${esc(x.id)}</small></div><h3>${esc(staffName(x,known))}</h3><div class="assignment">${esc(p.assignments.filter(a=>a.staff_id===x.id).map(a=>a.task_id+" / "+t("window")+" "+a.window).join(" · ")||t("noTasks"))}</div><strong>${h}/${limit} ${esc(t("hour"))}</strong><div class="bar" aria-hidden="true"><i style="width:${Math.max(0,Math.min(100,percent))}%"></i></div>${s.windows.map(w=>`<small class="window" data-window="${w}">${esc(t("window"))} ${esc(w)}: ${esc(m.hours[x.id][w])}/${esc(x.capacity[w])} ${esc(t("hour"))}</small>`).join("")}<small>${fmt(percent)}%</small></article>`;
    }).join("");
    text("balance",`${t("spread")}: ${fmt(m.spread_pp)} ${t("pp")}`);
    renderAnalysis(s,p);
    renderTimeline(s,p);
    renderMatrix(s,p);
    const negotiationLabels={explain_only:["Лише пояснення","Explanations only"],ready:["Готові","Ready"],discussing:["Обговорення","Discussing"],awaiting_confirmation:["Очікують підтвердження","Awaiting confirmation"],agreed:["Погоджено","Agreed"],no_agreement:["Без угоди","No agreement"]};
    const n=run.negotiation,c=run.proposals.find(p=>p.plan_id==="C"),base=run.proposals.find(p=>p.plan_id===n.base_plan_id);
    text("negotiation-status",(pair(negotiationLabels[n.status])||t("none"))+" · "+t("agreements")+": "+n.accepted_count);
    text("negotiation-summary",n.summary||"");
    $("negotiation-changes").replaceChildren();
    if(c&&base){
      const heading=document.createElement("h3");heading.textContent=t("publishedC")+" · "+t("changed")+" "+base.plan_id;$("negotiation-changes").append(heading);
      const list=document.createElement("ul");
      const slot=(q,id)=>{const a=q.assignments.find(x=>x.task_id===id);return a?a.staff_id+" · "+t("window")+" "+a.window:t("deferred")};
      for(const task of s.tasks){const before=slot(base,task.id),after=slot(c,task.id);if(before!==after){const item=document.createElement("li");item.textContent=task.id+" · "+taskName(task)+" : "+before+" → "+after;list.append(item)}}
      if(list.childElementCount)$("negotiation-changes").append(list);
      const reason=document.createElement("p");reason.textContent=c.reason;$("negotiation-changes").append(reason);
      for(const note of c.notes){const line=document.createElement("small");line.className="change-note";line.textContent=note.task_id+" · "+note.text;$("negotiation-changes").append(line)}
    }
    lab.mount($("decision-lab"),run,{lang,loadAnalysis:()=>api.analysis(run),previewAnalysis:w=>api.analysis(run,w)});
    decision.mount(run,lang,!!(session?.dirty||session?.busy||session?.conflict&&!session.conflict.match));
    $("public-comparison").innerHTML=B.table(run,run.proposals,lang);
    for(const r of ["education","research"]){
      const rec=Array.isArray(run.recommendations)?run.recommendations.find(x=>x.role===r):run.recommendations?.[r];
      text("rec-"+r,rec?`${rec.plan_id} · ${rec.reason}`:t("notSubmitted"));
    }
    text("final",run.result?`${t("final")}: ${run.result.plan_id} · ${run.result.reason}`:`${t("final")}: ${t("notApproved")}`);
    globalThis.BoardPolish?.apply(document,{run,session,plan:p,lang});
  }

  function renderAnalysis(s,p){
    const m=p.metrics,groups=C.groupsFor(s.id),labels={E:"exams",G:"grant",N:"course",S:"science"};
    text("analytics-source",t("sourceMetrics"));
    const ratio=(a,b)=>b?Math.max(0,Math.min(100,100*a/b)):0;
    const bar=(n,d,cls="")=>`<div class="bar ${cls}" aria-hidden="true"><i style="width:${ratio(n,d)}%"></i></div>`;
    $("group-metrics").innerHTML=groups.map(k=>`<article class="metric" data-group="${k}"><small>${esc(t(labels[k]))}</small><strong>${m.groups[k].ontime}/${m.groups[k].total}</strong>${bar(m.groups[k].ontime,m.groups[k].total)}<small>${esc(t("ontime"))}</small></article>`).join("")+
      (s.id==="grant-01"?`<article class="metric" id="grant-ready" data-ready="${m.grant_ready}"><small>${esc(t("grant"))}</small><h3 class="${m.grant_ready?"good":"warn"}">${esc(t(m.grant_ready?"grantReady":"grantNotReady"))}</h3><small>G1–G3 · ${esc(t("ontime"))}</small></article>`:"")+
      `<article class="metric"><small>${esc(t("qualified"))}</small><strong>${m.qualified_count}/${p.assignments.length}</strong><small>${esc(t("overloaded"))}: ${m.overloaded_count}</small></article>`;
    $("comparison").innerHTML=[["onTimePriority",x=>x.priority_ontime,x=>x.priority_total],["budget",x=>x.spent,()=>s.budget],["time",x=>C.used(x),()=>C.capacity(s)],["spread",x=>x.spread_pp,()=>100]].map(([key,num,den])=>`<article class="chart-card"><h3>${esc(t(key))}</h3>${run.proposals.map(o=>`<div class="chart-row"><div class="row"><small>${esc(o.plan_id)}</small><b>${fmt(num(o.metrics))}${key==="spread"?" "+t("pp"):"/"+fmt(den(o.metrics))}</b></div>${bar(num(o.metrics),den(o.metrics),o.plan_id==="B"?"bar-b":o.plan_id==="D"?"bar-d":o.plan_id==="C"?"bar-c":"")}</div>`).join("")}</article>`).join("");
  }
  function renderTimeline(s,p){
    $("timeline-grid").innerHTML=s.tasks.map(x=>{
      const a=p.assignments.find(v=>v.task_id===x.id),state=p.metrics.deferred.includes(x.id)?"deferred":p.metrics.late.includes(x.id)?"late":"ontime";
      return `<article class="time-row" data-timeline-task="${esc(x.id)}"><div class="time-label"><strong>${esc(x.id+" · "+taskName(x))}</strong><small>${esc(t(state))} · ${esc(t(x.priority?"required":"optional"))}</small></div><div class="time-slots" style="--windows:${s.windows.length}">${s.windows.map(w=>`<div class="time-slot ${a?.window===w?state:""}"><small>${esc(t("window"))} ${w}</small>${x.due===w?`<span class="deadline-marker">${esc(t("due"))}</span>`:""}${a?.window===w?`<b>${esc(a.staff_id)}</b>`:""}${!a&&w===s.windows[0]?`<small>${esc(t("notAssigned"))}</small>`:""}</div>`).join("")}</div></article>`;
    }).join("");
  }
  function renderMatrix(s,p){
    $("competency").innerHTML=`<table class="matrix-table"><thead><tr><th scope="col">${esc(t("taskNav"))}</th>${s.staff.map(x=>`<th scope="col" title="${esc(staffName(x))}">${esc(x.id)}</th>`).join("")}</tr></thead><tbody>${s.tasks.map(x=>`<tr><th scope="row" title="${esc(taskName(x))}">${esc(x.id)}${x.priority?"":"*"}</th>${s.staff.map(v=>{const ok=x.eligible.includes(v.id),assigned=p.assignments.some(a=>a.task_id===x.id&&a.staff_id===v.id);return `<td class="${assigned?"matrix-assigned":ok?"matrix-yes":"matrix-no"}" aria-label="${esc(t(ok?"eligibleYes":"eligibleNo")+(assigned?", "+t("assigned"):""))}">${ok?"✓":"—"}${assigned?" •":""}</td>`}).join("")}</tr>`).join("")}</tbody></table>`;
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
  function clearPublished(){
    lab.reset();decision.reset();
    for(const id of ["metrics","plans","group-metrics","comparison","board","timeline-grid","team","competency","negotiation-changes","public-comparison"]){$(id).replaceChildren()}
    for(const id of ["analytics-source","summary","balance","negotiation-status","negotiation-summary","rec-education","rec-research","final"])text(id,"");
  }
  function clearRun(){
    DecisionGuide.reset();
    globalThis.EventBoard?.reset();
    globalThis.BoardPolish?.reset();$("chat-link").hidden=true;$("chat-link").removeAttribute("href");session?.dispose();session=null;run=null;ui={task:null,staff:null,window:null,mobileStaff:null,base:"A",drag:null};selected="A";
    $("manual-board").replaceChildren();clearPublished();$("published-board").hidden=true;$("dashboard").hidden=true;
    for(const id of ["scenario-id","scenario-title","scenario-info","role","run-info","presence"])text(id,"");
  }
  function render(){renderStatic();renderGate();if(run&&!err&&!busy&&A.permissions(role,run).authenticated)renderBoard();if(A.permissions(role,run).authenticated)renderCalendar();else{for(const id of ["calendar-grid","roster","selected-date","day-duty"])$(id).replaceChildren()}}
  function denyAccess(error){
    ++generation;clearRun();role=null;catalog=[];busy=false;err=error;
    // Sign-out handles its own 401/403 result, but the protected DOM is cleared immediately.
    if(!loggingOut){signedOut=false;logoutUnknown=false;render()}
  }
  async function logout(){
    if(loggingOut||busy||session?.busy||(!A.permissions(role,run).logout&&!logoutUnknown))return;
    if(leavingDraft()&&!window.confirm(t("confirmLogout")))return;
    const seq=++generation;loggingOut=true;clearRun();role=null;catalog=[];signedOut=false;logoutUnknown=false;err=null;busy=true;render();
    try{await api.logout();signedOut=true}
    catch(e){if(e.status===401)signedOut=true;else{logoutUnknown=true;err=e}}
    finally{loggingOut=false;busy=false;render()}
  }
  function installRun(r){
    session?.dispose();session=null;run=r;role=r?.my_role??role;selected=r?.result?.plan_id??(r?.proposals.some(p=>p.plan_id==="C")?"C":r?.proposals[0]?.plan_id)??"A";
    if(r?.my_role==="head"&&r.status==="open"&&r.manual.status==="pending"){
      const current=new M.Session(r,api,x=>{if(session!==x)return;run=x.run;if(x.notice==="fixed")selected="D";
        const focus=document.activeElement?.id;
        const card=document.activeElement?.closest(".d-task")?.dataset.id;
        render();
        if(card&&document.activeElement===document.body){
          const target=Array.from($("manual-board").querySelectorAll(".d-task")).find(e=>e.dataset.id===card&&e.getClientRects().length&&!e.disabled);
          (target??$("d-task-select")??$("d-status"))?.focus({preventScroll:true});
        }
        if(focus&&$(focus)&&document.activeElement===document.body)$(focus).focus({preventScroll:true})});
      session=current;return current;
    }
    return null;
  }
  async function load(){
    if(busy||loggingOut||signedOut||logoutUnknown||leavingDraft())return;
    const seq=++generation;clearRun();role=null;catalog=[];busy=true;err=null;render();
    let pending=null;
    try{const x=await api.initial(new URLSearchParams(location.search).get("run"));if(seq!==generation)return;role=x.run?.my_role??x.role;catalog=x.scenarios??[];pending=installRun(x.run??null)}
    catch(e){if(seq!==generation)return;err=e;clearRun();role=null;catalog=[]}finally{if(seq===generation){busy=false;render()}}
    if(pending&&session===pending)await pending.load();
  }
  let exerciseId="",profile=null;
  async function create(id,mode,op=null,readOnly=false){
    if(busy||run||role!=="head"||!C.ids.includes(id)||!catalog.some(s=>s.id===id)||(uncertain&&!op))return;
    if(!op){
      if(pendingCreation()){render();return}
      try{
        const weights=exerciseId||!profile?undefined:Object.fromEntries(L.keys.map(k=>[k,profile[k]===""?NaN:Number(profile[k])]));
        if(weights&&!L.validWeights(weights)){alert(lang==="en"?"Enter four nonnegative weights with a positive sum.":"Вкажіть чотири невід’ємні ваги з додатною сумою.");return}
        op={id,mode,key:crypto.randomUUID(),exercise:exerciseId,weights};
        sessionStorage.setItem(storageKey,JSON.stringify(op));
      }catch{window.alert(lang==="en"?"Enable tab storage and use HTTPS.":"Дозвольте зберігання даних вкладки та відкрийте сайт через HTTPS.");return}
    }
    const seq=++generation;busy=true;err=null;render();
    let pending=null;
    try{const r=readOnly?await api.recoverCreation(op):await api.create(id,mode,op.key,op.exercise,op.weights);if(seq!==generation)return;if(r.my_role!==role){denyAccess(C.fail("forbidden",403));return}const u=new URL(location.href);u.searchParams.set("run",r.run_id);u.searchParams.delete("mode");u.searchParams.delete("scenario");history.replaceState(null,"",u);sessionStorage.removeItem(storageKey);uncertain=false;pending=installRun(r)}
    catch(e){if(seq!==generation)return;err=e;uncertain=readOnly||!e.status||e.status>=500||(e.status===409&&e.code!=="exercise_locked");
      if(!uncertain)sessionStorage.removeItem(storageKey);
      clearRun()}finally{if(seq===generation){busy=false;render()}}
    if(pending&&session===pending)await pending.load();
  }
  document.querySelectorAll("[data-lang]").forEach(b=>b.onclick=()=>{lang=b.dataset.lang;try{localStorage.setItem("department-language",lang)}catch{}render()});
  $("year").onchange=e=>{year=Number(e.target.value);renderCalendar()};
  $("month").onchange=e=>{month=Number(e.target.value);renderCalendar()};
  $("refresh-run").onclick=()=>{
    if(decision.pending())return syncBoard();
    if(session?.editable&&(session.dirty||session.conflict))return session.conflict?session.recover():syncBoard();
    if(session?.conflict?.terminal)return syncBoard();
    return load();
  };
  $("logout-button").onclick=logout;
  function leavingDraft(){
    return decision.pending()||session?.busy||(!session?.conflict?.match&&(session?.dirty||session?.conflict));
  }
  $("chat-link").onclick=e=>{if(decision.pending()){e.preventDefault();$("decision-reason")?.focus();window.alert(lang==="en"?"Finish the decision before leaving.":"Завершіть роботу з рішенням перед переходом.");return}if(leavingDraft()){e.preventDefault();$("manual-board").scrollIntoView({block:"start"});$("d-status")?.focus();window.alert(lang==="en"?"Save or reconcile the private draft before leaving the board.":"Збережіть або звірте приватну чернетку перед переходом до переговорів.")}};
  globalThis.addEventListener("beforeunload",e=>{if(leavingDraft()){e.preventDefault();e.returnValue=""}});
  globalThis.addEventListener("popstate",()=>{const id=new URLSearchParams(location.search).get("run");if((run?.run_id??null)!==id){if(leavingDraft()){location.reload();return}load()}});
  globalThis.addEventListener("pagehide",()=>{$("dashboard").hidden=true;$("task-detail").hidden=true});
  globalThis.addEventListener("pageshow",e=>{if(e.persisted){++generation;clearRun();role=null;catalog=[];busy=false;loggingOut=false;signedOut=false;logoutUnknown=false;err=null;load()}});
  globalThis.addEventListener("focus",()=>{if(document.visibilityState==="visible"&&!busy&&!loggingOut&&!signedOut&&!logoutUnknown&&A.permissions(role,run).authenticated){
    const prior=generation,priorRole=role;
    api.me().then(current=>{if(prior===generation&&current!==priorRole)denyAccess(C.fail("forbidden",403))}).catch(()=>{});
  }});
  function presence(r){
    if(r.run_id!==run?.run_id)return;
    run.active_roles=r.active_roles;
    text("presence",`${t("presence")}: ${(r.active_roles??[]).map(roleName).join(", ")||t("none")}`);
  }
  let pollSerial=0;
  async function syncBoard(){
    if(document.hidden||!run||busy||loggingOut||signedOut||logoutUnknown)return;
    const seq=generation,serial=++pollSerial;
    try{
      if(session?.editable){
        const current=session;
        const snapshot=await current.poll();
        if(snapshot&&session===current)presence(snapshot);
        return;
      }
      const r=await api.read(run.run_id);
      if(seq!==generation||serial!==pollSerial||!run)return;
      if(r.my_role!==role){denyAccess(C.fail("forbidden",403));return}
      presence(r);
      if(r.revision>run.revision){
        if(session?.conflict?.terminal){session.run=r;run=r}
        else {const choice=selected;installRun(r);if(r.proposals.some(p=>p.plan_id===choice))selected=choice}
        render();
      }
    }catch(e){if(seq===generation&&(e.status===401||e.status===403))denyAccess(e)}
  }
  setInterval(syncBoard,2000);
  document.addEventListener("visibilitychange",syncBoard);
  globalThis.addEventListener("focus",syncBoard);
  render();load();
})();
