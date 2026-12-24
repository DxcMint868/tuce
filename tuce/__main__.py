"""Command line: fetch sources, verify citations, write a report.

    python3 -m tuce fetch  [--case DIR]
    python3 -m tuce verify [--case DIR]
    python3 -m tuce report [--case DIR] [--product KEY] [--measure M]
                           [--without-table T] [--without-building B] [--out FILE]
    python3 -m tuce extract [--case DIR] --pages 1,4-5,133-135 [--source ID] [--replay RUN]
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
EXTRACT_ROOT = REPO_ROOT / ".cache" / "extracted"


def parse_pages(spec: str) -> list[int]:
    pages: list[int] = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        pages.extend(range(int(a), int(b or a) + 1))
    return pages


def cmd_extract(args) -> int:
    import datetime as dt

    from .extract import ExtractionError, build_request, call_model, run_record
    from .extract_eval import render as render_score, score
    from .ingest import ingest, product_key
    from .sources import DEFAULT_CACHE

    sources = load_sources(args.case)
    reviewed = load_case(args.case)
    out_dir = EXTRACT_ROOT / reviewed.case_id
    if args.replay:
        run = json.loads(args.replay.read_text(encoding="utf-8"))
        source = sources[run["source_id"]]
        if run["source_sha256"] != source.sha256:
            print(f"run was made on a different version of {source.id}", file=sys.stderr)
            return 1
        print(f"replaying {args.replay} (cached model output, no network)")
    else:
        source = sources[args.source] if args.source else next(s for s in sources.values() if s.language == "vi")
        if not args.pages:
            print("--pages is required unless --replay is given", file=sys.stderr)
            return 2
        try:
            import anthropic
        except ImportError:
            print("extraction needs the Anthropic SDK: uv venv && uv pip install -r requirements-extract.txt, "
                  "then run with .venv/bin/python", file=sys.stderr)
            return 2
        pages = parse_pages(args.pages)
        request = build_request(source, pages, DEFAULT_CACHE)
        print(f"extracting printed pages {pages} of {source.id} with {request['model']} ...", file=sys.stderr)
        try:
            result = call_model(anthropic.Anthropic(), request)
        except ExtractionError as exc:
            print(f"extraction failed: {exc}", file=sys.stderr)
            return 1
        except anthropic.APIError as exc:
            print(f"API error: {exc}", file=sys.stderr)
            return 1
        run = run_record(source, pages, request, result)
        stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        run_path = out_dir / "runs" / f"run-{stamp}.json"
        run_path.parent.mkdir(parents=True, exist_ok=True)
        run_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"saved run to {run_path} (model {run['model']}, request {run['request_id']})")

    ing = ingest(run["output"], source, DEFAULT_CACHE)
    case_dir = out_dir / "case"
    case_dir.mkdir(parents=True, exist_ok=True)
    project_id = next((e["identifiers"].get("vn_investment_project_code") for e in ing.entities
                       if e["role"] == "project"), None)
    (case_dir / "sources.json").write_text((args.case / "sources.json").read_text(encoding="utf-8"), encoding="utf-8")
    (case_dir / "facts.json").write_text(json.dumps(ing.facts_json(reviewed.case_id, source, project_id),
                                                    ensure_ascii=False, indent=1), encoding="utf-8")
    (case_dir / "products.json").write_text(json.dumps({"products": ing.products}, ensure_ascii=False, indent=1),
                                            encoding="utf-8")
    qd = json.loads((args.case / "question.json").read_text(encoding="utf-8"))
    qd["product_key"] = product_key(qd["product_label_vi"])
    (case_dir / "question.json").write_text(json.dumps(qd, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\naccepted {len(ing.facts)} facts, rejected {len(ing.rejected)}")
    for r in ing.rejected:
        print(f"  REJECTED {r['item']}: {r['reason']}")
    for n in ing.notes:
        print(f"  NOTE {n}")
    print("\n" + render_score(score(ing.to_case(reviewed.case_id), reviewed)))
    print(f"\nextracted case written to {case_dir}; report it with:\n  python3 -m tuce report --case {case_dir}")
    return 0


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
    e = sub.add_parser("extract", help="read permit pages with Claude into facts, then score them")
    e.add_argument("--case", type=Path, default=DEFAULT_CASE)
    e.add_argument("--pages", help="printed pages, e.g. 1,4-5,133-135")
    e.add_argument("--source", help="source id (default: the case's Vietnamese document)")
    e.add_argument("--replay", type=Path, help="re-ingest a saved run instead of calling the API")
    args = p.parse_args(argv)
    if args.cmd == "extract":
        return cmd_extract(args)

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
