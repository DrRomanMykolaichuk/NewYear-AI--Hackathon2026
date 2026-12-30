/* Read-only views of public run snapshots. Never retain drafts or chat. */
const DecisionGuide=(()=>{
  const tools=document.getElementById("guide-tools");
  const panel=document.createElement("dialog");
  panel.id="guide-panel";
  panel.setAttribute("aria-labelledby","guide-title");
  document.body.append(panel);
  let run,lang,selected,mode,step,target,ownsScreen=false;
  const history=[];
  const t=(ua,en)=>lang==="en"?en:ua;
  const names=()=>({
    tour:t("Цифровий екскурсовод","Guided tour"),
    show:t("Презентація","Presentation"),
    history:t("Історія рішень","Decision history"),
    report:t("Картка керівника","Leader’s report"),
    help:t("Центр допомоги","Help centre")
  });
  const esc=x=>String(x??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const plan=id=>t("План ","Plan ")+esc(id);
  const scenario=()=>esc(DepartmentCore.translate(run.scenario.event,lang));
  const plans=()=>DecisionLabCore.plans(run);
  const fmt=n=>n.toLocaleString(t("uk-UA","en-GB"),{maximumFractionDigits:1});
  function close(){
    target?.classList.remove("guide-target");
    target=null;
    mode=null;
    panel.close();
    panel.replaceChildren();
    if(ownsScreen&&document.fullscreenElement===document.documentElement)
      document.exitFullscreen().catch(()=>{});
    ownsScreen=false;
  }
  function reset(){
    close();
    run=null;
    history.length=0;
    tools.replaceChildren();
    tools.hidden=true;
  }
  function record(){
    const snapshot={
      ids:plans().map(p=>p.plan_id),
      agreements:run.negotiation.accepted_count,
      status:run.negotiation.status,
      positions:run.recommendations.map(({role,plan_id,reason})=>({role,plan_id,reason})),
      final:run.result&&{id:run.result.plan_id,reason:run.result.reason}
    };
    const prev=history.at(-1);
    if(prev&&JSON.stringify(prev.data)===JSON.stringify(snapshot))return;
    history.push({revision:run.revision,time:new Date(),data:snapshot});
    if(history.length>100)history.shift();
  }
  function timeline(){
    const states={
      ready:t("Готові","Ready"),explain_only:t("Лише пояснення","Explanations only"),
      discussing:t("Обговорення","Discussion"),awaiting_confirmation:t("Очікування підтвердження","Awaiting confirmation"),
      agreed:t("Досягнуто згоди","Agreement"),no_agreement:t("Без згоди","No agreement")
    };
    return '<p>'+t("Останні 100 змін, видимих у цій вкладці. Час отримання за годинником пристрою. Перезавантаження очищає історію.","Up to 100 changes seen in this tab. Times reflect receipt on this device. Reloading clears history.")+'</p>'+
      history.map(({revision,time,data:d},i)=>{
        const prev=history[i-1]?.data;
        const label=!prev?t("Початковий стан","Initial snapshot"):
          d.final?t("Затверджено","Approved")+" · "+plan(d.final.id):
          d.ids.join()!==prev.ids.join()?t("Оновлено плани","Plans updated"):
          JSON.stringify(d.positions)!==JSON.stringify(prev.positions)?t("Змінено рекомендації","Recommendations updated"):
          t("Переговори","Negotiations");
        return `<details ${i===history.length-1?"open":""}><summary>${time.toLocaleTimeString(t("uk-UA","en-GB"))} · v${revision} · ${label}</summary>
          <p>${t("Опубліковані плани","Published plans")} · ${d.ids.map(esc).join(", ")}</p>
          <p>${states[d.status]||esc(d.status)} · ${t("Підтверджено угод","Agreements")}: ${d.agreements}</p>
          ${d.positions.map(p=>`<p>${p.role==="education"?t("Навчання","Teaching"):t("Наука","Research")} · ${plan(p.plan_id)} — ${esc(p.reason)}</p>`).join("")}
          ${d.final?`<strong>${plan(d.final.id)} · ${esc(d.final.reason)}</strong>`:""}</details>`;
      }).join("");
  }
  function report(){
    const p=plans().find(p=>p.plan_id===(run.result?.plan_id??selected))??plans()[0];
    const m=p.metrics;
    const labels={
      ontime:t("Пріоритетні вчасно","Priorities on time"),
      coverage:t("Пріоритетні призначено","Priorities assigned"),
      reserve:t("Резерв бюджету","Budget reserve"),
      qualified:t("Відповідність компетентностей","Qualified assignments")
    };
    const tiles=DecisionLabCore.metrics(run.scenario,p).filter(x=>labels[x.id]).map(x=>
      `<article>${labels[x.id]}<h3>${x.pct===null?t("Не застосовується","Not applicable"):fmt(x.n)+" / "+fmt(x.d)}</h3>
      ${x.pct===null?"":`<progress aria-label="${labels[x.id]}" value="${Math.max(0,x.pct)}" max="100"></progress>`}</article>`).join("");
    return `<h2>${plan(p.plan_id)} · ${run.result?t("Затверджено","Approved"):t("Попередній перегляд","Preview")}</h2>
      <p>${scenario()}</p>${run.result&&mode!=="show"?`<p>${esc(run.result.reason)}</p>`:""}
      <div class="tiles">${tiles}</div>
      <p class="warn">${t("Із запізненням","Late")} · ${m.late.length}　${t("Відкладено","Deferred")} · ${m.deferred.length}</p>
      <p class="${m.overloaded_count?"over":""}">${t("Перевантажено працівників","Overloaded staff")} · ${m.overloaded_count}　${t("Розмах навантаження","Workload spread")} · ${fmt(m.spread_pp)} ${t("в. п.","pp")}</p>`;
  }
  function help(){
    return `<h3>${t("Кольори лабораторії","Lab colours")}</h3>
      <div class="tiles">${[
        ["mint","✓",t("М’ятний · успішне виконання","Mint · success")],
        ["gold","!",t("Бурштиновий · ризик","Amber · risk")],
        ["red","↑",t("Кораловий · перевантаження","Coral · overload")],
        ["lilac","⇄",t("Лавандовий · альтернатива","Lavender · alternative")]
      ].map(([color,sign,label])=>`<article style="color:var(--${color})">${sign} ${label}</article>`).join("")}</div>
      <details open><summary>${t("Як читати показники","Reading the metrics")}</summary>
      <p>${t("Призначені завдання мають виконавця. Вчасні також вкладаються у визначене вікно. Відкладені залишилися без призначення. Відповідність показує частку призначень із потрібними компетентностями.","Assigned tasks have an owner. On-time tasks also meet their deadline window. Deferred tasks have no assignment. Qualification measures assignments matching the required skills.")}</p>
      <p>${t("Резерв — невитрачена частина бюджету. Розмах — різниця між найбільшим і найменшим завантаженням працівників у відсоткових пунктах. Менший розмах означає рівномірніший розподіл.","Reserve is the unspent budget. Spread is the gap between highest and lowest staff utilisation in percentage points. A smaller gap indicates a more even distribution.")}</p></details>
      <details><summary>${t("Як формується бал","How scoring works")}</summary>
      <p>${t("У лабораторії відкрийте профіль оцінювання. Сервер зважує своєчасність і охоплення пріоритетних завдань, резерв бюджету та баланс навантаження. Бал дорівнює сумі зважених значень від 0 до 1, помноженій на 100. За нульового знаменника критерій пропускають і перераховують ваги решти. Недопустимий план не отримує бала.","Open the evaluation profile in the lab. The server weights priority timeliness, priority coverage, budget reserve and workload balance. The weighted sum of values from 0 to 1 is multiplied by 100. A zero denominator excludes that criterion and the remaining weights are normalised. Infeasible plans receive no score.")}</p></details>`;
  }
  function tour(){
    return [
      ["scenario-title",t("Прочитайте умову та перевірте найближчий строк.","Read the scenario and check the earliest deadline.")],
      ["manual-board",t("Перевірте стан плану D. Начальник кафедри може розподілити завдання до фіксації плану.","Check plan D. The head can allocate tasks before publication.")],
      ["plans",t("Виберіть стратегію, щоб оновити показники дошки.","Select a strategy to update the board metrics.")],
      ["analytics",t("Порівняйте своєчасність, витрати та навантаження.","Compare timeliness, spending and workload.")],
      ["decision-lab",t("Оберіть альтернативу та перевірте наслідки змін.","Choose an alternative and inspect the trade-offs.")],
      ["negotiations",t("Перегляньте підсумок переговорів і рекомендації перед затвердженням.","Review the negotiation summary and recommendations before approval.")],
      ["guide-tools",t("Тут можна відкрити довідку та доступні звіти.","Open help and available reports here.")]
    ].filter(([id])=>document.getElementById(id)?.getClientRects().length);
  }
  function slide(){
    if(step===0)return `<h2>${scenario()}</h2><div class="tiles">${[
      [run.scenario.tasks.length,t("Завдань","Tasks")],[run.scenario.staff.length,t("Працівників","Staff")],[run.scenario.budget,t("Бюджет","Budget")]
    ].map(([v,k])=>`<article><h2>${v}</h2>${k}</article>`).join("")}</div>`;
    if(step===2)return report();
    return `<h2>${t("Порівняння стратегій","Strategy comparison")}</h2><div class="tiles">${plans().map(({plan_id,metrics:m})=>
      `<article><small>${plan(plan_id)}</small><h2>${m.priority_ontime} / ${m.priority_total}</h2>${t("Пріоритетні вчасно","Priorities on time")}<p>${t("Витрати","Spent")} · ${m.spent}</p></article>`).join("")}</div>`;
  }
  function draw(){
    const steps=mode==="tour"?tour():[];
    const count=mode==="show"?3:steps.length;
    if(count)step=Math.min(step,count-1);
    let content;
    if(mode==="tour"){
      target?.classList.remove("guide-target");
      const [id,tip]=steps[step];
      target=document.getElementById(id);
      target.classList.add("guide-target");
      target.scrollIntoView({block:"start"});
      window.scrollBy(0,-75);
      content="<p>"+tip+"</p>";
    }else content=({show:slide,history:timeline,report,help})[mode]();
    panel.className=mode;
    panel.innerHTML=`<div class="line"><small id="guide-title">${names()[mode]} · v${run.revision}</small>
      <button data-do="close">${t("Закрити","Close")} ×</button></div>${content}
      ${count?`<div class="line"><button data-do="back" ${step?"":"disabled"}>← ${t("Назад","Back")}</button>
      <span>${step+1} / ${count}</span><button class="forward" data-do="next">${step===count-1?t("Готово","Finish"):t("Далі →","Next →")}</button></div>`:""}`;
    if(!panel.open)mode==="tour"?panel.show():panel.showModal();
    panel.scrollTop=0;
    (mode==="tour"?panel.querySelector(".forward"):panel.querySelector("button")).focus({preventScroll:true});
  }
  function move(delta){
    if(step+delta<0)return;
    if(step+delta>=(mode==="tour"?tour().length:3))return close();
    step+=delta;
    draw();
  }
  panel.onclick=e=>{
    const action=e.target.dataset.do;
    if(action==="close")close();
    if(action==="back"||action==="next")move(action==="next"?1:-1);
  };
  panel.oncancel=e=>{e.preventDefault();close()};
  document.addEventListener("keydown",e=>{
    if(!mode)return;
    if(e.key==="Escape"){close();return}
    if((mode==="show"||mode==="tour")&&panel.contains(e.target)&&["ArrowLeft","ArrowRight"].includes(e.key)){
      e.preventDefault();move(e.key==="ArrowRight"?1:-1);
    }
  });
  tools.onclick=e=>{
    if(!e.target.dataset.view)return;
    close();
    mode=e.target.dataset.view;
    step=0;
    draw();
    if(mode==="show"&&document.fullscreenEnabled&&!document.fullscreenElement){
      ownsScreen=true;
      document.documentElement.requestFullscreen().catch(()=>{ownsScreen=false});
    }
  };
  function mount(r,l,id){
    if(run&&(run.run_id!==r.run_id||run.my_role!==r.my_role||run.plans_visible!==r.plans_visible))reset();
    const changed=!run||run.revision!==r.revision||lang!==l||selected!==id;
    const rebuild=!run||lang!==l;
    run=r;lang=l;selected=id;
    if(plans().length)record();
    if(rebuild){
      tools.hidden=false;
      tools.innerHTML=Object.entries(names()).filter(([k])=>plans().length||["tour","help"].includes(k))
        .map(([k,label])=>`<button type="button" data-view="${k}">${label}</button>`).join("");
    }
    if(mode&&changed)draw();
  }
  window.addEventListener("pagehide",reset);
  return {mount,reset};
})();
