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
import os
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

    from .extract import MODEL, ExtractionError, build_request, call_model, run_record
    from .extract_eval import render as render_score, score
    from .ingest import ingest, product_key
    from .sources import DEFAULT_CACHE

    sources = load_sources(args.case)
    reviewed = load_case(args.case)
    qd = json.loads((args.case / "question.json").read_text(encoding="utf-8"))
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
        selection = None
        if not args.pages:
            from .selection import discover
            try:
                selection = discover(source, qd, DEFAULT_CACHE)
            except (SourceError, OSError) as exc:
                print(f"selection failed: {exc}", file=sys.stderr)
                return 1
            for page, why in selection.items():
                print(f"p. {page}: {why}", file=sys.stderr)
            if args.select_only:
                return 0
        env_file = REPO_ROOT / ".env"
        if env_file.is_file():
            try:
                from dotenv import load_dotenv
            except ImportError:
                print("install python-dotenv in the extraction environment to read .env", file=sys.stderr)
                return 2
            load_dotenv(env_file, override=False, interpolate=False)
        provider = args.provider or os.getenv("TUCE_PROVIDER", "anthropic")
        if provider == "claude":
            provider = "anthropic"
        try:
            pages = list(selection) if selection else parse_pages(args.pages)
            if provider == "openai":
                from . import openai_compat

                model = args.model or os.getenv("OPENAI_MODEL")
                base = args.base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
                fmt = args.response_format or os.getenv("OPENAI_RESPONSE_FORMAT", "json_schema")
                if fmt not in ("json_schema", "prompt"):
                    raise ExtractionError("OPENAI_RESPONSE_FORMAT must be json_schema or prompt")
                product = qd["product_label_vi"] if selection else None
                request = openai_compat.build_request(source, pages, DEFAULT_CACHE, model, fmt, product)
                print(f"extracting printed pages {pages} of {source.id} with {model} ...", file=sys.stderr)
                result = openai_compat.call_model(request, base)
            elif provider == "anthropic":
                if args.base_url or args.response_format:
                    raise ExtractionError("--base-url and --response-format require --provider openai")
                try:
                    import anthropic
                except ImportError as exc:
                    raise ExtractionError("install requirements-extract.txt for Claude") from exc
                model = args.model or os.getenv("ANTHROPIC_MODEL") or MODEL
                request = build_request(source, pages, DEFAULT_CACHE, model)
                print(f"extracting printed pages {pages} of {source.id} with {model} ...", file=sys.stderr)
                try:
                    result = call_model(anthropic.Anthropic(), request)
                except anthropic.APIError as exc:
                    raise ExtractionError(f"model request failed ({type(exc).__name__})") from exc
                except TypeError as exc:
                    if "Could not resolve authentication method" not in str(exc):
                        raise
                    raise ExtractionError("configure ANTHROPIC_API_KEY or select --provider openai") from exc
            else:
                raise ExtractionError("TUCE_PROVIDER must be anthropic, claude or openai")
        except (ExtractionError, SourceError, ValueError) as exc:
            print(f"extraction failed: {exc}", file=sys.stderr)
            return 1
        run = run_record(source, pages, request, result, provider)
        if selection:
            run["page_selection"] = selection
            if provider == "openai":
                run["target_product"] = product
        stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S%f")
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
    qd["product_key"] = product_key(qd["product_label_vi"])
    (case_dir / "question.json").write_text(json.dumps(qd, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"\naccepted {len(ing.facts)} facts, rejected {len(ing.rejected)}")
    for r in ing.rejected:
        print(f"  REJECTED {r['item']}: {r['reason']}")
    for n in ing.notes:
        print(f"  NOTE {n}")
    extracted = ing.to_case(reviewed.case_id)
    focus = score(extracted, reviewed, product=qd["product_label_vi"])
    print(f"\nQuestion product + printed totals matched: {focus.matched}/{focus.reviewed}")
    print("Full case: " + render_score(score(extracted, reviewed)))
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
    e = sub.add_parser("extract", help="extract permit facts with a model, then score them")
    e.add_argument("--provider", choices=("anthropic", "claude", "openai"),
                   help="overrides TUCE_PROVIDER (default: anthropic)")
    e.add_argument("--model", help="override ANTHROPIC_MODEL or OPENAI_MODEL")
    e.add_argument("--base-url", help="OpenAI-compatible API root including /v1 (OPENAI_BASE_URL)")
    e.add_argument("--response-format", choices=("json_schema", "prompt"),
                   help="OpenAI-compatible output: strict json_schema (default) or schema in prompt")
    e.add_argument("--case", type=Path, default=DEFAULT_CASE)
    mode = e.add_mutually_exclusive_group()
    mode.add_argument("--pages", help="override automatic selection, e.g. 1,4-5,133-135")
    mode.add_argument("--select-only", action="store_true", help="show candidate pages without a model request")
    e.add_argument("--source", help="source id (default: the case's Vietnamese document)")
    mode.add_argument("--replay", type=Path, help="re-ingest a saved run instead of calling the API")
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
