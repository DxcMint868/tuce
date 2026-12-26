"""Render an Analysis as a short Markdown report for a credit analyst."""

from __future__ import annotations

from .compare import Analysis
from .evidence import Case
from .sources import Source


def _n(v: int | None) -> str:
    return "unknown" if v is None else f"{v:,}"


def _signed(v: int | None) -> str:
    return "unknown" if v is None else f"{v:+,}"


def _cite(case: Case, sources: dict[str, Source], fact_id: str) -> str:
    f = case.fact(fact_id)
    c = f["citation"]
    src = sources[c["source_id"]]
    where = f"{c.get('table', '')} row {c.get('row', '?')}, {src.cited_label(c)}".strip()
    return f"[{where}]({src.cited_url(c)})"


def _finding(case: Case, a: Analysis) -> str:
    product = case.products.get(a.question.product_key, {}).get("en", a.question.product_key)
    parts = []
    if a.question.measure != "planned_capacity":
        parts.append(f"The evidence contains no {a.question.measure.replace('_', ' ')} records for {product.lower()}; "
                     "this report does not estimate them.")
    elif a.capacity:
        rev_b = case.revisions[a.capacity["before_revision"]]["label_vi"]
        rev_a = case.revisions[a.capacity["after_revision"]]["label_vi"]
        verb = {"unchanged": "keeps", "increased": "raises", "decreased": "lowers"}[a.verdict]
        parts.append(f"The revised plan {verb} planned annual capacity for {product.lower()} "
                     f"at {_n(a.capacity['after'])} {a.capacity['unit']} "
                     f"({_signed(a.capacity['delta'])} vs. {_n(a.capacity['before'])}; "
                     f"“{rev_b}” → “{rev_a}”).")
    else:
        parts.append(f"Planned annual capacity for {product.lower()} is **unverified**: "
                     "no capacity figures are in evidence, and line counts do not show throughput.")
    for t in a.transfers:
        parts.append(f"The filing reports a transfer of {t['lines']} lines from {t['from']} to {t['to']} ({t['status']}).")
    if a.site_lines:
        s = a.site_lines
        parts.append(f"Lines across the buildings listed for {s['site']}: {_n(s['before'])} → {_n(s['after'])} "
                     f"({_signed(s['delta'])}).")
    elif a.buildings:
        parts.append("The site-wide line count is unresolved.")
    if a.conflicts:
        parts.append(f"{len(a.conflicts)} conflicting figure(s) need review.")
    return " ".join(parts)


def render(case: Case, sources: dict[str, Source], a: Analysis) -> str:
    q = a.question
    product = case.products.get(q.product_key, {})
    out = [f"# {q.text or 'Investigation'}", ""]
    out += ["*Planned capacity from a 2025 environmental permit application. This is a historical comparison, "
            "not evidence of current output.*", ""]
    out += ["## What we found", "", _finding(case, a), ""]

    out += ["## Arithmetic", ""]
    if a.buildings:
        out += [f"Production lines, {product.get('en', q.product_key)} (“{' / '.join(product.get('labels_vi', []))}”):", "",
                "| Building | Before | Revised | Change | Sources |", "|---|---:|---:|---:|---|"]
        for b in a.buildings:
            ids = b.before_ids + b.after_ids
            after = "conflict" if b.conflict and b.conflict["phase"] == "after" else _n(b.after)
            out.append(f"| {b.building} | {_n(b.before)} | {after} | {_signed(b.delta)} | "
                       + ", ".join(dict.fromkeys(_cite(case, sources, i) for i in ids)) + " |")
        if a.site_lines:
            s = a.site_lines
            out.append(f"| **Listed buildings total** | **{_n(s['before'])}** | **{_n(s['after'])}** | **{_signed(s['delta'])}** | |")
        else:
            out.append(f"| **Site total** | unresolved | unresolved | | {a.site_lines_unresolved} |")
        out.append("")
        for t in a.transfers:
            if t["status"] == "matched by origin decrease":
                out.append(f"- Transfer counted once: {t['lines']} lines from {t['from']} to {t['to']}; "
                           "net new lines from the transfer: 0.")
            else:
                out.append(f"- Transfer reconciliation unresolved: {t['status']}.")
        out.append("")
    if a.capacity:
        c = a.capacity
        out += ["| Annual capacity | Before | Revised | Change | Sources |", "|---|---:|---:|---:|---|",
                f"| {product.get('en', q.product_key)} | {_n(c['before'])} | {_n(c['after'])} | {_signed(c['delta'])} | "
                + _cite(case, sources, c["before_ids"][0]) + " |"]
        if a.all_products_capacity:
            t = a.all_products_capacity
            out.append(f"| All products (context only, mixed units of output) | {_n(t['before'])} | {_n(t['after'])} | "
                       f"{_signed(t['delta'])} | " + _cite(case, sources, t["before_ids"][0]) + " |")
        out.append("")

    out += ["## Evidence (original wording)", ""]
    for fid in a.in_scope:
        f = case.fact(fid)
        if f["kind"] == "annual_capacity_all_products" or (f["product_key"] != q.product_key):
            continue
        rev = case.revisions[f["revision"]]
        out.append(f"- {_cite(case, sources, fid)} — {rev['status']}, “{rev['label_vi']}”: "
                   f"“{f['citation']['quote']}”")
    out.append("")

    out += ["## What we still don't know", ""]
    out += [f"- {g.what}" for g in a.gaps] or ["- Nothing outstanding in the evidence reviewed."]
    out += ["", "## What to ask next", ""]
    seen = set()
    for g in a.gaps:
        if g.next_record not in seen:
            seen.add(g.next_record)
            out.append(f"- {g.next_record}")
    out.append("")

    out += ["## Entities", ""]
    for e in case.entities:
        ids = ", ".join(f"{k} {v}" for k, v in e.get("identifiers", {}).items())
        src = sources[e["citation"]["source_id"]]
        out.append(f"- {e['role']}: {e['name']}{' (' + ids + ')' if ids else ''} — "
                   f"[{src.cited_label(e['citation'])}]({src.cited_url(e['citation'])})")
    for lk in case.links:
        out.append(f"- Link {lk['from']} → {lk['to']}: {lk['basis']}. {lk['note']}")
    if a.out_of_scope:
        out.append(f"- Not merged (different project): {', '.join(a.out_of_scope)}")
    if case.removed:
        out.append(f"- Evidence withheld for this replay: {', '.join(case.removed)}")
    out.append("")
    out += ["## Sources", ""]
    for s in sources.values():
        out.append(f"- {s.title}. {s.publisher}. <{s.url}> (retrieved {s.retrieved}, sha256 {s.sha256[:12]}…)")
    return "\n".join(out) + "\n"
