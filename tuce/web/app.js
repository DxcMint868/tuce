import {el, icon, link, proof, request} from "./evidence.js";
import {names, pageRef, place, switchLanguage, t, translate} from "./language.js";

const $ = selector => document.querySelector(selector);
const api = "/api/investigations";
const form = $("form"), drawer = $("#drawer"), target = $("#result");
const units = {"sản phẩm":"units", "đôi":"pairs", "lít":"litres", "tấn":"tonnes", "chiếc":"items"};
const date = (value,short=false) => new Date(value).toLocaleDateString(t("en-GB","zh-CN","zh-HK"),
  {day:"numeric",month:"short",year:short ? undefined : "numeric",timeZone:"UTC"});
const number = value => value.toLocaleString("en-US");
let cases = [], active, version = 0, timer, currentJob;
const selected = new Map();
const activeViews = new Map();
const verdictIcons = {"Increase":"up", "Decrease":"down", "Unchanged":"flat", "Needs review":"review"};

function error(message = "") {
  const box = $('[role="alert"]');
  box.textContent = message;
  box.hidden = !message;
}

function listCases() {
  const nav = $("nav");
  const filter = $("#filter").value.trim().toLowerCase();
  nav.replaceChildren();
  for (const job of cases) {
    const display = names(job);
    if (![job.company, job.product, job.zh?.product, job.zh?.hant?.product, ...(job.zh?.keywords || [])].join(" ").toLowerCase().includes(filter)) continue;
    const item = el("button");
    if (job.id === active) item.setAttribute("aria-current", "page");
    const head = el("span", null, "between");
    const stamp = el("small", job.retrieved ? date(job.retrieved,true) : t("Running","调查中"));
    if (job.retrieved) stamp.title = date(job.retrieved);
    head.append(el("strong",display.company),stamp);
    const sub = el("span",null,"between");
    sub.append(el("span",display.product));
    if (job.verdict) {
      const verdict = el("small",translate(job.verdict),job.verdict === "Needs review" ? "review" : "");
      verdict.prepend(icon(verdictIcons[job.verdict] || "file"));
      sub.append(verdict);
    }
    item.append(head, sub);
    item.onclick = () => navigate(job.id);
    nav.append(item);
  }
  if (!nav.children.length) nav.append(el("p", filter ? t("No investigations match this search.","未找到匹配的调查记录。") : t("No saved investigations yet.","暂无调查记录。")));
}

