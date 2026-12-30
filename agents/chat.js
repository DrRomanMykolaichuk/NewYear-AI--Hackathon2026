"use strict";
const id = name => document.getElementById(name);
const runId = document.body.dataset.run;
const path = "/api/v2/runs/" + runId;
const input = id("message"), recipient = id("recipient"), thread = id("thread");
let run, dialogue, pendingSend, busy = false, needsRead = true;
const labels = {head:"Завідувач", coordinator:"Координатор", all:"Усі співробітники"};
const closed = () => run?.status === "approved" || ["agreed", "no_agreement"].includes(dialogue?.negotiation.status);
const errors = {
  forbidden:"Чат доступний лише завідувачу.", unauthenticated:"Потрібен вхід.",
  manual_required:"Спочатку зафіксуйте план D на дошці.", not_found:"Перевірте посилання на спробу.",
  stale_revision:"Стан змінився. Перевірте чернетку перед надсиланням.",
  invalid_input:"Перевірте одержувача й текст повідомлення.",
  invalid_agreement:"Бракує згоди або порушено обмеження. Обмін не застосовано.",
  duplicate_turn:"Цей номер ходу вже використано.", finished:"Діалог завершено."
};
function node(tag, text, cls = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = cls;
  return el;
}
function updateRoom() {
  globalThis.MeetingRoomDesign?.mount(run, dialogue);
}
recipient.addEventListener("change", () => { controls(); updateRoom(); });
function controls() {
  const wasDisabled = recipient.disabled;
  id("send").disabled = busy || needsRead || closed() || !input.value.trim();
  id("refresh").disabled = busy;
  const poll = !!dialogue?.negotiation.base_plan_id;
  id("insert-example").hidden = !dialogue || (poll && recipient.value !== "all");
  id("insert-example").textContent = poll ? "Вставити запит до всіх" : "Вставити приклад";
  id("insert-example").disabled = busy || needsRead || !!input.value.trim();
  input.disabled = recipient.disabled = busy || !dialogue || closed();
  id("compose").hidden = closed();
  id("closed").hidden = !closed();
  // Перебудовуємо кнопки адресатів при зміні доступу, а не при кожній літері.
  if (wasDisabled !== recipient.disabled || !dialogue) updateRoom();
}
function context() {
  const {negotiation:n, pending, working_plan:plan} = dialogue;
  const s = run.scenario, week = s.id === "week-01";
  id("scenario").textContent = s.title;
  id("revision").textContent = "Версія " + dialogue.revision;
  if (recipient.options.length === 1) {
    for (const p of s.staff) {
      labels[p.id] = p.id + " · " + p.name;
      recipient.add(new Option(labels[p.id], p.id));
    }
  }
  const active = plan || (week ? run.proposals[0] : null);
  id("base").textContent = week ? "Пояснення · приклад A" : n.base_plan_id ?
    "Основа " + n.base_plan_id + " · погоджено " + n.accepted_count : "Початок переговорів";
  id("result").textContent = active ?
    "Вчасно " + active.metrics.priority_ontime + " із " + active.metrics.priority_total :
    "Оберіть основу A або B";
  const available = p => s.windows.map(w => p.capacity[w] - (active?.metrics.hours[p.id][w] || 0));
  const free = s.staff.reduce((sum,p) => sum + available(p).reduce((x,y) => x+y,0),0);
  id("resources").textContent = (active ? "Залишок" : "Усього") + " · " + free + " год · " +
    (s.budget - (active?.metrics.spent || 0)) + " од. з " + s.budget;
  id("late").textContent = active ? "Запізнення — " + (active.metrics.late.join(", ") || "немає") : "";
  id("hours").replaceChildren(...s.staff.map(p => node("p", p.id + " · " +
    available(p).map((v,i) => "вікно " + s.windows[i] + " — " + v + " год").join(", "))));
  const card = id("offer");
  card.classList.toggle("active", Boolean(pending));
  card.replaceChildren();
  if (pending) {
    const code = pending.offer_id;
    card.append(node("h2", "Обмін " + code + " · на розгляді"));
    for (const a of pending.after) {
      const b = pending.before.find(x => x.task_id === a.task_id);
      const due = s.tasks.find(x => x.id === a.task_id).due;
      card.append(node("p", a.task_id + "   " + b.staff_id + "·" + b.window + " → " +
        a.staff_id + "·" + a.window + "   (строк " + due + ")", "change"));
    }
    const proposal = dialogue.messages.find(m => m.kind === "proposal" && m.offer_id === code);
    if (proposal) card.append(node("p", proposal.text.split("Після обміну — ").at(-1)));
    const missing = pending.required.filter(pid => !pending.consents.includes(pid));
    card.append(node("p", "Погодили — " + (pending.consents.join(", ") || "ніхто")),
      node("p", missing.length ? "Чекаємо на " + missing.join(", ") :
        "Напишіть «Погоджую " + code + "» або «Відхиляю " + code + "»."));
  } else if (closed()) {
    card.append(node("h2", n.status === "agreed" ? "План C на дошці" : "Без угод"),
      node("p", n.summary || "Розподіл залишився без змін."));
  } else if (week) {
    card.append(node("h2", "Контрольний тиждень"),node("p", "Попросіть P4 пояснити відмову від R3. Тут доступні лише пояснення."));
  } else if (plan) {
    const first = plan.metrics.late[0];
    card.append(node("h2", "Наступна репліка"), node("p", first ?
      "«Запропонуйте варіант для " + first + "»" : "Вчасних пріоритетних робіт більше не додати."),
      node("p","Щоб закрити діалог, напишіть «Завершую переговори»."));
  } else {
    card.append(node("h2", "Порівняйте стратегії"));
    for (const p of run.proposals.slice(0,2))
      card.append(node("p", p.plan_id + " · " + p.title + " · вчасно " +
        p.metrics.priority_ontime + "/" + p.metrics.priority_total));
    card.append(node("p","Вибір у чаті не змінить опубліковані плани."));
  }
}
function exampleText() {
  if (dialogue.negotiation.base_plan_id) return "Нехай кожен скаже, що заважає вкластися у строк і що він може взяти на себе.";
  if (run.scenario.id === "week-01") return "P4, чому відмовилися від R3?";
  if (run.scenario.id === "grant-01") return "Беремо за основу A. Чому грант не встигає?";
  return "Обираю B. Як прискорити N1 без затримки S1?";
}
id("insert-example").onclick = () => {
  if (revoked || !run || input.disabled || input.value.trim()) return;
  input.value = exampleText();
  controls();
  input.focus();
};
const sources = {rules:"За правилами", local_model:"Локальна модель", fallback:"Резервна відповідь за правилами"};
function render() {
  context();
  thread.replaceChildren();
  if (!dialogue.messages.length) {
    thread.append(node("h2","Приклад запитання"), node("p",exampleText()),
      node("small","Вставте приклад, відредагуйте та надішліть, коли будете готові."));
  }
  for (const m of dialogue.messages) {
    const row = node("article", "", m.author + " " + m.kind);
    const to = m.author === "head" ? " → " + labels[m.recipient] :
      " · " + (sources[m.source] || "Джерело не зафіксовано");
    row.append(node("small",m.seq + " · " + labels[m.author] + to),node("p",m.text));
    thread.append(row);
  }
  thread.scrollTop = thread.scrollHeight;
  updateRoom();
}
async function request(url, body) {
  const res = await fetch(url, {cache:"no-store", signal:AbortSignal.timeout(20000),
    ...(body ? {method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify(body)} : {})});
  if (res.status === 401 || res.status === 403) {
    const reason = res.status === 401 ? "unauthenticated" : "forbidden";
    clearPrivate(reason);
    throw new Error(reason);
  }
  const data = await res.json();
  if (revoked) throw new Error("unauthenticated");
  if (!res.ok) throw new Error(data.detail);
  if (data.run_id !== runId) throw new Error("not_found");
  if (url !== path) {
    const mode = res.headers.get("X-Chat-Provider");
    id("provider").textContent = mode === "poll" ? "Джерела вказано біля відповідей" : "Діалог за правилами" +
      (mode === "groq" ? " · уточнення Groq" : mode === "ollama" ? " · уточнення Ollama" : "");
  }
  return data;
}
// Вихід з дошки в іншій вкладці може завершити вже відкриту сесію.
const main = document.querySelector("main");
let accessCheck = 0, revoked = false;
function clearPrivate(reason) {
  revoked = true;
  needsRead = true;
  run = dialogue = pendingSend = null;
  input.value = "";
  recipient.replaceChildren();
  for (const key of ["scenario", "revision", "provider", "thread", "offer", "base",
                     "result", "resources", "hours", "late"]) id(key).replaceChildren();
  for (const key of Object.keys(labels)) delete labels[key];
  document.querySelector(".layout").hidden = true;
  globalThis.MeetingRoomDesign?.mount(null, null);
  id("notice").textContent = errors[reason] || "Сесію не підтверджено. Оновіть сторінку.";
  if (reason === "unauthenticated") {
    const link = node("a", "Увійти через GitHub");
    link.href = "/auth/login?page=chat&run=" + encodeURIComponent(runId);
    id("notice").append(" ", link);
  }
  main.hidden = false;
}

