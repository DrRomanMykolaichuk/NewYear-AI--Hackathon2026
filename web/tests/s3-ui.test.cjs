/* Production UI behavioral checks with a minimal DOM adapter; not Chromium. */
const fs=require('node:fs'),path=require('node:path');
const C=require('../s3-core.js');
const html=fs.readFileSync(path.join(__dirname,'../s3.1/index.html'),'utf8');
const app=fs.readFileSync(path.join(__dirname,'../s3-app.js'),'utf8');
function harness(html,app,C,{query="",role="head",store={},fail=0,lang="uk",onlyWeek=false}={}){
 const markup=html.split("<!-- S3-JS-BEGIN -->")[0],decode=s=>s.replace(/&(?:amp|lt|gt|quot|#39);/g,x=>({"&amp;":"&","&lt;":"<","&gt;":">","&quot;":'"',"&#39;":"'"}[x]));
 const attrs=s=>Object.fromEntries([...s.matchAll(/([a-zA-Z][\w:-]*)(?:="([^"]*)")?/g)].map(m=>[m[1],decode(m[2]??"")]));
 const dk=k=>k.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase());
 function matches(e,sel){if(sel[0]==="#")return e.id===sel.slice(1);const m=sel.match(/^\[([\w-]+)(?:="([^"]*)")?\]$/);if(!m)return e.tag===sel.toLowerCase();const v=m[1].startsWith("data-")?e.dataset[dk(m[1])]:e.attrs[m[1]];return v!==undefined&&(m[2]===undefined||String(v)===m[2])}
 class E{
  constructor(tag="div",a={}){this.tag=tag;this.attrs=a;this.children=[];this.dataset={};for(const k of Object.keys(a))if(k.startsWith("data-"))this.dataset[dk(k)]=a[k];this.id=a.id??"";this.className=a.class??"";this.hidden=Object.hasOwn(a,"hidden");this._text="";this._html="";this.value=a.value??"";this.classList={toggle:()=>{}}}
  setAttribute(k,v){this.attrs[k]=String(v);if(k.startsWith("data-"))this.dataset[dk(k)]=String(v)}
  append(...x){this.children.push(...x)}
  replaceChildren(...x){this.children=x;this._text=this._html=""}
  set textContent(v){this._text=String(v);this._html="";this.children=[]}
  get textContent(){return this._text||this.children.map(x=>x.textContent??"").join("")}
  set innerHTML(v){this._html=String(v);this._text="";this.children=[];for(const m of this._html.matchAll(/<(button|option)\b([^>]*)>([\s\S]*?)<\/\1>/gi)){const e=new E(m[1],attrs(m[2]));e._text=decode(m[3].replace(/<[^>]+>/g,""));this.children.push(e)}}
  get innerHTML(){return this._html}
  querySelectorAll(sel){return this.children.flatMap(e=>[...(matches(e,sel)?[e]:[]),...e.querySelectorAll(sel)])}
  querySelector(sel){return this.querySelectorAll(sel)[0]??null}
  focus(){}
 }
 const elements=[],byId={};for(const m of markup.matchAll(/<([a-z][\w-]*)\b([^>]*)>/gi)){if(!/\b(?:id|data-i18n|data-lang|data-needs-run)\b/.test(m[2]))continue;const e=new E(m[1].toLowerCase(),attrs(m[2]));elements.push(e);if(e.id)byId[e.id]=e}
 byId.nav.children=elements.filter(e=>Object.hasOwn(e.attrs,"data-needs-run"));
 const document={title:"",documentElement:{lang},getElementById(id){return byId[id]??elements.map(e=>e.querySelector("#"+id)).find(Boolean)??null},querySelectorAll:sel=>elements.filter(e=>matches(e,sel)),createElement:tag=>new E(tag)};
 class Params{constructor(s=""){this.data={};for(const item of s.replace(/^\?/,"").split("&").filter(Boolean)){const [a,b=""]=item.split("=");this.data[decodeURIComponent(a)]=decodeURIComponent(b)}}get(k){return this.has(k)?this.data[k]:null}has(k){return Object.hasOwn(this.data,k)}set(k,v){this.data[k]=String(v)}delete(k){delete this.data[k]}toString(){return Object.entries(this.data).map(([k,v])=>encodeURIComponent(k)+"="+encodeURIComponent(v)).join("&")}}
 class Url{constructor(s){const [base,q=""]=String(s).split("?");this.base=base;this.searchParams=new Params(q)}get href(){const q=this.searchParams.toString();return this.base+(q?"?"+q:"")}}
 const location={protocol:"http:",pathname:"/",search:query,href:"http://example.test/"+query},history={replaceState(a,b,u){location.href=u.href;location.search=u.href.includes("?")?"?"+u.href.split("?")[1]:""}},localStorage={getItem:()=>lang,setItem:(k,v)=>{lang=v}};
 const calls=[];let counter=0;
 const fetch=async(path,opts)=>{calls.push({path,method:opts.method,body:opts.body});let status=200,data;if(fail){status=fail;data={detail:"mcp_unavailable"}}else if(path.endsWith("/me"))data={my_role:role};else if(path.endsWith("/scenarios"))data=C.demoCatalog().filter(x=>!onlyWeek||x.id==="week-01");else if(opts.method==="POST"){const id=JSON.parse(opts.body).scenario_id,uuid="00000000-0000-4000-8000-"+String(++counter+Object.keys(store).length).padStart(12,"0");data={...C.fixture(id),run_id:uuid,my_role:role};store[uuid]=data;status=201}else{const uuid=path.split("/").pop();data=store[uuid]?{...store[uuid],my_role:role}:null;if(!data){status=404;data={detail:"not_found"}}}return {ok:status>=200&&status<300,status,json:async()=>JSON.parse(JSON.stringify(data))}};
 new Function("document","location","history","localStorage","URLSearchParams","URL","fetch","globalThis",app)(document,location,history,localStorage,Params,Url,fetch,{DepartmentCore:C});
 return {document,location,calls,store,get(id){const e=document.getElementById(id);if(!e)throw Error("missing "+id);return e},setFailure(n){fail=n},async settle(){for(let i=0;i<40;i++)await Promise.resolve()}};
}
async function uiChecks(html,app,C){
 let count=0;const ok=(v,msg)=>{if(!v)throw Error(msg);count++};
 const h=harness(html,app,C);await h.settle();
 ok(h.get("scenario-select").children.map(x=>x.value).join(",")==="week-01,grant-01,course-01","all 3 IDs");
 ok(!h.get("gate").hidden&&h.get("dashboard").hidden,"no run before create");
 ok(h.calls.length===2&&h.calls.every(x=>x.method==="GET"),"catalog GET only");
 const outputs={};
 for(const sid of ["grant-01","course-01","week-01"]){
  const x=harness(html,app,C);await x.settle();
  const card=x.get("gate-body").querySelector(`[data-scenario="${sid}"]`);ok(!!card,"card "+sid);card.onclick();
  ok(x.get("scenario-select").value===sid,"selected "+sid);
  await x.get("start-run").onclick();await x.settle();
  ok(!x.get("dashboard").hidden&&x.get("gate").hidden&&x.location.search.includes("run="),"created "+sid);
  ok(x.calls.filter(c=>c.method==="POST").length===1&&JSON.parse(x.calls.find(c=>c.method==="POST").body).scenario_id===sid,"POST "+sid);
  const a=x.get("metrics").innerHTML,groupA=x.get("group-metrics").innerHTML;
  x.get("plans").querySelector('[data-plan="B"]').onclick();
  ok(x.get("plans").querySelector('[data-plan="B"]').attrs["aria-pressed"]==="true","B selected");
  ok(x.get("metrics").innerHTML!==a,"B metrics");
  if(sid==="grant-01"){ok(/data-group="E"[\s\S]*?<strong>0\/3<\/strong>/.test(x.get("group-metrics").innerHTML),"E 0/3");ok(/data-group="G"[\s\S]*?<strong>3\/3<\/strong>/.test(x.get("group-metrics").innerHTML)&&x.get("group-metrics").innerHTML.includes('data-ready="true"'),"grant ready");ok(x.get("board").innerHTML.includes('data-task="G4"')&&x.get("board").innerHTML.includes("Додаткове"),"G4 optional")}
  if(sid==="course-01"){ok(/data-task-status="late" data-task="N1"/.test(x.get("board").innerHTML),"N1 late");ok(/data-group="N"[\s\S]*?<strong>2\/3<\/strong>/.test(x.get("group-metrics").innerHTML)&&/data-group="S"[\s\S]*?<strong>3\/3<\/strong>/.test(x.get("group-metrics").innerHTML),"N2 S3");ok(x.get("board").innerHTML.includes('data-task="N4"')&&x.get("board").innerHTML.includes("Додаткове"),"N4 optional")}
  if(sid==="week-01")ok(/data-staff="P5"[\s\S]*?0\/4/.test(x.get("team").innerHTML),"P5 zero");
  else ok(x.get("team").innerHTML.includes('data-window="1"')&&x.get("team").innerHTML.includes('data-window="2"')&&x.get("team").innerHTML.includes("0/"),"two windows and zeros");
  x.get("plans").querySelector('[data-plan="A"]').onclick();
  ok(x.get("metrics").innerHTML===a&&x.get("group-metrics").innerHTML===groupA,"A B A "+sid);
  const restored=harness(html,app,C,{query:x.location.search,store:x.store});await restored.settle();
  ok(restored.calls.length===1&&restored.calls[0].method==="GET"&&restored.get("scenario-id").textContent.includes(sid),"restore "+sid);
  const err=harness(html,app,C,{query:x.location.search,store:x.store,fail:503});await err.settle();
  ok(err.get("dashboard").hidden&&err.get("gate-body").children[0].textContent.includes("503")&&err.get("demo-picker").hidden,"503 no fallback");
  err.setFailure(0);await err.get("gate-body").querySelector("button").onclick();await err.settle();ok(!err.get("dashboard").hidden&&err.calls.every(c=>c.method==="GET"),"retry read");
  const mock=harness(html,app,C,{query:"?mode=mock&scenario="+sid});await mock.settle();mock.get("plans").querySelector('[data-plan="B"]').onclick();
  ok(mock.calls.length===0,"mock no HTTP "+sid);
  outputs[sid]=Object.fromEntries(["metrics","group-metrics","team","comparison","board","timeline-grid","competency","plans"].map(id=>[id,mock.get(id).innerHTML]));
 }
 const m=harness(html,app,C,{query:"?mode=mock&scenario=grant-01"});await m.settle();
 ok(m.calls.length===0&&!m.get("demo-picker").hidden&&m.get("demo-select").value==="grant-01","isolated mock");
 m.get("demo-select").onchange({target:{value:"course-01"}});ok(m.calls.length===0&&m.get("scenario-id").textContent.includes("course-01"),"demo select");
 m.document.querySelectorAll("[data-lang]").find(x=>x.dataset.lang==="en").onclick();ok(m.document.documentElement.lang==="en"&&m.get("scenario-id").textContent.includes("New course"),"EN course");
 m.get("demo-select").onchange({target:{value:"week-01"}});ok(m.get("scenario-id").textContent.includes("Control week"),"EN week");
 m.get("year").onchange({target:{value:"2028"}});m.get("month").onchange({target:{value:"1"}});ok(m.get("calendar-grid").innerHTML.includes('data-day="29"'),"leap day");
 const deputy=harness(html,app,C,{role:"education"});await deputy.settle();ok(deputy.get("gate-body").querySelector("button")===null&&deputy.calls.every(c=>c.method==="GET"),"deputy no create");
 const old=harness(html,app,C,{onlyWeek:true});await old.settle();ok(old.get("scenario-select").children.map(x=>x.value).join(",")==="week-01","old server no injected choices");
 return {count,outputs};
}
uiChecks(html,app,C).then(r=>console.log('PASS: '+r.count+' UI/transport checks (DOM adapter)')).catch(e=>{console.error(e);process.exitCode=1});
