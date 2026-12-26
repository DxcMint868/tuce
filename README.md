# Tuce 實證

Did a factory increase capacity for a specific product, or did it move existing equipment? Tuce is a proposed research agent for Hong Kong credit analysts checking manufacturing claims against Vietnamese filings.

**Start with [the loan example](Tuce.md)** for the problem, evidence and proposed answer.

## Project plans

- [01 · MVP](plans/01-mvp.md) — Reconstruct one factory expansion and cite the original evidence.
- [02 · Evaluation](plans/02-evaluation.md) — Check accuracy, missing evidence and analyst review time.
- [03 · Submission](plans/03-submission.md) — Prepare the Hong Kong AI Agents Challenge entry by 3 January 2027.

## Analyst workspace

With Python 3.11+, Poppler and the [provider settings](#choose-an-extraction-provider) below, run:

```sh
.venv/bin/python -m tuce.workspace
```

Open http://127.0.0.1:8765 and select **New investigation**. Try `Viet Glory` / `Footwear`, `Goertek` / `Microphones` or `Luxshare` / `Headphones`. Click a figure to inspect the original quotation, page context and PDF. Completed investigations live in `.cache/investigations/` on this machine. Opening a saved report makes no model request.

Discovery searches the Nghệ An public permit index and a small catalog of previously identified PDFs. Each result shows its origin. The search considers up to four matching notices, up to four PDFs and six pages per PDF. Use Vietnamese product terms for products outside the English aliases. The workspace compares annual capacity within each filing. Source text matches do not establish whether a revision was implemented. Check the cited columns before relying on the result.

The CLI below reproduces the separate, detailed Luxshare line-transfer comparison from a prepared case.

## Setup

Requires Python 3.11+ and Poppler (`brew install poppler`). The offline CLI requires no additional Python packages. Live investigations require the selected provider's dependencies.

## Run

```sh
python3 -m tuce fetch    # download source PDFs to .cache/raw/ and check their SHA-256
python3 -m tuce verify   # check every citation's verbatim anchors on its cited page
python3 -m tuce report   # write reports/luxshare-nghean-2.md and print it
```

Missing-evidence and other replays:

```sh
python3 -m tuce report --without-table "Bảng 1.1" --out reports/missing-capacity.md
python3 -m tuce report --without-building "Nhà xưởng D4" --out reports/only-d9.md
python3 -m tuce report --product audio_accessories_housings --out reports/accessories.md
python3 -m tuce report --measure shipments --out reports/shipments.md
```

## Choose an extraction provider

Create a Python 3.11+ virtual environment once (`python3 -m venv .venv`). Run `python3 -m tuce fetch` first. Install only the dependency file for the provider you use.

Copy `.env.example` to `.env` in the repository root. Set `TUCE_PROVIDER=openai` or `TUCE_PROVIDER=claude` and fill in the matching settings. Live extraction reads `.env` automatically. CLI flags take precedence over shell variables, then `.env`, then defaults.

**OpenAI-compatible Chat Completions** (no Anthropic account needed):

```sh
.venv/bin/python -m pip install -r requirements-openai.txt
.venv/bin/python -m tuce extract --select-only  # inspect selected pages without a model call
.venv/bin/python -m tuce extract                # live, focused on the requested product and totals
.venv/bin/python -m tuce report --case .cache/extracted/luxshare-nghean-2/case --out reports/live.md
```

Set `OPENAI_MODEL` and `OPENAI_BASE_URL` in `.env`. Tuce appends `/chat/completions`. The default base is `https://api.openai.com/v1`. Use the configured endpoint's `OPENAI_API_KEY` only; leave it empty for a keyless local server. Set `OPENAI_RESPONSE_FORMAT=prompt` for servers without structured outputs.

This path sends layout-preserving page text so text-only models can read it. Strict JSON schema is the default. For servers without structured outputs, add `--response-format prompt` to send the schema as instructions instead. Both modes validate returned JSON locally. There is no automatic retry on a different provider.

**Claude** (default):

```sh
.venv/bin/python -m pip install -r requirements-extract.txt
ant auth login        # or set ANTHROPIC_API_KEY
.venv/bin/python -m tuce extract --provider claude --pages 1,4-5,133-135
```

Claude receives both the PDF pages and text. `--provider`, `--model` and `--base-url` override `TUCE_PROVIDER`, the selected model variable (`ANTHROPIC_MODEL` or `OPENAI_MODEL`) and `OPENAI_BASE_URL`, respectively. `--base-url` is only for compatible endpoints.

**Replay and report** (either provider):

```sh
python3 -m tuce extract --replay .cache/extracted/luxshare-nghean-2/runs/run-<stamp>.json   # offline
python3 -m tuce report --case .cache/extracted/luxshare-nghean-2/case
```

`extract` saves successful runs under `.cache/extracted/`, then prints accepted and rejected facts, the model's notes, and scores for the question plus totals and the full reviewed case. With a compatible endpoint, specifying `--pages` explicitly requests all products on those pages. Plain `report` reads the hand-reviewed data; use `--case` as above to see model results.

`report` runs offline from `corpus/`. `fetch` and `verify` need the PDFs; `.cache/` and `reports/` are git-ignored.

## Test

```sh
python3 -m unittest discover -s tests -t . -v
```

Use `.venv/bin/python` for the compatible server tests. They use a local HTTP stub with synthetic answers and skip without `requirements-openai.txt`. PDF tests need the cached files and Poppler.

## Layout

- `corpus/<case>/`: runtime inputs. `sources.json` (URLs, hashes, page offsets), `facts.json` (reviewed facts with original wording and anchors), `products.json`, `question.json`.
- `benchmarks/<case>/expected.json`: expected answers. Only tests read these.
- `tuce/`: `sources.py` (retrieval), `evidence.py` (loading, withholding evidence), `compare.py` (arithmetic and rules), `citations.py` (anchor checks), `report.py` (Markdown), `extract.py` (Claude request and run records), `ingest.py` (validating model output into facts), `extract_eval.py` (scoring against the reviewed corpus).
- `tests/fixtures/`: synthetic inputs, labelled as such.
