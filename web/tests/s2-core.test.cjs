const C=require('../s2-core.js');
async function runTests(C){
  let count=0;const check=(ok,msg)=>{if(!ok)throw Error(msg);count++};
  const r=C.checkRun(C.fixture()),[a,b]=r.proposals;
  check(C.capacity(r.scenario)===32,"capacity");check(a.metrics.spent===12&&C.used(a.metrics)===28&&a.metrics.deferred.join(",")==="R1,R2","A");check(b.metrics.spent===14&&C.used(b.metrics)===22&&b.metrics.hours.P5["1"]===0&&b.metrics.deferred.length===4,"B");
  check(C.monthInfo(2028,1).days===29&&C.monthInfo(2027,1).days===28&&C.monthInfo(2026,1).days===28,"February");
  check(C.monthInfo(2027,0).offset===4,"Jan 1 2027 Friday");
  for(let y=2026;y<=2028;y++)for(let m=0;m<12;m++){const roster=C.roster(y,m);check(roster.length===5&&new Set(roster.map(x=>x.day)).size===5&&roster.every(x=>{const d=new Date(Date.UTC(y,m,x.day)).getUTCDay();return d>0&&d<6}),"roster "+y+"/"+m)}
  const calls=[];let fail=0;
  const client=C.api(async(path,opts)=>{calls.push([path,opts.method,opts.body]);return {ok:!fail,status:fail||200,json:async()=>fail?{detail:"mcp_unavailable"}:path.endsWith("/me")?{my_role:"head"}:path.endsWith("/scenarios")?[{id:"week-01",title:"Control",event:""}]:r}});
  await client.initial("demo-id");check(calls.length===1&&calls[0][0]==="/api/v2/runs/demo-id"&&calls[0][1]==="GET","read existing only");
  calls.length=0;const init=await client.initial(null);check(calls.length===2&&calls.every(x=>x[1]==="GET")&&init.role==="head","catalog without creating");
  await client.create("week-01");check(calls[2][0]==="/api/v2/runs"&&calls[2][1]==="POST"&&calls[2][2]==='{"scenario_id":"week-01"}',"create payload");
  fail=503;let rejected=false;try{await client.read("demo-id")}catch(e){rejected=e.status===503&&e.code==="mcp_unavailable"}check(rejected,"503 propagates");
  return count;
}
runTests(C).then(n=>console.log('PASS: '+n+' assertions')).catch(e=>{console.error(e);process.exitCode=1});
