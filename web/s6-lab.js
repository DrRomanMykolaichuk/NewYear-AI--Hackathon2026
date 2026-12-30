/* Dark Decision Lab. No network or persistent storage; authorized API callbacks only. */
(function(){
 const L=globalThis.DecisionLabCore,C=globalThis.DepartmentCore;
 // Status colours never identify a specific plan. Only the baseline is lavender.
 const signs={success:"✓",risk:"!",over:"↑",alternative:"⇄"};
 function legend(en,base){
   const entries=en?[
     ["success","Mint","Successful completion"],["risk","Amber","Risk"],
     ["over","Coral","Overload"],["alternative","Lavender","Alternative plan"]
   ]:[
     ["success","М’ятний","Успішне виконання"],["risk","Бурштиновий","Ризик"],
     ["over","Кораловий","Перевантаження"],["alternative","Лавандовий","Альтернативний план"]
   ];
   return `<aside class="lab-legend" aria-labelledby="lab-key-title">
    <h3 id="lab-key-title">${en?"Colour key":"Легенда кольорів"}</h3>
    <ul>${entries.map(([type,name,label])=>`<li class="key-${type}">
      <span aria-hidden="true">${signs[type]}</span><div><b>${name}</b>${label}</div></li>`).join("")}</ul>
    <p>${en?"Current alternative":"Обрана альтернатива"} <strong>${esc(base)}</strong></p>
   </aside>`;
 }
 const dict={
 retro:["Ретроспективний розрахунок","Retrospective calculation"],
 title:["Лабораторія управлінських рішень","Decision Lab"],sub:["Від розподілу завдань до розуміння наслідків.","From task allocation to understanding the consequences."],source:["Один знімок · опубліковані плани","One snapshot · published plans"],demo:["Синтетичний приклад · без запису","Synthetic example · no persistence"],back:["До світлої дошки","Back to the light board"],
 A:["Навчання · агент","Teaching · agent"],B:["Наука · агент","Research · agent"],D:["Рішення людини","Human decision"],C:["Рішення після переговорів","Negotiated decision"],choose:["Досліджуване рішення","Decision under review"],base:["Основа порівняння","Comparison baseline"],
 story:["Що я зробила?","What did I do?"],gain:["Що я виграла?","What did I gain?"],cost:["Чим я пожертвувала?","What did I trade off?"],compare:["Як вчинив ШІ?","What did AI do?"],weights:["Що за інших пріоритетів?","What if priorities changed?"],
 changed:["Змінені призначення","Changed assignments"],replay:["Відтворити зіставлення","Replay comparison"],replayNote:["Порівняння призначень у двох планах.","Compare assignments in the two plans."],same:["Без змін","Unchanged"],pool:["Пул","Pool"],window:["Вікно","Window"],due:["Строк","Due"],eligible:["Допустимі виконавці","Eligible staff"],hour:["год","h"],unit:["од.","units"],priority:["Пріоритетне","Priority"],optional:["Додаткове","Optional"],timely:["Вчасно","On time"],late:["Із запізненням","Late"],deferred:["Відкладено","Deferred"],
 ontime:["Пріоритетні вчасно","Priorities on time"],coverage:["Пріоритетні призначено","Priorities assigned"],reserve:["Резерв бюджету","Budget reserve"],balance:["Рівномірність","Balance"],budget:["Витрати бюджету","Budget spent"],hours:["Використані години","Hours used"],freeHours:["Резерв годин","Hours remaining"],spread:["Розмах навантаження","Workload spread"],qualified:["Допущені призначення","Qualified assignments"],overloaded:["Перевантажені","Overloaded"],E:["Екзамени вчасно","Exams on time"],G:["Грантові роботи вчасно","Grant tasks on time"],N:["Дисципліна вчасно","Course tasks on time"],S:["Дослідження вчасно","Research tasks on time"],grant:["Готовність гранту","Grant readiness"],yes:["Так","Yes"],no:["Ні","No"],na:["Не застосовується","Not applicable"],none:["Немає","None"],pp:["в.п.","pp"],higher:["Більше — краще за критерієм","Higher is better"],lower:["Менше — краще за критерієм","Lower is better"],neutral:["Ресурсний компроміс","Resource trade-off"],
 gainsTitle:["Досягнення відносно основи","Gains relative to baseline"],lossTitle:["Втрати та компроміси","Losses and trade-offs"],noGains:["Немає покращень за показаними критеріями.","No improvements on these criteria."],noLoss:["Немає погіршень за показаними критеріями.","No deterioration on these criteria."],resourceTitle:["Зміни ресурсів","Resource changes"],lateTasks:["Роботи із запізненням","Late tasks"],deferredTasks:["Відкладені роботи","Deferred tasks"],grantWarning:["Грант не готовий: інтегральний бал не усуває цього факту.","Grant not ready: a composite score cannot remove this fact."],grantYes:["Усі G1–G3 вчасно.","All G1–G3 are on time."],noWinner:["Остаточний вибір залежить від цілей та пріоритетів. Автоматичного переможця немає.","The final choice depends on objectives and priorities. No automatic winner."],
 heat:["Ресурсна карта","Resource map"],heatNote:["Натисніть клітинку, щоб побачити завдання та строки.","Select a cell to see tasks and deadlines."],free:["Вільно","Free"],partial:["Частково зайнято","Partly occupied"],full:["Ліміт вичерпано","At capacity"],over:["Перевантаження","Overloaded"],unavailable:["Недоступно","Unavailable"],exact:["Точні числа і різниця","Exact figures and differences"],task:["Завдання","Task"],
 profile:["Профіль оцінювання","Evaluation profile"],load:["Отримати профіль","Load profile"],preview:["Перевірити пробні ваги","Preview weights"],reset:["Повернути збережений профіль","Restore saved profile"],trial:["Пробні ваги · не змінюють спробу","Trial weights · do not change the run"],saved:["Профіль сервера","Server profile"],wait:["Запит до сервера…","Requesting server…"],pending:["Оцінки сервера недоступні. Повторіть запит.","Server scores unavailable. Try again."],invalid:["Потрібні чотири скінченні невід'ємні ваги з додатною сумою.","Four finite non-negative weights with a positive sum are required."],stale:["Версія аналітики не збігається. Перечитайте спробу.","Analysis version mismatch. Reload the run."],schema:["Формат деталей оцінювання потребує узгодження з agents.","Score detail schema needs alignment with agents."],score:["Інтегральний бал","Composite score"],contribution:["Внесок","Contribution"],weight:["Вага","Weight"],noScore:["Без бала","Not scored"],warning:["Резерв може виникати через відкладення робіт. Своєчасність частково пов'язана з повнотою.","Reserve can result from deferred tasks. Timeliness is partly related to coverage."],next:["Далі","Next"],prev:["Назад","Previous"]
 };
 const tr=(k,l)=>dict[k]?.[l==="en"?1:0]??k,esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
 const fmt=(n,l)=>new Intl.NumberFormat(l==="en"?"en-GB":"uk-UA",{maximumFractionDigits:1}).format(n),steps=["story","gain","cost","compare","weights"];
 let root=null,run=null,ctx=null,st=null,epoch=0;
 const tx=(x,l)=>C?.translate?C.translate(x,l):x;
 const image=id=>id?`<img src="${ctx.demo?"../assets/avatars/":"/assets/avatars/"}${esc(id)}.webp" alt="" width="36" height="36" loading="lazy">`:`<span class="lab-pool">↺</span>`;
 function reset(){++epoch;if(root){root.replaceChildren();root.hidden=true;root.onclick=root.onchange=root.oninput=null}root=run=ctx=st=null}
 const value=(v,t,l)=>v.pct===null?t("na"):v.bool?t(v.n?"yes":"no"):v.pp?fmt(v.n,l)+" "+t("pp"):v.count?fmt(v.n,l):fmt(v.n,l)+"/"+fmt(v.d,l);
 const delta=(v,t,l)=>v.delta===null?t("na"):(v.delta>1e-9?"+":"")+fmt(Math.abs(v.delta)<1e-9?0:v.delta,l)+" "+t("pp");
 const slot=(a,t)=>`<span class="lab-slot">${image(a?.staff_id)}<span><b>${esc(a?.staff_id??t("pool"))}</b>${a?`<small>${esc(t("window"))} ${a.window}</small>`:""}</span></span>`;
 function render(){
  if(!root||!st||!run)return;const l=ctx.lang,t=k=>tr(k,l),s=run.scenario,items=L.plans(run);
  if(!items.length){reset();return}
  const p=items.find(x=>x.plan_id===st.plan)??items[0],b=items.find(x=>x.plan_id===st.base&&x.plan_id!==p.plan_id)??items.find(x=>x.plan_id!==p.plan_id)??p;st.plan=p.plan_id;st.base=b.plan_id;
  const palette=Object.fromEntries(items.map(q=>[q.plan_id,q===b?"var(--lavender)":q===p?"#F0F6F2":"#9CA9A2"]));
  const active=document.activeElement,focus=root.contains(active)?active?.dataset?.key:null,step=steps[st.step],diff=L.compare(s,p,b),moves=L.changes(s,p,b).filter(x=>x.changed);
  const button=(a,text,cls="")=>`<button type="button" class="lab-btn ${cls}" data-act="${a}" data-key="${a}">${esc(text)}</button>`;
  const opts=(v,exclude)=>items.filter(x=>x.plan_id!==exclude).map(x=>`<option value="${x.plan_id}" ${x.plan_id===v?"selected":""}>${x.plan_id} · ${esc(t(x.plan_id))}</option>`).join("");
  const goal=s.id==="grant-01"?`<p class="lab-goal ${p.metrics.grant_ready?"ok":""}">${p.metrics.grant_ready?"✓":"!"} ${esc(t(p.metrics.grant_ready?"grantYes":"grantWarning"))}</p>`:"";
  const tile=v=>`<article class="lab-delta ${v.direction}"><div><small>${esc(t(v.id))}</small><strong>${esc(value(v.before,t,l))} → ${esc(value(v,t,l))}</strong></div><b>${esc(delta(v,t,l))}</b></article>`;
  const tasks=ids=>ids.length?ids.map(id=>`<p class="lab-paper">${esc(id+" · "+tx(s.tasks.find(x=>x.id===id)?.title??id,l))}</p>`).join(""):`<p>${esc(t("none"))}</p>`;
  let content="";
  if(step==="story"){
   content=`<div class="lab-row"><div><h3>${esc(t("changed"))} · ${moves.length}/${s.tasks.length}</h3><small>${esc(t("replayNote"))}</small></div>${button("replay",t("replay"))}</div><div class="lab-moves ${st.replay?"replaying":""}">${moves.map((m,i)=>`<article class="lab-move ${m.state==="timely"?"key-success":"key-risk"}" style="--delay:${Math.min(i,6)*55}ms">${slot(m.from,t)}<button class="lab-paper lab-task" type="button" data-act="task" data-id="${esc(m.task.id)}" data-key="task-${esc(m.task.id)}" aria-expanded="${st.task===m.task.id}"><small>${esc(m.task.id)} · ${m.task.hours} ${esc(t("hour"))}</small><b>${esc(tx(m.task.title,l))}</b><small>${esc(t("due"))} ${m.task.due} · <span class="lab-task-state">${m.state==="timely"?"✓":"!"} ${esc(t(m.state))}</span></small></button>${slot(m.to,t)}</article>`).join("")||`<p>${esc(t("same"))}</p>`}</div>`;
   const m=moves.find(x=>x.task.id===st.task);if(m)content+=`<article class="lab-inspect"><h3>${esc(m.task.id+" · "+tx(m.task.title,l))}</h3><p>${esc(t(m.task.priority?"priority":"optional"))} · ${m.task.hours} ${esc(t("hour"))} · ${m.task.cost} ${esc(t("unit"))} · ${esc(t("due"))} ${m.task.due}</p><p>${esc(t("eligible"))}: ${esc(m.task.eligible.join(", "))}</p>${(p.notes??[]).filter(n=>n.task_id===m.task.id).map(n=>`<p>${esc(n.text)}</p>`).join("")}</article>`;
  }else if(step==="gain"||step==="cost"){
   const gain=step==="gain",list=diff.filter(x=>x.direction===(gain?"gain":"loss"));content=`<h3>${esc(t(gain?"gainsTitle":"lossTitle"))}</h3><div class="lab-grid">${list.map(tile).join("")||`<p>${esc(t(gain?"noGains":"noLoss"))}</p>`}</div>${goal}`;
   if(!gain)content+=`<h3>${esc(t("resourceTitle"))}</h3><div class="lab-grid">${diff.filter(x=>["budget","hours","freeHours"].includes(x.id)).map(tile).join("")}</div><h3>${esc(t("lateTasks"))}</h3>${tasks(p.metrics.late)}<h3>${esc(t("deferredTasks"))}</h3>${tasks(p.metrics.deferred)}`;
   content+=`<p class="lab-muted">${esc(t("noWinner"))}</p>`;
  }else if(step==="compare"){
   const all=new Map(items.map(q=>[q.plan_id,L.metrics(s,q)])),rows=all.get(p.plan_id);
   content=`<div class="lab-grid">${rows.map((r,i)=>`<article class="lab-chart"><h3>${esc(t(r.id))}</h3><small>${esc(t(r.better===1?"higher":r.better===-1?"lower":"neutral"))}</small>${items.map(q=>{const v=all.get(q.plan_id)[i];return `<div class="lab-bar-row"><b style="color:${palette[q.plan_id]}">${q.plan_id}</b><span class="lab-bar" aria-hidden="true"><i style="width:${L.clamp(v.pct??0)}%;background:${palette[q.plan_id]}"></i></span><strong>${esc(value(v,t,l))}</strong></div>`}).join("")}</article>`).join("")}</div><details class="lab-exact"><summary>${esc(t("exact"))}</summary><div class="lab-table" tabindex="0"><table><thead><tr><th>${esc(t("task"))}</th>${items.map(q=>`<th>${q.plan_id}</th>`).join("")}<th>${p.plan_id} − ${b.plan_id}</th></tr></thead><tbody>${rows.map((r,i)=>`<tr><th scope="row">${esc(t(r.id))}</th>${items.map(q=>`<td>${esc(value(all.get(q.plan_id)[i],t,l))}</td>`).join("")}<td>${esc(delta(diff[i],t,l))}</td></tr>`).join("")}</tbody></table></div></details>`;
   const cells=L.heat(s,p),selected=cells.find(x=>x.id+"-"+x.window===st.cell)??cells[0];st.cell=selected.id+"-"+selected.window;
   content+=`<h3>${esc(t("heat"))} · ${p.plan_id}</h3><p>${esc(t("heatNote"))}</p><div class="lab-heat" style="--windows:${s.windows.length}"><span></span>${s.windows.map(w=>`<small>${esc(t("window"))} ${w}</small>`).join("")}${s.staff.map(staff=>`<div class="lab-slot">${image(staff.id)}<b>${esc(staff.id)}</b></div>${cells.filter(c=>c.id===staff.id).map(c=>`<button class="lab-cell ${c.state}" type="button" data-act="cell" data-id="${esc(c.id+"-"+c.window)}" data-key="cell-${esc(c.id+"-"+c.window)}" aria-pressed="${st.cell===c.id+"-"+c.window}"><b>${c.state==="over"?"↑ ":c.state==="full"?"! ":""}${c.used}/${c.cap} ${esc(t("hour"))}</b><span>${c.pct===null?"—":esc(fmt(c.pct,l)+"%")}</span><small>${esc(t(c.state))}</small></button>`).join("")}`).join("")}</div><article class="lab-inspect"><h3>${selected.id} · ${esc(t("window"))} ${selected.window}</h3>${selected.tasks.map(task=>`<p>${esc(task.id+" · "+tx(task.title,l))} · ${esc(t("due"))} ${task.due}</p>`).join("")||`<p>${esc(t("none"))}</p>`}</article>${goal}`;
  }else{
   const a=st.analysis;content=`<div class="lab-row"><div><h3>${esc(t("profile"))}</h3><small>${esc(t("trial"))}</small></div>${button("load",t("load"))}</div><div class="lab-grid lab-weights">${L.keys.map(k=>`<label>${esc(t(k))}<input type="number" min="0" step="any" data-weight="${k}" data-key="w-${k}" value="${esc(st.weights[k])}" ${st.busy?"disabled":""}></label>`).join("")}</div><div class="lab-row">${button("preview",t("preview"),"primary")}${button("reset",t("reset"))}</div><p role="status">${esc(t(st.busy?"wait":st.message||(!a?"load":st.trial?"trial":a.retrospective?"retro":"saved")))}</p>`;
   if(a)content+=`<div class="lab-grid">${items.map(q=>{const x=a.plans.find(z=>z.plan_id===q.plan_id);return `<article class="lab-score" style="--plan:${palette[q.plan_id]}"><small>${q.plan_id} · ${esc(t(q.plan_id))}</small><strong>${x.score===null?esc(t("noScore")):esc(x.score.toLocaleString(l==="en"?"en-GB":"uk-UA",{minimumFractionDigits:1,maximumFractionDigits:1}))}</strong><small>${esc(t("score"))}</small>${x.details.map(c=>c.value===null?`<p>${esc(t(c.key))} · ${esc(t("na"))} (${l==="en"?"zero denominator":"нульовий знаменник"})</p>`:`<p>${esc(t(c.key))}: ${fmt(c.value*100,l)+"%"} · ${esc(t("weight"))} ${fmt(c.normalized_weight*100,l)}% · ${esc(t("contribution"))} ${fmt(c.contribution,l)}</p>`).join("")||`<p>${esc(t("noScore"))}</p>`}</article>`}).join("")}</div>`;
   content+=`<p>${esc(t("warning"))} ${esc(t("noWinner"))}</p>${goal}`;
  }
  root.hidden=false;
  root.innerHTML=`${legend(l==="en",b.plan_id)}<div class="lab-work"><header class="lab-hero"><div class="lab-kicker">ACADEMIC DECISION LAB / S6.2</div><h2>${esc(t("title"))}</h2><p>${esc(t("sub"))}</p><small>${esc(ctx.demo?t("demo"):t("source"))} · ${esc(s.id)} · r${run.revision}</small><a href="#manual-board">${esc(ctx.demo?(l==="en"?"Back to top":"На початок"):t("back"))} ↑</a></header><div class="lab-grid lab-selects"><label>${esc(t("choose"))}<select data-select="plan" data-key="plan">${opts(p.plan_id,null)}</select></label><label>${esc(t("base"))}<select data-select="base" data-key="base">${opts(b.plan_id,p.plan_id)}</select></label></div><div class="lab-versus">${[b,p].map(q=>`<div style="--plan:${palette[q.plan_id]}"><b>${q.plan_id}</b><small>${esc(t(q.plan_id))}</small></div>`).join('<span aria-hidden="true">→</span>')}</div><nav class="lab-steps" aria-label="${esc(t("title"))}">${steps.map((k,i)=>`<button type="button" data-act="step" data-id="${i}" data-key="step-${i}" aria-current="${st.step===i?"step":"false"}"><small>0${i+1}</small><strong>${esc(t(k))}</strong></button>`).join("")}</nav><section class="lab-content"><div class="lab-kicker">0${st.step+1} / 05</div><h2>${esc(t(step))}</h2>${content}<div class="lab-pagination">${st.step?button("prev",t("prev")):""}${st.step<4?button("next",t("next"),"primary"):""}</div></section></div>`;
  st.replay=false;root.querySelectorAll('[data-act="load"],[data-act="preview"],[data-act="reset"]').forEach(x=>x.disabled=st.busy);
  if(focus)Array.from(root.querySelectorAll("[data-key]")).find(x=>x.dataset.key===focus)?.focus({preventScroll:true});
 }
 async function query(preview){
  if(!st||st.busy||!L.plans(run).length)return;const current=st,r=run,id=++epoch,w=Object.fromEntries(L.keys.map(k=>[k,current.weights[k]===""?NaN:Number(current.weights[k])]));
  if(preview&&!L.validWeights(w)){current.analysis=null;current.message="invalid";render();return}
  current.busy=true;current.message="";current.analysis=null;render();
  try{const fn=preview?ctx.previewAnalysis:ctx.loadAnalysis;if(!fn)throw Error("pending");const raw=await(preview?fn(w):fn());if(id!==epoch||st!==current||run.revision!==r.revision)return;const a=L.acceptAnalysis(r,raw,preview?w:null);current.analysis=a;current.weights={...a.weights};current.trial=preview}
  catch(e){if(id===epoch&&st===current)current.message=e.code==="invalid_weights"?"invalid":e.code==="invalid_analysis"||e.code==="stale_revision"?"stale":e.code==="analysis_schema"?"schema":"pending"}
  finally{if(id===epoch&&st===current){current.busy=false;render()}}
 }
 function mount(node,r,options){
  if(!node||!L.plans(r).length){reset();return}
  if(root!==node||!run||run.run_id!==r.run_id||run.my_role!==r.my_role){reset();root=node;st={step:0,plan:L.plans(r).some(p=>p.plan_id==="D")?"D":L.plans(r)[0].plan_id,base:"B",weights:{...L.defaults},analysis:null,busy:false,message:"",trial:false,replay:false,task:null,cell:"P1-1"}}
  else if(run.revision!==r.revision){++epoch;Object.assign(st,{analysis:null,weights:{...L.defaults},busy:false,message:"",trial:false})}
  run=r;ctx=options;
  root.onclick=e=>{const b=e.target.closest("[data-act]");if(!b||b.disabled||!st)return;const a=b.dataset.act;
   if(a==="step")st.step=Number(b.dataset.id);else if(a==="next")st.step=Math.min(4,st.step+1);else if(a==="prev")st.step=Math.max(0,st.step-1);else if(a==="replay")st.replay=true;else if(a==="task")st.task=st.task===b.dataset.id?null:b.dataset.id;else if(a==="cell")st.cell=b.dataset.id;else if(a==="load"||a==="reset"){query(false);return}else if(a==="preview"){query(true);return}render()
  };
  root.onchange=e=>{const k=e.target.dataset.select;if(st&&["plan","base"].includes(k)&&L.plans(run).some(p=>p.plan_id===e.target.value)){st[k]=e.target.value;st.task=null;render()}};
  root.oninput=e=>{const k=e.target.dataset.weight;if(st&&!st.busy&&L.keys.includes(k)){st.weights[k]=e.target.value;st.analysis=null;root.querySelectorAll(".lab-score").forEach(x=>x.hidden=true)}};render()
 }
 globalThis.DecisionLab={mount,reset};
})();
