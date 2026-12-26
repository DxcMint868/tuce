"""Score an automated extraction against the hand-reviewed corpus for the same case.

Facts are matched on (table, building, product, phase); values are compared as
multisets because one phase can have several columns (Table 1.18 has two "after"
columns). Products the reviewer did not label are counted, not scored.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from .evidence import Case
from .ingest import product_key


def _key(case: Case, f: dict, label_to_key) -> tuple:
    return (f["citation"].get("table"), f.get("building"), label_to_key(f),
            case.revisions[f["revision"]]["phase"])


@dataclass
class Score:
    matched: int = 0
    reviewed: int = 0
    mismatches: list[dict] = field(default_factory=list)
    missing: list[dict] = field(default_factory=list)
    extra: list[dict] = field(default_factory=list)
    unreviewed_products: int = 0
    entity_checks: list[tuple[str, str | None, str | None]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return (self.matched == self.reviewed and not self.mismatches and not self.extra
                and all(a == b for _, a, b in self.entity_checks))


def score(extracted: Case, reviewed: Case, *, product: str | None = None) -> Score:
    def label_key(f):  # reviewed facts carry English slugs; align both sides by the Vietnamese label
        return "_all_products" if f["product_key"] == "_all_products" else product_key(f["product_label"])

    scope = {product_key(product), "_all_products"} if product else None
    rev: dict[tuple, Counter] = {}
    for f in reviewed.facts:
        if scope and label_key(f) not in scope:
            continue
        rev.setdefault(_key(reviewed, f, label_key), Counter())[f["value"]] += 1
    ext: dict[tuple, Counter] = {}
    for f in extracted.facts:
        if scope and label_key(f) not in scope:
            continue
        ext.setdefault(_key(extracted, f, label_key), Counter())[f["value"]] += 1

    s = Score(reviewed=sum(sum(c.values()) for c in rev.values()))
    reviewed_products = {k[2] for k in rev}
    for k, want in rev.items():
        got = ext.get(k, Counter())
        common = want & got
        s.matched += sum(common.values())
        miss, more = want - got, got - want
        if miss and more:
            s.mismatches.append({"key": k, "reviewed": sorted(miss.elements()), "extracted": sorted(more.elements())})
        elif miss:
            s.missing.append({"key": k, "reviewed": sorted(miss.elements())})
        elif more:
            s.extra.append({"key": k, "extracted": sorted(more.elements())})
    for k, got in ext.items():
        if k in rev:
            continue
        if k[2] in reviewed_products:
            s.extra.append({"key": k, "extracted": sorted(got.elements())})
        else:
            s.unreviewed_products += 1

    def ident(case, role, field_name):
        e = case.entity(role)
        return (e or {}).get("identifiers", {}).get(field_name)
    for role, fname in (("operator", "vn_enterprise_code"), ("project", "vn_investment_project_code")):
        s.entity_checks.append((f"{role}.{fname}", ident(reviewed, role, fname), ident(extracted, role, fname)))
    return s


def render(s: Score) -> str:
    lines = [f"Reviewed facts matched: {s.matched}/{s.reviewed}"]
    for m in s.mismatches:
        lines.append(f"  MISMATCH {m['key']}: reviewed {m['reviewed']} vs extracted {m['extracted']}")
    for m in s.missing:
        lines.append(f"  MISSING  {m['key']}: reviewed {m['reviewed']}")
    for m in s.extra:
        lines.append(f"  EXTRA    {m['key']}: extracted {m['extracted']}")
    for name, want, got in s.entity_checks:
        lines.append(f"  {'ok  ' if want == got else 'DIFF'} {name}: reviewed {want} / extracted {got}")
    lines.append(f"Extracted fact groups for products the reviewer did not label: {s.unreviewed_products}")
    return "\n".join(lines)
