"""Select printed pages from a known Vietnamese permit, without consulting reviewed facts."""

import re
import subprocess

from .ingest import product_key
from .sources import SourceError, fetch, normalise


def select_pages(pages: dict[int, str], label: str, project_id: str) -> dict[int, str]:
    product = product_key(label)
    if not product or not project_id:
        raise SourceError("automatic selection requires a Vietnamese product label and project ID")
    selected = {}
    tables = {}
    for page, text in pages.items():
        s = normalise(text).lower()
        if project_id in s and "mã số dự án" in s and "mã số doanh nghiệp" in s:
            selected[page] = "operator and project identifiers"
        if "nhà xưởng" in s and re.search(r"\d+\s+dây chuyền", s):
            tables[page] = "workshop lines"
        elif "công suất" in s and ("cnđt" in s or "sản phẩm/ năm" in s or "sản phẩm/năm" in s):
            # Require a tabular pair, not two values mentioned in separate paragraphs.
            if re.search(r"\b\d{1,3}(?:\.\d{3})+[ \t]{2,}\d", text):
                tables[page] = "capacity"
    if not selected:
        raise SourceError("project and operator identifiers not located; confirm the filing or specify --pages")
    hits = {p for p in tables if f" {product} " in f" {product_key(pages[p])} "}
    if not hits:
        raise SourceError("no table matched the requested product; review the label or specify --pages")
    for p in sorted(hits):
        for neighbor in (p - 1, p + 1):
            if neighbor not in hits and tables.get(neighbor) == tables[p]:
                selected[neighbor] = f"adjacent {tables[p]} table context"
        selected[p] = f"product in {tables[p]} table"
    if len(selected) > 10:
        raise SourceError("more than ten candidate pages; narrow the product or specify --pages")
    return dict(sorted(selected.items()))


def discover(source, question, cache):
    path = fetch(source, cache)
    try:
        text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                              text=True, timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise SourceError("could not scan permit; verify Poppler and the PDF") from exc
    pages = {i - source.pdf_page_offset: page for i, page in enumerate(text.split("\f"), 1)
             if i > source.pdf_page_offset}
    return select_pages(pages, question["product_label_vi"], question["project_id"])
