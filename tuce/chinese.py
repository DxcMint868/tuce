"""Simplified Chinese presentation of workspace evidence. Never translate a source anchor."""
import re

from .followup import diagnose

UNITS = {"đôi": "双", "sản phẩm": "件", "lít": "升", "tấn": "吨", "chiếc": "个"}
STAGES = {"approved": "已获批", "requested": "本次申请", "planned": "规划",
          "installed": "已安装", "unknown": "阶段不明"}
ORIGINS = {"Indexed filing": "已收录文件", "Live archive": "省政府公开档案"}
PRODUCTS = {"microphones": "麦克风", "headphones": "耳机", "footwear": "鞋类",
            "shoes": "鞋类", "water": "水", "cables": "电缆"}
COMPANIES = {"立讯": "Luxshare", "立讯精密": "Luxshare", "歌尔": "Goertek", "歌尔股份": "Goertek",
             "立訊": "Luxshare", "立訊精密": "Luxshare", "歌爾": "Goertek", "歌爾股份": "Goertek"}
SEARCH_PRODUCTS = {**{zh: key.capitalize() for key, zh in PRODUCTS.items()},
                   "鞋类": "Footwear", "鞋子": "Footwear", "话筒": "Microphones",
                   "耳機": "Headphones", "麥克風": "Microphones", "电线电缆": "Cables",
                   "電線電纜": "Cables", "電纜": "Cables", "鞋類": "Footwear", "話筒": "Microphones"}


def search_terms(company, product):
    return COMPANIES.get(company, company), SEARCH_PRODUCTS.get(product, product)


def display_names(job):
    company, product = job["company"], job["product"]
    names = [name for name, term in COMPANIES.items() if term.casefold() == company.casefold()]
    terms = [name for name, term in SEARCH_PRODUCTS.items() if term.casefold() == product.casefold()]
    traditional = {"立讯": "立訊", "歌尔": "歌爾", "麦克风": "麥克風", "耳机": "耳機", "鞋类": "鞋類", "电缆": "電纜"}
    label = PRODUCTS.get(product.casefold(), product)
    return dict(company=f"{names[0]}（{company}）" if names else company,
                product=label, keywords=names + terms,
                hant=dict(company=f"{traditional.get(names[0], names[0])}（{company}）" if names else company,
                          product=traditional.get(label, label)))


# Older saved extractions have English-only scope labels. Never infer a scope from
# a company, number or page. Leave unknown legacy labels intact.
LEGACY_LABELS = {
    "Earlier approval (April 2025 environmental permit)": "原批复（2025年4月环境许可证）",
    "Current permit request (August 2025 revision; unchanged)": "本次许可申请（2025年8月修订，产能不变）",
    "Existing design capacity under the fourth investment registration revision": "投资登记证第4次变更所列的原设计产能",
    "Expansion capacity in the current permit request under the fifth investment registration revision": "本次许可申请所列的扩建产能（投资登记证第5次变更）",
    "Original EIA approval: Phase 1 factory capacity": "原环评批复：一期工厂产能",
    "Phase 2 EIA-approved increment, not implemented": "二期环评批准的新增产能，未实施",
    "EIA-approved expanded factory capacity, not implemented": "环评批准的扩建后全厂产能，未实施",
    "Investment certificate: Phase 1 capacity": "投资登记证：一期产能",
    "Investment certificate: Phase 2 capacity": "投资登记证：二期产能",
    "Current environmental permit request: factory capacity retained after the expansion was not implemented": "本次环境许可申请：扩建未实施，保留原有产能",
}

GAPS = {
    "conflicting figures": ("数据口径不一致", "文件列出了不同阶段或范围的产能，无法直接计算增减。",
                            "请确认哪份批复涵盖全厂，并索取对应的产品产能明细表。"),
    "missing prior approval": ("缺少原批复", "未找到该产品原获批的年产能。",
                               "请索取同一厂区、同一产品原获批的产能明细表。"),
    "missing revised capacity": ("缺少修订后的产能", "未找到该产品修订后的年产能。",
                                 "请索取修订后的申请文件及年产能明细表。"),
    "incompatible units": ("计量单位不一致", "原批复与修订文件采用了不同的计量单位。",
                           "请索取按相同单位列示年产能的两份明细表。"),
}


