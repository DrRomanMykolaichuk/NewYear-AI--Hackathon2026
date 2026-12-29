/* S2: reference data, dates and API transport */
function createCore(){
  const staffNames=[
    ["P1","Професорка з ШІ","AI professor",8],["P2","Доцент з моделювання","Associate professor of modelling",8],
    ["P3","Викладачка Python","Python lecturer",6],["P4","Викладач баз даних","Database lecturer",6],["P5","Асистентка з аналітики","Analytics assistant",4]
  ];
  const rows=[
    ["C1","Оновити курс з основ ШІ","Update the AI fundamentals course","teaching",6,2,["P1","P3"]],
    ["C2","Оновити курс з моделювання","Update the modelling course","teaching",6,2,["P2","P4"]],
    ["C3","Підготувати практикум Python","Prepare a Python workshop","teaching",4,2,["P3","P4"]],
    ["C4","Підготувати лабораторну з SQL","Prepare an SQL lab","teaching",4,1,["P4","P5"]],
    ["R1","Провести дослід із навчанням з підкріпленням","Run a reinforcement learning experiment","research",8,5,["P1","P2"]],
    ["R2","Побудувати модель навантаження","Build a workload model","research",6,4,["P2","P3"]],
    ["R3","Проаналізувати набір даних","Analyse a dataset","research",4,3,["P4","P5"]],
    ["M1","Проконсультувати аспіранта А","Advise PhD student A","mentoring",2,1,["P1","P3"]],
    ["M2","Проконсультувати аспірантку Б","Advise PhD student B","mentoring",2,1,["P2","P5"]]
  ];
  const names={A:["Спочатку навчання","Teaching first"],B:["Спочатку наука","Research first"]};
  const reasons={A:["Курси → консультації → дослідження","Courses → mentoring → research"],B:["Дослідження → консультації → курси","Research → mentoring → courses"]};
  const scenarios={ "week-01":["Контрольний тиждень","Control week"],"grant-01":["Грант і сесія","Grant and exams"],"course-01":["Нова дисципліна","New course"]};
  // Snapshot from accepted PR #4; keep this offline fixture in sync with mcp_db/data/week-01.json.
  const canonicalScenario={
  "id": "week-01",
  "title": "Контрольний тиждень",
  "event": "Потрібно виконати навчальні, наукові та консультаційні завдання за обмежених ресурсів.",
  "budget": 14,
  "windows": [
    1
  ],
  "staff": [
    {
      "id": "P1",
      "name": "Професорка з ШІ",
      "capacity": {
        "1": 8
      }
    },
    {
      "id": "P2",
      "name": "Доцент з моделювання",
      "capacity": {
        "1": 8
      }
    },
    {
      "id": "P3",
      "name": "Викладачка Python",
      "capacity": {
        "1": 6
      }
    },
    {
      "id": "P4",
      "name": "Викладач баз даних",
      "capacity": {
        "1": 6
      }
    },
    {
      "id": "P5",
      "name": "Асистентка з аналітики",
      "capacity": {
        "1": 4
      }
    }
  ],
  "tasks": [
    {
      "id": "C1",
      "title": "Оновити курс з основ ШІ",
      "area": "teaching",
      "hours": 6,
      "cost": 2,
      "eligible": [
        "P1",
        "P3"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "C2",
      "title": "Оновити курс з моделювання",
      "area": "teaching",
      "hours": 6,
      "cost": 2,
      "eligible": [
        "P2",
        "P4"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "C3",
      "title": "Підготувати практикум Python",
      "area": "teaching",
      "hours": 4,
      "cost": 2,
      "eligible": [
        "P3",
        "P4"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "C4",
      "title": "Підготувати лабораторну з SQL",
      "area": "teaching",
      "hours": 4,
      "cost": 1,
      "eligible": [
        "P4",
        "P5"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "R1",
      "title": "Провести дослід із навчанням з підкріпленням",
      "area": "research",
      "hours": 8,
      "cost": 5,
      "eligible": [
        "P1",
        "P2"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "R2",
      "title": "Побудувати модель навантаження",
      "area": "research",
      "hours": 6,
      "cost": 4,
      "eligible": [
        "P2",
        "P3"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "R3",
      "title": "Проаналізувати набір даних",
      "area": "research",
      "hours": 4,
      "cost": 3,
      "eligible": [
        "P4",
        "P5"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "M1",
      "title": "Проконсультувати аспіранта А",
      "area": "mentoring",
      "hours": 2,
      "cost": 1,
      "eligible": [
        "P1",
        "P3"
      ],
      "due": 1,
      "priority": true
    },
    {
      "id": "M2",
      "title": "Проконсультувати аспірантку Б",
      "area": "mentoring",
      "hours": 2,
      "cost": 1,
      "eligible": [
        "P2",
        "P5"
      ],
      "due": 1,
      "priority": true
    }
  ]
};
  const event=[canonicalScenario.event,"Teaching, research and mentoring tasks must be completed with limited resources."];
  const maps={A:{C1:"P1",C2:"P2",C3:"P3",C4:"P4",R3:"P5",M1:"P1",M2:"P2"},B:{R1:"P1",R2:"P2",R3:"P4",M1:"P3",M2:"P2"}};
  function fixture(){
    const scenario=JSON.parse(JSON.stringify(canonicalScenario));
    const proposals=Object.entries(maps).map(([id,map])=>{
      const assignments=scenario.tasks.filter(t=>map[t.id]).map(t=>({task_id:t.id,staff_id:map[t.id],window:1}));
      const hours=Object.fromEntries(scenario.staff.map(s=>[s.id,{"1":0}]));
      const completed={teaching:0,research:0,mentoring:0};let spent=0;
      for(const a of assignments){const t=scenario.tasks.find(t=>t.id===a.task_id);hours[a.staff_id]["1"]+=t.hours;completed[t.area]++;spent+=t.cost}
      const shares=scenario.staff.map(s=>100*hours[s.id]["1"]/s.capacity["1"]);
      const deferred=scenario.tasks.filter(t=>!map[t.id]).map(t=>t.id);
      const notes=deferred.map(task_id=>({task_id,staff_id:null,code:id==="B"?"budget_exceeded":"hours_exceeded",text:id==="B"?"Бюджет вичерпано.":task_id==="R1"?"P1 і P2 не мають вільних годин.":"P2: 0 год, P3: 2 год; потрібно 6."}));
      if(id==="A") notes.push({task_id:"R3",staff_id:"P4",code:"hours_exceeded",text:"P4: 2 год резерву; потрібно 4. На відмові бюджет не списано."},{task_id:"R3",staff_id:"P5",code:"accepted",text:"P5 приймає R3: 4 год, 3 із 5 доступних од. Залишок бюджету 2."});
      return {plan_id:id,title:names[id][0],reason:reasons[id][0],assignments,notes,metrics:{spent,hours,completed,priority_total:9,priority_assigned:assignments.length,priority_ontime:assignments.length,late:[],deferred,qualified_count:assignments.length,overloaded_count:0,spread_pp:Math.max(...shares)-Math.min(...shares),groups:{},grant_ready:null}};
    });
    return {run_id:"DEMO-S2",revision:0,status:"open",rules_version:"2.0",scenario,proposals,negotiation:{status:"explain_only",summary:"",accepted_count:0,base_plan_id:null},recommendations:[],result:null,my_role:"education",active_roles:[]};
  }
  const total=o=>Object.values(o??{}).reduce((sum,n)=>sum+Number(n),0);
  const used=m=>Object.values(m.hours??{}).reduce((sum,o)=>sum+total(o),0);
  const capacity=s=>s.staff.reduce((sum,p)=>sum+total(p.capacity),0);
  const roleOk=x=>["head","education","research"].includes(x);
  const uuidOk=x=>typeof x==="string"&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(x);
  const integer=x=>Number.isInteger(x)&&x>=0;
  const invalid=()=>Object.assign(new Error("invalid_response"),{code:"invalid_response"});
  function checkRun(r){
    if(!r||typeof r.run_id!=="string"||!integer(r.revision)||!["open","approved"].includes(r.status)||!roleOk(r.my_role)||!r.scenario||!Array.isArray(r.proposals)||!r.proposals.length)throw invalid();
    const s=r.scenario;
    if(typeof s.id!=="string"||typeof s.title!=="string"||typeof s.event!=="string"||!integer(s.budget)||!Array.isArray(s.staff)||!s.staff.length||!Array.isArray(s.tasks)||!s.tasks.length||!Array.isArray(s.windows)||!s.windows.length||!s.windows.every(integer))throw invalid();
    if(s.staff.some(x=>typeof x.id!=="string"||typeof x.name!=="string"||!x.capacity||s.windows.some(w=>!integer(x.capacity[w])))||s.tasks.some(x=>typeof x.id!=="string"||typeof x.title!=="string"||!["teaching","research","mentoring"].includes(x.area)||!integer(x.hours)||!integer(x.cost)||!s.windows.includes(x.due)||typeof x.priority!=="boolean"||!Array.isArray(x.eligible)||!x.eligible.every(id=>s.staff.some(v=>v.id===id))))throw invalid();
    const taskIds=new Set(s.tasks.map(x=>x.id)),staffIds=new Set(s.staff.map(x=>x.id));
    if(taskIds.size!==s.tasks.length||staffIds.size!==s.staff.length||new Set(r.proposals.map(x=>x.plan_id)).size!==r.proposals.length)throw invalid();
    for(const p of r.proposals){
      const m=p.metrics;
      if(!["A","B","C"].includes(p.plan_id)||typeof p.title!=="string"||typeof p.reason!=="string"||!Array.isArray(p.assignments)||p.assignments.some(a=>!taskIds.has(a.task_id)||!staffIds.has(a.staff_id)||!s.windows.includes(a.window))||!m||!integer(m.spent)||!m.hours||!m.completed||!["teaching","research","mentoring"].every(k=>integer(m.completed[k]))||!Array.isArray(m.deferred)||!Array.isArray(m.late)||![...m.deferred,...m.late].every(id=>taskIds.has(id))||!integer(m.priority_total)||!integer(m.priority_ontime)||!Number.isFinite(m.spread_pp)||s.staff.some(x=>!m.hours[x.id]||s.windows.some(w=>!integer(m.hours[x.id][w]))))throw invalid();
    }
    if(!r.proposals.some(p=>p.plan_id==="A")||!r.proposals.some(p=>p.plan_id==="B")||(s.id==="week-01"&&r.proposals.some(p=>p.plan_id==="C")))throw invalid();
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
      async create(id){const r=checkRun(await request("/runs",{scenario_id:id}));if(!uuidOk(r.run_id)||r.scenario.id!==id)throw invalid();return r},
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
  return {staffNames,rows,names,reasons,scenarios,event,fixture,total,used,capacity,checkRun,api,monthInfo,roster};
}
const DepartmentCore=createCore();
if(typeof module!=="undefined"&&module.exports)module.exports=DepartmentCore;else globalThis.DepartmentCore=DepartmentCore;
