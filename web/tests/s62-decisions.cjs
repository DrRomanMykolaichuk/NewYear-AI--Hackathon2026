const assert=require("node:assert/strict"),C=require("../s32-core.js");
const F=require("../s3-fixtures.js"),{makeServer}=require("./s32-manual.test.cjs");
(async()=>{
 const server=makeServer(C,F),start=C.api(server.fetch);
 const r=await start.create("grant-01"),hidden=await start.create("grant-01","human_first");
 const calls=[];
 const api=C.api(async(url,opt)=>{
   const body=opt.body?JSON.parse(opt.body):null;calls.push({url,method:opt.method,body});
   const role=url.endsWith("turns")?"head":"education";
   const data={...r,my_role:role,revision:1};
   if(role==="head"){data.status="approved";data.result={plan_id:"A",reason:"ok"}}
   else data.recommendations=[{role,plan_id:"B",reason:"position"}];
   return {ok:true,status:200,json:async()=>data};
 });
 await assert.rejects(api.decide(hidden,"A","x"));
 await assert.rejects(api.analysis(hidden));
 await assert.rejects(api.decide(r,"D","x"));
 await assert.rejects(api.decide(r,"B","  "));
 assert.equal(calls.length,0);
 const ed=await api.decide({...r,my_role:"education"},"B"," position ");
 assert.equal(calls[0].method,"PUT");
 assert.equal(calls[0].url,"/api/v2/runs/"+r.run_id+"/recommendation");
 assert.deepEqual(calls[0].body,{plan_id:"B",reason:"position",expected_revision:0});
 assert.equal(ed.recommendations[0].role,"education");
 const done=await api.decide(r,"A","ok");
 assert.equal(calls[1].method,"POST");assert.ok(calls[1].url.endsWith("/turns"));
 await assert.rejects(api.decide(done,"B","new"));
 const weights={ontime:100,coverage:0,reserve:0,balance:0};
 await api.analysis(r,weights);
 assert.deepEqual(calls[2],{method:"POST",url:"/api/v2/runs/"+r.run_id+"/analysis/preview",body:{weights}});
 console.log("PASS decision URLs, roles, hidden plans, trial weights, terminal state");
})().catch(e=>{console.error(e);process.exitCode=1});