def filing_text(doc, info):
    analysis = doc["analysis"]
    rows = analysis["records"]
    delta = analysis["delta"]
    resolution = info["resolution"]
    if resolution:
        title = "扩建未实施"
        summary = "文件说明扩建未实施，不能据此认定实际产量下降。"
        if "approved" in resolution:
            unit = UNITS[resolution["basis"]]
            summary = (f"原批复年产能为 {resolution['approved']:,} {unit}，"
                       f"本次申请为 {resolution['requested']:,} {unit}。" + summary)
        ask = "请索取已签发的许可证及投产记录，核实扩建进度。"
    elif delta is not None:
        stage = STAGES[info["stage"]]
        unit = UNITS[next(r["basis"] for r in rows if r["stage"] == "approved")]
        if delta:
            change = "增加" if delta > 0 else "减少"
            title = f"{stage}产能{change}"
            summary = f"{stage}年产能较原批复{change} {abs(delta):,} {unit}。"
        else:
            title = "年产能不变"
            summary = f"原批复与{stage}的年产能均为 {info['revised']:,} {unit}。"
        ask = ("请索取已签发的许可证、投产日期及月度生产记录。" if delta > 0 else
               "请索取最新获批的产能明细表及各车间的月度生产记录。")
    else:
        title = "待复核"
        if rows:
            _, summary, ask = GAPS[diagnose(analysis)]
        else:
            summary = "未能在所查页面中核实年产能数据。"
            ask = "请索取列明年产能、计量单位和批复日期的产品明细表。"
    labels = [r.get("label_zh") or LEGACY_LABELS.get(r["label"], r["label"]) for r in rows]
    return dict(title=title, summary=summary, ask=ask, labels=labels,
                origin=ORIGINS.get(doc["origin"], doc["origin"]),
                percent="不足 0.1%" if info.get("percent") == "less than 0.1%" else info.get("percent"))


def findings(job, documents, *, traditional=False):
    names = display_names(job)
    if traditional:
        names = names["hant"]

    def text(value):
        return hant(value) if traditional else value

    lines = [f"{names['company']} / {names['product']} · {text('越南义安省')}",
             text("调查时间：") + job["retrieved"], text("产能数据不能证明实际产量。")]
    for i, doc in enumerate(documents, 1):
        zh = doc["hant" if traditional else "zh"]
        lines.extend(["", f"文件 {i} · {zh['origin']} · {zh['title']}", zh["summary"]])
        if zh["percent"]:
            lines.append(text("较原批复变动：") + zh["percent"])
        resolution = doc["brief"]["resolution"]
        if resolution:
            if not doc["analysis"].get("resolution"):
                lines.append(text("原结论：待复核。以上结论基于已保存的文件重新核对。"))
            lines.append(text(f"范围说明（第{resolution['page']}页）：") + f"“{resolution['quote']}”")
        for row, label in zip(doc["analysis"]["records"], zh["labels"]):
            lines.append(text(f"{STAGES[row['stage']]}：{row['annual']:,} {UNITS[row['basis']]}/年"
                              f"（第{row['page']}页）· ") + label)
        lines.extend([zh["ask"], doc["url"]])
    return "\n".join(lines)


# Only for the finite vocabulary of our own messages. Source quotes, names,
# filing titles, external URLs and free-form extraction labels bypass this.
_TERMS = {
    "原批复": "原有批核", "批复": "批核", "待复核": "待覆核",
    "复核": "覆核", "核实": "核實", "公开档案": "公開檔案", "已收录文件": "已收錄文件",
    "匹配": "相符", "数据": "數據", "缓存": "快取", "获取": "取得", "调用模型": "使用模型",
    "模型请求": "模型請求", "已保存": "已儲存", "保存": "儲存", "载入": "載入",
    "信息": "資訊", "下载": "下載", "输入": "輸入", "联系": "聯絡", "产能明细表": "產能明細表",
    "原结论": "原結論", "重新核对": "重新核對", "扩建未实施": "擴建未落實",
    "重复": "重複", "设置": "設定", "月度": "每月", "链接": "連結", "采用": "採用",
    "原有产能": "原有產能", "月度生产记录": "每月生產紀錄", "生产记录": "生產紀錄",
    "环境许可申请": "環境許可申請", "计量单位": "計量單位", "记录": "紀錄",
}
_LETTERS = str.maketrans(dict(pair for pair in """
与與 业業 个個 为為 义義 于於 产產 从從 减減 划劃 动動 区區 单單 厂廠
双雙 发發 变變 后後 吨噸 围圍 处處 复復 实實 对對 尝嘗 并並 应應 开開
异異 录錄 径徑 扩擴 据據 数數 无無 时時 暂暫 机機 来來 档檔 检檢 独獨
环環 电電 确確 称稱 签簽 简簡 类類 线線 细細 结結 续續 网網 联聯 范範
获獲 营營 补補 规規 计計 认認 讯訊 记記 许許 论論 设設 证證 评評 试試
话話 该該 语語 说說 请請 读讀 调調 败敗 资資 车車 转轉 载載 较較 输輸
过過 运運 进進 选選 释釋 链鏈 间間 阶階 际際 页頁 继繼 库庫 订訂 盖蓋 两兩
""".split()))


