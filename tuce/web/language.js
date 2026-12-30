function preferredLanguage() {
  try {
    const saved = localStorage.getItem("tuce.language");
    if (["zh-Hant","zh-CN","en"].includes(saved)) return saved;
  } catch {}
  for (const tag of navigator.languages?.length ? navigator.languages : [navigator.language]) {
    try {
      const locale = new Intl.Locale(tag);
      if (locale.language === "en") return "en";
      if (locale.language === "zh") return locale.maximize().script === "Hant" ? "zh-Hant" : "zh-CN";
    } catch {}
  }
  return "en";
}
let language = preferredLanguage();
export const t = (en, zh, hant) => language === "en" ? en : language === "zh-CN" ? zh : hant ?? traditional[zh] ?? zh;
export const pageRef = n => t(`p. ${n}`,`第${n}页`,`第${n}頁`);
export const place = () => t("Nghệ An, Vietnam","越南义安省","越南義安省");
export const names = job => t(job, job.zh, job.zh?.hant) || job;

// Interface strings only. Variables and publisher text are never transliterated.
const traditional = {
  "Tuce · 越南工厂产能调查":"Tuce · 越南工廠產能調查",
  "跳至正文":"跳至正文","打开调查列表":"開啟調查列表","关闭调查列表":"關閉調查列表",
  "产业情报":"產業情報","新建调查":"新增調查","调查记录":"調查紀錄",
  "搜索企业或产品":"搜尋企業或產品","环境许可档案":"環境許可檔案","越南义安省":"越南義安省",
  "义安省工厂产能调查":"義安省工廠產能調查",
  "查阅越南环境许可文件，对比企业原获批的年产能与本次申请的年产能。":"查閱越南環境許可文件，比較企業原獲批的年產能與本次申請的年產能。",
  "企业名称":"企業名稱","产品名称":"產品名稱","歌尔或 Goertek":"歌爾或 Goertek","麦克风":"麥克風",
  "支持部分中文名称。若未找到文件，请尝试企业英文简称和越南语产品名称。":"支援部分中文名稱。如找不到文件，請嘗試使用企業英文簡稱和越南語產品名稱。",
  "开始调查":"開始調查","每次调查最多调用模型 4 次（含补充查询），可能产生费用。":"每次調查最多使用模型 4 次（包括補充查詢），可能產生費用。",
  "复制调查结果":"複製調查結果","选中并复制调查结果":"選取並複製調查結果","关闭调查结果":"關閉調查結果",
  "调查中":"調查中","未找到匹配的调查记录。":"找不到相符的調查紀錄。","暂无调查记录。":"暫無調查紀錄。",
  "查看原文件":"查看原文件","范围说明":"範圍說明","打开引用页":"開啟引用頁","年产能":"年產能",
  "按单位列示":"按單位列示","已查阅页面":"已查閱頁面","下一步核查事项":"下一步核查事項",
  "产能数据不能证明实际产量。":"產能數據不能證明實際產量。","文件详情":"文件詳情","已复制":"已複製",
  "打印报告":"列印報告","调查日期：":"調查日期：","修改查询":"修改查詢","调查进度":"調查進度","重试":"重試",
  "无法连接工作台，请恢复连接后重试。":"無法連接工作台，請恢復連線後重試。",
  "无法连接工作台，请重试。":"無法連接工作台，請重試。",
  "暂不支持此中文企业名称，请输入企业的英文或越南语名称。":"暫不支援此中文企業名稱，請輸入企業的英文或越南語名稱。",
  "暂不支持此中文产品名称，请输入越南语产品名称。":"暫不支援此中文產品名稱，請輸入越南語產品名稱。",
  "无法打开调查记录，请重新加载工作台。":"無法開啟調查紀錄，請重新載入工作台。",
  "无法打开此调查，请选择其他记录。":"無法開啟此調查，請選擇其他紀錄。",
  "查看上下文":"查看上下文","正在打开 PDF 页面":"正在開啟 PDF 頁面","滚动查看 PDF 页面":"捲動查看 PDF 頁面",
  "查看整页":"查看整頁","还原":"還原","匹配 1 处":"找到 1 處","无法精确定位，请核对原页。":"無法精確定位，請核對原頁。",
  "无法打开缓存页面，请打开原始 PDF 核对数据。":"無法開啟快取頁面，請開啟原始 PDF 核對數據。",
  "原文依据":"原文依據","已获批":"已獲批","本次申请":"本次申請","规划":"規劃","已安装":"已安裝",
  "阶段不明":"階段不明","减少":"減少","不变":"不變","待复核":"待覆核","扩建未实施":"擴建未落實","双":"雙","吨":"噸","个":"個"
};

const labels = {
  approved:"已获批", requested:"本次申请", planned:"规划", installed:"已安装", unknown:"阶段不明",
  "Increase":"增加", "Decrease":"减少", "Unchanged":"不变", "Needs review":"待复核",
  "Expansion not implemented":"扩建未实施",
  "sản phẩm":"件", "đôi":"双", "lít":"升", "tấn":"吨", "chiếc":"个"
};
export function translate(value) {
  return t(value,labels[value] || value.replace(/^(\d+) filings$/, "$1 份文件"));
}

// Capture only authored interface text. Never substitute inside filing content.
const strings = [];
for (const [key,attr] of [["en",null],["en-label","aria-label"],["en-placeholder","placeholder"]]) {
  for (const node of document.querySelectorAll(`[data-${key}]`)) {
    const en = node.getAttribute(`data-${key}`);
    const zh = attr ? node.getAttribute(attr) : node.textContent;
    strings.push(() => {
      if (attr) node.setAttribute(attr,t(en,zh));
      else node.textContent = t(en,zh);
    });
  }
}
function apply() {
  document.documentElement.lang = language;
  const picker = document.querySelector("#language");
  picker.value = language;
  picker.setAttribute("aria-label", t("Language","语言","語言"));
  strings.forEach(update => update());
}
export function switchLanguage(value) {
  language = value;
  apply();
  try { localStorage.setItem("tuce.language",document.documentElement.lang); } catch {}
}
apply();
