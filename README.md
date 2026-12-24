# Tuce 實證

Did a factory increase capacity for a specific product, or did it move existing equipment? Tuce is a proposed research agent for Hong Kong credit analysts checking manufacturing claims against Vietnamese filings.

**Start with [the loan example](Tuce.md)** for the problem, evidence and proposed answer.

## Project plans

- [01 · MVP](plans/01-mvp.md) — Reconstruct one factory expansion and cite the original evidence.
- [02 · Evaluation](plans/02-evaluation.md) — Check accuracy, missing evidence and analyst review time.
- [03 · Submission](plans/03-submission.md) — Prepare the Hong Kong AI Agents Challenge entry by 3 January 2027.

Status: the first comparison runs from a fixed, hand-reviewed document set (plan 01, step 2). The agent does not yet search for documents on its own. See [AGENTS.md](AGENTS.md) for contribution and evidence rules.

## Setup

Requires Python 3.11+ (tested with 3.14) and poppler's `pdftotext` (`brew install poppler`). No Python packages to install.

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

`report` runs offline from `corpus/`. `fetch` and `verify` need the PDFs; `.cache/` and `reports/` are git-ignored.

## Test

```sh
python3 -m unittest discover -s tests -t . -v
```

The citation tests skip, with a message, if the PDFs have not been fetched.

## Layout

- `corpus/<case>/`: runtime inputs. `sources.json` (URLs, hashes, page offsets), `facts.json` (reviewed facts with original wording and anchors), `products.json`, `question.json`.
- `benchmarks/<case>/expected.json`: expected answers. Only tests read these.
- `tuce/`: `sources.py` (retrieval), `evidence.py` (loading, withholding evidence), `compare.py` (arithmetic and rules), `citations.py` (anchor checks), `report.py` (Markdown).
