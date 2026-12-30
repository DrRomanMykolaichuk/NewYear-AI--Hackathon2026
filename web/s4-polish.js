/* View-only UI enhancement. Receives validated run/draft metrics; no API requests or strategy computation. */
(function(){
 "use strict";
 const C=globalThis.DepartmentCore,M=globalThis.ManualCore;
 const defs=[
 [["Час","Time","Використано годин","Hours used"],["Використані / доступні години всіх працівників. Вікна не є календарними датами.","Used / available staff hours. Windows are not calendar dates."]],
 [["Бюджет","Budget","Витрати","Spent","Залишок бюджету","Budget remaining"],["Витрачений і залишковий бюджет. Показники отримано від сервера.","Spent and remaining budget from server metrics."]],
 [["Вчасно","On time","Пріоритетні вчасно","Priorities on time","Пріоритетних вчасно"],["Кількість пріоритетних робіт, призначених до строку включно, відносно всіх пріоритетних робіт.","Priority tasks assigned by their deadline, out of all priority tasks."]],
 [["Розмах навантаження","Workload spread","Розмах, в.п.","Spread, pp"],["Різниця між найбільшим і найменшим відносним завантаженням, включно з нулем. У відсоткових пунктах; менше означає рівномірніше.","Difference between maximum and minimum relative utilization, including zero, in percentage points. Lower means more balanced."]],
 [["Заявка G1–G3","Grant G1–G3","Грант готовий","Grant ready"],["Грант готовий, якщо G1–G3 вчасно. G4 не впливає на готовність.","The grant is ready if G1–G3 are on time. G4 is optional."]],
 [["Відповідність компетентностей","Qualified assignments","Допущені призначення"],["Призначення допущеним виконавцям за каталогом.","Assignments to eligible staff in the catalogue."]],
 [["Ризик зриву строку","Deadline risk"],["За поточного розподілу інших завдань немає допустимого вчасного місця. Це не прогноз календарного часу.","No feasible on-time slot given the other current assignments. Not a calendar-time forecast."]]
 ];
 let ctx=null,selected=null,doc=null,lastFocus=null,history=new Map(),runId=null,installed=false;
 const tr=(uk,en)=>ctx?.lang==="en"?en:uk;
 const node=(tag,text,cls)=>{const e=doc.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
 const ratio=(n,d)=>d>0?Math.min(100,Math.max(0,n/d*100)):0;
 function meterValues(s,m){return [{id:"time",n:C.used(m),d:C.capacity(s)},{id:"budget",n:m.spent,d:s.budget},{id:"priority",n:m.priority_ontime,d:m.priority_total},{id:"spread",n:m.spread_pp,d:100}]}
 function attachMeter(e,key,n,d){
   if(!e||!Number.isFinite(n)||!Number.isFinite(d))return;
   const next=ratio(n,d),old=history.get(key)??next;
   e.querySelector(".resource-meter")?.remove();const bar=node("div",undefined,"resource-meter"),fill=node("i");bar.dataset.meter=key.split(":").at(-1);bar.dataset.over=String(n>d&&d>0);bar.setAttribute("aria-hidden","true");fill.style.width=old+"%";bar.append(fill);e.append(bar);history.set(key,next);
   if(old!==next){void fill.offsetWidth;fill.style.width=next+"%"}
 }
 function help(el,description){if(!el||el.querySelector(".metric-help"))return;const d=node("details",undefined,"metric-help"),s=node("summary","?"),p=node("span",description,"help-body");s.setAttribute("aria-label",tr("Пояснення показника","Explain indicator"));d.append(s,p);el.append(d)}
 function details(){
   const root=doc.getElementById("task-detail");
   const s=ctx?.run?.scenario;const task=s?.tasks.find(t=>t.id===selected?.id);
   const isDraft=selected?.kind==="draft",x=ctx?.session,plan=isDraft?(ctx.run.my_role==="head"&&x?.local&&x.metrics?{plan_id:"D",assignments:x.local.assignments,metrics:x.metrics,notes:[]}:null):ctx?.plan;
   if(!task||!plan){root.hidden=true;root.replaceChildren();return}
   const a=plan.assignments.find(a=>a.task_id===task.id),m=plan.metrics,p=s.staff.find(p=>p.id===a?.staff_id),risk=M.risk(s,plan.assignments,task);
   const late=m.late.includes(task.id),deferred=m.deferred.includes(task.id),state=risk?tr("Ризик зриву строку","Deadline risk"):late?tr("Із запізненням","Late"):deferred?(isDraft?tr("Без призначення","Unassigned"):tr("Відкладено","Deferred")):tr("Вчасно","On time");
   const h=node("div",undefined,"detail-toggle"),title=node("h2",task.id+" · "+C.translate(task.title,ctx.lang));title.id="detail-heading";
   const close=node("button","×","detail-close d-btn");close.type="button";close.setAttribute("aria-label",tr("Закрити деталі","Close details"));close.onclick=()=>closeDetails(true);h.append(title,close);
   const dl=node("dl");
   const entries=[[tr("План","Plan"),isDraft?tr("D · приватна чернетка","D · private draft"):plan.plan_id],[tr("Категорія","Area"),({teaching:tr("Навчання","Teaching"),research:tr("Наука","Research"),mentoring:tr("Консультації","Mentoring")})[task.area]],[tr("Пріоритет","Priority"),task.priority?tr("Пріоритетне","Priority"):tr("Додаткове","Optional")],[tr("Строк","Due"),tr("Вікно ","Window ")+task.due],[tr("Потрібно годин","Hours required"),task.hours],[tr("Вартість","Cost"),task.cost],[tr("Допустимі виконавці","Eligible staff"),task.eligible.join(", ")],[tr("Призначення","Assignment"),a?a.staff_id+" · "+tr("вікно ","window ")+a.window:tr("Немає","None")],[tr("Поточний бюджет","Current budget"),m.spent+"/"+s.budget],[tr("Ресурс часу","Hours used"),C.used(m)+"/"+C.capacity(s)]];
   if(a&&p)entries.push([tr("Години виконавця у вікні","Staff hours in window"),m.hours[p.id][a.window]+"/"+p.capacity[a.window]]);
   for(const [key,val] of entries)dl.append(node("dt",key),node("dd",String(val)));
   root.replaceChildren(h,node("p",state,"detail-status "+(risk?"risk":late?"late":deferred?"":"ontime")),dl);
   if(p){const r=node("div",undefined,"detail-avatar"),img=node("img");img.src="/assets/avatars/"+p.id+".webp";img.width=46;img.height=46;img.alt="";r.append(img,node("strong",p.id+" · "+C.translate(p.name,ctx.lang)));root.append(r)}
   for(const n of (plan.notes||[]).filter(n=>n.task_id===task.id))root.append(node("p",n.text,"detail-note"));
   root.append(node("p",tr("Показники актуального плану. Вартість і години завдання — його ресурсна потреба, не прогноз результату зміни.","Current plan metrics. The task cost and hours are its resource demand, not a forecast of a change."),"muted"));
   root.hidden=false;
 }
 function closeDetails(focus){selected=null;const root=doc?.getElementById("task-detail");if(root){root.hidden=true;root.replaceChildren()}if(focus&&lastFocus?.isConnected)lastFocus.focus();lastFocus=null}
 function openDetails(id,kind,source){selected={id,kind};lastFocus=source;details();doc.querySelector("#task-detail .detail-close")?.focus()}
 function install(){if(installed)return;installed=true;
   doc.addEventListener("click",e=>{if(!ctx?.run)return;const explicit=e.target.closest("[data-detail-task]");if(explicit){const kind=explicit.closest("#manual-board")?"draft":"public";openDetails(explicit.dataset.detailTask,kind,explicit);return}if(e.target.closest("button,a,summary,details"))return;const card=e.target.closest("#board [data-task]");if(card)openDetails(card.dataset.task,"public",card)});
   doc.addEventListener("keydown",e=>{if(e.key==="Escape"&&selected){closeDetails(true);return}const card=e.target.closest?.("#board [data-task]");if(card&&e.target===card&&["Enter"," "].includes(e.key)){e.preventDefault();openDetails(card.dataset.task,"public",card)}});
 }
 function apply(d,next){doc=d;ctx=next;if(runId!==next.run.run_id){closeDetails(false);history.clear();runId=next.run.run_id}install();
   const s=next.run.scenario,plan=next.plan,x=next.session;
   if(plan&&next.run.plans_visible){const a=doc.querySelectorAll("#metrics .metric");for(const [i,v] of meterValues(s,plan.metrics).slice(0,3).entries())attachMeter(a[i+1],"public:"+v.id,v.n,v.d);attachMeter(doc.querySelector("#balance"),"public:spread",plan.metrics.spread_pp,100);
     for(const e of doc.querySelectorAll("#board [data-task]")){e.tabIndex=0;e.setAttribute("role","button");e.setAttribute("aria-label",tr("Деталі завдання ","Task details ")+e.dataset.task)}
   }
   if(next.run.my_role==="head"&&x?.local&&x.metrics){const a=doc.querySelectorAll("#manual-board .d-metrics .metric");for(const [i,v] of meterValues(s,x.metrics).entries())attachMeter(a[i],"draft:"+v.id,v.n,v.d)}
   for(const el of doc.querySelectorAll(".metric > small:first-child,.chart-card > h3")){const match=defs.find(([labels])=>labels.includes(el.textContent.trim()));if(match)help(el,match[1][next.lang==="en"?1:0])}
   if(selected)details();
   globalThis.DepartmentWorkspace?.show(next.run,next.plan,next.lang);
 }
 function reset(){globalThis.DepartmentWorkspace?.reset();closeDetails(false);history.clear();runId=null;ctx=null}
 globalThis.BoardPolish={apply,reset,ratio,meterValues};
})();
