const C=require('../s3-core.js'),fixtures=require('../s3-fixtures.js');
async function verify(C, fixtures){
 let n=0;const ok=(v,msg)=>{if(!v)throw Error(msg);n++};const clone=x=>JSON.parse(JSON.stringify(x));
 const expected={"week-01":{A:[28,12,7,2,0],B:[22,14,5,4,0]},"grant-01":{A:[18,12,4,1,2],B:[17,12,3,2,1]},"course-01":{A:[19,13,3,1,2],B:[20,14,5,1,1]}};
 for(const id of C.ids){
   const s=C.checkRun(C.fixture(id)),snapshot=JSON.stringify(s);
   ok(JSON.stringify(s)===JSON.stringify(fixtures[id]),"exact snapshot "+id);
   for(const key of ["A","B","A"]){
     const p=s.proposals.find(x=>x.plan_id===key),m=p.metrics,sc=s.scenario;
     ok(JSON.stringify([C.used(m),m.spent,m.priority_ontime,m.deferred.length,m.late.length])===JSON.stringify(expected[id][key]),id+" "+key);
     const totals=Object.fromEntries(sc.staff.map(x=>[x.id,Object.fromEntries(sc.windows.map(w=>[w,0]))]));
     let spent=0;const set=new Set();
     for(const a of p.assignments){const t=sc.tasks.find(t=>t.id===a.task_id);ok(t.eligible.includes(a.staff_id)&&!set.has(t.id),"eligible & unique "+t.id);set.add(t.id);totals[a.staff_id][a.window]+=t.hours;spent+=t.cost}
     ok(JSON.stringify(totals)===JSON.stringify(m.hours)&&spent===m.spent,"independent fixture metric cross-check");
     ok(sc.staff.every(x=>sc.windows.every(w=>totals[x.id][w]<=x.capacity[w]))&&spent<=sc.budget,"fixture limits");
     ok(sc.tasks.filter(t=>t.priority&&p.assignments.some(a=>a.task_id===t.id&&a.window<=t.due)).length===m.priority_ontime,"on time");
     for(const k of C.groupsFor(id)){ok(sc.tasks.filter(t=>t.priority&&t.id.startsWith(k)).length===m.groups[k].total&&sc.tasks.filter(t=>t.priority&&t.id.startsWith(k)&&p.assignments.some(a=>a.task_id===t.id&&a.window<=t.due)).length===m.groups[k].ontime,"group "+k);}
   }
   ok(JSON.stringify(s)===snapshot,"A/B/A immutable");
 }
 const gb=C.fixture("grant-01").proposals[1].metrics,cb=C.fixture("course-01").proposals[1].metrics;
 ok(gb.groups.G.ontime===3&&gb.groups.E.ontime===0&&gb.grant_ready===true,"T05");ok(cb.late.includes("N1")&&cb.groups.N.ontime===2&&cb.groups.S.ontime===3,"T06");
 ok(C.fixture("grant-01").proposals[0].metrics.hours.P2["1"]===0&&C.fixture("grant-01").proposals[0].metrics.hours.P2["2"]===0,"zero windows");
 ok(C.monthInfo(2028,1).days===29&&C.monthInfo(2027,1).days===28,"calendar retained");
 const id="11111111-2222-4333-8444-555555555555",calls=[];let current="week-01",role="head",failure=0,broken="";
 const client=C.api(async(path,options)=>{calls.push([path,options.method,options.body]);if(options.method==="POST")current=JSON.parse(options.body).scenario_id;let data=path.endsWith("/me")?{my_role:role}:path.endsWith("/scenarios")?C.demoCatalog():{...C.fixture(current),run_id:id,my_role:role};if(data.proposals&&broken==="group")delete data.proposals[0].metrics.groups.G;if(data.proposals&&broken==="zero")delete data.proposals[0].metrics.hours.P2["2"];return {ok:!failure,status:failure|| (options.method==="POST"?201:200),json:async()=>failure?{detail:"mcp_unavailable"}:data}});
 ok((await client.initial(null)).scenarios.length===3&&calls.every(c=>c[1]==="GET"),"API catalog");
 for(const scenario of C.ids){calls.length=0;const r=await client.create(scenario);ok(r.scenario.id===scenario&&calls.length===1&&calls[0][1]==="POST"&&JSON.parse(calls[0][2]).scenario_id===scenario,"create "+scenario);calls.length=0;ok((await client.initial(id)).run.scenario.id===scenario&&calls.length===1&&calls[0][1]==="GET","restore "+scenario);}
 current="grant-01";failure=503;let rejected=false;try{await client.read(id)}catch(e){rejected=e.status===503}ok(rejected,"503 no fallback");failure=0;ok((await client.read(id)).scenario.id==="grant-01","read recovery");
 for(const b of ["group","zero"]){broken=b;rejected=false;try{await client.read(id)}catch(e){rejected=e.code==="invalid_response"}ok(rejected,"malformed "+b)}broken="";
 role="education";calls.length=0;ok((await client.initial(null)).role==="education"&&calls.every(c=>c[1]==="GET"),"deputy read");
 const hidden={...C.fixture("course-01"),plans_visible:false,proposals:[]};rejected=false;try{C.checkRun(hidden)}catch{rejected=true}ok(rejected,"S3.2 hidden not supported yet");
 return n;
}
verify(C,fixtures).then(n=>console.log('PASS: '+n+' checks')).catch(e=>{console.error(e);process.exitCode=1});