function conceal() {
  ++accessCheck;
  main.hidden = true;
}

async function recheck() {
  if (document.hidden) return;
  if (revoked) { main.hidden = false; return; }
  const check = ++accessCheck;
  main.hidden = true;
  try {
    const res = await fetch("/api/v2/me", {cache:"no-store", signal:AbortSignal.timeout(8000)});
    const user = res.ok ? await res.json() : null;
    if (check !== accessCheck || revoked) return;
    if (res.status === 401) clearPrivate("unauthenticated");
    else if (res.status === 403 || (res.ok && user?.my_role !== "head")) clearPrivate("forbidden");
    else if (!res.ok) clearPrivate("unavailable");
    else main.hidden = false;
  } catch {
    if (check === accessCheck && !revoked) clearPrivate("unavailable");
  }
}
window.addEventListener("pagehide", conceal);
window.addEventListener("pageshow", e => { if (e.persisted) recheck(); });
document.addEventListener("visibilitychange", () => document.hidden ? conceal() : recheck());
window.addEventListener("focus", recheck);

function restore() {
  if (!pendingSend) return;
  const saved = dialogue.messages.find(m => m.author === "head" && m.turn_id === pendingSend.turn_id);
  if (saved && saved.text === pendingSend.text && saved.recipient === pendingSend.recipient) {
    if (input.value.trim() === saved.text && recipient.value === saved.recipient) input.value = "";
    pendingSend = null;
    id("notice").textContent = "";
  } else if (saved) {
    pendingSend = null;
    id("notice").textContent = errors.duplicate_turn;
  } else {
    id("notice").textContent ||= "Повідомлення не знайдено в журналі. Перевірте чернетку й надішліть її знову.";
  }
}
async function read() {
  const current = await request(path);
  const chat = await request(path + "/chat");
  if (current.revision !== chat.revision) throw new Error("stale_revision");
  run = current;
  dialogue = chat;
  needsRead = false;
  restore();
  render();
}
async function sync(send = false) {
  if (revoked || busy || (send && id("send").disabled)) return;
  busy = true;
  controls();
  id("notice").textContent = send ? "Очікуємо відповіді…" : "";
  try {
    if (send) {
      const text = input.value.trim();
      if (pendingSend?.text !== text || pendingSend?.recipient !== recipient.value)
        pendingSend = {turn_id:crypto.randomUUID(),recipient:recipient.value,text};
      pendingSend.expected_revision = dialogue.revision;
      dialogue = await request(path + "/chat/messages", pendingSend);
      restore();
      render();
    } else await read();
  } catch (e) {
    if (revoked) return;
    needsRead = true;
    id("notice").textContent = errors[e.message] || "Немає підтвердження. Натисніть «Оновити».";
    if (["forbidden", "unauthenticated", "manual_required", "not_found"].includes(e.message)) {
      clearPrivate(e.message);
    } else if (send) {
      try { await read(); } catch { needsRead = true; }
    }
  } finally {
    busy = false;
    controls();
    if (send && !revoked && !closed()) input.focus();
  }
}
id("refresh").onclick = () => sync();
id("compose").onsubmit = e => { e.preventDefault(); sync(true); };
input.oninput = controls;
input.onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    sync(true);
  }
};
sync();
