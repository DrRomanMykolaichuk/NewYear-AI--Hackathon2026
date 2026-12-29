/* S3.1: read-only A/B snapshots, dates and HTTP v2 transport */
function createCore(){
  const fixtures=typeof module!=="undefined"&&module.exports?require("./s3-fixtures.js"):globalThis.S3Fixtures;
  const ids=["week-01","grant-01","course-01"];
  const clone=x=>JSON.parse(JSON.stringify(x));
  const fixture=(id="week-01")=>clone(fixtures[ids.includes(id)?id:"week-01"]);
  const demoCatalog=()=>ids.map(id=>{const {title,event}=fixtures[id].scenario;return {id,title,event}});
  const staffNames=[["P1","Професорка з ШІ","AI professor",8],["P2","Доцент з моделювання","Associate professor of modelling",8],["P3","Викладачка Python","Python lecturer",6],["P4","Викладач баз даних","Database lecturer",6],["P5","Асистентка з аналітики","Analytics assistant",4]];
  const rows=[["C1","Оновити курс з основ ШІ","Update the AI fundamentals course","teaching",6,2,["P1","P3"]],["C2","Оновити курс з моделювання","Update the modelling course","teaching",6,2,["P2","P4"]],["C3","Підготувати практикум Python","Prepare a Python workshop","teaching",4,2,["P3","P4"]],["C4","Підготувати лабораторну з SQL","Prepare an SQL lab","teaching",4,1,["P4","P5"]],["R1","Провести дослід із навчанням з підкріпленням","Run a reinforcement learning experiment","research",8,5,["P1","P2"]],["R2","Побудувати модель навантаження","Build a workload model","research",6,4,["P2","P3"]],["R3","Проаналізувати набір даних","Analyse a dataset","research",4,3,["P4","P5"]],["M1","Проконсультувати аспіранта А","Advise PhD student A","mentoring",2,1,["P1","P3"]],["M2","Проконсультувати аспірантку Б","Advise PhD student B","mentoring",2,1,["P2","P5"]]];
  const names={"A":["Спочатку навчання","Teaching first"],"B":["Спочатку наука","Research first"]};
  const reasons={"A":["Курси → консультації → дослідження","Courses → mentoring → research"],"B":["Дослідження → консультації → курси","Research → mentoring → courses"]};
  const groupsFor=id=>id==="grant-01"?["E","G"]:id==="course-01"?["N","S"]:[];
  const translations={"Контрольний тиждень":"Control week","Професорка з ШІ":"AI professor","Доцент з моделювання":"Associate professor of modelling","Викладачка Python":"Python lecturer","Викладач баз даних":"Database lecturer","Асистентка з аналітики":"Analytics assistant","Оновити курс з основ ШІ":"Update the AI fundamentals course","Оновити курс з моделювання":"Update the modelling course","Підготувати практикум Python":"Prepare a Python workshop","Підготувати лабораторну з SQL":"Prepare an SQL lab","Провести дослід із навчанням з підкріпленням":"Run a reinforcement learning experiment","Побудувати модель навантаження":"Build a workload model","Проаналізувати набір даних":"Analyse a dataset","Проконсультувати аспіранта А":"Advise PhD student A","Проконсультувати аспірантку Б":"Advise PhD student B","Спочатку навчання":"Teaching first","Спочатку наука":"Research first","Курси → консультації → дослідження":"Courses → mentoring → research","Дослідження → консультації → курси":"Research → mentoring → courses","Потрібно виконати навчальні, наукові та консультаційні завдання за обмежених ресурсів.":"Teaching, research and mentoring tasks must be completed with limited resources.","Міжнародний грант і екзаменаційна сесія":"International grant and examinations","До кінця першого вікна слід підготувати три частини грантової заявки та паралельно підготувати матеріали для екзаменів.":"Prepare three parts of a grant application by the end of window 1, while also preparing exam materials.","Нова дисципліна і завершення досліджень":"New course and research deadlines","Термінова розробка нової дисципліни одночасно із завершенням планових досліджень. Лише академічне планування на синтетичних даних.":"Urgent development of a new course alongside scheduled research. Academic planning with synthetic data only.","Наукова методологія та проєктування курсів":"Research methodology and course design","Моделювання та планування":"Modelling and planning","Практикуми й опрацювання даних":"Workshops and data processing","Оцінювання та робота з даними":"Assessment and data work","Аналітика й оформлення матеріалів":"Analytics and materials preparation","Підготувати екзаменаційні завдання":"Prepare exam questions","Перевірити практичну частину іспиту":"Review practical exam materials","Підготувати відомості й розклад консультацій":"Prepare records and consultation schedule","Підготувати методологію заявки":"Prepare grant methodology","Скласти план опрацювання даних":"Plan data processing","Звести кошторис і пакет документів":"Compile budget and documents","Додати необов’язковий аналіз чутливості":"Add optional sensitivity analysis","Узгодити програму та результати навчання":"Agree syllabus and learning outcomes","Підготувати практикум на синтетичних даних":"Prepare a workshop using synthetic data","Підготувати рубрику оцінювання":"Prepare the assessment rubric","Додати факультативний семінар":"Add an optional seminar","Завершити серію модельних експериментів":"Complete model experiments","Узагальнити експериментальні дані":"Summarise experimental data","Завершити методологічний розділ звіту":"Finish the methodology section","Курси, потім консультації та дослідження.":"Courses, then mentoring and research.","Дослідження, потім консультації та курси.":"Research, then mentoring and courses."};
  const translate=(value,lang)=>lang==="en"&&Object.hasOwn(translations,value)?translations[value]:value;
  const total=o=>Object.values(o??{}).reduce((sum,n)=>sum+Number(n),0);
  const used=m=>Object.values(m.hours??{}).reduce((sum,o)=>sum+total(o),0);
  const capacity=s=>s.staff.reduce((sum,p)=>sum+total(p.capacity),0);
  const roleOk=x=>["head","education","research"].includes(x);
  const uuidOk=x=>typeof x==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(x);
  const integer=x=>Number.isInteger(x)&&x>=0;
  const invalid=()=>Object.assign(new Error("invalid_response"),{code:"invalid_response"});
  function checkRun(r){
    if(!r||r.plans_visible===false||r.mode==="human_first"||typeof r.run_id!=="string"||!integer(r.revision)||!["open","approved"].includes(r.status)||!roleOk(r.my_role)||!r.scenario||!Array.isArray(r.proposals)||!r.proposals.length)throw invalid();
    const s=r.scenario;
    if(!ids.includes(s.id)||JSON.stringify(s.windows)!==JSON.stringify(s.id==="week-01"?[1]:[1,2])||typeof s.title!=="string"||typeof s.event!=="string"||!integer(s.budget)||!Array.isArray(s.staff)||!s.staff.length||!Array.isArray(s.tasks)||!s.tasks.length||!Array.isArray(s.windows)||!s.windows.length||!s.windows.every(integer))throw invalid();
    if(s.staff.some(x=>typeof x.id!=="string"||typeof x.name!=="string"||!x.capacity||s.windows.some(w=>!integer(x.capacity[w])))||s.tasks.some(x=>typeof x.id!=="string"||typeof x.title!=="string"||!["teaching","research","mentoring"].includes(x.area)||!integer(x.hours)||!integer(x.cost)||!s.windows.includes(x.due)||typeof x.priority!=="boolean"||!Array.isArray(x.eligible)||!x.eligible.every(id=>s.staff.some(v=>v.id===id))))throw invalid();
    const taskIds=new Set(s.tasks.map(x=>x.id)),staffIds=new Set(s.staff.map(x=>x.id));
    if(taskIds.size!==s.tasks.length||staffIds.size!==5||s.staff.length!==5||!["P1","P2","P3","P4","P5"].every(id=>staffIds.has(id))||new Set(r.proposals.map(x=>x.plan_id)).size!==r.proposals.length)throw invalid();
    for(const p of r.proposals){
      const m=p.metrics;
      if(!["A","B"].includes(p.plan_id)||typeof p.title!=="string"||typeof p.reason!=="string"||!Array.isArray(p.assignments)||p.assignments.some(a=>!taskIds.has(a.task_id)||!staffIds.has(a.staff_id)||!s.windows.includes(a.window))||!m||!integer(m.spent)||!m.hours||!m.completed||!["teaching","research","mentoring"].every(k=>integer(m.completed[k]))||!Array.isArray(m.deferred)||!Array.isArray(m.late)||![...m.deferred,...m.late].every(id=>taskIds.has(id))||!integer(m.priority_total)||!integer(m.priority_ontime)||!Number.isFinite(m.spread_pp)||s.staff.some(x=>!m.hours[x.id]||s.windows.some(w=>!integer(m.hours[x.id][w]))))throw invalid();
      const groups=groupsFor(s.id);if(!m.groups||Object.keys(m.groups).sort().join(",")!==[...groups].sort().join(",")||groups.some(k=>!m.groups[k]||!integer(m.groups[k].total)||!integer(m.groups[k].ontime)||m.groups[k].total!==3||m.groups[k].ontime>m.groups[k].total)||!integer(m.qualified_count)||!integer(m.overloaded_count)||!integer(m.priority_assigned)||m.priority_assigned>m.priority_total||m.priority_ontime>m.priority_assigned||m.qualified_count>p.assignments.length||(s.id==="grant-01"?typeof m.grant_ready!=="boolean"||m.grant_ready!==(m.groups.G.ontime===3):m.grant_ready!==null))throw invalid();
    }
    if(r.proposals.length!==2||!r.proposals.some(p=>p.plan_id==="A")||!r.proposals.some(p=>p.plan_id==="B")||(s.id==="week-01"&&r.proposals.some(p=>p.plan_id==="C")))throw invalid();
    if(r.status==="approved"&&(!r.result||!r.proposals.some(p=>p.plan_id===r.result.plan_id)))throw invalid();
    return r;
  }
  function api(fetcher){
    async function request(path,body){
      let response;
      try{response=await fetcher("/api/v2"+path,{method:body===undefined?"GET":"POST",credentials:"same-origin",cache:"no-store",headers:body===undefined?{"Accept":"application/json"}:{"Accept":"application/json","Content-Type":"application/json"},...(body===undefined?{}:{body:JSON.stringify(body)})})}
      catch{throw Object.assign(new Error("network"),{code:"network"})}
      let data;try{data=await response.json()}catch{data=null}
      if(!response.ok)throw Object.assign(new Error("http_"+response.status),{status:response.status,code:typeof data?.detail==="string"?data.detail:"http_"+response.status});
      if(!data)throw Object.assign(new Error("invalid_response"),{code:"invalid_response"});
      return data;
    }
    return {async read(id){if(!uuidOk(id))throw Object.assign(new Error("not_found"),{status:404,code:"not_found"});const r=checkRun(await request("/runs/"+encodeURIComponent(id)));if(r.run_id.toLowerCase()!==id.toLowerCase())throw invalid();return r},
      async create(id){if(!ids.includes(id))throw Object.assign(new Error("not_found"),{status:404,code:"not_found"});const r=checkRun(await request("/runs",{scenario_id:id}));if(!uuidOk(r.run_id)||r.scenario.id!==id)throw invalid();return r},
      async initial(id){if(id!==null)return {run:await this.read(id)};
        const [me,raw]=await Promise.all([request("/me"),request("/scenarios")]);
        const list=Array.isArray(raw)?raw:raw.scenarios;
        if(!roleOk(me.my_role)||!Array.isArray(list)||list.some(s=>typeof s?.id!=="string"||typeof s.title!=="string"||typeof s.event!=="string"))throw Object.assign(new Error("invalid_response"),{code:"invalid_response"});
        return {role:me.my_role,scenarios:list};
      }};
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
  return {staffNames,rows,names,reasons,ids,groupsFor,translate,fixture,demoCatalog,total,used,capacity,checkRun,api,monthInfo,roster};
}
const DepartmentCore=createCore();
if(typeof module!=="undefined"&&module.exports)module.exports=DepartmentCore;else globalThis.DepartmentCore=DepartmentCore;
