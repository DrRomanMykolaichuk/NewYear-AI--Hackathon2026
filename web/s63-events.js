/* S6.3 · server-owned events on the grant board. No local catalog mutation. */
(() => {
  'use strict';
  const codes = {
    alert:['Повітряна тривога','Air raid alert'],
    outage:['Відключення електроенергії','Power outage'],
    absence:['Відсутність працівника','Staff absence'],
    budget_cut:['Скорочення бюджету','Budget cut'],
    urgent_task:['Термінове завдання','Urgent assignment']
  };
  const errors = {
    manual_required:['Спочатку зафіксуйте D.','Finalize D first.'],
    chat_open:['Завершіть активні переговори.','Finish the open negotiation.'],
    stale_revision:['Версія змінилася. Перечитайте спробу.','Revision changed. Refresh the run.'],
    invalid_event:['Подія несумісна з цією вправою.','This event is unavailable for this exercise.'],
    empty_plan:['Немає допустимого плану. Початкові дані збережено.','No valid plan. The initial run is unchanged.'],
    exercise_locked:['Подію цієї вправи визначає викладач.','The instructor controls this exercise.'],
    event_exists:['Етап уже створено. Перевірте зв’язок.','Stage already created. Check the link.'],
    creation_conflict:['Ключ належить іншій операції. Перевірте зв’язок.','Key conflict. Check the link.']
  };
  const uuid = v=>typeof v==='string' && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(v);
  const number = n=>Number.isInteger(n)&&n>=0;
  const fmt = n=>Number.isFinite(n)?n.toFixed(1).replace('.',state.lang==='en'?'.':','):'—';
  const t = (u,e)=>state.lang==='en'?e:u;
  const root=document.createElement('section');
  root.id='stage63';
  root.setAttribute('aria-labelledby','stage63-title');
  root.hidden=true;
  const css=document.createElement('link');
  css.rel='stylesheet';
  css.href='./assets/s63-events.css';
  document.head.append(css);
  let state;
  function node(parent,tag,label,cls){
    const el=document.createElement(tag);
    if(label!==undefined)el.textContent=label;
    if(cls)el.className=cls;
    parent.append(el);
    return el;
  }
  function button(parent,label,action,cls){
    const b=node(parent,'button',label,cls);
    b.type='button';
    b.disabled=state.busy;
    b.onclick=action;
    return b;
  }
  function reset(){
    if(state){state.controller.abort();clearInterval(state.timer)}
    state=null;
    root.hidden=true;
    root.replaceChildren();
  }
  function mount(run,lang,deny){
    if(!run||run.scenario.id!=='grant-01')return reset();
    if(state && state.run.run_id===run.run_id && state.run.revision===run.revision &&
        state.run.my_role===run.my_role && state.run.plans_visible===run.plans_visible &&
        state.run.negotiation.status===run.negotiation.status){
      state.run=run;
      if(lang!==state.lang){state.lang=lang;render()}
      return;
    }
    reset();
    document.getElementById('manual-board').before(root);
    const s=state={run,lang,deny,controller:new AbortController(),key:'s63.event.'+run.run_id};
    if(run.my_role==='head'){
      try{
        const op=JSON.parse(sessionStorage.getItem(s.key));
        if(op&&uuid(op.key)&&Object.hasOwn(codes,op.code)&&number(op.revision))s.op=op;
      }catch{}
    }
    poll(s);
    s.timer=setInterval(()=>{if(!document.hidden&&!s.event&&!s.unsupported)poll(s)},2000);
  }
  document.addEventListener('visibilitychange',()=>{
    if(state&&!document.hidden&&!state.event)poll(state);
  });
  window.addEventListener('pagehide',reset);
  async function request(s,path,op,post=false){
    const headers={Accept:'application/json'};
    if(op)headers['Idempotency-Key']=op.key;
    if(post)headers['Content-Type']='application/json';
    const response=await fetch('/api/v2/'+path,{
      credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([s.controller.signal,AbortSignal.timeout(12000)]),
      method:post?'POST':'GET',headers,
      body:post?JSON.stringify({expected_revision:op.revision,event_code:op.code}):undefined
    });
    const data=await response.json().catch(()=>null);
    if(s!==state)throw Error('obsolete');
    if(!response.ok){
      const error=Object.assign(Error('event'),{status:response.status,code:data?.detail});
      if([401,403].includes(response.status))s.deny(error);
      throw error;
    }
    if(!data)throw Error('invalid response');
    return data;
  }
  const endpoint=(s,suffix)=>'runs/'+s.run.run_id+'/'+suffix;
  function validLink(v,id){
    return v && uuid(v.parent_run_id)&&uuid(v.child_run_id)&&v.parent_run_id!==v.child_run_id &&
      [v.parent_run_id,v.child_run_id].includes(id)&&Object.hasOwn(codes,v.event_code)&&
      v.event_version==='event-v1'&&validChanges(v.event_code,v.changes);
  }
  function validChanges(code,changes){
    if(!changes||Object.keys(changes).length!==1)return false;
    const {budget,capacity,added_tasks}=changes;
    if(code==='budget_cut')return budget?.before===12&&budget.after===10;
    if(code==='urgent_task'){
      const x=added_tasks?.[0];
      return Array.isArray(added_tasks)&&added_tasks.length===1&&x?.id==='X1'&&x.hours===2&&
        x.due===1&&x.priority===true&&x.cost===1&&x.area==='teaching'&&
        Array.isArray(x.eligible)&&x.eligible.length===2&&['P2','P3'].every(p=>x.eligible.includes(p));
    }
    if(!Array.isArray(capacity)||!capacity.every(c=>/^P[1-5]$/.test(c?.staff_id)&&
      [1,2].includes(c.window)&&number(c.before)&&number(c.after)))return false;
    if(code==='alert')return new Set(capacity.map(c=>c.staff_id)).size===5&&capacity.length===5&&
      capacity.every(c=>c.window===1&&c.after===Math.max(0,c.before-1));
    if(code==='absence')return capacity.length===2&&capacity[0].window!==capacity[1].window&&
      capacity.every(c=>c.staff_id==='P5'&&c.after===0);
    const [c]=capacity;
    return code==='outage'&&capacity.length===1&&c.staff_id==='P3'&&c.window===2&&c.before===3&&c.after===0;
  }
  function forget(s){
    s.op=null;
    try{sessionStorage.removeItem(s.key)}catch{}
  }
  async function poll(s){
    if(s!==state||s.reading||s.busy||s.event)return;
    s.reading=true;
    const old=s.phase;
    try{
      const v=await request(s,endpoint(s,'event'));
      if(s!==state||s.busy)return;
      if(!validLink(v,s.run.run_id))throw Error('unknown event');
      s.event=v;
      s.phase='linked';
      forget(s);
      s.error=null;
      render();
      if(v.child_run_id===s.run.run_id)await details(s);
    }catch(e){
      if(s!==state||s.busy)return;
      if(e.status===404&&e.code==='not_found')s.phase='ready';
      else if(e.status===404||e.status===405){s.phase='unavailable';s.unsupported=true}
      else s.phase='offline';
    }finally{
      s.reading=false;
      if(s===state&&old!==s.phase&&!s.event)render();
    }
  }
  async function details(s){
    if(s.loading)return;
    s.loading=true;
    s.failed=false;
    const id=s.event.parent_run_id;
    const jobs=[];
    if(s.run.my_role==='head' && s.run.manual.status==='pending'){
      jobs.push(request(s,'runs/'+id).then(raw=>{
        const parent=DepartmentCore.checkRun(raw);
        if(parent.run_id!==id||parent.my_role!=='head'||parent.scenario.id!==s.run.scenario.id||
           parent.manual.status!=='fixed'||!parent.plans_visible)throw Error();
        s.previous=parent.proposals.find(p=>p.plan_id==='D')?.assignments;
      }));
    }
    if(s.run.plans_visible){
      jobs.push(request(s,endpoint(s,'analysis')).then(a=>{
        if(a.run_id!==s.run.run_id||a.revision!==s.run.revision||a.formula_version!=='score-v1'||
           !validLink(a.event,s.run.run_id)||a.event.parent_run_id!==id||
           a.event.event_code!==s.event.event_code||!Array.isArray(a.adaptation))throw Error();
        const ids=new Set(s.run.proposals.map(p=>p.plan_id));
        const seen=new Set();
        for(const item of a.adaptation){
          const revised=item.revised_after;
          const missing=revised===null && !ids.has(item.plan_id) && ['D','C'].includes(item.plan_id);
          if(seen.has(item.plan_id)||(!missing&&!ids.has(item.plan_id)))throw Error();
          seen.add(item.plan_id);
          const states=[item.before,item.unchanged_after];
          if(!missing)states.push(revised);
          if(!states.every(
            x=>typeof x?.admissible==='boolean'&&Array.isArray(x.violations)&&x.violations.every(v=>typeof v?.code==='string')
            && (!x.admissible||(number(x.metrics?.priority_ontime)&&number(x.metrics?.priority_total)))))throw Error();
        }
        if(!seen.has('A')||!seen.has('B'))throw Error();
        s.comparisons=a.adaptation;
        if(s.run.status==='approved'&&a.summary?.plan_id===s.run.result?.plan_id&&a.summary)s.summary=a.summary;
      }));
    }
    const results=await Promise.allSettled(jobs);
    if(s!==state)return;
    s.loading=false;
    s.failed=results.some(r=>r.status==='rejected');
    render();
  }
  async function submit(s,recover=false){
    if(s!==state||s.busy||s.event||s.run.my_role!=='head'||s.phase!=='ready')return;
    if(!s.op){
      if(!Object.hasOwn(codes,s.choice)||!s.confirmed||s.run.manual.status!=='fixed')return;
      try{
        const op={key:crypto.randomUUID(),revision:s.run.revision,code:s.choice};
        sessionStorage.setItem(s.key,JSON.stringify(op));
        s.op=op;
      }catch{s.error='storage';render();return}
    }
    const fromPanel=root.contains(document.activeElement);
    s.busy=true;s.error=null;render();
    try{
      const child=await request(s,recover?'run-creations/current':endpoint(s,'events'),s.op,!recover);
      if(s!==state)return;
      if(!uuid(child.run_id)||child.run_id===s.run.run_id||child.my_role!=='head'||
        child.mode!==s.run.mode||child.scenario?.id!==s.run.scenario.id)throw Error();
      const link=await request(s,endpoint(s,'event'));
      if(s!==state)return;
      if(!validLink(link,s.run.run_id)||link.parent_run_id!==s.run.run_id||
          link.child_run_id!==child.run_id||link.event_code!==s.op.code)throw Error();
      s.event=link;s.phase='linked';forget(s);
    }catch(e){
      if(s!==state)return;
      if(recover&&e.status===404&&e.code==='not_found')s.retry=true;
      else if(!recover&&[409,422].includes(e.status)){
        s.error=e.code==='event_conflict'?'event_exists':e.code;
        forget(s);s.confirmed=false;
      }else s.error='unknown';
    }finally{
      if(s===state){
        const restore=fromPanel&&(document.activeElement===document.body||root.contains(document.activeElement));
        s.busy=false;
        render();
        if(restore)root.querySelector('a,button.ev-primary:enabled,button[aria-pressed=true],button:enabled')?.focus();
        if(!s.event)poll(s);
      }
    }
  }
  function controls(s){
    if(s.phase!=='ready'){
      node(root,'p',s.phase==='unavailable'?t('Сервер ще не підтримує зміну умов.','Events are not supported by this server yet.'):t('Не вдалося звірити етап. Створення призупинено.','Stage check failed. Creation paused.'));
      button(root,t('Звірити етап','Check stage'),()=>{s.unsupported=false;poll(s)});
      return;
    }
    if(s.run.my_role!=='head'){
      node(root,'p',t('Після зміни умов тут з’явиться перехід до нового етапу.','A link will appear here when the conditions change.'));
      return;
    }
    if(s.op){
      node(root,'p',t(...codes[s.op.code])+' · '+(s.busy?t('Звіряємо…','Checking…'):t('Перевірте результат попереднього запиту.','Check the previous request.')));
      if(s.busy)return;
      button(root,t('Відновити за ключем','Recover by key'),()=>submit(s,true));
      if(s.retry)button(root,t('Повторити з тим самим ключем','Retry with the same key'),()=>submit(s),'ev-primary');
      return;
    }
    if(s.run.manual.status!=='fixed')return node(root,'p',t(...errors.manual_required));
    if(!['ready','agreed','no_agreement','explain_only'].includes(s.run.negotiation.status))return node(root,'p',t(...errors.chat_open));
    const list=node(root,'div',undefined,'ev-choices');
    for(const [code,names] of Object.entries(codes)){
      const b=button(list,t(...names),()=>{s.choice=code;s.confirmed=false;s.error=null;render();root.querySelector('[aria-pressed=true]').focus()});
      b.dataset.event=code;b.setAttribute('aria-pressed',String(s.choice===code));
    }
    if(s.choice){
      const label=node(root,'label');
      const cb=node(label,'input');cb.type='checkbox';cb.checked=!!s.confirmed;
      label.append(t(' Створити один пов’язаний етап із порожньою чернеткою D. Початкова спроба збережеться.',' Create one linked stage with a blank D. The initial run will be preserved.'));
      const b=button(root,t('Застосувати подію','Apply event'),()=>submit(s),'ev-primary');
      b.disabled=!s.confirmed;
      cb.onchange=()=>{s.confirmed=cb.checked;b.disabled=!cb.checked};
    }
  }
  function changes(e){
    const {budget,capacity,added_tasks}=e.changes;
    const list=node(root,'div',undefined,'ev-deltas');
    if(number(budget?.before)&&number(budget.after))node(list,'b',t('Бюджет','Budget')+' · '+budget.before+' → '+budget.after);
    if(Array.isArray(capacity))for(const c of capacity){
      if(/^P[1-5]$/.test(c?.staff_id)&&[1,2].includes(c.window)&&number(c.before)&&number(c.after))
        node(list,'b',c.staff_id+' · '+t('Вікно ','Window ')+c.window+' · '+c.before+' → '+c.after+t(' год',' h'));
    }
    if(Array.isArray(added_tasks)&&added_tasks.some(x=>x?.id==='X1'))
      node(list,'b',t('X1 · Термінова довідка · 2 год · вікно 1 · P2 або P3','X1 · Urgent brief · 2 h · window 1 · P2 or P3'));
    if(e.event_code==='absence')node(root,'p',t('G3 має лише одного допустимого виконавця. Без P5 заявку вчасно не завершити.','Only P5 can take G3. The grant cannot be completed on time.'));
  }
  function compare(item){
    const card=node(root,'article');
    node(card,'h4',t('План ','Plan ')+item.plan_id);
    const grid=node(card,'div',undefined,'ev-states');
    const labels=[t('До події','Before'),t('Зі старим розподілом','Original assignments'),t('Після перегляду','Revised')];
    [item.before,item.unchanged_after,item.revised_after].forEach((x,i)=>{
      if(x===null){
        const col=node(grid,'div');
        node(col,'small',labels[i]);
        node(col,'strong',t('Ще не опубліковано','Not published yet'));
        return;
      }
      const col=node(grid,'div',undefined,x.admissible?'':'ev-invalid');
      node(col,'small',labels[i]);
      if(x.admissible){
        node(col,'strong',fmt(x.score)+t(' бала',' points'));
        node(col,'span',t('Вчасно ','On time ')+x.metrics.priority_ontime+'/'+x.metrics.priority_total);
      }else{
        node(col,'strong',t('Недопустимо','Infeasible'));
        for(const v of x.violations){
          const reason=v.code==='budget_exceeded'?t('Бюджет','Budget'):
            v.code==='hours_exceeded'?v.staff_id+' · '+t('вікно ','window ')+v.window:t('Порушення обмеження','Constraint violation');
          node(col,'span',reason+(number(v.excess)?' · +'+v.excess:''));
        }
      }
    });
    // X1 changes the denominator. Compare the same priorities on both sides.
    const c=item.common_priority;
    if(item.added_task_ids?.includes('X1')&&number(c?.total)&&c.total>0&&
       number(c.before)&&c.before<=c.total&&number(c.revised_after)&&c.revised_after<=c.total){
      node(card,'p',t('Спільні пріоритети вчасно (без X1) ','Shared priorities on time (without X1) ')+
        c.before+'/'+c.total+' → '+c.revised_after+'/'+c.total);
    }
    const valid=item.unchanged_after.admissible&&item.revised_after?.admissible;
    node(card,'p',t('Вплив події ','Impact ')+(item.before.admissible&&item.unchanged_after.admissible?fmt(item.event_impact):'—')+
      t(' · Виграш від адаптації ',' · Adaptation gain ')+(valid?fmt(item.adaptation_gain):'—')+
      t(' · Змінено завдань ',' · Tasks changed ')+(number(item.changed_count)?item.changed_count:'—'));
    if(!item.unchanged_after.admissible&&item.revised_after?.admissible)
      node(card,'p',t('Допустимість відновлено. Виграш від недопустимого розподілу не обчислюємо.','Feasibility restored. No gain is calculated from an infeasible baseline.'));
  }
  function render(){
    const s=state,e=s.event;
    root.hidden=false;
    root.replaceChildren();
    node(root,'small','S6.3   /   '+t('АДАПТАЦІЯ','ADAPTATION'),'ev-tag');
    node(root,'h3',e?t(...codes[e.event_code]):t('Зміна умов','Change of conditions')).id='stage63-title';
    if(!e){
      controls(s);
      if(s.error)node(root,'p',Object.hasOwn(errors,s.error)?t(...errors[s.error]):s.error==='storage'?
        t('Для відновлення потрібне сховище вкладки. Запит не надіслано.','Tab storage is required for recovery. Request not sent.'):
        t('Результат не підтверджено. Звірте етап.','Result unconfirmed. Check the stage.'),'ev-error');
      return;
    }
    const child=s.run.run_id===e.child_run_id;
    const link=node(root,'a',child?t('← Початкова спроба','← Original run'):t('Перейти до нового етапу →','Open new stage →'));
    link.href='/?run='+(child?e.parent_run_id:e.child_run_id);
    changes(e);
    if(!child)return;
    if(s.previous){
      const d=node(root,'details');
      node(d,'summary',t('Попередній D · лише для перегляду','Previous D · read only'));
      const list=node(d,'div',undefined,'ev-deltas');
      for(const x of s.previous)node(list,'span',x.task_id+' → '+x.staff_id+t(' · вікно ',' · window ')+x.window);
    }
    if(!s.run.plans_visible)node(root,'p',t('Складіть новий D. Порівняння відкриється після фіксації.','Create a new D. Comparison opens after finalization.'));
    if(s.failed){
      node(root,'p',t('Частину даних не підтверджено для цієї версії.','Some data is unverified for this revision.'));
      button(root,t('Звірити дані','Retry'),()=>details(s));
    }
    if(s.run.plans_visible && s.comparisons){
      for(const item of s.comparisons)compare(item);
      if(s.summary){
        const m=s.summary;
        node(root,'h4',t('Затверджено план ','Approved plan ')+m.plan_id+' · '+fmt(m.score));
        if(number(m.priority_ontime)&&number(m.priority_total))node(root,'p',t('Вчасно ','On time ')+m.priority_ontime+'/'+m.priority_total);
        const plans=s.run.proposals,alt=m.alternative;
        const chosen=plans.find(p=>p.plan_id===m.plan_id)?.metrics;
        const other=plans.find(p=>p.plan_id===alt?.plan_id)?.metrics;
        if(chosen&&other){
          node(root,'p',t('Альтернатива','Alternative')+' · '+alt.plan_id+' · '+fmt(alt.score)+
            (alt.equal_score?t(' · Бали рівні',' · Equal scores'):''));
          const facts=[
            [t('Пріоритети у строк','On time'),chosen.priority_ontime,other.priority_ontime],
            [t('Призначено','Assigned'),chosen.priority_assigned,other.priority_assigned],
            ...Object.keys(chosen.groups).map(k=>[k,chosen.groups[k].ontime,other.groups[k].ontime]),
            [t('Резерв бюджету','Budget reserve'),m.budget-chosen.spent,m.budget-other.spent],
            [t('Рівномірність, %','Balance, %'),100-chosen.spread_pp,100-other.spread_pp]
          ];
          const describe=([label,x,y])=>label+' · '+m.plan_id+' '+fmt(x)+' / '+alt.plan_id+' '+fmt(y);
          const plus=facts.filter(([,x,y])=>x>y).map(describe);
          const minus=facts.filter(([,x,y])=>x<y).map(describe);
          const none=t('За цими показниками різниці в цьому напрямі немає.','No such difference on these measures.');
          node(root,'p',t('Сильна сторона','Strength')+' · '+(plus[0]||none));
          node(root,'p',t('Слабка сторона','Weakness')+' · '+(minus[0]||none));
          if(plus.length&&minus.length)node(root,'p',t('Компроміс','Trade-off')+' · '+plus[0]+' ↔ '+minus[0]);
        }
        const change=m.adaptation;
        const effect=!change?t('Немає відповідного початкового плану.','No matching initial plan.'):
          change.restored_admissibility?t('Допустимість відновлено.','Feasibility restored.'):
          t('Виграш у балах ','Gain in points ')+fmt(change.adaptation_gain);
        node(root,'p',t('Адаптація','Adaptation')+' · '+effect);
        node(root,'p',t('Межі · Висновок стосується однієї синтетичної вправи. Відкладення робіт може збільшувати резерв.',
          'Limitations · This result applies to one synthetic exercise. Deferrals can increase the reserve.'));
      }
    }
  }
  globalThis.EventBoard={mount,reset,validLink};
})();