function filing(doc, index, count) {
  const a = doc.analysis, b = {...doc.brief,...t({},doc.zh,doc.hant)};
  const article = el("article");
  const sheet = el("div", null, "sheet");
  const viewer = el("div", null, "viewer");
  const source = el("div", null, "source");
  if (count > 1) source.append(el("strong",t(`Filing ${index+1} of ${count}`,`文件 ${index+1}/${count}`)));
  source.append(el("span",b.origin || doc.origin),link(t("Open filing","查看原文件"),doc.url));
  if (doc.notice) source.append(link(t("Publisher notice","查看公告"),doc.notice));
  sheet.append(source);
  if (b.resolution && !a.resolution) {
    sheet.append(el("small",t(`Saved verdict: ${a.verdict}. Rechecked against the saved filing.`,`原结论：${translate(a.verdict)}。已根据保存的文件重新核对。`,`原結論：${translate(a.verdict)}。已根據儲存的文件重新核對。`), "review"));
  }
  const title = el("h2", b.title);
  title.prepend(icon(b.resolution ? "file" : verdictIcons[a.verdict] || "file"));
  if (b.percent) title.append(el("span", b.percent));
  sheet.append(title, el("p",b.summary));
  if (b.resolution) {
    const note = el("details");
    const quote = el("blockquote",b.resolution.quote);
    quote.lang = "vi";
    note.append(el("summary",`${t("Scope note","范围说明")} · ${pageRef(b.resolution.page)}`),quote,
      link(t("Open cited page","打开引用页"),b.resolution.url));
    sheet.append(note);
  }
  const rows = el("div", null, "rows");
  const annual = r => t(`${units[r.basis]}/year`,`${translate(r.basis)}/年`);
  const unit = new Set(a.records.map(annual));
  const comparable = a.delta != null && unit.size === 1 && a.records.length === 2;
  const maximum = comparable ? Math.max(...a.records.map(r => r.annual)) : 0;
  if (a.records.length) {
    const caption = el("div",null,"between");
    caption.append(el("h3",t("Annual capacity","年产能")), el("small",unit.size === 1 ? [...unit][0] : t("By unit","按单位列示")));
    sheet.append(caption,rows);
  }
  const tabs = el("div",null,"views");
  const content = el("div");
  const figures = doc.figures || [];
  const labels = [t("Evidence","证据","證據"), ...figures.map(f => f.kind === "map"
    ? t("Site map","厂区地图","廠區地圖") : t("Production flow","生产流程","生產流程"))];
  if (figures.length) {
    labels.forEach((label,i) => {
      const tab = el("button",label);
      tab.onclick = () => display(i);
      tabs.append(tab);
    });
    viewer.append(tabs);
  }
  viewer.append(content);
  function display(view) {
    activeViews.set(index,view);
    Array.from(tabs.children).forEach((button,i) => button.setAttribute("aria-pressed",String(i === view)));
    const i = selected.get(index);
    if (view) {
      const f = figures[view-1];
      const record = {...f,quote:f.caption,url:`${doc.url}#page=${f.page}`};
      content.replaceChildren(proof(doc,record,`${api}/${active}/figures/${index}/${view-1}`,labels[view]));
    } else if (a.records.length) {
      content.replaceChildren(proof(doc, a.records[i], `${api}/${active}/evidence/${index}/${i}`));
    } else {
      content.replaceChildren(el("h3",t("Pages examined","已查阅页面")));
      for (const page of Object.keys(doc.pages)) content.append(link(`PDF ${pageRef(page)}`,`${doc.url}#page=${page}`));
    }
  }
  function select(i, reveal) {
    selected.set(index,i);
    Array.from(rows.children).forEach((button,j) => button.setAttribute("aria-pressed", String(i === j)));
    display(reveal ? 0 : activeViews.get(index) || 0);
    if (reveal && matchMedia("(max-width: 959px)").matches) viewer.scrollIntoView({block:"start"});
  }
  for (const [i,r] of a.records.entries()) {
    const button = el("button",null,"record");
    const row = el("span",null,"numbers");
    const amount = number(r.annual) + (unit.size > 1 ? ` ${annual(r)}` : "");
    row.append(el("span",translate(r.stage)), el("span",pageRef(r.page)), el("strong",amount));
    button.append(row);
    if (maximum) {
      const bar = el("progress");
      bar.setAttribute("aria-hidden","true");
      bar.max = maximum;
      bar.value = r.annual;
      button.append(bar);
    }
    button.append(el("small",b.labels?.[i] || r.label));
    button.onclick = () => select(i, true);
    rows.append(button);
  }
  select(selected.get(index) ?? b.focus ?? 0, false);
  const ask = el("div",null,"ask");
  const followup = el("h3",t("What to verify next","下一步核查事项"));
  followup.prepend(icon("note"));
  ask.append(followup, el("p",b.ask));
  if (!b.resolution) ask.append(el("p",t("Capacity figures do not establish actual output.","产能数据不能证明实际产量。")));
  sheet.append(ask);
  const details = el("details",null,"document");
  const pages = Object.keys(doc.pages).join(", ");
  details.append(el("summary",t("Filing details","文件详情")),el("p",doc.title),
    el("p",t(`Pages examined: ${pages}. ${a.records.length} citations matched, ${a.rejected} excluded.`,
      `已查阅第 ${pages} 页。核实 ${a.records.length} 处引文，排除 ${a.rejected} 处。`,
      `已查閱第 ${pages} 頁。核實 ${a.records.length} 處引文，排除 ${a.rejected} 處。`)),
    el("small",`SHA-256: ${doc.digest}`));
  article.append(sheet,viewer,details);
  return article;
}

