/* S6.2: display published snapshots, never generate plans or live scores. */
const DecisionLabCore=(()=>{
 const keys=["ontime","coverage","reserve","balance"],defaults={ontime:45,coverage:25,reserve:15,balance:15};
 const validWeights=w=>!!w&&Object.keys(w).length===4&&keys.every(k=>Object.hasOwn(w,k)&&typeof w[k]==="number"&&Number.isFinite(w[k])&&w[k]>=0)&&Number.isFinite(keys.reduce((s,k)=>s+w[k],0))&&keys.some(k=>w[k]>0);
 const plans=r=>r?.plans_visible===true&&Array.isArray(r.proposals)?r.proposals.filter(p=>["A","B","D","C"].includes(p.plan_id)):[];
 const clamp=v=>Math.max(0,Math.min(100,v)),ratio=(n,d)=>d>0?100*n/d:null;
 const sum=o=>Object.values(o).reduce((a,b)=>a+b,0);
 const hours=p=>Object.values(p.metrics.hours).reduce((a,x)=>a+sum(x),0),capacity=s=>s.staff.reduce((a,p)=>a+sum(p.capacity),0);
 function metrics(s,p){
  const m=p.metrics,cap=capacity(s),used=hours(p);
  return [
   {id:"ontime",n:m.priority_ontime,d:m.priority_total,better:1},{id:"coverage",n:m.priority_assigned,d:m.priority_total,better:1},
   ...Object.keys(m.groups).sort().map(k=>({id:k,n:m.groups[k].ontime,d:m.groups[k].total,better:1})),
   ...(m.grant_ready===null?[]:[{id:"grant",n:Number(m.grant_ready),d:1,better:1,bool:true}]),
   {id:"budget",n:m.spent,d:s.budget,better:0},{id:"reserve",n:s.budget-m.spent,d:s.budget,better:1},
   {id:"hours",n:used,d:cap,better:0},{id:"freeHours",n:cap-used,d:cap,better:0},{id:"spread",n:m.spread_pp,d:100,better:-1,pp:true},
   {id:"late",n:m.late.length,d:s.tasks.length,better:-1,count:true},{id:"deferred",n:m.deferred.length,d:s.tasks.length,better:-1,count:true},
   {id:"qualified",n:m.qualified_count,d:p.assignments.length,better:1},{id:"overloaded",n:m.overloaded_count,d:s.staff.length,better:-1,count:true}
  ].map(x=>({...x,pct:ratio(x.n,x.d)}));
 }
 function compare(s,p,b){const old=new Map(metrics(s,b).map(x=>[x.id,x]));return metrics(s,p).map(x=>{const before=old.get(x.id),delta=x.pct!==null&&before.pct!==null?x.pct-before.pct:null;return {...x,before,delta,difference:x.n-before.n,direction:delta===null?"na":Math.abs(delta)<1e-9?"equal":!x.better?"neutral":x.better*delta>0?"gain":"loss"}})}
 function changes(s,p,b){return s.tasks.map(task=>{const from=b.assignments.find(a=>a.task_id===task.id)??null,to=p.assignments.find(a=>a.task_id===task.id)??null,state=p.metrics.deferred.includes(task.id)?"deferred":p.metrics.late.includes(task.id)?"late":"timely";return {task,from,to,state,changed:from?.staff_id!==to?.staff_id||from?.window!==to?.window}})}
 function heat(s,p){return s.staff.flatMap(st=>s.windows.map(w=>{const used=p.metrics.hours[st.id][w],cap=st.capacity[w];return {id:st.id,window:w,used,cap,pct:ratio(used,cap),state:used>cap?"over":cap===0?"unavailable":used===0?"free":used===cap?"full":"partial",tasks:p.assignments.filter(a=>a.staff_id===st.id&&a.window===w).map(a=>s.tasks.find(t=>t.id===a.task_id))}}))}
 // Verify the server snapshot and its arithmetic before displaying any score.
 function acceptAnalysis(r,a,requested){
  const items=plans(r),seen=new Set();
  const check=(ok,code="analysis_schema")=>{if(!ok)throw Object.assign(new Error(code),{code})};
  const close=(x,y)=>Number.isFinite(x)&&Math.abs(x-y)<1e-6;
  check(items.length&&a&&a.run_id===r.run_id&&a.revision===r.revision&&
    a.formula_version==="score-v1"&&validWeights(a.weights)&&Array.isArray(a.plans)&&
    a.plans.length===items.length&&(a.event===null||globalThis.EventBoard?.validLink(a.event,r.run_id))&&
    (!(requested||r.status!=="approved")||a.summary===null),"invalid_analysis");
  if(requested)check(keys.every(k=>requested[k]===a.weights[k]),"invalid_analysis");
  const excluded=new Map();
  const results=a.plans.map(p=>{
    const source=items.find(q=>q.plan_id===p?.plan_id);
    check(source&&!seen.has(p.plan_id),"invalid_analysis");seen.add(p.plan_id);
    check(Array.isArray(p.violations)&&p.criteria);
    for(const staff of r.scenario.staff)for(const w of r.scenario.windows){
      check(p.hours?.[staff.id]?.[w]===source.metrics.hours[staff.id][w]&&p.capacity?.[staff.id]?.[w]===staff.capacity[w]);
    }
    if(p.score===null){
      check(p.violations.length>0&&!Object.keys(p.criteria).length);
      return {plan_id:p.plan_id,score:null,details:[]};
    }
    check(!p.violations.length&&p.score>=0&&p.score<=100&&Object.keys(p.criteria).length===4);
    const total=keys.reduce((v,k)=>v+(p.criteria[k]?.value===null?0:a.weights[k]),0);
    check(total>0);
    let score=0;
    const details=keys.map(key=>{
      const c=p.criteria[key];check(c);
      const skipped=c.value===null;
      if(excluded.has(key))check(skipped===excluded.get(key));
      excluded.set(key,skipped);
      if(skipped)check(c.normalized_weight===0&&c.contribution===null&&c.reason==="zero_denominator");
      else{
        check(Number.isFinite(c.value)&&c.value>=0&&c.value<=1&&close(c.normalized_weight,a.weights[key]/total));
        check(close(c.contribution,100*c.value*c.normalized_weight));
        score+=c.contribution;
      }
      return {key,value:c.value,normalized_weight:c.normalized_weight,contribution:c.contribution};
    });
    check(close(p.score,score));
    return {plan_id:p.plan_id,score:p.score,details};
  });
  return {weights:{...a.weights},plans:results,retrospective:a.retrospective===true};
 }
 return {keys,defaults,validWeights,plans,clamp,ratio,hours,capacity,metrics,compare,changes,heat,acceptAnalysis};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=DecisionLabCore;else globalThis.DecisionLabCore=DecisionLabCore;
