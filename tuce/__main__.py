"""Command line: fetch sources, verify citations, write a report.

    python3 -m tuce fetch  [--case DIR]
    python3 -m tuce verify [--case DIR]
    python3 -m tuce report [--case DIR] [--product KEY] [--measure M]
                                  [--without-table T] [--without-building B] [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .citations import check_citations
from .compare import MEASURES, Question, analyse
from .evidence import load_case
from .report import render
from .sources import REPO_ROOT, SourceError, fetch, load_sources

DEFAULT_CASE = REPO_ROOT / "corpus" / "luxshare-nghean-2"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tuce")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "verify", "report"):
        s = sub.add_parser(name)
        s.add_argument("--case", type=Path, default=DEFAULT_CASE)
    r = sub.choices["report"]
    r.add_argument("--product")
    r.add_argument("--measure", choices=MEASURES)
    r.add_argument("--without-table", action="append", default=[],
                   help="replay with a table withheld, e.g. 'Bảng 1.1'")
    r.add_argument("--without-building", action="append", default=[])
    r.add_argument("--out", type=Path, help="write Markdown here (default: reports/<case>.md)")
    args = p.parse_args(argv)

    sources = load_sources(args.case)
    if args.cmd == "fetch":
        for s in sources.values():
            try:
                print(f"ok   {s.id}: {fetch(s)}")
            except (SourceError, OSError) as exc:
                print(f"FAIL {s.id}: {exc}", file=sys.stderr)
                return 1
        return 0

    case = load_case(args.case)
    if args.cmd == "verify":
        results = check_citations(case, sources)
        bad = [r for r in results if not r.ok]
        for r in results:
            mark = "ok  " if r.ok else "FAIL"
            print(f"{mark} {r.owner_id} p.{r.printed_page or '-'} (pdf {r.pdf_page}): {r.anchor[:70]}"
                  + (f"  [{r.error}]" if r.error else ""))
        print(f"\n{len(results) - len(bad)}/{len(results)} anchors found on their cited pages.")
        return 1 if bad else 0

    qd = json.loads((args.case / "question.json").read_text(encoding="utf-8"))
    q = Question(project_id=qd["project_id"], product_key=args.product or qd["product_key"],
                 measure=args.measure or qd["measure"], text=qd["text"])
    if args.without_table or args.without_building:
        case = case.without(tables=tuple(args.without_table), buildings=tuple(args.without_building))
    md = render(case, sources, analyse(case, q))
    out = args.out or REPO_ROOT / "reports" / f"{case.case_id}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(md)
    print(f"(written to {out})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
