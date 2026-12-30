"""Bounded, evidence-driven follow-ups for the annual-capacity workspace."""
import re
import subprocess
from datetime import datetime, timezone

from .discovery import NoMatchingPermit, search, words
from .extract import ExtractionError
from .research import ALIASES, find, report, request_records
from .sources import DEFAULT_CACHE, SourceError, normalise, sha256_of

MAX_CALLS = 4
UNITS = {"đôi": "pairs", "sản phẩm": "units", "lít": "litres", "tấn": "tonnes", "chiếc": "items"}


def diagnose(analysis):
    rows = analysis["records"]
    before = {(r["basis"], r["annual"]) for r in rows if r["stage"] == "approved"}
    after = {(r["basis"], r["annual"]) for r in rows if r["stage"] in ("requested", "planned")}
    if len(before) > 1 or len(after) > 1:
        return "conflicting figures"
    if not before:
        return "missing prior approval"
    if not after:
        return "missing revised capacity"
    if analysis["delta"] is None:
        return "incompatible units"
    return None


def reconcile(doc):
    """Narrow a conflicting history to an explicit permit scope, never infer output."""
    a = doc["analysis"]
    rows = a["records"]
    requested = [r for r in rows if r["stage"] == "requested"]
    if not requested or len({(r["basis"], r["annual"]) for r in rows
                              if r["stage"] in ("requested", "planned")}) != 1:
        return False
    for r in requested:
        page = doc["pages"].get(r["page"]) or doc["pages"].get(str(r["page"]), "")
        lines = page.splitlines()
        for i, line in enumerate(lines):
            line = normalise(line)
            if normalise(r["quote"]) not in line:
                continue
            header = normalise(" ".join(lines[max(0, i-10):i])).lower()
            if not re.search(r"theo (?:qđ|quyết định).*?(?:xin|đề nghị) cấp giấy phép", header):
                continue
            if not re.search(r"không (?:nâng|tăng) công suất", line.lower()):
                continue
            # Both values must be printed on this row, in the header's order.
            figures = re.findall(r"(?<![\d.,])(\d+(?:[.,]\d+)*)\s*" +
                                 re.escape(normalise(r["unit"])), line, re.I)
            if len(figures) != 2 or figures[1] != r["value"] or figures[0] == figures[1]:
                continue
            prior = next((x for x in rows if x["stage"] == "approved" and x["value"] == figures[0]
                          and normalise(x["unit"]) == normalise(r["unit"])), None)
            if not prior or prior["annual"] <= r["annual"]:
                continue
            summary = (f"The application requests {r['annual']:,} {UNITS[r['basis']]}/year. "
                       f"The earlier approval allowed {prior['annual']:,}. The filing says the expansion "
                       "did not proceed. This does not establish a decrease in actual production.")
            a.update(verdict="Expansion not implemented", delta=None, finding="The filing explains why the requested capacity is below the earlier approval.",
                     resolution={"summary": summary, "page": r["page"], "quote": line, "url": r["url"],
                                 "approved": prior["annual"], "requested": r["annual"], "basis": r["basis"]},
                     followup="Request the issued permit and the commissioning record before relying on the expansion.")
            return True
    return False


def additional_pages(doc, product, gap):
    """Look beyond the first six hits for schedules and continuation pages."""
    path = DEFAULT_CACHE / "raw" / (doc["digest"] + ".pdf")
    if sha256_of(path) != doc["digest"]:
        raise SourceError("Cached source version changed.")
    text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                          text=True, timeout=60, check=True).stdout
    known = {int(n) for n in doc["pages"]}
    target = " ".join(words(ALIASES.get(product.casefold(), product)))
    markers = ("phê duyệt", "hiện hữu", "quyết định") if gap == "missing prior approval" else (
        "điều chỉnh", "đề nghị", "mở rộng", "xin cấp", "không nâng")
    choices = []
    for n, body in enumerate(text.split("\f"), 1):
        if n in known or not body.strip():
            continue
        s = normalise(body).lower()
        hit = f" {target} " in f" {' '.join(words(s))} "
        adjacent = n - 1 in known or n + 1 in known
        if (hit or adjacent) and re.search(r"công suất|/\s*năm", s):
            score = 3 * hit + 2 * adjacent + sum(marker in s for marker in markers)
            choices.append((-score, n, body.strip()))
    return {n: body for _, n, body in sorted(choices)[:3]}


def investigate_filings(company, product, log):
    result = dict(company=company, product=product, documents=[],
                  retrieved=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    seen, excluded = set(), set()
    calls = 0
    try:
        queue = search(company, log)
    except NoMatchingPermit:
        queue = []
    broadened = False
    attempts = 0
    while calls < MAX_CALLS and attempts < 4:
        if not queue:
            if broadened:
                break
            broadened = True
            log("Searching additional notices by product and operator")
            try:
                queue = search(company, log, related=ALIASES.get(product.casefold(), product), exclude=excluded)
            except SourceError:
                if not result["documents"]:
                    raise
                log("Additional sources unavailable; retaining the evidence already checked")
                break
            if not queue:
                break
        item = queue.pop(0)
        if item["url"] in excluded:
            continue
        excluded.update([item["url"], item.get("notice")])
        attempts += 1
        try:
            doc = find(company, product, log, candidates=[item], seen=seen)["documents"][0]
        except SourceError:
            continue
        calls += 1
        log(f"Reading {len(doc['pages'])} pages · request {calls}/{MAX_CALLS}")
        try:
            answer = request_records(product, doc)
        except (ExtractionError, OSError, ValueError):
            if not result["documents"]:
                raise
            log("Additional filing could not be extracted; earlier results retained")
            break
        doc["analysis"] = report(doc, answer)
        result["documents"].append(doc)
        log(f"Matched {len(doc['analysis']['records'])} citations to PDF text")
        if reconcile(doc):
            log("Matched a permit scope row to the earlier approval and expansion note")
            break
        gap = diagnose(doc["analysis"])
        if gap:
            log(f"Investigating {gap} in the permit schedule")
            if calls < MAX_CALLS:
                try:
                    extra = additional_pages(doc, product, gap)
                except (OSError, SourceError, subprocess.SubprocessError):
                    extra = {}
                    log("Could not read further pages in this version")
                if extra:
                    calls += 1
                    log(f"Checking additional pages {', '.join(map(str, extra))} · request {calls}/{MAX_CALLS}")
                    try:
                        second = request_records(product, dict(doc, pages=extra))
                    except (ExtractionError, OSError, ValueError):
                        log("Follow-up extraction failed; retaining the original evidence")
                        continue
                    # Each call may only cite pages it actually received.
                    supplement = report(dict(doc, pages=extra), second)
                    doc["pages"].update(extra)
                    combined = doc["analysis"]["records"] + supplement["records"]
                    excluded_count = doc["analysis"]["rejected"] + supplement["rejected"]
                    doc["analysis"] = report(doc, dict(answer, output={"records": combined}))
                    doc["analysis"]["rejected"] += excluded_count
                    doc["analysis"]["followup_usage"] = second.get("usage")
                    if reconcile(doc):
                        log("Additional evidence explains the conflicting figures")
                        break
                    gap = diagnose(doc["analysis"])
        if not gap:
            log("Comparable annual figures found within one filing")
            break
        log(f"Still unresolved: {gap}. Checking for a separate filing")
    if not result["documents"]:
        raise SourceError("No matching permit found. Try the short operator name and a Vietnamese product label.")
    result["model_calls"] = calls
    log(f"Finished after {calls} model request(s). Each filing is assessed independently.")
    return result
