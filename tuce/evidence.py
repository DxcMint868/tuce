"""Load a case's reviewed evidence: entities, revisions, coverage and extracted facts."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Case:
    case_id: str
    entities: list[dict]
    links: list[dict]
    revisions: dict[str, dict]
    coverage: list[dict]
    facts: list[dict]
    products: dict[str, dict]
    removed: list[str] = field(default_factory=list)

    def fact(self, fact_id: str) -> dict:
        for f in self.facts:
            if f["id"] == fact_id:
                return f
        raise KeyError(fact_id)

    def entity(self, role: str) -> dict | None:
        return next((e for e in self.entities if e["role"] == role), None)

    def without(self, *, tables: tuple[str, ...] = (), fact_ids: tuple[str, ...] = (),
                buildings: tuple[str, ...] = ()) -> "Case":
        """Return a copy with evidence removed, for missing-evidence replays.

        Removing a table also drops its coverage records; removing a building drops
        coverage for that table/product, because the reviewer's completeness claim
        no longer holds.
        """
        c = copy.deepcopy(self)
        def dropped(f: dict) -> bool:
            cit = f["citation"]
            return (cit.get("table") in tables or f["id"] in fact_ids
                    or (f.get("building") in buildings))
        gone = [f for f in c.facts if dropped(f)]
        c.facts = [f for f in c.facts if not dropped(f)]
        hit = {(f["citation"].get("table"), f["product_key"]) for f in gone}
        c.coverage = [cv for cv in c.coverage
                      if cv["table"] not in tables and (cv["table"], cv["product_key"]) not in hit]
        c.removed = c.removed + [f["id"] for f in gone]
        return c


def load_case(case_dir: Path) -> Case:
    facts = json.loads((case_dir / "facts.json").read_text(encoding="utf-8"))
    products_file = case_dir / "products.json"
    products = (json.loads(products_file.read_text(encoding="utf-8"))["products"]
                if products_file.exists() else {})
    case = Case(
        case_id=facts["case_id"],
        entities=facts.get("entities", []),
        links=facts.get("links", []),
        revisions=facts.get("revisions", {}),
        coverage=facts.get("coverage", []),
        facts=facts.get("facts", []),
        products=products,
    )
    for f in case.facts:
        if f["revision"] not in case.revisions:
            raise ValueError(f"fact {f['id']} uses unknown revision {f['revision']}")
    return case