def hant(value):
    for term, replacement in _TERMS.items():
        value = value.replace(term, replacement)
    return value.translate(_LETTERS)


def traditional_filing(doc, zh):
    result = {key: hant(value) if isinstance(value, str) else value for key, value in zh.items()}
    result["labels"] = [r.get("label_hant") or
                        (hant(LEGACY_LABELS[r["label"]]) if r["label"] in LEGACY_LABELS else r["label"])
                        for r in doc["analysis"]["records"]]
    return result


MESSAGES = {
    "Replayed saved extraction": "已载入保存的提取结果",
    "Checked source quotations": "已核对原文引述",
    "Searching the provincial permit archive": "正在检索义安省环境许可档案",
    "Searching additional notices by product and operator": "正在按产品和企业名称扩大检索范围",
    "Additional sources unavailable; retaining the evidence already checked": "暂时无法获取其他来源，已保留核实过的证据",
    "Additional filing could not be extracted; earlier results retained": "未能提取补充文件，已保留先前结果",
    "Matched a permit scope row to the earlier approval and expansion note": "已核对许可范围表中的原批复和扩建说明",
    "Could not read further pages in this version": "无法读取此版本的其他页面",
    "Follow-up extraction failed; retaining the original evidence": "补充提取失败，已保留原有证据",
    "Additional evidence explains the conflicting figures": "补充证据解释了数据差异",
    "Comparable annual figures found within one filing": "已在同一文件中找到可比的年产能数据",
    "Skipped a duplicate copy of the same filing": "已跳过重复文件",
    "A permit notice was unavailable; continuing with the next candidate": "一份公告暂时无法打开，继续查看下一份",
    "No matching product and capacity evidence in this filing.": "该文件中未找到相符的产品和产能证据",
    "No matching permit found. Try the short operator name and a Vietnamese product label.": "未找到匹配的许可文件。请尝试企业英文简称及越南语产品名称。",
    "Provincial search unavailable. Try again later.": "暂时无法检索省政府档案，请稍后重试。",
    "Enter an operator or factory name.": "请输入运营商或工厂名称。",
    "Enter a company and product.": "请输入企业名称和产品名称。",
    "Could not complete extraction. Check your model settings and retry.": "未能完成提取。请检查模型设置后重试。",
    "An investigation is in progress. Open it in the sidebar.": "已有调查正在进行，请从调查列表打开。",
    "The archive did not return a readable PDF.": "档案库返回的 PDF 无法读取。",
    "The cached permit differs from its archived version.": "本地文件与存档版本不一致。",
    "The publisher changed this filing. Review the new version first.": "发布方已更新文件，请先复核新版本。",
    "Document exceeds download limit.": "文件超出下载大小限制。",
    "Unsupported filing host.": "文件来源不受支持。",
    "Redirect left the official filing archive.": "链接跳转到了官方档案库以外的网站。",
}


def message(text):
    if text in MESSAGES:
        return MESSAGES[text]
    for pattern, translation in (
        (r"Searched (\d+) Nghệ An permit notices", "已检索义安省的 {} 份许可公告"),
        (r"Found (\d+) additional notices by operator or product", "按企业或产品另找到 {} 份公告"),
        (r"Found (\d+) candidate PDF\(s\)", "找到 {} 份候选 PDF"),
        (r"Reading (\d+) pages · request (\d+)/(\d+)", "正在读取 {} 页 · 模型请求 {}/{}"),
        (r"Matched (\d+) citations to PDF text", "已核实 {} 处 PDF 原文引述"),
        (r"Checking additional pages ([\d, ]+) · request (\d+)/(\d+)", "正在核查第 {} 页 · 模型请求 {}/{}"),
        (r"Finished after (\d+) model request\(s\). Each filing is assessed independently.", "共调用模型 {} 次。各份文件独立评估。"),
        (r"Document unavailable \(.+\)", "暂时无法读取文件"),
        (r"Provincial search incomplete \(.+\)", "省政府档案检索未完成"),
    ):
        match = re.fullmatch(pattern, text)
        if match:
            return translation.format(*match.groups())
    match = re.fullmatch(r"(Live archive|Indexed filing): (cached|downloaded) PDF, selected pages ([\d, ]+)", text)
    if match:
        mode = "已缓存" if match[2] == "cached" else "已下载"
        return f"{ORIGINS[match[1]]}：{mode} PDF，选取第 {match[3]} 页"
    for gap, (label, _, _) in GAPS.items():
        if text == f"Investigating {gap} in the permit schedule":
            return f"正在核对许可明细表：{label}"
        if text == f"Still unresolved: {gap}. Checking for a separate filing":
            return f"仍需复核：{label}。正在查找其他文件"
    return text
