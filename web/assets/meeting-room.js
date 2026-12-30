/* Optional view adapter: agents owns chat state and calls render after its verified read.
No fetch, no private storage, no second composer, no negotiation logic. */
(function(){
 "use strict";
 const ids=["P1","P2","P3","P4","P5"];
 function view(run,dialogue,recipient){
   if(!run||run.my_role!=="head"||run.plans_visible!==true||!dialogue||run.run_id!==dialogue.run_id||!Number.isInteger(run.revision)||!Number.isInteger(dialogue.revision)||run.revision>dialogue.revision||!Array.isArray(run.scenario?.staff)||!ids.every(id=>run.scenario.staff.some(p=>p.id===id)))return null;
   const pending=dialogue.pending,required=new Set(pending?.required||[]),agreed=new Set(pending?.consents||[]);
   return ids.map(id=>({id,name:run.scenario.staff.find(p=>p.id===id)?.name||id,active:recipient===id,status:required.has(id)?agreed.has(id)?"agreed":"waiting":"none"}));
 }
 function mount(run,dialogue){
   const d=document,recipient=d.getElementById("recipient"),layout=d.querySelector(".layout"),offer=d.getElementById("offer");
   if(!recipient||!layout||!offer)return;
   const members=view(run,dialogue,recipient.value);
   function remove(){d.getElementById("meeting-team")?.remove();d.getElementById("meeting-table")?.remove();d.body.classList.remove("meeting-room")}
   if(!members||layout.hidden){remove();return}
   const uk=d.documentElement.lang!=="en",t=(a,b)=>uk?a:b;
   const el=(tag,text,cls)=>{const e=d.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
   const avatar=(id,cls)=>{const e=el("img",undefined,cls);e.src="/assets/avatars/"+id+".webp";e.alt="";e.width=38;e.height=38;return e};
   const status=p=>p.status==="agreed"?t("Погодив","Agreed"):p.status==="waiting"?t("Очікується згода","Awaiting consent"):t("Без активної угоди","No pending offer");
   d.body.classList.add("meeting-room");
   const brand=d.querySelector(".brand");if(brand&&!brand.querySelector("img")){const img=el("img");img.src="/assets/emblem.webp?v=cc154e54";img.width=48;img.height=48;img.alt=t("Емблема кафедри інформаційно-аналітичних технологій","Department of Information and Analytical Technologies emblem");brand.querySelector("svg")?.replaceWith(img)}
   let team=d.getElementById("meeting-team");if(!team){team=el("section",undefined,"panel meeting-team");team.id="meeting-team";layout.prepend(team)}
   const selected=d.activeElement?.dataset?.meetingRecipient;
   team.replaceChildren(el("h2",t("Співробітники","Staff")),el("p",t("Адресат розмови","Conversation recipient")));
   for(const p of [{id:"all",name:t("Усі співробітники","All staff"),active:recipient.value==="all",status:"none"},...members]){
     const b=el("button",undefined,"meeting-person");b.type="button";b.dataset.meetingRecipient=p.id;b.disabled=recipient.disabled;b.setAttribute("aria-pressed",String(p.active));if(p.id!=="all")b.append(avatar(p.id));const label=el("span");label.append(el("strong",p.id==="all"?p.name:p.id+" · "+p.name));if(p.id!=="all")label.append(el("small",status(p)));b.append(label);b.onclick=()=>{if(recipient.disabled)return;recipient.value=p.id;recipient.dispatchEvent(new Event("change",{bubbles:true}))};team.append(b);
   }
   if(selected)team.querySelector('[data-meeting-recipient="'+selected+'"]')?.focus();
   let table=d.getElementById("meeting-table");if(!table){table=el("div",undefined,"meeting-table");table.id="meeting-table";offer.parentElement.prepend(table)}
   const seat=p=>{const a=el("div",undefined,"meeting-seat "+(p.active?"active ":"")+p.status);a.append(avatar(p.id),el("strong",p.id),el("small",status(p)));a.title=p.name;return a};
   const head=el("div",undefined,"meeting-seat");head.append(el("span","HEAD","meeting-head"),el("small",t("Начальник кафедри","Department head")));
   table.replaceChildren(seat(members[0]),head,seat(members[1]),el("div",t("Переговорний стіл","Meeting table"),"meeting-desk"),...members.slice(2).map(seat));
   const thread=d.getElementById("thread");if(thread)for(const row of thread.querySelectorAll("article")){const id=ids.find(i=>row.classList.contains(i)),label=row.querySelector("small");if(id&&label&&!label.querySelector("img"))label.prepend(avatar(id,"thread-avatar"))}
 }
 globalThis.MeetingRoomDesign={mount,view};
})();
