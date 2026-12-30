/* Local navigation and observation tools. The app retains control over role visibility. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const nav = $('nav');
  const css = document.createElement('link');
  css.rel = 'stylesheet';
  css.href = './assets/workspace.css';
  document.head.append(css);
  const t = (uk,en) => document.documentElement.lang === 'en' ? en : uk;
  const mobile = matchMedia('(max-width: 900px)');
  const motion = matchMedia('(prefers-reduced-motion: no-preference)');
  const body = document.body;
  const groups = [
    ['Простір','Workspace','overview calendar-section','M3 10 12 3 21 10V21H15V14H9V21H3Z'],
    ['Керування','Manage','tasks timeline team-section matrix','M4 4H20V20H4ZM4 10H20M10 10V20'],
    ['Рішення','Decisions','manual-board analytics decision-lab','M4 20V12M12 20V4M20 20V9'],
    ['Взаємодія','Discuss','negotiations','M3 4H21V17H10L4 21V17H3Z'],
    ['Тренажер','Training','scenarios','M3 9 12 4 21 9 12 14ZM6 11V17Q12 22 18 17V11']
  ];
  const tools = document.createElement('div');
  tools.className = 'ws-tools';
  $('platform-cover').before(tools);
  const dialog = document.createElement('dialog');
  dialog.id = 'ws-study';
  dialog.setAttribute('aria-labelledby','ws-title');
  body.append(dialog);
  const actions = [
    ['compact','Згорнути меню','Collapse menu','☰'],
    ['steel','Сталева тема','Steel theme','◐'],
    ['focus','Фокус','Focus','◎'],
    ['full','На весь екран','Fullscreen','⛶'],
    ['study-action','Дослідження','Research','∿']
  ];
  const sections = [];
  let run, active, lastPlan, lang, points = new Map();
  let runningLabel;
  let started = null, elapsed = 0, eventAt = null, reaction = null, edits = 0, rows = [];
  const clock = () => elapsed + (started === null ? 0 : performance.now()-started);
  function freeze(){
    elapsed = clock();
    started = null;
    body.classList.remove('ws-running');
    if(runningLabel)runningLabel.remove();
  }
  function clearClock(){
    freeze();
    elapsed = edits = 0;
    eventAt = reaction = null;
  }
  function reset(){
    run = active = lastPlan = null;
    rows = [];
    points.clear();
    clearClock();
    clearInterval(ticker);
    if(dialog.open) dialog.close();
    dialog.replaceChildren();
    body.classList.remove('ws-focus');
    sync();
  }
  function usable(){
    return !!run && !nav.hidden && !$('dashboard').hidden;
  }
  function visible(){
    return usable() && run.plans_visible && active;
  }
  function closeMenus(){
    sections.forEach(s => s.open = false);
  }
  function sync(){
    tools.hidden = nav.hidden;
    if(nav.hidden && mobile.matches) closeMenus();
    if(!usable() && dialog.open) dialog.close();
    for(const [id,uk,en] of actions){
      const b = $('ws-'+id);
      if(!b) continue;
      b.hidden = (id==='study-action' && !usable()) || (id==='full' && !document.fullscreenEnabled);
      if(id!=='study-action') b.setAttribute('aria-pressed',String(id==='full' ? !!document.fullscreenElement : body.classList.contains('ws-'+id)));
      b.title = id==='compact' && body.classList.contains('ws-compact') ? t('Розгорнути меню','Expand menu') : t(uk,en);
      b.querySelector('span').textContent = b.title;
    }
    sections.forEach((s,i)=>{
      s.querySelector('summary span').textContent = t(...groups[i]);
      s.firstChild.title=t(...groups[i]);
      const hide = !s.querySelector('a:not([hidden]),button:not([hidden])');
      if(s.hidden!==hide)s.hidden=hide;
    });
  }
  function init(){
    nav.classList.add('ws-nav');
    for(const [i,g] of groups.entries()){
      const s = document.createElement('details');
      s.innerHTML = '<summary><svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+g[3]+'"/></svg><span></span></summary><div></div>';
      const menu = s.lastChild;
      for(const id of g[2].split(' ')){
        const a = nav.querySelector('a[href="#'+id+'"]');
        if(a) menu.append(a);
      }
      if(i===4){
        const b = document.createElement('button');
        b.id = 'ws-open';
        b.onclick = () => {closeMenus(); openStudy()};
        menu.append(b);
      }
      s.open = !mobile.matches;
      s.addEventListener('toggle',()=>{
        if(s.open && (mobile.matches || body.classList.contains('ws-compact')))
          sections.forEach(other=>{if(other!==s)other.open=false});
      });
      sections.push(s);
      nav.append(s);
    }
    function resize(){sections.forEach(s=>s.open=!mobile.matches&&!body.classList.contains('ws-compact'))}
    mobile.addEventListener('change',resize);
    for(const [id,,,icon] of actions){
      const b = document.createElement('button');
      b.id='ws-'+id;
      b.innerHTML='<b aria-hidden="true">'+icon+'</b><span></span>';
      b.onclick=async()=>{
        if(id==='study-action') return openStudy();
        if(id==='full'){
          try{if(document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen()}
          catch{b.disabled=true; b.title=t('Браузер заборонив повний екран','Fullscreen blocked')}
        }else body.classList.toggle('ws-'+id);
        if(id==='compact')resize();
        sync();
      };
      tools.append(b);
    }
    document.addEventListener('fullscreenchange',sync);
    document.addEventListener('click',e=>{
      const link=e.target.closest('#nav a');
      if(link){
        nav.querySelectorAll('a').forEach(a=>a.removeAttribute('aria-current'));
        link.setAttribute('aria-current','location');
        const target=$(link.hash.slice(1));
        if(target){target.tabIndex=-1; target.focus({preventScroll:true})}
      }
      if((mobile.matches||body.classList.contains('ws-compact'))&&(link||!nav.contains(e.target)))closeMenus();
    });
    document.addEventListener('keydown',e=>{
      if(e.key!=='Escape'||dialog.open)return;
      const s=nav.querySelector('details[open]:focus-within');
      if(s){s.open=false;s.firstChild.focus()}
      else {body.classList.remove('ws-focus');sync()}
    });
    document.addEventListener('visibilitychange',()=>{
      if(document.hidden && started!==null){freeze(); if(dialog.open)refreshClock(); else clearInterval(ticker)}
    });
    new MutationObserver(updateLabels).observe(nav,{attributes:true,subtree:true,attributeFilter:['hidden']});
    new MutationObserver(updateLabels).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
    new MutationObserver(updateLabels).observe($('dashboard'),{attributes:true,attributeFilter:['hidden']});
    updateLabels();
  }
  function updateLabels(){
    const open=$('ws-open');
    if(open && open.hidden===usable())open.hidden=!usable();
    if(open)open.textContent=t('Дослідження','Research');
    sync();
  }
  document.addEventListener('DOMContentLoaded',init);
  function highlight(person,on){
    if(!visible())return;
    const id=person.dataset.staff;
    const related=run.scenario.tasks.filter(x=>x.eligible.includes(id)).map(x=>x.id);
    document.querySelectorAll('#board [data-task]').forEach(el=>el.classList.toggle('ws-linked',on&&related.includes(el.dataset.task)));
    document.querySelectorAll('#team .person').forEach(el=>el.classList.toggle('ws-related',on&&el===person));
    const badge=person.querySelector('.ws-eligible');
    if(badge) badge.hidden=!on;
  }
  function paint(plan){
    const next=new Map();
    const animate=motion.matches && !document.hidden;
    for(const card of document.querySelectorAll('#manual-board [data-task-card]')){
      const key=card.dataset.taskCard, box=card.getBoundingClientRect(), prev=points.get(key);
      if(!box.width)continue;
      const x=box.left+scrollX, y=box.top+scrollY;
      next.set(key,{x,y});
      if(animate&&prev&&Math.hypot(x-prev.x,y-prev.y)>3 && Math.abs(y-prev.y)<innerHeight){
        card.animate([{transform:'translate('+(prev.x-x)+'px,'+(prev.y-y)+'px)'},{transform:'none'}],{duration:270,easing:'ease-out'});
      }
    }
    points=next;
    if(!plan)return;
    for(const person of document.querySelectorAll('#team .person')){
      const eligible=run.scenario.tasks.filter(x=>x.eligible.includes(person.dataset.staff));
      const badge=document.createElement('span');
      badge.className='ws-eligible';
      badge.hidden=true;
      badge.textContent=t('Допуски · ','Eligible · ')+eligible.map(x=>x.id).join(', ');
      person.append(badge);
      person.tabIndex=0;
      person.onmouseenter=person.onfocus=()=>highlight(person,true);
      person.onmouseleave=person.onblur=()=>highlight(person,false);
    }
    const key=plan.plan_id+':'+run.revision;
    if(animate&&key!==lastPlan){
      for(const el of document.querySelectorAll('#metrics strong,#metrics .value,#analytics .chart-card,#board .task-risk')){
        el.animate([{opacity:.58,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:320});
      }
    }
    lastPlan=key;
  }
  function show(r,p,l){
    if(run && (run.run_id!==r.run_id||run.my_role!==r.my_role||run.plans_visible&&!r.plans_visible))reset();
    const changed=run?.revision!==r.revision || lang!==l || run?.plans_visible!==r.plans_visible;
    run=r;active=r.plans_visible?p:null;lang=l;
    updateLabels();
    paint(active);
    if(changed && dialog.open)openStudy();
  }
  globalThis.DepartmentWorkspace={show,reset};

  // Observation time is explicitly started by the observer. No clock or marks are inferred from network events.
  const modes=['human','agent','assisted','post_training'];
  const labels=()=>[t('Людина самостійно','Unaided human'),t('Агентний план','Agent plan'),t('Людина з ШІ','AI-assisted human'),t('Після навчання','After training')];
  function snapshot(p){
    const m=p.metrics;
    return {plan:p.plan_id,onTime:m.priority_ontime,total:m.priority_total,
      hours:DepartmentCore.used(m),capacity:DepartmentCore.capacity(run.scenario),
      cost:m.spent,budget:run.scenario.budget,qualified:m.qualified_count,
      assigned:p.assignments.length,spreadPP:m.spread_pp};
  }
  function element(tag,parent,text){
    const el=document.createElement(tag);
    if(text!==undefined)el.textContent=text;
    parent.append(el);
    return el;
  }
  function button(parent,id,name,fn){
    const b=element('button',parent,name);
    b.type='button';b.id='ws-'+id;b.onclick=fn;return b;
  }
  function table(parent,headers,data){
    const box=element('div',parent);box.className='ws-table';box.tabIndex=0;
    const grid=element('table',box);
    const header=element('tr',element('thead',grid));
    headers.forEach(h=>element('th',header,h).scope='col');
    const contents=element('tbody',grid);
    for(const row of data){
      const tr=element('tr',contents);
      row.forEach((v,i)=>element(i?'td':'th',tr,v));
    }
  }
  function control(parent,text,id,options){
    const label=element('label',parent,text);
    const select=element('select',label);
    select.id='ws-'+id;
    for(const [i,name] of options.entries()) select.add(new Option(name,String(i)));
    return select;
  }
  const sec=x=>x==null?'—':(x/1000).toFixed(1);
  function refreshClock(){
    if(started!==null){
      if(!runningLabel)runningLabel=document.createElement('small');
      if(!runningLabel.isConnected)$('ws-study-action').append(runningLabel);
      runningLabel.textContent=' · '+Math.floor(clock()/1000)+t(' с',' s');
    }
    if(!$('ws-elapsed'))return;
    $('ws-elapsed').textContent=sec(clock())+t(' с',' s');
    $('ws-start').textContent=started===null?t('Старт / далі','Start / resume'):t('Пауза','Pause');
    $('ws-change').textContent=t('Перегляди рішення · ','Decision revisions · ')+edits;
    $('ws-event').disabled=started===null || eventAt!==null;
    $('ws-response').disabled=started===null || eventAt===null || reaction!==null;
    $('ws-response').textContent=t('Реакція · ','Response · ')+sec(reaction)+t(' с',' s');
    $('ws-change').disabled=started===null;
  }
  let ticker;
  dialog.onclose=()=>{if(started===null)clearInterval(ticker)};
  function openStudy(){
    if(!usable())return;
    dialog.replaceChildren();
    const head=element('div',dialog);head.className='ws-row';
    element('h2',head,t('Дослідження рішень','Decision research')).id='ws-title';
    button(head,'close',t('Закрити','Close'),()=>dialog.close());
    const meta=element('p',dialog,run.scenario.id+' · '+t('Версія ','Revision ')+run.revision+t(' · Локальний протокол',' · Local protocol'));
    meta.className='ws-meta';
    if(visible()){
      const metrics=run.proposals.map(snapshot);
      const pair=(a,b)=>b?a+'/'+b:'—';
      table(dialog,[t('План','Plan'),t('Вчасно','On time'),t('Години','Hours'),t('Бюджет','Budget'),t('За допуском','Qualified'),t('Розмах, в.п.','Spread, pp')],
        metrics.map(m=>[m.plan,pair(m.onTime,m.total),pair(m.hours,m.capacity),pair(m.cost,m.budget),pair(m.qualified,m.assigned),m.spreadPP.toFixed(1)]));
      element('small',dialog,t('Вчасно — серед пріоритетних завдань. Розмах — різниця між найбільшим і найменшим навантаженням.','Timeliness covers priority tasks. Spread is the difference between highest and lowest workloads.'));
    }else element('p',dialog,t('Порівняння відкриється після публікації планів.','Comparison opens after plans are published.'));
    const timer=element('div',dialog);timer.className='ws-row ws-clock';
    element('strong',timer).id='ws-elapsed';
    button(timer,'start','',()=>{
      if(started!==null)freeze();
      else {started=performance.now();body.classList.add('ws-running')}
      refreshClock();
    });
    button(timer,'change','',()=>{edits++;refreshClock()});
    button(timer,'event',t('Позначити зміну умов','Mark condition change'),()=>{eventAt=clock();refreshClock()});
    button(timer,'response','',()=>{reaction=clock()-eventAt;refreshClock()});
    button(timer,'zero',t('Скинути замір','Reset timer'),()=>{clearClock();refreshClock()});
    refreshClock();
    element('small',dialog,t('Запустіть замір і закрийте вікно для роботи на дошці. Лічильник переглядів, зміна умов та реакція позначаються вручну. Приховування вкладки ставить час на паузу.','Start timing and close this dialog to work. Mark revisions, a change and response manually. Hiding the tab pauses timing.'));
    if(visible()){
      const form=element('div',dialog);form.className='ws-row ws-form';
      const mode=control(form,t('Умова досліду','Condition'),'mode',['—',...labels()]);
      const plan=control(form,t('План','Plan'),'plan',run.proposals.map(p=>p.plan_id));
      plan.selectedIndex=run.proposals.findIndex(p=>p.plan_id===active.plan_id);
      const criteria=['goal','constraints','tradeoff','adaptation'];
      const names=[t('Мета','Goal'),t('Обмеження','Constraints'),t('Компроміс','Trade-off'),t('Адаптація','Adaptation')];
      const marks=names.map((n,i)=>control(form,n,criteria[i],['—','0','1','2']));
      element('small',dialog,t('Оцінка пояснення спостерігачем. 0 — немає, 1 — часткове, 2 — обґрунтоване даними. Пропуск не дорівнює нулю. Умову обирайте за фактичним протоколом вправи.','Observer rating. 0 absent, 1 partial, 2 supported by data. Missing is not zero. Select the actual experimental condition.'));
      const controls=element('div',dialog);controls.className='ws-row';
      const status=element('p',dialog);status.setAttribute('role','status');
      button(controls,'record',t('Додати спостереження','Record observation'),()=>{
        const source=run?.proposals[plan.selectedIndex];
        if(!visible()||!source)return;
        const condition=modes[mode.selectedIndex-1];
        if(!condition){status.textContent=t('Оберіть умову досліду.','Select a condition.');mode.focus();return}
        if((condition==='agent'&&!['A','B'].includes(source.plan_id)) || (['human','post_training'].includes(condition)&&source.plan_id!=='D') || (condition==='assisted'&&!['C','D'].includes(source.plan_id))){
          status.textContent=t('Для агентного плану оберіть A або B. Для самостійної роботи чи перевірки після навчання потрібен опублікований D. Для роботи з ШІ оберіть C або D.','Choose A/B for an agent plan. Independent and post-training trials require a published D. Assisted trials require C or D.');return
        }
        freeze();
        const scores=marks.map(m=>m.selectedIndex?Number(m.value)-1:null);
        rows.push({...snapshot(source),condition,revision:run.revision,
          observedMs:elapsed?Math.round(elapsed):null,manualRevisions:elapsed?edits:null,
          changeMs:eventAt===null?null:Math.round(eventAt),reactionMs:reaction===null?null:Math.round(reaction),
          rubric:Object.fromEntries(criteria.map((key,i)=>[key,scores[i]])),
          totalScore:scores.includes(null)?null:scores.reduce((a,b)=>a+b,0)});
        clearClock(); openStudy(); $('ws-record').focus();
      });
      if(rows.length){
        button(controls,'export',t('Зберегти JSON','Save JSON'),()=>{
          const file=new Blob([JSON.stringify({schema:'observation-v1',scenario:run.scenario.id,observerRole:run.my_role,rows},null,2)],{type:'application/json'});
          const a=document.createElement('a');a.download='observations.json';a.href=URL.createObjectURL(file);
          a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
        });
        button(controls,'undo',t('Прибрати останнє','Undo last'),()=>{rows.pop();openStudy()});
        table(dialog,[t('Умова','Condition'),t('План','Plan'),t('Вчасно','On time'),t('Час, с','Time, s'),t('Перегляди','Revisions'),t('Реакція, с','Response, s'),t('Бал / 8','Score / 8')],
          rows.map(r=>[labels()[modes.indexOf(r.condition)],r.plan,r.onTime+'/'+r.total,sec(r.observedMs),r.manualRevisions??'—',sec(r.reactionMs),r.totalScore??'—']));
      }
    }
    element('p',dialog,t('Експериментальний протокол. Це спостереження, а не доказ ефективності ШІ. Збережіть JSON до перечитування спроби, перезавантаження чи виходу.','Pilot observations cannot establish AI effectiveness. Export before re-reading, reloading or leaving.'));
    if(!dialog.open) dialog.showModal();
    clearInterval(ticker);
    ticker=setInterval(refreshClock,250);
  }
})();

