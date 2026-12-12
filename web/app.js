const $ = id => document.getElementById(id);
const CATEGORIES = ["Urgent", "Normal", "Spam"];
const MAX_EMAILS = 40;
let emails = []; // { id, sender, subject, body, category, summary, reason, reply, error, sorting }
let selected = null;
let nextId = 1;
let sorting = false;

// Email text only ever becomes text nodes, never HTML, so a message cannot run code here.
const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

async function api(path, options) {
  let response;
  try { response = await fetch(path, options); }
  catch { throw new Error("Could not reach the server. Check your connection and try again."); }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "The server could not handle this request.");
  }
  return response;
}
const postJson = (path, data) => api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });

function setStatus(text, bad = false) {
  $("status").textContent = text;
  $("status").classList.toggle("bad", bad);
}

// ---------- List ----------
const trayOf = email => email.category || (email.error ? "Failed" : "New");
const TRAYS = { Failed: "Could not sort", Urgent: "Urgent", New: "Unsorted", Normal: "Normal", Spam: "Spam" };

function renderList(arrived) {
  $("trays").replaceChildren(...Object.entries(TRAYS).flatMap(([tray, label]) => {
    const items = emails.filter(e => trayOf(e) === tray);
    if (!items.length) return [];
    return [el("section", { className: `tray ${tray}` },
      el("h2", {}, label, el("span", { textContent: items.length })),
      ...items.map(email => {
        const button = el("button", { className: "item", onclick: () => select(email, true) },
          el("b", { textContent: email.subject || "(no subject)" }),
          el("span", { textContent: email.summary || email.sender || email.body }));
        button.dataset.id = email.id;
        button.classList.toggle("sorting", !!email.sorting);
        button.classList.toggle("arrived", !!arrived?.has(email.id));
        button.setAttribute("aria-current", email === selected);
        return button;
      }))];
  }));
  const unsorted = emails.filter(e => !e.category).length;
  $("empty").hidden = emails.length > 0;
  $("clear").hidden = !emails.length;
  $("export").hidden = !emails.some(e => e.category);
  $("sort").disabled = sorting || !unsorted;
  $("sort").textContent = sorting ? "Sorting" : unsorted && unsorted < emails.length ? `Sort ${unsorted} more` : unsorted || !emails.length ? "Sort these emails" : "All sorted";
  for (const id of ["openFile", "openPaste", "clear"]) $(id).disabled = sorting;
}

function select(email, open = false) {
  selected = email;
  document.querySelectorAll(".item").forEach(b => b.setAttribute("aria-current", +b.dataset.id === email?.id));
  renderLetter();
  if (open) {
    document.body.classList.add("reading");
    $("letter").scrollTop = 0;
    if (innerWidth <= 800) $("letter").focus();
  }
}

