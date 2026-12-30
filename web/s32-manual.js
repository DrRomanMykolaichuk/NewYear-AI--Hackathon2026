/* S3.2 manual state machine. All official metrics come from HTTP. */
function createManual(C){
  const copy=C.clone;
  const triples=a=>a.assignments.map(({task_id,staff_id,window})=>[task_id,staff_id,window]).sort((x,y)=>x[0].localeCompare(y[0]));
  const equal=(a,b)=>a.source===b.source&&C.same(triples(a),triples(b));
  function target(s,assignments,taskId,staffId,window){
    const t=s.tasks.find(x=>x.id===taskId),p=s.staff.find(x=>x.id===staffId);
    if(!t)return {ok:false,code:"unknown_id"};
    const rest=assignments.filter(a=>a.task_id!==taskId);
    if(staffId===null)return {ok:true,code:"pool",assignments:rest};
    if(!p||!s.windows.includes(window))return {ok:false,code:"invalid_window"};
    if(!t.eligible.includes(staffId))return {ok:false,code:"ineligible"};
    const tasks=Object.fromEntries(s.tasks.map(t=>[t.id,t]));
    const free=p.capacity[window]-rest.filter(a=>a.staff_id===staffId&&a.window===window).reduce((n,a)=>n+tasks[a.task_id].hours,0);
    if(t.hours>free)return {ok:false,code:"hours_exceeded",free,need:t.hours};
    const remaining=s.budget-rest.reduce((n,a)=>n+tasks[a.task_id].cost,0);
    if(t.cost>remaining)return {ok:false,code:"budget_exceeded",free:remaining,need:t.cost};
    return {ok:true,code:window>t.due?"late":"ontime",assignments:[...rest,{task_id:taskId,staff_id:staffId,window}]};
  }
  // Advisory risk only, derived from current assignments and objective constraints.
  // No plan search, auto-reallocation, deadline clock or server metric overrides.
  function risk(s,a,t){
    if(!t.priority)return false;
    const current=a.find(x=>x.task_id===t.id);
    if(current&&current.window<=t.due)return false;
    return !t.eligible.some(id=>s.windows.some(w=>w<=t.due&&target(s,a,t.id,id,w).ok));
  }
  class Session{
    constructor(run,api,changed=()=>{}){
      this.run=run;this.api=api;this.changed=changed;this.saved=null;this.local=null;this.metrics=null;this.canFinalize=false;this.history=[];this.busy=false;this.error=null;this.conflict=null;this.closed=false;this.epoch=0;this.notice="";
    }
    emit(){if(!this.closed)this.changed(this)}
    dispose(){this.closed=true;this.epoch++}
    get editable(){return !this.closed&&this.run.my_role==="head"&&this.run.status==="open"&&this.run.manual.status==="pending"}
    get dirty(){return !!this.saved&&!!this.local&&!equal(this.saved,this.local)}
    get ready(){return this.editable&&!!this.local&&!this.busy&&!this.conflict}
    get canSave(){return this.ready}
    get canCommit(){return this.ready&&!this.dirty&&this.canFinalize&&this.local.assignments.length>0}
    adopt(d){this.saved=copy(d);this.local={source:d.source,assignments:copy(d.assignments)};this.metrics=copy(d.metrics);this.canFinalize=d.assignments.length>0;this.history=[]}
    async action(work,{write=false}={}){
      if(this.busy||this.closed)return false;
      const epoch=++this.epoch;this.busy=true;this.error=null;this.emit();
      try{const value=await work();if(this.closed||epoch!==this.epoch)return false;return value}
      catch(e){if(!this.closed&&epoch===this.epoch){this.error={code:e.code??"network",status:e.status,free:e.free,need:e.need};if(e.status===401||e.status===403){this.local=null;this.saved=null;this.metrics=null;this.history=[];this.canFinalize=false;this.conflict={code:this.error.code,remote:null,remoteRun:null};this.notice="recovery"}else if(e.status===409||e.status===503||!e.status||e.status>=500){this.conflict={code:this.error.code,remote:null,remoteRun:null};this.notice="recovery"}}return false}
      finally{if(!this.closed&&epoch===this.epoch){this.busy=false;this.emit()}}
    }
    async load(){
      if(!this.editable||this.local||this.conflict)return false;
      return this.action(async()=>{const d=await this.api.draft(this.run);if(this.closed)return false;this.adopt(d);return true});
    }
    async change(next,{undo=false,rebase=false}={}){
      if(!this.ready&&!rebase)return false;
      if(equal(this.local,next)&&!rebase)return true;
      const previous=copy(this.local);
      return this.action(async()=>{const p=await this.api.preview(this.run,next.source,next.assignments);if(this.closed)return false;
        if(undo)this.history.pop();else if(!rebase)this.history.push(previous);
        this.local=copy(next);this.metrics=copy(p.metrics);this.canFinalize=p.can_finalize;this.notice="preview";return true;
      });
    }
    async move(taskId,staffId,window){
      if(!this.ready)return false;
      const v=target(this.run.scenario,this.local.assignments,taskId,staffId,window);
      if(!v.ok){this.error={code:v.code,free:v.free,need:v.need};this.emit();return false}
      const prev=this.local.assignments.find(a=>a.task_id===taskId);
      if(staffId===null&&!prev||prev&&prev.staff_id===staffId&&prev.window===window)return true;
      return this.change({source:this.local.source,assignments:v.assignments});
    }
    async reset(source="blank"){
      if(!this.ready||!["blank","A","B"].includes(source))return false;
      if(source!=="blank"&&(!this.run.plans_visible||this.run.mode!=="standard"))return false;
      const plan=source==="blank"?null:this.run.proposals.find(p=>p.plan_id===source);
      if(source!=="blank"&&!plan)return false;
      return this.change({source,assignments:copy(plan?.assignments??[])});
    }
    async undo(){if(!this.ready||!this.history.length)return false;return this.change(copy(this.history.at(-1)),{undo:true})}
    async save(){
      if(!this.canSave)return false;
      return this.action(async()=>{const d=await this.api.save(this.run,this.saved,this.local.source,this.local.assignments);if(this.closed)return false;this.saved=copy(d);this.metrics=copy(d.metrics);this.canFinalize=d.assignments.length>0;this.notice="saved";return true},{write:true});
    }
    async finalize(){
      if(!this.canCommit)return false;
      return this.action(async()=>{const r=await this.api.finalize(this.run,this.saved);if(this.closed)return false;this.run=r;this.local=null;this.saved=null;this.metrics=null;this.history=[];this.canFinalize=false;this.notice="fixed";return true},{write:true});
    }
    reconcileFixed(r){
      const d=r.proposals.find(p=>p.plan_id==="D");
      const match=!!(this.local&&d&&equal(this.local,{source:r.manual.source,assignments:d.assignments}));
      this.conflict=r.status==="approved"&&!d&&!this.dirty?null:{remoteRun:r,remote:null,terminal:true,match};
      this.run=r;this.error=null;this.notice="remote_fixed";
    }
    async poll(){
      if(!this.editable||this.busy||!this.saved)return;
      const ticket=this.pollTicket=(this.pollTicket||0)+1,epoch=this.epoch;
      const current=()=>!this.closed&&this.epoch===epoch&&ticket>(this.lastApplied||0);
      try{
        const r=await this.api.read(this.run.run_id);
        if(!current()||r.revision<this.run.revision)return;
        if(r.my_role!=="head")throw C.fail("forbidden",403);
        if(r.manual.status==="fixed"||r.status!=="open"){
          this.lastApplied=ticket;this.reconcileFixed(r);this.emit();return;
        }
        const d=await this.api.draft(r);
        if(!current())return;
        this.lastApplied=ticket;
        const prior=this.conflict?.remote??this.saved;
        if(d.revision<prior.revision||d.draft_revision<prior.draft_revision)return;
        if(d.revision===prior.revision&&d.draft_revision===prior.draft_revision){
          if(this.conflict?.pollFailure){this.conflict=null;this.notice="";this.emit()}
          return r;
        }
        if(!this.dirty&&(!this.conflict||this.conflict.pollFailure)&&d.draft_revision===this.saved.draft_revision&&equal(this.local,d)){
          this.run=r;this.saved=copy(d);this.conflict=null;this.notice="";this.emit();return r;
        }
        this.run=r;
        this.conflict={remoteRun:r,remote:d};this.notice="review";this.error=null;this.emit();
      }catch(e){
        if(!current())return;
        if(e.status===401||e.status===403)throw e;
        if(!this.conflict){this.conflict={remote:null,pollFailure:true};this.notice="recovery";this.emit()}
      }
    }
    async recover(){
      if(!this.conflict||this.busy)return false;
      return this.action(async()=>{const r=await this.api.read(this.run.run_id);if(this.closed)return false;
        if(r.manual.status==="fixed"||r.status!=="open"||r.my_role!=="head"){
          // Keep a private local copy for inspection only if the viewer is still head.
          this.reconcileFixed(r);
          if(r.my_role!=="head"){this.local=null;this.saved=null;this.metrics=null;this.history=[]}
          this.run=r;this.notice="remote_fixed";return true;
        }
        const d=await this.api.draft(r);if(this.closed)return false;
        if(!this.local){this.run=r;this.adopt(d);this.conflict=null;this.notice="remote";return true}
        this.conflict={...this.conflict,remoteRun:r,remote:d};this.notice="review";return true;
      });
    }
    useRemote(){
      if(this.busy||!this.conflict?.remote)return false;
      this.run=this.conflict.remoteRun;this.adopt(this.conflict.remote);this.conflict=null;this.error=null;this.notice="remote";this.emit();return true;
    }
    async keepLocal(){
      if(this.busy||!this.conflict?.remote||!this.local)return false;
      const next=copy(this.local),r=this.conflict.remoteRun,d=this.conflict.remote;
      return this.action(async()=>{const p=await this.api.preview(r,next.source,next.assignments);if(this.closed)return false;
        this.run=r;this.saved=copy(d);this.local=next;this.metrics=copy(p.metrics);this.canFinalize=p.can_finalize;this.history=[];this.conflict=null;this.notice="rebased";return true;
      });
    }
    discardTerminal(){if(!this.conflict?.terminal||this.busy)return;this.local=null;this.saved=null;this.metrics=null;this.conflict=null;this.history=[];this.emit()}
  }
  return {target,risk,Session};
}
const ManualCore=createManual(typeof module!=="undefined"&&module.exports?require("./s32-core.js"):globalThis.DepartmentCore);
if(typeof module!=="undefined"&&module.exports)module.exports=ManualCore;else globalThis.ManualCore=ManualCore;
