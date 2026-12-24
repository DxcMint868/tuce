"""Compare reviewed facts across revisions. All arithmetic happens here, in code.

Rules applied (see AGENTS.md):
- Only facts for the question's project are compared; others are listed, never merged.
- Line counts and annual capacity are separate measures and never substitute for each other.
- A transfer is counted once: the destination gain is offset by the origin loss. A
  matching change in counts without a transfer note is reported as unexplained.
- Conflicting figures for the same building and revision are shown side by side.
- Site totals require a coverage record saying which buildings the table lists.
- Planned capacity says nothing about actual production or shipments.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .evidence import Case

MEASURES = ("planned_capacity", "actual_production", "shipments")


@dataclass
class Question:
    project_id: str
    product_key: str
    measure: str = "planned_capacity"
    text: str = ""

    def __post_init__(self) -> None:
        if self.measure not in MEASURES:
            raise ValueError(f"measure must be one of {MEASURES}")


@dataclass
class BuildingChange:
    building: str
    before: int | None
    after: int | None
    before_ids: list[str]
    after_ids: list[str]
    conflict: dict | None = None

    @property
    def delta(self) -> int | None:
        if self.before is None or self.after is None:
            return None
        return self.after - self.before


@dataclass
class Gap:
    what: str
    next_record: str
    fact_ids: list[str] = field(default_factory=list)


@dataclass
class Analysis:
    question: Question
    in_scope: list[str]
    out_of_scope: list[str]
    buildings: list[BuildingChange]
    transfers: list[dict]
    site_lines: dict | None
    site_lines_unresolved: str | None
    capacity: dict | None
    all_products_capacity: dict | None
    conflicts: list[dict]
    verdict: str
    gaps: list[Gap]


def _phase(case: Case, fact: dict) -> str:
    return case.revisions[fact["revision"]]["phase"]


def _single(values: list[tuple[int, str]]) -> tuple[int | None, dict | None]:
    distinct = sorted({v for v, _ in values})
    if not distinct:
        return None, None
    if len(distinct) == 1:
        return distinct[0], None
    return None, {"values": [{"value": v, "fact_id": i} for v, i in values]}


def _building_changes(case: Case, facts: list[dict]) -> tuple[list[BuildingChange], list[dict]]:
    by_building: dict[str, list[dict]] = {}
    for f in facts:
        by_building.setdefault(f["building"], []).append(f)
    changes, conflicts = [], []
    for building in sorted(by_building):
        rows = by_building[building]
        before_rows = [(f["value"], f["id"]) for f in rows if _phase(case, f) == "before"]
        after_rows = [(f["value"], f["id"]) for f in rows if _phase(case, f) == "after"]
        before, c1 = _single(before_rows)
        after, c2 = _single(after_rows)
        conflict = None
        for phase, c in (("before", c1), ("after", c2)):
            if c:
                conflict = {"building": building, "phase": phase, **c}
                conflicts.append(conflict)
        changes.append(BuildingChange(building, before, after,
                                      [i for _, i in before_rows], [i for _, i in after_rows],
                                      conflict))
    return changes, conflicts


def _transfers(facts: list[dict], changes: list[BuildingChange]) -> list[dict]:
    by_b = {c.building: c for c in changes}
    out = []
    for f in facts:
        t = f.get("transfer")
        if not t or t["direction"] != "in":
            continue
        origin = by_b.get(t["counterpart"])
        origin_note = next(
            (g["id"] for g in facts
             if g["building"] == t["counterpart"] and g.get("transfer", {}).get("direction") == "out"
             and g["transfer"]["counterpart"] == f["building"]), None)
        origin_delta = origin.delta if origin else None
        if origin is None:
            status = "origin rows not in evidence"
        elif origin_delta is None:
            status = "origin change unresolved"
        elif origin_delta == -t["lines"]:
            status = "matched by origin decrease"
        else:
            status = f"origin changed by {origin_delta}, not -{t['lines']}"
        out.append({
            "from": t["counterpart"], "to": f["building"], "lines": t["lines"],
            "capacity_note": t.get("capacity_note"), "destination_fact": f["id"],
            "origin_fact": origin_note, "status": status,
        })
    # Count each transfer once even if several destination columns repeat it.
    seen, unique = set(), []
    for t in out:
        key = (t["from"], t["to"], t["lines"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(t)
    return unique


def _unexplained_shifts(changes: list[BuildingChange], transfers: list[dict]) -> list[dict]:
    noted = {(t["from"], t["to"]) for t in transfers}
    gains = [c for c in changes if (c.delta or 0) > 0]
    losses = [c for c in changes if (c.delta or 0) < 0]
    return [{"from": lo.building, "to": g.building, "lines": g.delta}
            for g in gains for lo in losses
            if g.delta == -lo.delta and (lo.building, g.building) not in noted]


def _site_lines(case: Case, q: Question, changes: list[BuildingChange],
                table: str) -> tuple[dict | None, str | None]:
    cov = next((c for c in case.coverage
                if c["product_key"] == q.product_key and c["table"] == table), None)
    if cov is None:
        return None, (f"No record that all {table} rows for this product were extracted; "
                      "a site total cannot be formed from the rows in evidence.")
    by_b = {c.building: c for c in changes}
    missing = [b for b in cov["buildings"] if b not in by_b]
    if missing:
        return None, f"Rows for {', '.join(missing)} are not in evidence."
    unresolved = [b for b in cov["buildings"] if by_b[b].delta is None]
    if unresolved:
        return None, f"Line counts for {', '.join(unresolved)} are unresolved (missing or conflicting)."
    before = sum(by_b[b].before for b in cov["buildings"])
    after = sum(by_b[b].after for b in cov["buildings"])
    return {"before": before, "after": after, "delta": after - before,
            "buildings": cov["buildings"], "site": cov["site"],
            "row_numbers_absent": cov.get("row_numbers_absent", [])}, None


def _before_after(case: Case, facts: list[dict]) -> dict | None:
    before = [f for f in facts if _phase(case, f) == "before"]
    after = [f for f in facts if _phase(case, f) == "after"]
    if not before or not after:
        return None
    b, cb = _single([(f["value"], f["id"]) for f in before])
    a, ca = _single([(f["value"], f["id"]) for f in after])
    if cb or ca:
        return {"conflict": cb or ca}
    return {
        "before": b, "after": a, "delta": a - b, "unit": before[0]["unit"],
        "before_ids": [f["id"] for f in before], "after_ids": [f["id"] for f in after],
        "before_revision": before[0]["revision"], "after_revision": after[0]["revision"],
    }


def _amendment_gap(case: Case, capacity: dict | None) -> Gap | None:
    project = case.entity("project")
    if not capacity or not project:
        return None
    history = project.get("attributes", {}).get("investment_certificate_amendments", [])
    b = case.revisions[capacity["before_revision"]].get("amendments", [])
    a = case.revisions[capacity["after_revision"]].get("amendments", [])
    if not (history and b and a):
        return None
    lo, hi = max(b)[:10], min(a)[:10]
    skipped = [h for h in history if lo < h[:10] < hi]
    if not skipped:
        return None
    return Gap(f"The capacity comparison skips investment certificate amendment(s) {', '.join(skipped)}.",
               "The skipped amendment's capacity schedule, to confirm nothing changed and reverted in between.")


def analyse(case: Case, q: Question) -> Analysis:
    in_scope = [f for f in case.facts if f["project_id"] == q.project_id]
    out_of_scope = [f["id"] for f in case.facts if f["project_id"] != q.project_id]

    lines = [f for f in in_scope if f["kind"] == "production_lines" and f["product_key"] == q.product_key]
    caps = [f for f in in_scope if f["kind"] == "annual_capacity" and f["product_key"] == q.product_key]
    totals = [f for f in in_scope if f["kind"] == "annual_capacity_all_products"]
    actuals = [f for f in in_scope if f["kind"] == q.measure and f["product_key"] == q.product_key]

    changes, conflicts = _building_changes(case, lines)
    transfers = _transfers(lines, changes)
    table = lines[0]["citation"]["table"] if lines else "Bảng 1.18"
    site, site_unresolved = _site_lines(case, q, changes, table) if lines else (None, "No line counts in evidence.")
    capacity = _before_after(case, caps)
    if capacity and "conflict" in capacity:
        conflicts.append({"building": "project", "phase": "capacity", **capacity["conflict"]})
        capacity = None
    all_caps = _before_after(case, totals)

    gaps: list[Gap] = []
    if q.measure == "planned_capacity":
        if capacity is None:
            verdict = "unverified"
            gaps.append(Gap("Annual capacity for this product is not in evidence. Line counts alone do not show throughput.",
                            "The capacity-by-product table (Table 1.1 of the permit application) or the investment registration certificate amendment."))
        else:
            verdict = ("unchanged" if capacity["delta"] == 0
                       else "increased" if capacity["delta"] > 0 else "decreased")
    else:
        verdict = "unverified" if not actuals else "see records"
        if not actuals:
            label = q.measure.replace("_", " ")
            gaps.append(Gap(f"No {label} records are in evidence. Planned capacity is not an estimate of {label}.",
                            f"The borrower's monthly {label} records for this product at this site, last 12 months."))

    if site_unresolved:
        gaps.append(Gap(f"Site-wide line count unresolved: {site_unresolved}",
                        "The full building table for this product and site."))
    elif site and site["row_numbers_absent"]:
        gaps.append(Gap(f"{table} skips row numbers {', '.join(site['row_numbers_absent'])}; "
                        "the site total covers only the buildings the table lists.",
                        "Confirmation from the operator, or the approved ĐTM report, that no other building houses this product."))
    for t in transfers:
        if t["status"] != "matched by origin decrease":
            gaps.append(Gap(f"Transfer {t['from']} → {t['to']} ({t['lines']} lines): {t['status']}.",
                            f"The {t['from']} row of the same table.", [t["destination_fact"]]))
    for s in _unexplained_shifts(changes, transfers):
        gaps.append(Gap(f"{s['from']} lost and {s['to']} gained {s['lines']} lines, but no note says the lines moved. "
                        "Matching counts alone do not establish relocation.",
                        "An equipment relocation record or the operator's explanation."))
    for c in conflicts:
        ids = [v["fact_id"] for v in c["values"]]
        vals = " vs ".join(str(v["value"]) for v in c["values"])
        gaps.append(Gap(f"Conflicting figures for {c['building']} ({c['phase']}): {vals}. The document does not say which supersedes the other.",
                        "The issued environmental permit, or the operator's confirmation of which figure applies.", ids))
    amend = _amendment_gap(case, capacity)
    if amend:
        gaps.append(amend)
    if q.measure == "planned_capacity" and not [f for f in in_scope if f["kind"] == "actual_production"]:
        gaps.append(Gap("Actual output is not in evidence. Output could rise by running existing lines for more hours.",
                        "Last year's monthly production figures for this product and the proposed shift schedule."))
    link = next((lk for lk in case.links if lk["basis"] == "name_match"), None)
    if link:
        gaps.append(Gap("The parent's filing links to the operator by name only; no shared identifier.",
                        "The Vietnamese enterprise registration extract showing the operator's owner."))

    return Analysis(
        question=q, in_scope=[f["id"] for f in in_scope], out_of_scope=out_of_scope,
        buildings=changes, transfers=transfers, site_lines=site,
        site_lines_unresolved=site_unresolved, capacity=capacity,
        all_products_capacity=all_caps if all_caps and "conflict" not in all_caps else None,
        conflicts=conflicts, verdict=verdict, gaps=gaps,
    )
