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
 // Outer envelope per CONTRACTS.md. Provisional inner schema: score + criteria map;
 // the actual agents S6.2 implementation must confirm it before acceptance.
 function acceptAnalysis(r,a){
  const ids=plans(r).map(p=>p.plan_id),err=code=>Object.assign(new Error(code),{code});
  if(!ids.length||!a||a.run_id!==r.run_id||a.revision!==r.revision||a.formula_version!=="score-v1"||!validWeights(a.weights)||!Array.isArray(a.plans)||a.event!==null||a.plans.length!==ids.length||new Set(a.plans.map(p=>p.plan_id)).size!==ids.length||!a.plans.every(p=>ids.includes(p.plan_id)))throw err("invalid_analysis");
  return {weights:{...a.weights},plans:a.plans.map(p=>{
   if(!Object.hasOwn(p,"score")||!(p.score===null||Number.isFinite(p.score)&&p.score>=0&&p.score<=100))throw err("analysis_schema");
   const details=[];for(const k of keys){const c=p.criteria?.[k];if(c&&["value","normalized_weight","contribution"].every(x=>Number.isFinite(c[x]))&&c.value>=0&&c.value<=1&&c.normalized_weight>=0&&c.normalized_weight<=1&&c.contribution>=0&&c.contribution<=100)details.push({key:k,value:c.value,normalized_weight:c.normalized_weight,contribution:c.contribution})}
   return {plan_id:p.plan_id,score:p.score,details};
  })};
 }
 return {keys,defaults,validWeights,plans,clamp,ratio,hours,capacity,metrics,compare,changes,heat,acceptAnalysis};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=DecisionLabCore;else globalThis.DecisionLabCore=DecisionLabCore;
