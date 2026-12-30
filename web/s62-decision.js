/* Keep draft text and its original version separate from the polled snapshot. */
function createDecisionPanel(root,api,update){
  let draft,run,lang,ticket=0;
  function reset(){
    ticket++; draft=run=null;
    root.replaceChildren();root.hidden=true;
  }
  function mount(r,l,blocked=false){
    if(!r?.plans_visible){reset();return}
    if(run?.run_id!==r.run_id||run.my_role!==r.my_role)reset();
    run=r;lang=l;
    const t=(uk,en)=>lang==="en"?en:uk;
    const head=r.my_role==="head",approved=r.status==="approved";
    if(!draft)draft={revision:r.revision,plan:r.proposals[0].plan_id,text:"",dirty:false};
    const d=draft;
    if(!d.dirty&&!d.busy)d.revision=r.revision;
    if(approved&&!d.dirty){root.replaceChildren();root.hidden=true;return}
    root.hidden=false;
    const active=root.contains(document.activeElement)?document.activeElement:null;
    const start=active?.selectionStart,end=active?.selectionEnd;
    const stale=d.revision!==r.revision;
    const negotiating=head&&!["ready","explain_only","agreed","no_agreement"].includes(r.negotiation.status);
    const disabled=blocked||negotiating||approved||d.busy;
    const action=head?t("Затвердити план","Approve plan"):t("Подати рекомендацію","Submit recommendation");
    root.innerHTML=`<label>${t("Опублікований план","Published plan")}<select id="decision-plan"></select></label>
      <label>${t("Обґрунтування","Reason")}<textarea id="decision-reason" rows="3" maxlength="300" required></textarea></label>
      <small id="decision-status" role="status"></small>
      <button type="button" class="primary" id="decision-send"></button>
      <button type="button" id="decision-clear">${t("Очистити обґрунтування","Clear reason")}</button>`;
    const select=root.querySelector("select"),field=root.querySelector("textarea"),send=root.querySelector("button");
    for(const p of r.proposals)select.add(new Option(p.plan_id,p.plan_id));
    select.value=d.plan;field.value=d.text;
    select.disabled=field.disabled=!!(approved||d.busy);
    const messages={
      confirm:t("Перевірте позиції вище та підтвердьте ще раз.","Review positions above and confirm again."),
      unavailable:t("Сервер ще не підтримує цю дію.","This action is not available on the server yet."),
      saved:t("Рекомендацію збережено.","Recommendation saved."),
      read:t("Перевірте стан перед повтором.","Read the current state before retrying."),
      invalid:t("Перевірте вибір та обґрунтування.","Check the plan and reason."),
      closed:t("Рішення вже затверджено. Нижче збережено ваш текст.","Already approved. Your unsent text has been retained."),
      conflict:t("Версія змінилася. Звірте позиції.","Version changed. Review the positions."),
      finish:t("Спочатку завершіть переговори.","Finish negotiations first."),
      manual:t("Збережіть або звірте чернетку D.","Save or reconcile draft D first.")
    };
    const clear=root.querySelector("#decision-clear");
    clear.disabled=!!d.busy;
    clear.onclick=()=>{
      if(d.text&&!confirm(t("Видалити введений текст?","Discard your text?")))return;
      draft=null;mount(run,lang,blocked);
    };
    function refresh(){
      const key=approved?"closed":d.busy?"":d.read?"read":stale?"conflict":negotiating?"finish":blocked?"manual":d.message;
      root.querySelector("small").textContent=`v${d.revision} → v${r.revision} · ${d.text.length}/300 · ${messages[key]||""}`;
      send.textContent=d.busy?t("Зачекайте…","Please wait…"):d.read?t("Перечитати стан","Check status"):stale?t("Звірити версії","Review versions"):action;
      send.disabled=!!(disabled||(!d.read&&!stale&&!d.text.trim()));
    }
    select.onchange=field.oninput=()=>{
      d.plan=select.value;d.text=field.value;d.dirty=true;d.message="";refresh();
    };
    send.onclick=async()=>{
      if(d.busy||send.disabled)return;
      if(stale&&!d.read){d.revision=r.revision;d.message="confirm";mount(run,lang,blocked);return}
      if(!d.read&&head&&!confirm(t("Остаточно затвердити план ","Approve this plan permanently: ")+d.plan+"?"))return;
      const seq=++ticket;
      d.busy=true;d.dirty=true;mount(run,lang,blocked);
      let next;
      try{
        if(!d.read)next=await api.decide(r,d.plan,d.text.trim());
      }catch(e){
        if(seq!==ticket)return;
        if([404,405,501].includes(e.status))d.message="unavailable";
        else if(e.status===422)d.message="invalid";
        else d.read=true;
      }
      if(seq!==ticket)return;
      if(d.read){
        try{next=await api.read(r.run_id)}catch{ /* Explicit read required. */ }
      }
      if(seq!==ticket)return;
      d.busy=false;
      if(next&&next.my_role===r.my_role&&next.revision>=run.revision){
        const position=head?next.result:next.recommendations.find(x=>x.role===r.my_role);
        d.read=false;
        if(position?.plan_id===d.plan&&position.reason===d.text.trim()){
          d.dirty=false;d.text="";d.message="saved";
        }else d.message="confirm";
        update(next);
      }else{
        if(next)d.read=true;
        mount(run,lang,blocked);
      }
    };
    refresh();
    if(active?.id){
      const el=root.querySelector("#"+active.id);el?.focus({preventScroll:true});
      if(el===field)field.setSelectionRange(start,end);
    }
  }
  return {mount,reset,pending:()=>!!(draft?.busy||draft?.dirty)};
}
