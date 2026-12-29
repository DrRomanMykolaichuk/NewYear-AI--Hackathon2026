const C=require('../s2-core.js');
const fs=require('node:fs');
const path=require('node:path');
const canonical=JSON.parse(fs.readFileSync(path.join(__dirname,'../../mcp_db/data/week-01.json'),'utf8'));
async function verify(C,canonical){
  let count=0;function check(ok,msg){if(!ok)throw Error(msg);count++}
  const r=C.checkRun(C.fixture()),[a,b]=r.proposals,s=r.scenario;
  const historicNames=["Професорка з ШІ","Доцент з моделювання","Викладачка Python","Викладач баз даних","Асистентка з аналітики"],currentNames=["Професор кафедри","Доцент кафедри","Старший викладач кафедри","Викладач кафедри","Ад'юнкт"];
  const nameSet=canonical.staff.map(p=>p.name);
  check([historicNames,currentNames].some(names=>JSON.stringify(names)===JSON.stringify(nameSet)),"catalog role labels S2 or S4");
  const archived={...canonical,staff:canonical.staff.map((p,i)=>({...p,name:historicNames[i]}))};
  check(JSON.stringify(s)===JSON.stringify(archived),"catalog exact #4 (only accepted role rename normalized)");
  check(s.staff.length===5&&s.tasks.length===9&&C.capacity(s)===32&&s.tasks.reduce((n,x)=>n+x.hours,0)===42&&s.budget===14&&s.tasks.reduce((n,x)=>n+x.cost,0)===21,"T01 totals");
  const expected={A:{map:{C1:"P1",C2:"P2",C3:"P3",C4:"P4",R3:"P5",M1:"P1",M2:"P2"},h:[8,8,4,4,4],spent:12,total:28,counts:[4,1,2],deferred:["R1","R2"],spread:100/3},B:{map:{R1:"P1",R2:"P2",R3:"P4",M1:"P3",M2:"P2"},h:[8,8,2,4,0],spent:14,total:22,counts:[0,3,2],deferred:["C1","C2","C3","C4"],spread:100}};
  for(const p of [a,b,a]){
    const e=expected[p.plan_id],m=p.metrics;
    check(p.assignments.length===Object.keys(e.map).length&&p.assignments.every(x=>e.map[x.task_id]===x.staff_id&&x.window===1),"exact assignments "+p.plan_id);
    check(JSON.stringify(s.staff.map(x=>m.hours[x.id]["1"]))===JSON.stringify(e.h),"all staff including zero");
    check(C.used(m)===e.total&&m.spent===e.spent,"hours/cost");
    check(JSON.stringify(["teaching","research","mentoring"].map(k=>m.completed[k]))===JSON.stringify(e.counts),"area metrics");
    check(JSON.stringify(m.deferred)===JSON.stringify(e.deferred)&&!m.late.length,"late/deferred");
    check(Math.abs(m.spread_pp-e.spread)<1e-8&&m.qualified_count===p.assignments.length&&!m.overloaded_count,"balance and qualification");
  }
  check(a.notes.some(n=>n.task_id==="R3"&&n.staff_id==="P4"&&n.code==="hours_exceeded")&&a.notes.some(n=>n.task_id==="R3"&&n.staff_id==="P5"&&n.code==="accepted"),"R3 explanation PR #3");
  check(C.monthInfo(2028,1).days===29&&C.monthInfo(2027,1).days===28&&C.monthInfo(2026,1).days===28,"leap year");
  check(C.monthInfo(2027,0).offset===4,"Monday-first calendar");
  for(let y=2026;y<=2028;y++)for(let m=0;m<12;m++){const roster=C.roster(y,m);check(roster.length===5&&new Set(roster.map(x=>x.day)).size===5&&roster.every(x=>{const d=new Date(Date.UTC(y,m,x.day)).getUTCDay();return d>0&&d<6}),"roster "+y+"/"+m)}
  const id="11111111-2222-4333-8444-555555555555",id2="aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee";
  const calls=[];let fail=0,returnedId=id,role="head",corrupt=false;
  const client=C.api(async(path,opts)=>{
    calls.push([path,opts.method,opts.body,opts.credentials]);
    let payload=path.endsWith("/me")?{my_role:role}:path.endsWith("/scenarios")?[{id:s.id,title:s.title,event:s.event}]:{...C.fixture(),run_id:returnedId,my_role:role};
    if(corrupt&&payload.proposals)delete payload.proposals[1].metrics.hours.P5;
    return {ok:!fail,status:fail|| (opts.method==="POST"?201:200),json:async()=>fail?{detail:fail===503?"mcp_unavailable":"forbidden"}:payload};
  });
  const fresh=await client.initial(null);
  check(fresh.role==="head"&&calls.length===2&&calls.every(x=>x[1]==="GET"&&x[3]==="same-origin"),"catalog only");
  const created=await client.create(s.id);
  check(created.run_id===id&&calls[2][0]==="/api/v2/runs"&&calls[2][1]==="POST"&&calls[2][2]==='{"scenario_id":"week-01"}',"exact POST and UUID");
  calls.length=0;const restored=await client.initial(id);
  check(restored.run.run_id===id&&calls.length===1&&calls[0][0]==="/api/v2/runs/"+id&&calls[0][1]==="GET","restore only GET");
  check(restored.run.proposals.map(p=>p.plan_id).join(",")==="A,B","only A/B");
  returnedId=id2;let bad=false;try{await client.read(id)}catch(e){bad=e.code==="invalid_response"}check(bad,"mismatched run rejected");
  returnedId=id;corrupt=true;bad=false;try{await client.read(id)}catch(e){bad=e.code==="invalid_response"}check(bad,"missing P5 zero rejected");corrupt=false;
  for(const status of [401,403,404,409,422,503]){fail=status;bad=false;try{await client.read(id)}catch(e){bad=e.status===status}check(bad,"HTTP "+status+" propagated")}
  fail=0;calls.length=0;bad=false;try{await client.initial("bad-id")}catch(e){bad=e.status===404}check(bad&&calls.length===0,"invalid run link never creates");
  role="education";calls.length=0;const edu=await client.initial(null);check(edu.role==="education"&&calls.every(x=>x[1]==="GET"),"deputy read only");
  const network=C.api(async()=>{throw Error("offline")});bad=false;try{await network.read(id)}catch(e){bad=e.code==="network"}check(bad,"network failure");
  return count;
}
verify(C,canonical).then(n=>console.log('PASS: '+n+' assertions against accepted S1 catalogue and HTTP test transport')).catch(e=>{console.error(e);process.exitCode=1});
