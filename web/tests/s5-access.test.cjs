/* S5 contract/gating tests, synthetic HTTP; no OAuth tokens or real user data. */
const C=require('../s32-core.js'),A=require('../s5-access.js'),F=require('../s3-fixtures.js');
async function testS5(C,A,F){
  let n=0;const ok=(v,m)=>{if(!v)throw Error(m);n++};
  const id="11111111-2222-4333-8444-555555555555";let role="head",authenticated=false,forbidden=false,wrongRole=false,logoutStatus=204,readStatus=200,denied=[],calls=[];
  const run=r=>({...C.clone(F["grant-01"]),run_id:id,my_role:r,active_roles:["head","education","research"],mode:"standard",plans_visible:true,manual:{status:"pending",source:null},negotiation:{base_plan_id:null,status:"ready",summary:"",accepted_count:0}});
  const fetch=async(path,opts)=>{calls.push({path,...opts});let status=200,data;
    if(!authenticated){status=401;data={detail:"unauthenticated"}}
    else if(forbidden){status=403;data={detail:"forbidden"}}
    else if(path.endsWith("/me"))data={my_role:role};
    else if(path.endsWith("/logout")){status=logoutStatus;if(status===204)authenticated=false;else data={detail:"auth_unavailable"}}
    else if(path.endsWith("/scenarios"))data=C.ids.map(id=>{const {title,event}=F[id].scenario;return {id,title,event}});
    else if(path.endsWith("/manual")){status=403;data={detail:"forbidden"}}
    else {status=readStatus;data=status===200?run(wrongRole?"research":role):{detail:"mcp_unavailable"}}
    return {ok:status>=200&&status<300,status,json:async()=>{if(status===204)throw Error("no body");return C.clone(data)}};
  };
  const api=C.api(fetch,{onDenied:e=>denied.push(e.status)});
  const reject=async(fn,status)=>{let e;try{await fn()}catch(x){e=x}ok(e?.status===status,"expected "+status+" got "+e?.status)};
  ok(A.loginUrl(id)==="/auth/login?run="+id,"preserve run");
  for(const bad of [null,"//evil.example","https://evil.example","x&role=head",id+"?page=chat",id+"/../"]){ok(A.loginUrl(bad)==="/auth/login","fixed origin return");}
  await reject(()=>api.initial(id),401);ok(calls.length===1&&calls[0].path.endsWith("/me"),"no run data before auth");ok(denied.at(-1)===401,"401 callback");
  authenticated=true;forbidden=true;calls=[];await reject(()=>api.initial(id),403);ok(calls.length===1&&denied.at(-1)===403,"403 no data");forbidden=false;
  for(const r of ["head","education","research"]){
    role=r;calls=[];const landing=await api.initial(null);ok(landing.role===r,"role from server");ok(calls.map(x=>x.path).join(",")===(r==="head"?"/api/v2/me,/api/v2/scenarios":"/api/v2/me"),"role scoped catalogue "+r);
    calls=[];const got=await api.initial(id);ok(got.role===r&&got.run.run_id===id&&calls.length===2&&calls.every(c=>c.method==="GET"),"restore same id "+r);
    const perm=A.permissions(r,got.run);ok(perm.read&&perm.logout&&perm.manual===(r==="head")&&perm.chat===(r==="head")&&perm.approve===(r==="head")&&perm.recommend===(r!=="head"),"S5 permissions "+r);
    ok(A.permissions(r,null).create===(r==="head"),"create only head");
    if(r!=="head"){calls=[];await reject(()=>api.draft(got.run),403);ok(!calls.length,"no private request");}
    else{calls=[];await reject(()=>api.draft(got.run),403);ok(calls.length===1&&denied.at(-1)===403,"server denial callback");}
  }
  role="head";wrongRole=true;await reject(()=>api.initial(id),403);ok(denied.at(-1)===403,"changed role between reads");wrongRole=false;
  ok(!A.permissions("research",run("head")).authenticated,"mismatched role closed");
  const hidden={...run("head"),mode:"human_first",plans_visible:false,proposals:[]};ok(A.permissions("head",hidden).manual&&!A.permissions("head",hidden).chat,"hidden plans gated");
  readStatus=503;calls=[];await reject(()=>api.initial(id),503);ok(calls.length===2&&calls.every(c=>c.method==="GET"),"503 no fallback");readStatus=200;
  logoutStatus=503;await reject(()=>api.logout(),503);ok(authenticated,"uncertain logout not success");
  logoutStatus=204;calls=[];ok(await api.logout()===true&&!authenticated,"204 logout");ok(calls.length===1&&calls[0].method==="POST"&&calls[0].body===undefined&&calls[0].credentials==="same-origin"&&calls[0].cache==="no-store","logout protocol");
  await reject(()=>api.initial(id),401);ok(A.accessMessage(401)==="login"&&A.accessMessage(403)==="forbidden","access messages");
  return n;
}
testS5(C,A,F).then(n=>console.log('PASS: '+n+' S5 checks')).catch(e=>{console.error(e);process.exitCode=1});
