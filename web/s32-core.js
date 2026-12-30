/* S3.2 live core. No mock assignments or metrics in this module. */
function createCore(){
  const ids=["week-01","grant-01","course-01"];
  const staffNames=[["P1","Професорка з ШІ","AI professor",8],["P2","Доцент з моделювання","Associate professor of modelling",8],["P3","Викладачка Python","Python lecturer",6],["P4","Викладач баз даних","Database lecturer",6],["P5","Асистентка з аналітики","Analytics assistant",4]];
  const rows=[["C1","Оновити курс з основ ШІ","Update the AI fundamentals course","teaching",6,2,["P1","P3"]],["C2","Оновити курс з моделювання","Update the modelling course","teaching",6,2,["P2","P4"]],["C3","Підготувати практикум Python","Prepare a Python workshop","teaching",4,2,["P3","P4"]],["C4","Підготувати лабораторну з SQL","Prepare an SQL lab","teaching",4,1,["P4","P5"]],["R1","Провести дослід із навчанням з підкріпленням","Run a reinforcement learning experiment","research",8,5,["P1","P2"]],["R2","Побудувати модель навантаження","Build a workload model","research",6,4,["P2","P3"]],["R3","Проаналізувати набір даних","Analyse a dataset","research",4,3,["P4","P5"]],["M1","Проконсультувати аспіранта А","Advise PhD student A","mentoring",2,1,["P1","P3"]],["M2","Проконсультувати аспірантку Б","Advise PhD student B","mentoring",2,1,["P2","P5"]]];
  const names={"A":["Спочатку навчання","Teaching first"],"B":["Спочатку наука","Research first"]};
  const reasons={"A":["Курси → консультації → дослідження","Courses → mentoring → research"],"B":["Дослідження → консультації → курси","Research → mentoring → courses"]};
  const groupsFor=id=>id==="grant-01"?["E","G"]:id==="course-01"?["N","S"]:[];
  const translations={"Професор кафедри":"Professor","Доцент кафедри":"Associate professor","Старший викладач кафедри":"Senior lecturer","Викладач кафедри":"Lecturer","Ад'юнкт":"Doctoral researcher","Ад’юнкт":"Doctoral researcher","Контрольний тиждень":"Control week","Професорка з ШІ":"AI professor","Доцент з моделювання":"Associate professor of modelling","Викладачка Python":"Python lecturer","Викладач баз даних":"Database lecturer","Асистентка з аналітики":"Analytics assistant","Оновити курс з основ ШІ":"Update the AI fundamentals course","Оновити курс з моделювання":"Update the modelling course","Підготувати практикум Python":"Prepare a Python workshop","Підготувати лабораторну з SQL":"Prepare an SQL lab","Провести дослід із навчанням з підкріпленням":"Run a reinforcement learning experiment","Побудувати модель навантаження":"Build a workload model","Проаналізувати набір даних":"Analyse a dataset","Проконсультувати аспіранта А":"Advise PhD student A","Проконсультувати аспірантку Б":"Advise PhD student B","Спочатку навчання":"Teaching first","Спочатку наука":"Research first","Курси → консультації → дослідження":"Courses → mentoring → research","Дослідження → консультації → курси":"Research → mentoring → courses","Потрібно виконати навчальні, наукові та консультаційні завдання за обмежених ресурсів.":"Teaching, research and mentoring tasks must be completed with limited resources.","Міжнародний грант і екзаменаційна сесія":"International grant and examinations","До кінця першого вікна слід підготувати три частини грантової заявки та паралельно підготувати матеріали для екзаменів.":"Prepare three parts of a grant application by the end of window 1, while also preparing exam materials.","Нова дисципліна і завершення досліджень":"New course and research deadlines","Термінова розробка нової дисципліни одночасно із завершенням планових досліджень. Лише академічне планування на синтетичних даних.":"Urgent development of a new course alongside scheduled research. Academic planning with synthetic data only.","Наукова методологія та проєктування курсів":"Research methodology and course design","Моделювання та планування":"Modelling and planning","Практикуми й опрацювання даних":"Workshops and data processing","Оцінювання та робота з даними":"Assessment and data work","Аналітика й оформлення матеріалів":"Analytics and materials preparation","Підготувати екзаменаційні завдання":"Prepare exam questions","Перевірити практичну частину іспиту":"Review practical exam materials","Підготувати відомості й розклад консультацій":"Prepare records and consultation schedule","Підготувати методологію заявки":"Prepare grant methodology","Скласти план опрацювання даних":"Plan data processing","Звести кошторис і пакет документів":"Compile budget and documents","Додати необов’язковий аналіз чутливості":"Add optional sensitivity analysis","Узгодити програму та результати навчання":"Agree syllabus and learning outcomes","Підготувати практикум на синтетичних даних":"Prepare a workshop using synthetic data","Підготувати рубрику оцінювання":"Prepare the assessment rubric","Додати факультативний семінар":"Add an optional seminar","Завершити серію модельних експериментів":"Complete model experiments","Узагальнити експериментальні дані":"Summarise experimental data","Завершити методологічний розділ звіту":"Finish the methodology section","Курси, потім консультації та дослідження.":"Courses, then mentoring and research.","Дослідження, потім консультації та курси.":"Research, then mentoring and courses."};
  const translate=(value,lang)=>lang==="en"&&Object.hasOwn(translations,value)?translations[value]:value;
  const total=o=>Object.values(o??{}).reduce((sum,n)=>sum+Number(n),0);
  const used=m=>Object.values(m.hours??{}).reduce((sum,o)=>sum+total(o),0);
  const capacity=s=>s.staff.reduce((sum,p)=>sum+total(p.capacity),0);
  const roleOk=x=>["head","education","research"].includes(x);
  const uuidOk=x=>typeof x==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(x);
  const integer=x=>Number.isInteger(x)&&x>=0;
  const invalid=()=>Object.assign(new Error("invalid_response"),{code:"invalid_response"});

  const clone=x=>JSON.parse(JSON.stringify(x));
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const modeOk=x=>x==="standard"||x==="human_first";
  const sourceOk=x=>["blank","A","B"].includes(x);
  const fail=(code,status)=>Object.assign(new Error(code),{code,status});
  const valid=(condition)=>{if(!condition)throw invalid()};
  function checkScenario(s){
    valid(s&&ids.includes(s.id)&&typeof s.title==="string"&&typeof s.event==="string"&&integer(s.budget)&&same(s.windows,s.id==="week-01"?[1]:[1,2]));
    valid(Array.isArray(s.staff)&&s.staff.length===5&&same(s.staff.map(x=>x.id).sort(),["P1","P2","P3","P4","P5"])&&s.staff.every(x=>typeof x.name==="string"&&x.capacity&&same(Object.keys(x.capacity).sort(),s.windows.map(String))&&s.windows.every(w=>integer(x.capacity[w]))));
    valid(Array.isArray(s.tasks)&&s.tasks.length>0&&new Set(s.tasks.map(t=>t.id)).size===s.tasks.length&&s.tasks.every(t=>typeof t.id==="string"&&typeof t.title==="string"&&["teaching","research","mentoring"].includes(t.area)&&integer(t.hours)&&t.hours>0&&integer(t.cost)&&s.windows.includes(t.due)&&typeof t.priority==="boolean"&&Array.isArray(t.eligible)&&t.eligible.length>0&&new Set(t.eligible).size===t.eligible.length&&t.eligible.every(id=>s.staff.some(p=>p.id===id))));
    return s;
  }
  function checkAssignments(s,a){
    valid(Array.isArray(a)&&new Set(a.map(x=>x.task_id)).size===a.length&&a.every(x=>s.tasks.some(t=>t.id===x.task_id&&t.eligible.includes(x.staff_id))&&s.staff.some(p=>p.id===x.staff_id)&&s.windows.includes(x.window)));
    return a.map(x=>({task_id:x.task_id,staff_id:x.staff_id,window:x.window}));
  }
  function checkMetrics(s,m,a){
    const groupIds=groupsFor(s.id),idsSet=new Set(s.tasks.map(t=>t.id));
    valid(m&&integer(m.spent)&&m.spent<=s.budget&&m.hours&&m.completed&&["teaching","research","mentoring"].every(k=>integer(m.completed[k]))&&m.priority_total===s.tasks.filter(t=>t.priority).length&&integer(m.priority_assigned)&&integer(m.priority_ontime)&&m.priority_ontime<=m.priority_assigned&&m.priority_assigned<=m.priority_total&&integer(m.qualified_count)&&integer(m.overloaded_count)&&Number.isFinite(m.spread_pp)&&m.spread_pp>=0&&m.spread_pp<=100);
    valid(s.staff.every(p=>m.hours[p.id]&&s.windows.every(w=>integer(m.hours[p.id][w])))&&Array.isArray(m.late)&&Array.isArray(m.deferred)&&[...m.late,...m.deferred].every(id=>idsSet.has(id))&&m.groups&&same(Object.keys(m.groups).sort(),[...groupIds].sort())&&groupIds.every(k=>integer(m.groups[k]?.total)&&m.groups[k].total===3&&integer(m.groups[k].ontime)&&m.groups[k].ontime<=3));
    valid(s.id==="grant-01"?typeof m.grant_ready==="boolean"&&m.grant_ready===(m.groups.G.ontime===3):m.grant_ready===null);
    if(a)valid(m.qualified_count<=a.length&&m.late.every(id=>a.some(x=>x.task_id===id))&&m.deferred.every(id=>!a.some(x=>x.task_id===id)));
    return m;
  }
  function checkRun(raw){
    valid(raw&&uuidOk(raw.run_id)&&integer(raw.revision)&&["open","approved"].includes(raw.status)&&roleOk(raw.my_role)&&Array.isArray(raw.proposals));
    valid(Object.keys(raw).every(k=>["run_id","revision","status","rules_version","scenario","proposals","negotiation","recommendations","result","mode","plans_visible","manual","my_role","active_roles"].includes(k)));
    const s=checkScenario(raw.scenario),meta=["mode","plans_visible","manual"],present=meta.filter(k=>Object.hasOwn(raw,k));
    valid(present.length===0||present.length===3);
    const r=present.length?raw:{...raw,mode:"standard",plans_visible:true,manual:{status:"pending",source:null}};
    valid(modeOk(r.mode)&&typeof r.plans_visible==="boolean"&&r.manual&&["pending","fixed"].includes(r.manual.status)&&Object.keys(r.manual).every(k=>["status","source"].includes(k)));
    const fixed=r.manual.status==="fixed";
    valid(r.plans_visible===(r.mode==="standard"||fixed)&&(fixed?sourceOk(r.manual.source)&&r.revision>0:r.manual.source===null)&&!(r.mode==="human_first"&&fixed&&r.manual.source!=="blank"));
    const n=r.negotiation;
    valid(n&&["explain_only","ready","discussing","awaiting_confirmation","agreed","no_agreement"].includes(n.status)&&integer(n.accepted_count)&&typeof n.summary==="string"&&[null,"A","B"].includes(n.base_plan_id));
    const initial=s.id==="week-01"?"explain_only":"ready";
    if(!r.plans_visible||r.revision===0||s.id==="week-01"||["ready","explain_only"].includes(n.status))valid(n.status===initial&&n.base_plan_id===null&&!n.summary&&n.accepted_count===0);
    else valid(n.base_plan_id!==null&&(n.status!=="agreed"||n.accepted_count>0)&&(n.status!=="no_agreement"||n.accepted_count===0));
    const expected=r.plans_visible?(fixed?["A","B","D"]:["A","B"]):[];
    if(n.status==="agreed")expected.push("C");
    valid(same(r.proposals.map(p=>p.plan_id),expected));
    if(!r.plans_visible){
      valid(r.status==="open"&&r.result===null&&Array.isArray(r.recommendations)&&r.recommendations.length===0&&r.negotiation&&r.negotiation.base_plan_id===null&&!r.negotiation.summary&&r.negotiation.accepted_count===0);
      valid(Object.keys(r).every(k=>["run_id","revision","status","rules_version","scenario","proposals","negotiation","recommendations","result","mode","plans_visible","manual","my_role","active_roles"].includes(k)));
    }
    for(const p of r.proposals){valid(typeof p.title==="string"&&typeof p.reason==="string"&&Array.isArray(p.notes)&&p.assignments?.length>0);checkMetrics(s,p.metrics,checkAssignments(s,p.assignments))}
    valid(Array.isArray(r.recommendations)&&r.recommendations.length<=2&&new Set(r.recommendations.map(x=>x.role)).size===r.recommendations.length&&
      r.recommendations.every(x=>["education","research"].includes(x.role)&&expected.includes(x.plan_id)&&typeof x.reason==="string"&&x.reason.trim().length>0));
    if(r.status==="open")valid(r.result===null);
    if(r.status==="approved")valid(r.result&&r.proposals.some(p=>p.plan_id===r.result.plan_id));
    return r;
  }
  function checkDraft(run,d){
    valid(d&&Object.keys(d).every(k=>["run_id","revision","draft_revision","source","assignments","metrics"].includes(k))&&uuidOk(d.run_id)&&d.run_id.toLowerCase()===run.run_id.toLowerCase()&&d.revision===run.revision&&integer(d.draft_revision)&&sourceOk(d.source)&&!(run.mode==="human_first"&&d.source!=="blank"));
    const a=checkAssignments(run.scenario,d.assignments);checkMetrics(run.scenario,d.metrics,a);return {...d,assignments:a};
  }
  function checkPreview(run,p,a){
    valid(p&&Object.keys(p).every(k=>["metrics","can_finalize"].includes(k))&&typeof p.can_finalize==="boolean"&&p.can_finalize===(a.length>0));checkMetrics(run.scenario,p.metrics,a);return p;
  }
  function api(fetcher,{onDenied=()=>{}}={}){
    async function request(path,method="GET",body,key){
      let response;
      try{response=await fetcher("/api/v2"+path,{method,credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json",...(body===undefined?{}:{"Content-Type":"application/json"}),...(key?{"Idempotency-Key":key}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})})}
      catch{throw fail("network")}
      if(response.status===204&&path==="/logout"&&method==="POST"&&response.ok)return null;
      let data;try{data=await response.json()}catch{data=null}
      if(!response.ok){const error=fail(typeof data?.detail==="string"?data.detail:"http_"+response.status,response.status);if(response.status===401||response.status===403)onDenied(error);throw error}
      if(!data)throw invalid();return data;
    }
    const path=id=>{if(!uuidOk(id))throw fail("not_found",404);return "/runs/"+encodeURIComponent(id)};
    const editable=r=>{if(r.my_role!=="head")throw fail("forbidden",403);if(r.status!=="open"||r.manual.status!=="pending")throw fail("manual_fixed",409)};
    const input=(r,source,assignments)=>{editable(r);if(!sourceOk(source)||(r.mode==="human_first"&&source!=="blank"))throw fail("invalid_input",422);return {source,assignments:checkAssignments(r.scenario,assignments)}};
    const versions=(r,d)=>{valid(integer(d.draft_revision)&&d.revision===r.revision);return {expected_revision:r.revision,expected_draft_revision:d.draft_revision}};
    return {
      async read(id){const r=checkRun(await request(path(id)));valid(r.run_id.toLowerCase()===id.toLowerCase());return r},
      async recoverCreation({id,mode,key}){
        if(!uuidOk(key))throw fail("invalid_input",422);
        const r=checkRun(await request("/run-creations/current","GET",undefined,key));
        valid(r.scenario.id===id&&r.mode===mode);
        return r;
      },
      async analysis(r,weights){
        if(!r.plans_visible||!roleOk(r.my_role))throw fail("manual_required",409);
        const url=path(r.run_id)+"/analysis";
        return weights?request(url+"/preview","POST",{weights}):request(url);
      },
      async decide(r,plan_id,reason){
        if(!roleOk(r.my_role)||!r.plans_visible||r.status!=="open")throw fail("forbidden",403);
        if(!r.proposals.some(p=>p.plan_id===plan_id)||!reason.trim()||reason.trim().length>300)throw fail("invalid_input",422);
        const head=r.my_role==="head";
        const next=checkRun(await request(path(r.run_id)+(head?"/turns":"/recommendation"),head?"POST":"PUT",
          {expected_revision:r.revision,plan_id,reason:reason.trim()}));
        valid(next.run_id===r.run_id&&next.my_role===r.my_role&&next.revision===r.revision+1&&next.status===(head?"approved":"open"));
        return next;
      },
      async create(id,mode="standard",key,exercise,weights){
        if((key!==undefined&&!uuidOk(key))||(exercise&&!uuidOk(exercise)))throw fail("invalid_input",422);
        if(!ids.includes(id)||!modeOk(mode))throw fail("invalid_input",422);const r=checkRun(await request("/runs","POST",{scenario_id:id,mode,...(exercise?{exercise_id:exercise}:weights?{weights}:{})},key));valid(r.scenario.id===id&&r.mode===mode);return r},
      async me(){const me=await request("/me");valid(me&&roleOk(me.my_role));return me.my_role},
      async initial(id){const role=await this.me();if(id!==null){const run=await this.read(id);if(run.my_role!==role){const e=fail("forbidden",403);onDenied(e);throw e}return {role,run}}if(role!=="head")return {role,scenarios:[]};const raw=await request("/scenarios");const list=Array.isArray(raw)?raw:raw.scenarios;valid(Array.isArray(list)&&list.every(s=>typeof s?.id==="string"&&typeof s.title==="string"&&typeof s.event==="string"));return {role,scenarios:list}},
      async logout(){const result=await request("/logout","POST");if(result!==null)throw invalid();return true},
      async draft(r){editable(r);return checkDraft(r,await request(path(r.run_id)+"/manual"))},
      async preview(r,source,a){const b=input(r,source,a);return checkPreview(r,await request(path(r.run_id)+"/manual/preview","POST",b),b.assignments)},
      async save(r,d,source,a){const b={...input(r,source,a),...versions(r,d)};const next=checkDraft(r,await request(path(r.run_id)+"/manual","PUT",b));valid(next.draft_revision===d.draft_revision+1&&next.source===b.source&&same(next.assignments,b.assignments));return next},
      async finalize(r,d){editable(r);const next=checkRun(await request(path(r.run_id)+"/manual/finalize","POST",versions(r,d)));valid(next.run_id===r.run_id&&next.my_role===r.my_role&&next.status==="open"&&(!r.plans_visible||same(next.proposals.filter(p=>p.plan_id!=="D"),r.proposals))&&next.mode===r.mode&&same(next.scenario,r.scenario)&&next.revision===r.revision+1&&next.manual.status==="fixed"&&next.manual.source===d.source&&same(next.proposals.find(p=>p.plan_id==="D").assignments,d.assignments));return next}
    };
  }
  function monthInfo(year,month){
    const days=new Date(Date.UTC(year,month+1,0)).getUTCDate(),offset=(new Date(Date.UTC(year,month,1)).getUTCDay()+6)%7;
    return {days,offset};
  }
  function roster(year,month){
    const {days}=monthInfo(year,month),out=[];
    for(let d=1;d<=days&&out.length<staffNames.length;d++){const w=new Date(Date.UTC(year,month,d)).getUTCDay();if(w>=1&&w<=5)out.push({day:d,id:staffNames[out.length][0]})}
    return out;
  }

  return {ids,staffNames,groupsFor,translate,total,used,capacity,clone,same,checkRun,checkDraft,checkPreview,api,monthInfo,roster,fail};
}
const DepartmentCore=createCore();
if(typeof module!=="undefined"&&module.exports)module.exports=DepartmentCore;else globalThis.DepartmentCore=DepartmentCore;