function actions(job) {
  const buttons = el("div",null,"actions");
  const copy = el("button", null,"primary");
  const note = t(job.note,job.note_zh,job.note_hant);
  const label = el("span",t("Copy findings","复制调查结果"));
  copy.setAttribute("aria-label",label.textContent);
  copy.append(icon("copy"),label);
  let reset;
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(note);
      copy.replaceChildren(icon("check"),t("Copied","已复制"));
      clearTimeout(reset);
      reset = setTimeout(() => copy.replaceChildren(icon("copy"),label),1800);
    } catch {
      $("#note").value = note;
      $("#manual").showModal();
      $("#note").select();
    }
  };
  const print = el("button",null);
  print.append(icon("print"),el("span",t("Print report","打印报告")));
  print.setAttribute("aria-label",t("Print report","打印报告"));
  print.onclick = () => window.print();
  buttons.append(print,copy);
  return buttons;
}

function show(job) {
  currentJob = job;
  const head = el("div",null,"casehead");
  const subject = el("div");
  const meta = el("div",null,"meta");
  const facts = [["product",names(job).product],["pin",place()]];
  if (job.retrieved) facts.push(["date",`${t("Investigated","调查日期：")} ${date(job.retrieved)} UTC`]);
  for (const [type,value] of facts) {
    const field = el("span",value);
    field.prepend(icon(type));
    meta.append(field);
  }
  subject.append(el("h1",names(job).company),meta);
  head.append(subject,$("#campus").content.cloneNode(true));
  target.replaceChildren(head);
  if (job.state === "done") {
    $("#tools").replaceChildren(actions(job));
    job.documents.forEach((doc,i) => target.append(filing(doc,i,job.documents.length)));
    target.append(el("pre",t(job.note,job.note_zh,job.note_hant),"print"));
  } else if (job.state === "running") {
    target.append(el("div",null,"running"));
  } else {
    error(t(job.error,job.error_zh,job.error_hant));
    const edit = el("button",t("Edit search","修改查询"));
    edit.onclick = () => navigate("new",job);
    target.append(edit);
  }
  const log = el("details",null,"activity");
  log.open = job.state !== "done";
  log.append(el("summary",job.state === "running" ? t("Live investigation","调查进度") :
    t(`Investigation log · ${job.events.length} steps`,`调查日志 · ${job.events.length} 步`,`調查紀錄 · ${job.events.length} 步`)));
  const list = el("ol");
  t(job.events,job.events_zh,job.events_hant).forEach(event => list.append(el("li",event)));
  log.append(list);
  target.append(log);
}

function navigate(id, fields = {}, push = true) {
  if (drawer.open) drawer.close();
  clearTimeout(timer);
  const current = ++version;
  active = id;
  currentJob = null;
  selected.clear();
  activeViews.clear();
  if (push && location.hash !== `#${id}`) history.pushState({id},"",`#${id}`);
  error();
  listCases();
  $("#top").scrollTo(0,0);
  $("#tools").replaceChildren();
  $("#start").hidden = id !== "new";
  $("#new").hidden = id === "new";
  target.replaceChildren();
  if (id === "new") {
    for (const input of form.querySelectorAll("input")) {
      input.value = fields[input.name] || "";
      input.removeAttribute("aria-invalid");
      input.nextElementSibling.textContent = "";
    }
    $("#company").focus();
    return;
  }
  target.append(el("div",null,"skeleton"));
  let count = -1;
  async function update() {
    try {
      const job = await request(`${api}/${id}`);
      if (current !== version) return;
      if (job.state !== "running" || count !== job.events.length) show(job);
      count = job.events.length;
      if (job.state === "running") timer = setTimeout(update,1200);
      else if (cases.find(c => c.id === id)?.state === "running") {
        cases = await request(api);
        listCases();
      }
    } catch(e) {
      if (current !== version) return;
      const retry = el("button", t("Retry","重试"));
      retry.onclick = () => navigate(id);
      target.replaceChildren(retry);
      error(e instanceof TypeError ? t("Could not reach the workspace. Reconnect and try again.","无法连接工作台，请恢复连接后重试。") : e.message);
    }
  }
  update();
}