// ---------- Letter ----------
function postmark(category) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const add = (tag, attributes, text) => {
    const node = document.createElementNS(ns, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    if (text) node.textContent = text;
    svg.append(node);
  };
  svg.setAttribute("viewBox", "0 0 210 110");
  svg.setAttribute("class", "stamp");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Sorted as ${category}`);
  const line = { fill: "none", stroke: "currentColor", "stroke-width": 2.5 };
  add("circle", { cx: 152, cy: 55, r: 50, ...line });
  add("circle", { cx: 152, cy: 55, r: 44, ...line, "stroke-width": 1.2 });
  for (const y of [31, 47, 63, 79]) add("path", { d: `M2 ${y}q12-9 24 0t24 0 24 0 24 0`, ...line });
  add("text", { x: 152, y: 61, "text-anchor": "middle" }, category);
  return svg;
}

function renderLetter(fresh = false) {
  const email = selected, host = $("letter");
  if (!email) { host.replaceChildren(); return; }
  const back = el("button", { className: "text back", textContent: "Back to the list", onclick: closeLetter });
  const head = el("div", { className: `letter-head ${email.category || ""}` });
  if (email.category) {
    const stamp = postmark(email.category);
    if (fresh) stamp.classList.add("fresh");
    head.append(stamp);
  }
  head.append(el("h2", { textContent: email.subject || "(no subject)" }), el("p", { className: "from", textContent: email.sender ? `From ${email.sender}` : "Sender not given" }));
  const parts = [back, head];
  if (email.category) {
    const move = el("div", { className: "move" }, "Wrong tray?");
    for (const category of CATEGORIES.filter(c => c !== email.category)) {
      move.append(el("button", { className: "text", textContent: `Move to ${category}`, onclick: () => {
        email.category = category;
        email.reason = "You moved this email here.";
        renderList(new Set([email.id]));
        renderLetter(true);
        report();
      } }));
    }
    parts.push(el("div", { className: "verdict" }, el("p", { textContent: email.summary }), el("p", { textContent: email.reason }), move));
  } else if (email.error) {
    parts.push(el("div", { className: "verdict" }, el("p", { textContent: email.error }), el("p", { textContent: "Choose Sort to try it again." })));
  }
  parts.push(el("div", { className: "message", textContent: email.body || "(empty message)" }));
  if (email.category && email.category !== "Spam") parts.push(replyBox(email));
  host.replaceChildren(...parts);
}

// Find a promise outside [placeholders], so the visitor notices it before sending.
const promise = text => text.replace(/\[[^\]]*\]/g, "").match(/\b(I will|I[’']ll|I can|I have|I[’']ve|we will|we[’']ll|we can|we have|we[’']ve)\b/i)?.[0];
const advice = text => {
  const found = promise(text);
  return found ? `This draft says “${found}”. Make sure that is true before you send it.` : "Check names, dates and [placeholders] before you send it.";
};

function replyBox(email) {
  const area = el("textarea", { value: email.reply || "", placeholder: "This email does not seem to need an answer. Write one here, or choose Write a reply.", oninput: () => { email.reply = area.value; say(advice(area.value)); } });
  const note = el("p", { className: "note", textContent: advice(email.reply || "") });
  note.setAttribute("role", "status");
  const buttons = [];
  const say = (text, bad = false) => { note.textContent = text; note.classList.toggle("bad", bad); };
  const change = (label, instruction) => buttons.push(el("button", { type: "button", textContent: label, onclick: async () => {
    buttons.forEach(b => { b.disabled = true; });
    area.readOnly = true;
    say("Rewriting the reply");
    try {
      const { reply } = await (await postJson("api/reply", { email: slim(email), draft: area.value.slice(0, 8000), instruction })).json();
      email.reply = area.value = reply;
      say(`Rewritten. ${advice(reply)}`);
    } catch (error) { say(error.message, true); }
    buttons.forEach(b => { b.disabled = false; });
    area.readOnly = false;
  } }));
  buttons.push(el("button", { type: "button", className: "solid", textContent: "Copy reply", onclick: async () => {
    if (!area.value.trim()) return say("There is no reply to copy yet.", true);
    try { await navigator.clipboard.writeText(area.value); say("Copied."); }
    catch { area.select(); say("Press Ctrl+C to copy the selected text."); }
  } }));
  if (!email.reply) change("Write a reply", "Write a short, polite reply to this email.");
  change("Shorter", "Make it shorter: at most two sentences.");
  change("Warmer", "Make it friendlier and warmer, without adding facts.");
  change("Say no politely", "Politely decline what the email asks for, without inventing a reason.");
  return el("div", { className: "reply" }, el("label", {}, el("h3", { textContent: "Draft reply" }), area), el("div", { className: "row" }, ...buttons), note);
}

function closeLetter() {
  document.body.classList.remove("reading");
  document.querySelector(`.item[data-id="${selected?.id}"]`)?.focus();
}

// ---------- Sorting ----------
const slim = ({ sender, subject, body }) => ({ sender: sender.slice(0, 1000), subject: subject.slice(0, 2000), body: body.slice(0, 20000) });
const count = category => emails.filter(e => e.category === category).length;
function report() {
  const urgent = count("Urgent"), failed = emails.filter(e => e.error).length;
  const text = urgent ? `${urgent} ${urgent === 1 ? "email needs" : "emails need"} you today` : "Nothing urgent";
  setStatus(failed ? `${text}. ${failed} could not be sorted.` : `${text}.`, failed > 0);
}

async function sort() {
  const batch = emails.filter(e => !e.category);
  if (sorting || !batch.length) return;
  sorting = true;
  batch.forEach(e => { e.sorting = true; e.error = null; });
  renderList();
  renderLetter();
  let done = 0, opened = false;
  const progress = () => setStatus(`Sorted ${done} of ${batch.length}. This can take a minute.`);
  progress();
  try {
    const response = await postJson("api/triage", { emails: batch.map(slim) });
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = "", finished = false;
    for (;;) {
      const { value, done: ended } = await reader.read();
      if (ended) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      const arrived = new Set();
      for (const line of lines.filter(Boolean)) {
        const { step, message, index, ...result } = JSON.parse(line);
        if (step === "error") throw new Error(message);
        if (step === "done") finished = true;
        if (step) continue;
        Object.assign(batch[index], result, { sorting: false });
        arrived.add(batch[index].id);
        done++;
      }
      if (!arrived.size) continue;
      renderList(arrived);
      progress();
      const urgent = emails.find(e => arrived.has(e.id) && e.category === "Urgent");
      if (urgent && !opened && !document.body.classList.contains("reading")) { opened = true; selected = urgent; renderList(arrived); renderLetter(true); }
      else if (arrived.has(selected?.id)) renderLetter(true);
    }
    if (!finished) throw new Error("The connection closed before sorting finished. Sort again to continue.");
    sorting = false;
    report();
  } catch (error) {
    setStatus(error.message, true);
  }
  sorting = false;
  batch.forEach(e => { e.sorting = false; });
  renderList();
}

// ---------- Adding emails ----------
function add(list, replace = false) {
  if (replace) emails = [];
  const room = MAX_EMAILS - emails.length;
  const added = list.slice(0, room).map(({ sender = "", subject = "", body = "" }) => ({ id: nextId++, sender, subject, body }));
  emails.push(...added);
  if (added.length) selected = added[0];
  renderList();
  renderLetter();
  return added.length;
}
let isSample = false;
async function loadSample() {
  try {
    const raw = await (await api("sample_inbox.csv")).blob();
    const { emails: list } = await (await api("api/import?name=sample.csv", { method: "POST", body: raw })).json();
    if (emails.length) return; // the visitor added their own email while this loaded
    add(list, true);
    isSample = true;
    setStatus(`A sample inbox with ${list.length} emails. Sort it, or add your own.`);
  } catch (error) { setStatus(error.message, true); renderList(); }
}
async function addFiles(files) {
  if (sorting || !files.length) return;
  setStatus("Reading your files");
  const found = [], problems = [];
  let total = 0;
  for (const file of files) {
    try {
      const data = await (await api(`api/import?name=${/\.eml$/i.test(file.name) ? "mail.eml" : /\.csv$/i.test(file.name) ? "mail.csv" : "other"}`, { method: "POST", body: file })).json();
      found.push(...data.emails);
      total += data.found;
    } catch (error) { problems.push(`${file.name}: ${error.message}`); }
  }
  if (found.length) {
    const added = add(found, isSample);
    isSample = false;
    if (added < total) problems.push(`Only ${added} of ${total} emails were added, because the limit is ${MAX_EMAILS}.`);
    else setStatus(`Added ${added} ${added === 1 ? "email" : "emails"}.`);
  }
  if (problems.length) setStatus(problems.join(" "), true);
}

// ---------- Download ----------
function download() {
  // A leading quote stops spreadsheet apps from running a cell that starts like a formula.
  const cell = value => `"${String(value || "").replace(/^(?=[=+\-@\t])/, "'").replaceAll('"', '""')}"`;
  const fields = ["category", "sender", "subject", "summary", "reason", "reply", "body"];
  const rows = [...emails].sort((a, b) => CATEGORIES.indexOf(a.category) - CATEGORIES.indexOf(b.category));
  const csv = [fields.join(","), ...rows.map(e => fields.map(f => cell(e[f])).join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿", csv], { type: "text/csv" }));
  el("a", { href: url, download: "sorted-inbox.csv" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

$("sort").onclick = sort;
$("export").onclick = download;
$("sample").onclick = loadSample;
$("clear").onclick = () => { emails = []; selected = null; isSample = false; renderList(); renderLetter(); setStatus(""); };
$("openFile").onclick = () => $("file").click();
$("file").onchange = e => { addFiles([...e.target.files]); e.target.value = ""; };
$("openPaste").onclick = () => $("paste").showModal();
$("pasteCancel").onclick = () => $("paste").close();
$("pasteForm").onsubmit = e => {
  if (!$("pasteBody").value.trim()) { e.preventDefault(); return; }
  if (!isSample && emails.length >= MAX_EMAILS) { setStatus(`The limit is ${MAX_EMAILS} emails. Clear the list first.`, true); return; }
  add([{ sender: $("pasteSender").value.trim(), subject: $("pasteSubject").value.trim(), body: $("pasteBody").value.trim() }], isSample);
  isSample = false;
  e.target.reset();
  sort();
};
["dragover", "dragleave", "drop"].forEach(type => addEventListener(type, e => {
  e.preventDefault();
  $("room").classList.toggle("dropping", type === "dragover");
  if (type === "drop") addFiles([...e.dataTransfer.files]);
}));
addEventListener("keydown", e => { if (e.key === "Escape" && document.body.classList.contains("reading") && !$("paste").open) closeLetter(); });

loadSample();
