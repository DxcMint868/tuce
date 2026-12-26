"use strict";
const $ = selector => document.querySelector(selector);
const api = "/api/investigations";
let cases = [], active, timer, version = 0;
const fmt = new Intl.NumberFormat("en-US");
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text != null) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function link(label, url) {
  const a = node("a", label + " ↗");
  if (url && new URL(url).protocol === "https:") a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
function error(message) {
  const box = $('[role="alert"]');
  box.textContent = message;
  box.hidden = !message;
}
async function request(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Cannot open this investigation.");
  return data;
}
function historyList() {
  const nav = $("nav");
  nav.replaceChildren();
  const filter = $("#filter").value.trim().toLowerCase();
  for (const job of cases) {
    if (!`${job.company} ${job.product}`.toLowerCase().includes(filter)) continue;
    const button = node("button", job.company);
    button.setAttribute("aria-current", String(active === job.id));
    const date = job.retrieved ? new Date(job.retrieved).toLocaleDateString("en-GB", {day:"numeric",month:"short"}) : "Running";
    button.append(node("small", `${job.product} · ${date}`));
    button.onclick = () => openCase(job.id);
    nav.append(button);
  }
  if (!nav.children.length) nav.append(node("p", filter ? "No matching investigations." : "No investigations yet."));
}
function proof(doc, record) {
  const panel = node("section", null, "proof");
  const header = node("div", null, "toolbar");
  header.append(node("h3", "Source evidence"), link(`PDF p. ${record.page}`, record.url));
  const quote = node("blockquote", record.quote.replace(/\s+/g, " "));
  quote.lang = "vi";
  const details = node("details");
  const page = node("pre");
  page.lang = "vi";
  const text = doc.pages[record.page].normalize().replace(/\s+/g, " ");
  const pos = text.indexOf(quote.textContent.normalize());
  if (pos < 0) page.textContent = text;
  else page.append(text.slice(0,pos), node("mark", quote.textContent), text.slice(pos+quote.textContent.length));
  details.append(node("summary","Read surrounding text"), page);
  details.ontoggle = () => {
    const mark = page.querySelector("mark");
    if (details.open && mark) page.scrollTop = mark.offsetTop - page.offsetTop - 75;
  };
  panel.append(header, quote, node("small", `${record.value} ${record.unit} · ${record.label}`), details);
  return panel;
}
function filing(doc, index) {
  const result = doc.analysis;
  const section = node("article");
  const bar = node("div",null,"toolbar");
  bar.append(node("h2",`Filing ${index + 1} · Annual capacity`),
    node("span",result.verdict, result.delta == null ? "tag review" : "tag"));
  const grid = node("div",null,"grid"), values = node("div");
  const panel = node("div");
  grid.append(values,panel);
  const units = {"sản phẩm":"units", "đôi":"pairs", "lít":"litres", "tấn":"tonnes", "chiếc":"items"};
  for (const r of result.records) {
    const button = node("button",null,"row");
    const label = node("span",r.stage);
    label.append(node("small",r.label));
    const amount = node("b",fmt.format(r.annual));
    amount.append(node("small",`${units[r.basis] || r.basis}/year · p. ${r.page}`));
    button.append(label,amount);
    button.onclick = () => {
      for (const b of values.children) b.setAttribute("aria-pressed", String(b === button));
      panel.replaceChildren(proof(doc, r));
    };
    values.append(button);
  }
  values.firstElementChild?.click();
  const refs = node("div",null,"toolbar");
  refs.append(node("small",doc.origin),link("Open filing",doc.url));
  if (doc.notice) refs.append(link("Publisher notice",doc.notice));
  const note = node("div",null,"note");
  note.append(node("h3","What to ask next"),node("p",result.followup));
  const info = node("details");
  info.append(node("summary","Document details"),node("p",`PDF pages examined: ${Object.keys(doc.pages).join(", ")}`),
    node("p",`${result.records.length} source matches · ${result.rejected} excluded`),
    node("p",`SHA-256: ${doc.digest}`));
  section.append(bar, node("p",result.finding,"finding"), grid, refs, note, info);
  return section;
}
function show(job) {
  const target = $("#result");
  const title = node("div", null, "toolbar");
  title.append(node("h1", job.company));
  target.replaceChildren(title, node("p",`${job.product} · Nghệ An, Vietnam`,"meta"));
  if (job.state === "done") {
    const print = node("button","Print report");
    print.onclick = () => window.print();
    title.append(print);
    target.append(node("small",`Investigated ${new Date(job.retrieved).toLocaleString()}`));
    job.documents.forEach((doc,i) => target.append(filing(doc,i)));
  } else if (job.state === "running") {
    target.append(node("div", null, "running"));
  } else {
    error(job.error);
    const edit = node("button", "Edit search");
    edit.onclick = () => start(job);
    target.append(edit);
  }
  const trace = node("details");
  trace.open = job.state !== "done";
  trace.append(node("summary","Investigation log"));
  for (const message of job.events) trace.append(node("p",message));
  target.append(trace);
}
function start(job = {}) {
  clearTimeout(timer);
  version++;
  active = null;
  error("");
  $("#result").replaceChildren();
  $("#start").hidden = false;
  for (const field of ["company","product"]) $("form").elements[field].value = job[field] || "";
  $("form").elements.company.focus();
  historyList();
}
async function openCase(id) {
  clearTimeout(timer);
  const current = ++version;
  active = id;
  $("#start").hidden = true;
  historyList();
  error("");
  $("#result").replaceChildren(node("div",null,"running"));
  async function update() {
    try {
      const job = await request(`${api}/${id}`);
      if (current !== version) return;
      show(job);
      if (job.state === "running") timer = setTimeout(update, 1200);
      else {
        cases = await request(api);
        historyList();
      }
    } catch(e) { if (current === version) error(e.message); }
  }
  await update();
}
$("#new").onclick = () => start();
$("#filter").oninput = historyList;
$("form").onsubmit = async event => {
  event.preventDefault();
  const submit = $("form button");
  submit.disabled = true;
  error("");
  try {
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    const job = await request(api,{method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(fields)});
    $("#filter").value = "";
    cases.unshift({...fields,id:job.id});
    openCase(job.id);
  } catch(e) { error(e.message); }
  finally { submit.disabled = false; }
};
request(api).then(data => {
  cases = data;
  if (!version && cases.length) openCase(cases[0].id);
  else if (!version) start();
  else historyList();
}).catch(e => { start(); error(e.message); });
