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
  const event=["Дев’ять робіт, обмежені ресурси","Nine tasks, limited resources"];
  const maps={A:{C1:"P1",C2:"P2",C3:"P3",C4:"P4",R3:"P5",M1:"P1",M2:"P2"},B:{R1:"P1",R2:"P2",R3:"P4",M1:"P3",M2:"P2"}};
  function fixture(){
    const scenario={id:"week-01",title:scenarios["week-01"][0],event:event[0],budget:14,windows:[1],staff:staffNames.map(([id,name,,cap])=>({id,name,capacity:{"1":cap}})),tasks:rows.map(([id,title,,area,hours,cost,eligible])=>({id,title,area,hours,cost,eligible,due:1,priority:true}))};
    const proposals=Object.entries(maps).map(([id,map])=>{
      const assignments=scenario.tasks.filter(t=>map[t.id]).map(t=>({task_id:t.id,staff_id:map[t.id],window:1}));
      const hours=Object.fromEntries(scenario.staff.map(s=>[s.id,{"1":0}]));
      const completed={teaching:0,research:0,mentoring:0};let spent=0;
      for(const a of assignments){const t=scenario.tasks.find(t=>t.id===a.task_id);hours[a.staff_id]["1"]+=t.hours;completed[t.area]++;spent+=t.cost}
      const shares=scenario.staff.map(s=>100*hours[s.id]["1"]/s.capacity["1"]);
      const deferred=scenario.tasks.filter(t=>!map[t.id]).map(t=>t.id);
      const notes=deferred.map(task_id=>({task_id,staff_id:null,code:id==="B"?"budget_exceeded":"hours_exceeded",text:id==="B"?"Бюджет вичерпано.":task_id==="R1"?"P1 і P2 не мають вільних годин.":"P2: 0 год, P3: 2 год; потрібно 6."}));
      if(id==="A") notes.push({task_id:"R3",staff_id:"P4",code:"hours_exceeded",text:"P4: 2 год резерву; потрібно 4. Приймає P5."});
      return {plan_id:id,title:names[id][0],reason:reasons[id][0],assignments,notes,metrics:{spent,hours,completed,priority_total:9,priority_assigned:assignments.length,priority_ontime:assignments.length,late:[],deferred,qualified_count:assignments.length,overloaded_count:0,spread_pp:Math.max(...shares)-Math.min(...shares),groups:{},grant_ready:null}};
    });
    return {run_id:"DEMO-S2",revision:0,status:"open",rules_version:"2.0",scenario,proposals,negotiation:{status:"explain_only",summary:"",accepted_count:0,base_plan_id:null},recommendations:[],result:null,my_role:"education",active_roles:[]};
  }
  const total=o=>Object.values(o??{}).reduce((sum,n)=>sum+Number(n),0);
  const used=m=>Object.values(m.hours??{}).reduce((sum,o)=>sum+total(o),0);
  const capacity=s=>s.staff.reduce((sum,p)=>sum+total(p.capacity),0);
  const roleOk=x=>["head","education","research"].includes(x);
  function checkRun(r){
    if(!r||typeof r.run_id!=="string"||!Number.isInteger(r.revision)||!["open","approved"].includes(r.status)||!roleOk(r.my_role)||!r.scenario||!Array.isArray(r.scenario.staff)||!Array.isArray(r.scenario.tasks)||!Array.isArray(r.scenario.windows)||!Array.isArray(r.proposals)||!r.proposals.length)throw Object.assign(new Error("invalid_response"),{code:"invalid_response"});
    for(const p of r.proposals){
      const m=p.metrics;
      if(!p.plan_id||!Array.isArray(p.assignments)||!m||!Number.isFinite(m.spent)||!m.hours||!m.completed||!Array.isArray(m.deferred)||!Array.isArray(m.late)||!Number.isFinite(m.priority_total)||!Number.isFinite(m.priority_ontime)||!Number.isFinite(m.spread_pp)||r.scenario.staff.some(s=>!m.hours[s.id]||Object.keys(s.capacity??{}).some(w=>!Number.isFinite(m.hours[s.id][w]))))throw Object.assign(new Error("invalid_response"),{code:"invalid_response"});
    }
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
    return {read:id=>request("/runs/"+encodeURIComponent(id)).then(checkRun),
      create:id=>request("/runs",{scenario_id:id}).then(checkRun),
      async initial(id){if(id!==null)return {run:await this.read(id)};
        const [me,raw]=await Promise.all([request("/me"),request("/scenarios")]);
        const list=Array.isArray(raw)?raw:raw.scenarios;
        if(!roleOk(me.my_role)||!Array.isArray(list))throw Object.assign(new Error("invalid_response"),{code:"invalid_response"});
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
