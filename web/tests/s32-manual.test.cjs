/* S3.2 contract/state tests; isolated HTTP adapter, not real PostgreSQL or browser. */
const C=require('../s32-core.js'),M=require('../s32-manual.js'),F=require('../s3-fixtures.js');
function makeServer(C,F,role="head"){
  // Test-only independent evaluator; never loaded by live HTML.
  const clone=C.clone, runs={},calls=[];let seq=0,failNext=null;
  const fail=(code,status)=>{throw C.fail(code,status)};
  const measure=(s,a)=>{
    const tasks=Object.fromEntries(s.tasks.map(x=>[x.id,x])),staff=Object.fromEntries(s.staff.map(x=>[x.id,x])),hours=Object.fromEntries(s.staff.map(p=>[p.id,Object.fromEntries(s.windows.map(w=>[w,0]))])),completed={teaching:0,research:0,mentoring:0},assigned={},groups={};
    let spent=0;
    for(const x of a){const t=tasks[x.task_id];if(!t||!staff[x.staff_id])fail("unknown_id",422);if(Object.hasOwn(assigned,t.id))fail("duplicate_task",422);if(!t.eligible.includes(x.staff_id))fail("ineligible",422);if(!s.windows.includes(x.window))fail("invalid_window",422);hours[x.staff_id][x.window]+=t.hours;if(hours[x.staff_id][x.window]>staff[x.staff_id].capacity[x.window])fail("hours_exceeded",422);spent+=t.cost;if(spent>s.budget)fail("budget_exceeded",422);completed[t.area]++;assigned[t.id]=x.window}
    const pri=s.tasks.filter(t=>t.priority),on=t=>Object.hasOwn(assigned,t.id)&&assigned[t.id]<=t.due;
    for(const k of C.groupsFor(s.id)){const g=pri.filter(t=>t.id.startsWith(k));groups[k]={total:g.length,ontime:g.filter(on).length}}
    const loads=s.staff.map(p=>C.total(p.capacity)?100*C.total(hours[p.id])/C.total(p.capacity):0);
    return {spent,hours,completed,priority_total:pri.length,priority_assigned:pri.filter(t=>Object.hasOwn(assigned,t.id)).length,priority_ontime:pri.filter(on).length,late:s.tasks.filter(t=>Object.hasOwn(assigned,t.id)&&!on(t)).map(t=>t.id),deferred:s.tasks.filter(t=>!Object.hasOwn(assigned,t.id)).map(t=>t.id),qualified_count:a.length,overloaded_count:0,spread_pp:Math.max(...loads)-Math.min(...loads),groups,grant_ready:s.id==="grant-01"?groups.G.ontime===3:null};
  };
  const publicRun=r=>({...clone(r.run),my_role:role,active_roles:[role]});
  function handle(path,method,b){
    if(path==="/api/v2/me")return {my_role:role};
    if(path==="/api/v2/scenarios")return C.ids.map(id=>{const {title,event}=F[id].scenario;return {id,title,event}});
    if(method==="POST"&&path==="/api/v2/runs"){
      if(role!=="head")fail("forbidden",403);
      const f=clone(F[b.scenario_id]);if(!f)fail("not_found",404);
      const id="00000000-0000-4000-8000-"+String(++seq).padStart(12,"0"),mode=b.mode??"standard";
      const {proposals}=f;
      f.negotiation={base_plan_id:null,status:b.scenario_id==="week-01"?"explain_only":"ready",summary:"",accepted_count:0};
      const run={...f,run_id:id,rules_version:2,mode,plans_visible:mode==="standard",manual:{status:"pending",source:null},proposals:mode==="standard"?proposals:[],my_role:role,active_roles:[role]};
      const draft={run_id:id,revision:0,draft_revision:0,source:"blank",assignments:[],metrics:measure(run.scenario,[])};
      runs[id]={run,draft,proposals};return publicRun(runs[id]);
    }
    const [,id,suffix=""]=path.match(/^\/api\/v2\/runs\/([^/]+)(.*)$/)||[];
    const r=runs[id];if(!r)fail("not_found",404);
    if(!suffix&&method==="GET")return publicRun(r);
    if(role!=="head")fail("forbidden",403);
    if(r.run.manual.status==="fixed")fail("manual_fixed",409);
    if(suffix==="/manual"&&method==="GET")return clone(r.draft);
    if(suffix==="/manual/preview"&&method==="POST"){if(r.run.mode==="human_first"&&b.source!=="blank")fail("invalid_input",422);return {metrics:measure(r.run.scenario,b.assignments),can_finalize:b.assignments.length>0}}
    if(b.expected_revision!==r.run.revision)fail("stale_revision",409);
    if(b.expected_draft_revision!==r.draft.draft_revision)fail("stale_draft",409);
    if(suffix==="/manual"&&method==="PUT"){
      if(r.run.mode==="human_first"&&b.source!=="blank")fail("invalid_input",422);
      r.draft={...r.draft,draft_revision:r.draft.draft_revision+1,source:b.source,assignments:clone(b.assignments),metrics:measure(r.run.scenario,b.assignments)};return clone(r.draft);
    }
    if(suffix==="/manual/finalize"&&method==="POST"){
      if(!r.draft.assignments.length)fail("empty_plan",422);
      const d={plan_id:"D",title:"Ручний план",reason:"Рішення завідувача",assignments:clone(r.draft.assignments),metrics:clone(r.draft.metrics),notes:[]};
      r.run={...r.run,revision:r.run.revision+1,plans_visible:true,manual:{status:"fixed",source:r.draft.source},proposals:[...r.proposals,d]};return publicRun(r);
    }
    fail("not_found",404);
  }
  const fetch=async(path,opts)=>{const b=opts.body===undefined?undefined:JSON.parse(opts.body);calls.push({path,method:opts.method,body:b,cache:opts.cache});try{if(failNext&&failNext.path===path&&failNext.method===opts.method){const e=failNext;failNext=null;fail(e.code,e.status)}const data=handle(path,opts.method,b);return {ok:true,status:path==="/api/v2/runs"?201:200,json:async()=>clone(data)}}catch(e){return {ok:false,status:e.status??503,json:async()=>({detail:e.code??"mcp_unavailable"})}}};
  return {fetch,measure,runs,calls,setRole:r=>{role=r},failOnce:(path,method,status=503,code="mcp_unavailable")=>{failNext={path,method,status,code}}};
}
async function test(C,M,F){
 let n=0;const ok=(v,msg)=>{if(!v)throw Error(msg);n++};
 const reject=async(fn,code)=>{let e;try{await fn()}catch(x){e=x}ok(e?.code===code,"expected "+code+", got "+e?.code)};
 const server=makeServer(C,F),api=C.api(server.fetch);
 ok((await api.initial(null)).scenarios.length===3,"catalogue");
 const old={...C.clone(F["week-01"]),run_id:"11111111-1111-4111-8111-111111111111",negotiation:{base_plan_id:null,status:"explain_only",summary:"",accepted_count:0}};
 ok(C.checkRun(old).mode==="standard","S2 migration");
 let r=await api.create("week-01"),x=new M.Session(r,api);
 ok(r.plans_visible&&r.proposals.length===2,"standard");await x.load();ok(!x.canCommit&&x.local.assignments.length===0,"empty");
 const baseline=C.clone(r.proposals);
 await x.reset("A");ok(x.metrics.spent===12,"T25 copy A");await x.move("C2",null);ok(x.metrics.spent===10,"T25 pool");await x.move("R2","P2",1);ok(x.metrics.spent===14&&C.used(x.metrics)===28&&x.metrics.priority_ontime===7,"T25 D");ok(x.metrics.deferred.join(",")==="C2,R1"&&Math.abs(x.metrics.spread_pp-100/3)<1e-8,"T25 metrics");
 ok(C.same(r.proposals,baseline)&&x.dirty&&!x.canCommit,"immutable A/B");await x.save();ok(!x.dirty&&x.canCommit&&x.saved.draft_revision===1,"save");await x.finalize();ok(x.run.status==="open"&&x.run.manual.status==="fixed"&&x.run.proposals.map(p=>p.plan_id).join(",")==="A,B,D","publish");ok(!x.editable&&C.same(x.run.proposals.slice(0,2),baseline),"fixed immutable");
 const bRun=await api.create("week-01"),b=new M.Session(bRun,api);await b.load();await b.reset("B");ok(b.metrics.spent===14&&C.used(b.metrics)===22,"copy B");
 r=await api.create("grant-01","human_first");x=new M.Session(r,api);ok(!r.plans_visible&&r.proposals.length===0,"T26 hidden");
 for(const bad of [{...r,proposals:F["grant-01"].proposals},{...r,plans_visible:true},{...r,manual:{status:"pending",source:"A"}},{...r,mode:undefined},{...r,private_draft:{}}])await reject(async()=>C.checkRun(bad),"invalid_response");
 await x.load();ok(x.local.assignments.length===0&&x.metrics.spent===0&&x.metrics.deferred.length===7,"blank draft");
 const calls=server.calls.length;ok(await x.reset("A")===false&&server.calls.length===calls,"copy blocked");await reject(()=>api.preview(r,"A",[]),"invalid_input");
 await x.move("G1","P1",1);ok(x.metrics.spent===3&&x.metrics.late.length===0,"T27 on time");
 await x.move("G1","P1",2);ok(x.metrics.spent===3&&x.metrics.late.includes("G1"),"late no double cost");
 const before=C.clone(x.local);ok(await x.move("G1","P2",2)===false&&C.same(before,x.local)&&x.error.code==="ineligible","rollback invalid");
 await x.move("G1",null);ok(x.metrics.spent===0&&C.used(x.metrics)===0,"pool releases");
 await x.undo();ok(x.metrics.spent===3&&x.metrics.late.includes("G1"),"undo");
 await x.reset();ok(x.local.assignments.length===0&&!x.canCommit,"clear");await x.save();ok(x.saved.draft_revision===1&&!x.canCommit,"empty saved");
 await x.move("E1","P1",1);ok(M.risk(r.scenario,x.local.assignments,r.scenario.tasks.find(t=>t.id==="G1")),"red deadline risk");
 ok(M.target(r.scenario,x.local.assignments,"G1","P1",2).code==="late","yellow feasible late");
 const gDraft=C.clone(x.local);server.failOnce("/api/v2/runs/"+r.run_id+"/manual/preview","POST",422,"hours_exceeded");ok(await x.move("E2","P3",1)===false&&C.same(x.local,gDraft),"server rejection rollback");
 await x.move("G1","P1",2);ok(x.metrics.spent===5,"grant partial");await x.save();
 const reopened=await api.read(r.run_id);ok(!reopened.plans_visible&&reopened.proposals.length===0,"reopen hidden");
 server.setRole("education");const deputy=await api.read(r.run_id);ok(deputy.proposals.length===0&&!Object.hasOwn(deputy,"draft"),"deputy hidden");
 await reject(()=>api.draft(deputy),"forbidden");await reject(()=>api.preview(deputy,"blank",[]),"forbidden");await reject(()=>api.save(deputy,x.saved,"blank",[]),"forbidden");await reject(()=>api.finalize(deputy,x.saved),"forbidden");
 server.setRole("head");
 r=await api.create("course-01","human_first");x=new M.Session(r,api);await x.load();await x.move("N1","P2",2);await x.save();ok(x.metrics.late.includes("N1")&&x.saved.draft_revision===1,"T29 late");
 await x.move("N1","P1",1);await x.save();ok(x.metrics.late.length===0&&x.saved.draft_revision===2,"T29 ontime");
 let reload=new M.Session(await api.read(r.run_id),api);await reload.load();ok(reload.saved.draft_revision===2&&reload.local.assignments[0].staff_id==="P1","reopen saved");
 const y=new M.Session(await api.read(r.run_id),api);await y.load();await x.move("N3","P5",1);await y.move("N2","P3",1);await x.save();
 ok(await y.save()===false&&y.conflict&&y.local.assignments.some(a=>a.task_id==="N2"),"T30 stale preserves local");
 await y.recover();ok(y.conflict.remote.draft_revision===3&&y.local.assignments.some(a=>a.task_id==="N2"),"read remote no overwrite");
 await y.keepLocal();ok(y.dirty&&y.saved.draft_revision===3&&!y.conflict,"explicit rebase");await y.save();ok(y.saved.draft_revision===4&&!y.dirty,"explicit save");
 ok(await x.finalize()===false&&x.conflict,"stale publish");await x.recover();ok(x.conflict.remote.draft_revision===4,"latest draft");x.useRemote();ok(C.same(x.local,y.local),"use server");
 const both=await Promise.all([x.finalize(),y.finalize()]);ok(both.filter(Boolean).length===1,"one publication");
 const losing=both[0]?y:x;await losing.recover();ok(losing.run.manual.status==="fixed"&&losing.run.revision===1&&losing.conflict.terminal,"fixed conflict recovery");
 for(const sid of C.ids){
   r=await api.create(sid,"human_first");x=new M.Session(r,api);await x.load();
   const t=r.scenario.tasks[0];await x.move(t.id,t.eligible[0],1);await x.save();
   server.failOnce("/api/v2/runs/"+r.run_id+"/manual/finalize","POST");ok(await x.finalize()===false&&!x.run.plans_visible&&x.local.assignments.length===1,"T31 failure "+sid);
   await x.recover();ok(!x.run.plans_visible&&!!x.conflict.remote,"read before retry "+sid);x.useRemote();
   ok(await x.finalize()===true&&x.run.proposals.map(p=>p.plan_id).join(",")==="A,B,D"&&x.run.status==="open"&&x.run.manual.source==="blank","T31 publish "+sid);
   ok((await api.read(r.run_id)).revision===1,"published reread");
   const next=await api.create(sid,"human_first");ok(next.proposals.length===0&&next.run_id!==r.run_id,"new independent run");
 }
 for(const sid of C.ids){r=await api.create(sid);ok(C.same(r.proposals,F[sid].proposals),"T32 standard reference "+sid);x=new M.Session(r,api);await x.load();await x.reset("A");await x.save();await x.finalize();ok(C.same(x.run.proposals.slice(0,2),F[sid].proposals),"T32 A/B preserved "+sid)}
 // Stale pending response after disposal cannot write into a new session.
 r=await api.create("week-01");let finish;const delayed={...api,preview:()=>new Promise(resolve=>{finish=resolve})};x=new M.Session(r,delayed);await x.load();const op=x.move("C1","P1",1);ok(x.busy,"preview busy");ok(await x.move("C3","P3",1)===false,"serial previews");x.dispose();finish({metrics:server.measure(r.scenario,[{task_id:"C1",staff_id:"P1",window:1}]),can_finalize:true});await op;ok(x.local.assignments.length===0,"disposed response ignored");
 ok(server.calls.every(c=>c.cache==="no-store"),"no cache");
 const writes=server.calls.filter(c=>c.method==="PUT"||c.path.endsWith("/finalize"));ok(writes.every(c=>!Object.hasOwn(c.body,"metrics")&&!Object.hasOwn(c.body,"role")&&!Object.hasOwn(c.body,"proposals")),"no client metrics/role/plan writes");
 return n;
}
if(require.main===module)test(C,M,F).then(n=>console.log('PASS: '+n+' manual/API checks')).catch(e=>{console.error(e);process.exitCode=1});
module.exports={makeServer,test};
