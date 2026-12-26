"""Validate a model extraction and convert it to the corpus schema.

The model's output is untrusted. Code, not the model:
- checks every anchor is verbatim on the cited page,
- parses printed Vietnamese numbers and requires them in the anchors,
- derives product keys, revision ids, coverage and row-number gaps.
Anything that fails is kept as a rejection with its reason, never silently dropped.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .sources import Source, SourceError, normalise, page_text

KINDS = ("production_lines", "annual_capacity", "annual_capacity_all_products")
UNITS = {"production_lines": "lines", "annual_capacity": "products/year",
         "annual_capacity_all_products": "products/year"}


def product_key(label: str) -> str:
    """Key for a product label: case- and punctuation-insensitive, words kept verbatim.

    'Tai nghe, cấu kiện âm thanh' and 'Tai nghe/cấu kiện âm thanh' share a key;
    'Vỏ tai nghe' and 'Phụ kiện âm thanh, vỏ tai nghe' do not.
    """
    s = unicodedata.normalize("NFC", label).lower()
    s = re.sub(r"[/,;:+()\-–]", " ", s)
    return " ".join(s.split())


def building_label(label: str | None) -> str | None:
    if not label:
        return None
    m = re.search(r"(?i)nhà\s+xưởng\s+([A-Za-z]\d+[A-Za-z]?)", label)
    return f"Nhà xưởng {m.group(1).upper()}" if m else normalise(label)


_GROUPED = re.compile(r"^\d{1,3}(\.\d{3})*$")


def parse_vi_number(printed: str) -> int | None:
    """Parse a Vietnamese integer ('12.000.000', '30', '0'). Ambiguous forms return None."""
    s = printed.strip()
    if _GROUPED.match(s):
        return int(s.replace(".", ""))
    return None


def _number_in(printed: str, texts: list[str]) -> bool:
    pat = re.compile(r"(?<![\d.])" + re.escape(printed.strip()) + r"(?![\d]|\.\d)")
    return any(pat.search(t) for t in texts)


def _row_gaps(rows: list[str]) -> list[str]:
    """Missing minor numbers in a 'major.minor' sequence, e.g. 1.5 -> 1.10 gives 1.6-1.9."""
    parsed = [tuple(int(p) for p in r.split(".")) for r in rows if re.fullmatch(r"\d+\.\d+", r)]
    if not parsed or len({p[0] for p in parsed}) != 1:
        return []
    major = parsed[0][0]
    minors = sorted(p[1] for p in parsed)
    return [f"{major}.{m}" for m in range(minors[0], minors[-1] + 1) if m not in set(minors)]


@dataclass
class Ingested:
    entities: list[dict] = field(default_factory=list)
    revisions: dict[str, dict] = field(default_factory=dict)
    coverage: list[dict] = field(default_factory=list)
    facts: list[dict] = field(default_factory=list)
    products: dict[str, dict] = field(default_factory=dict)
    rejected: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_case(self, case_id: str):
        from .evidence import Case
        links = [{"from": "ent-operator", "to": "ent-project", "basis": "same_document",
                  "note": "Extracted from the same permit application."}] if self.entities else []
        return Case(case_id=case_id, entities=self.entities, links=links, revisions=self.revisions,
                    coverage=self.coverage, facts=self.facts, products=self.products)

    def facts_json(self, case_id: str, source: Source, project_id: str | None) -> dict:
        links = [{"from": "ent-operator", "to": "ent-project", "basis": "same_document",
                  "note": "Extracted from the same permit application."}] if self.entities else []
        return {
            "case_id": case_id,
            "reviewed_by": f"automated extraction from {source.id}; not human-reviewed",
            "note": "Generated. Rejected items and model notes are in the run file.",
            "entities": self.entities, "links": links, "revisions": self.revisions,
            "coverage": self.coverage, "facts": self.facts,
        }


class _Pages:
    def __init__(self, source: Source, cache):
        self.source, self.cache, self._memo = source, cache, {}

    def texts(self, printed_page: int) -> list[str]:
        if printed_page not in self._memo:
            pdf = self.source.pdf_page(printed_page)
            self._memo[printed_page] = [normalise(page_text(self.source, pdf, m, self.cache))
                                        for m in ("raw", "layout")]
        return self._memo[printed_page]


def _check_anchors(pages: _Pages, printed_page: int, anchors: list[str]) -> str | None:
    if not anchors:
        return "no anchors"
    try:
        texts = pages.texts(printed_page)
    except SourceError as exc:
        return str(exc)
    for a in anchors:
        if not any(normalise(a) in t for t in texts):
            return f"anchor not on printed page {printed_page}: {a[:80]!r}"
    return None


def ingest(raw: dict, source: Source, cache, project_id: str | None = None) -> Ingested:
    out = Ingested(notes=list(raw.get("notes", [])))
    pages = _Pages(source, cache)

    # Entities
    ent = raw.get("entities") or {}
    amendments: dict[int, str] = {}
    if ent:
        err = _check_anchors(pages, ent["printed_page"], ent["anchors"])
        joined = " ".join(normalise(a) for a in ent["anchors"])
        for code_field in ("enterprise_code", "project_code"):
            if ent.get(code_field) and ent[code_field] not in joined:
                err = err or f"{code_field} {ent[code_field]} not in anchors"
        if err:
            out.rejected.append({"item": "entities", "reason": err})
        else:
            cit = {"source_id": source.id, "printed_page": ent["printed_page"], "anchors": ent["anchors"]}
            for a in ent.get("amendments", []):
                amendments[a["number"]] = f"{a['date']} #{a['number']}"
            out.entities = [
                {"id": "ent-operator", "role": "operator", "name": ent["operator_name"],
                 "identifiers": {"vn_enterprise_code": ent["enterprise_code"]} if ent.get("enterprise_code") else {},
                 "citation": cit},
                {"id": "ent-project", "role": "project", "name": ent["project_name"],
                 "identifiers": {"vn_investment_project_code": ent["project_code"]} if ent.get("project_code") else {},
                 "attributes": {"investment_certificate_amendments": sorted(amendments.values())},
                 "citation": cit},
            ]
            project_id = project_id or ent.get("project_code")

    # Revisions (one per table column)
    tables = {t["table"]: t for t in raw.get("tables", [])}
    col_rev: dict[tuple[str, str], str] = {}
    for t in tables.values():
        slug = re.sub(r"\W+", "", t["table"].lower().replace("bảng", "t"))
        for c in t["columns"]:
            rid = f"{slug}-{c['column_id']}"
            rev = {"label_vi": c["label_vi"], "phase": c["phase"], "status": c["status"]}
            n = c.get("investment_certificate_amendment")
            if n is not None and n in amendments:
                rev["amendments"] = [amendments[n]]
            out.revisions[rid] = rev
            col_rev[(t["table"], c["column_id"])] = rid

    # Facts
    seen_ids: set[str] = set()
    for i, f in enumerate(raw.get("facts", [])):
        reason = None
        rid = col_rev.get((f["table"], f["column_id"]))
        value = parse_vi_number(f["value_printed"])
        if f["kind"] not in KINDS:
            reason = f"unknown kind {f['kind']}"
        elif f["kind"] == "production_lines" and not building_label(f.get("building")):
            reason = "production lines require a building"
        elif rid is None:
            reason = f"column {f['column_id']} not declared for {f['table']}"
        elif value is None:
            reason = f"ambiguous printed number {f['value_printed']!r}"
        else:
            reason = _check_anchors(pages, f["printed_page"], f["anchors"])
            if not reason and not _number_in(f["value_printed"], [normalise(a) for a in f["anchors"]]):
                reason = f"printed value {f['value_printed']!r} not in anchors"
        if reason:
            out.rejected.append({"item": f"fact[{i}]", "reason": reason, "fact": f})
            continue
        building = building_label(f.get("building"))
        key = product_key(f["product_label"]) if f["kind"] != "annual_capacity_all_products" else "_all_products"
        fid = re.sub(r"\W+", "-", f"{rid}-{building or 'project'}-{key}").strip("-").lower()
        n = 2
        base = fid
        while fid in seen_ids:
            fid, n = f"{base}-{n}", n + 1
        seen_ids.add(fid)
        fact = {
            "id": fid, "kind": f["kind"], "unit": UNITS[f["kind"]],
            "project_id": project_id, "site": f.get("site") or "project", "building": building,
            "product_key": key, "product_label": f["product_label"], "revision": rid, "value": value,
            "citation": {"source_id": source.id, "printed_page": f["printed_page"], "table": f["table"],
                         "row": f.get("row") or "?", "quote": f["quote"], "anchors": f["anchors"]},
        }
        t = f.get("transfer") or {}
        if t.get("direction") in ("in", "out"):
            note = normalise(" ".join(f["anchors"])).lower()
            counterpart = building_label(t.get("counterpart"))
            lines = t.get("lines")
            if (not counterpart or counterpart.lower() not in note or "chuyển" not in note
                    or (t["direction"] == "in" and
                        (not lines or not re.search(rf"chuyển\s+{lines}\s+dây chuyền\b", note)))):
                out.notes.append(f"Transfer withheld for {fid}: incomplete or unsupported transfer note.")
                t = {}
        if t.get("direction") in ("in", "out"):
            fact["transfer"] = {"direction": t["direction"], "counterpart": building_label(t.get("counterpart")),
                                "lines": t.get("lines")}
            if t.get("capacity_note"):
                fact["transfer"]["capacity_note"] = t["capacity_note"]
        out.facts.append(fact)
        if key != "_all_products":
            p = out.products.setdefault(key, {"en": f["product_label"], "labels_vi": []})
            if f["product_label"] not in p["labels_vi"]:
                p["labels_vi"].append(f["product_label"])

    # Coverage: buildings per (table, product) for tables the model says it read in full.
    # A rejected fact for that table and product withholds coverage: the totals would
    # otherwise silently omit the building it described.
    tainted = {(r["fact"]["table"], product_key(r["fact"]["product_label"]))
               for r in out.rejected if "fact" in r}
    for t in tables.values():
        if not t.get("all_rows_extracted"):
            continue
        gaps = _row_gaps(t.get("row_numbers", []))
        by_product: dict[str, set[str]] = {}
        for f in out.facts:
            if f["citation"]["table"] == t["table"] and f["kind"] == "production_lines":
                by_product.setdefault(f["product_key"], set()).add(f["building"])
        for key, buildings in sorted(by_product.items()):
            if (t["table"], key) in tainted:
                out.notes.append(f"Coverage withheld for {t['table']} / {key}: a fact was rejected.")
                continue
            out.coverage.append({
                "table": t["table"], "site": t.get("site") or "project", "product_key": key,
                "buildings": sorted(buildings), "rows_reviewed": t.get("row_numbers", []),
                "row_numbers_absent": gaps, "basis": "model-reported row list",
            })
    return out
