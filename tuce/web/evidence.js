import {pageRef, t} from "./language.js";

export function el(tag, text, cls) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (cls) element.className = cls;
  return element;
}

export function icon(name) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  const use = document.createElementNS(ns, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.setAttribute("aria-hidden", "true");
  svg.append(use);
  return svg;
}

export function link(label, url) {
  const a = el("a", label);
  a.append(icon("open"));
  if (url && new URL(url).protocol === "https:") a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

export async function request(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const message = t(data.error,data.error_zh,data.error_hant) || t("Investigation unavailable. Choose another investigation.","无法打开此调查，请选择其他记录。");
    throw Object.assign(new Error(message),{code:data.code,field:data.field});
  }
  return data;
}

function surroundingText(text, quote) {
  const page = el("pre");
  page.lang = "vi";
  // Preserve the column spacing and mark every occurrence, not just the first.
  const pattern = quote.normalize().split(/\s+/).map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+");
  const source = text.normalize();
  let cursor = 0;
  for (const match of source.matchAll(new RegExp(pattern, "g"))) {
    page.append(source.slice(cursor, match.index), el("mark", match[0]));
    cursor = match.index + match[0].length;
  }
  page.append(source.slice(cursor));
  const details = el("details");
  details.append(el("summary", t("Read surrounding text","查看上下文")), page);
  details.ontoggle = () => {
    const mark = page.querySelector("mark");
    if (!mark || !details.open) return;
    page.scrollTop = mark.offsetTop - 80;
    page.scrollLeft = mark.offsetLeft - 80;
  };
  return details;
}

async function draw(frame, controls, status, url, record) {
  const canvas = el("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", `PDF ${pageRef(record.page)}: ${record.quote}`);
  const loading = el("div", null, "skeleton");
  loading.setAttribute("aria-label", t("Opening PDF page","正在打开 PDF 页面"));
  frame.append(loading);
  try {
    const {png, boxes} = await request(url);
    if (!frame.isConnected) return;
    const bytes = Uint8Array.from(atob(png), c => c.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], {type:"image/png"}));
    const w = image.width, h = image.height;
    const figure = record.rect;
    if (!figure && w > h) canvas.className = "landscape";
    const ctx = canvas.getContext("2d");
    const source = el("canvas");
    source.width = w;
    source.height = h;
    source.getContext("2d").drawImage(image, 0, 0);
    image.close();
    if (!frame.isConnected) return;
    function paint(crop) {
      const [left,top,width,height] = crop || [0,0,1,1];
      canvas.width = Math.round(w*width);
      canvas.height = Math.round(h*height);
      ctx.drawImage(source,-left*w,-top*h);
      ctx.globalCompositeOperation = "multiply";
      for (const [x,y,bw,bh] of boxes) {
        ctx.fillStyle = "#ffe276";
        ctx.fillRect(x*w-5, y*h-4, bw*w+10, bh*h+8);
        ctx.fillStyle = "#b76500";
        ctx.fillRect(x*w-5, (y+bh)*h+3, bw*w+10, 3);
      }
    }
    const view = el("div", null, "paper");
    view.tabIndex = 0;
    view.setAttribute("aria-label", t("Scroll PDF page","滚动查看 PDF 页面"));
    view.append(canvas);
    frame.replaceChildren(view);
    const toggle = el("button");
    const zoom = el("button", "Enlarge");
    const center = () => {
      if (!boxes.length || !view.isConnected) return;
      const [x,y,bw,bh] = boxes[0];
      view.scrollTop = (y+bh/2)*canvas.clientHeight - view.clientHeight/2;
      // Leave room for the product column to the left of landscape table cells.
      const anchor = view.dataset.view === "row" && w > h && x > .55 ? .65 : .5;
      view.scrollLeft = (x+bw/2)*canvas.clientWidth - view.clientWidth*anchor;
    };
    function display(mode) {
      if (!view.dataset.view || (figure && (mode === "page" || view.dataset.view === "page"))) {
        paint(mode === "page" ? null : figure);
      }
      view.dataset.view = mode;
      const focusLabel = figure ? t("Show figure","查看图示","查看圖示") : t("Show evidence","定位引文");
      toggle.replaceChildren(icon("fit"),mode === "page" ? focusLabel : t("Show full page","查看整页"));
      zoom.replaceChildren(icon("zoom"),mode === "large" ? t("Reset zoom","还原") : t("Enlarge","放大"));
      if (mode === "page" || figure) view.scrollTo(0,0);
      else center();
    }
    if (figure) {
      view.classList.add("figure");
      canvas.onpointerdown = event => {
        if (event.pointerType !== "mouse" || event.button !== 0) return;
        canvas.setPointerCapture(event.pointerId);
      };
      canvas.onpointermove = event => {
        if (event.pointerType === "mouse" && canvas.hasPointerCapture(event.pointerId)) {
          view.scrollBy(-event.movementX,-event.movementY);
        }
      };
    }
    toggle.onclick = () => display(view.dataset.view === "page" ? "row" : "page");
    zoom.onclick = () => display(view.dataset.view === "large" ? "row" : "large");
    controls.append(zoom, toggle);
    status.textContent = figure ? t("Source figure","原文图示","原文圖示") : boxes.length === 1 ? t("1 match","匹配 1 处") :
      boxes.length ? t(`${boxes.length} matches. Check the columns.`,`匹配 ${boxes.length} 处，请核对列名。`,`找到 ${boxes.length} 處，請核對欄名。`) :
        t("No exact location. Check the page.","无法精确定位，请核对原页。");
    display(figure || boxes.length ? "row" : "page");
  } catch {
    status.textContent = "";
    frame.replaceChildren(el("p", t("The saved page is unavailable. Open the original PDF to check the figure.","无法打开缓存页面，请打开原始 PDF 核对数据。")));
  }
}

export function proof(doc, record, url, titleText = t("Filing evidence","原文依据")) {
  const panel = el("div", null, "proof");
  const header = el("div", null, "between");
  const title = el("h3",titleText);
  title.prepend(icon("file"));
  header.append(title, link(`PDF ${pageRef(record.page)}`, record.url));
  const quote = el("blockquote", record.quote.trim().replace(/\s+/g, " "));
  quote.lang = "vi";
  const controls = el("div", null, "controls");
  const status = el("small");
  controls.append(status);
  const frame = el("div", null, "frame");
  panel.append(header, quote, controls, frame);
  if (record.rect) panel.classList.add("figure-panel");
  else panel.append(surroundingText(doc.pages[record.page], quote.textContent));
  draw(frame, controls, status, url, record);
  return panel;
}