$("#language").onchange = event => {
  const scroll = $("#top").scrollTop;
  const open = Array.from(target.querySelectorAll("details"), d => d.open);
  switchLanguage(event.target.value);
  listCases();
  if (currentJob) {
    show(currentJob);
    target.querySelectorAll("details").forEach((d,i) => d.open = open[i]);
    $("#top").scrollTop = scroll;
  }
  for (const input of form.querySelectorAll('[aria-invalid="true"]')) fieldError(input,input.dataset.code);
};
$("#menu").onclick = () => {
  drawer.append($("#cases"));
  drawer.showModal();
  $("#menu").setAttribute("aria-expanded","true");
  $("#filter").focus();
};
$("#close").onclick = () => drawer.close();
drawer.onclose = () => {
  $(".workspace").prepend($("#cases"));
  $("#menu").setAttribute("aria-expanded","false");
};
matchMedia("(min-width: 1160px)").onchange = () => drawer.close();
$("#manual button").onclick = () => $("#manual").close();
$("#new").onclick = () => navigate("new");
$("#filter").oninput = listCases;
$(".skip-link").onclick = event => {
  event.preventDefault();
  $("#top").focus();
};
function fieldError(input,code) {
  const company = input.name === "company";
  input.setAttribute("aria-invalid","true");
  input.dataset.code = code;
  input.nextElementSibling.textContent = code === "unsupported_term"
    ? company ? t("Unknown company alias. Use the operator’s English or Vietnamese name.","暂不支持此中文企业名称，请输入企业的英文或越南语名称。")
              : t("Unknown product alias. Use the Vietnamese product name.","暂不支持此中文产品名称，请输入越南语产品名称。")
    : t(`Enter a ${input.name} with at least two characters, including a letter or number.`,
        `请输入${company ? "企业" : "产品"}名称，至少两个字符，且包含文字或数字。`,
        `請輸入${company ? "企業" : "產品"}名稱，至少兩個字元，並包含文字或數字。`);
}
form.onsubmit = async event => {
  event.preventDefault();
  error();
  const fields = {};
  for (const input of form.querySelectorAll("input")) {
    const value = fields[input.name] = input.value.trim();
    input.removeAttribute("aria-invalid");
    input.nextElementSibling.textContent = "";
    if ((value.length < 2 && !(input.name==="product" && value==="水")) || !/[\p{Letter}\p{Number}]/u.test(value)) fieldError(input,"invalid");
  }
  const first = form.querySelector('[aria-invalid="true"]');
  if (first) return first.focus();
  const current = version;
  const submit = $("form button");
  submit.disabled = true;
  try {
    const job = await request(api, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(fields)});
    const {id} = job;
    cases.unshift({...job,state:"running"});
    $("#filter").value = "";
    if (version === current) navigate(id);
    else listCases();
  } catch(e) {
    if (version !== current) return;
    if (e.code === "unsupported_term") {
      fieldError(form.elements[e.field],e.code);
      form.elements[e.field].focus();
    } else error(e instanceof TypeError ? t("Could not reach the workspace. Try again.","无法连接工作台，请重试。") : e.message);
  } finally { submit.disabled = false; }
};
function route() {
  const id = location.hash.slice(1);
  navigate(/^(new|[a-f0-9]{32})$/.test(id) ? id : cases[0]?.id || "new", {}, false);
}
window.onpopstate = route;
request(api).then(data => {
  cases = data;
  if (!version) route();
  else listCases();
}).catch(() => {
  if (!version) navigate("new",{},false);
  error(t("Could not open saved investigations. Reload the workspace.","无法打开调查记录，请重新加载工作台。"));
});
