# 01. Build the first investigation

## Steps

- [ ] Confirm the analyst's question and check the source documents by hand. *Documents checked by hand 2026-12-24 (see Status below); the question has not yet been confirmed with an analyst.*
- [x] Reproduce the two-building comparison from a fixed document set. *Verified 2026-12-24: `python3 -m tuce verify` finds 29/29 citation anchors on their cited pages; the report gives 30 → 30 lines and 12,000,000 → 12,000,000 units/year; withholding Table 1.1 gives “unverified”.*
- [ ] Let the agent select and retrieve evidence for a new question. *In progress (2026-12-24): `tuce extract` has Claude read given pages into facts that code validates and scores against the reviewed corpus. Verified only with a synthetic response and a fake client (35 tests); not yet run against the live model. Page selection and filing search are still manual.*
- [ ] Deliver a reviewable report and replay the investigation locally. *Partly done: the Markdown report renders offline from the fixed corpus, and missing-evidence replays work (`--without-table`, `--without-building`). Not done: tool-action logs and replay of an agent's own search.*

## The question

“Did the revised plan for Luxshare–ICT (Nghệ An) 2 increase annual headphone and audio component capacity?” Start with this historical comparison. A question about current output needs different evidence.

Ask a credit analyst how they checked the last overseas expansion they reviewed, what they could not verify, and which document they asked for next. Treat time savings as a hypothesis until measured.

## First working version

1. Follow the two sources in [the brief](../Tuce.md). Verify the parent–subsidiary link in the HKEX report and the local operator, project ID, and amendment dates in the Vietnamese application. Record page and table references before automating extraction.
2. Save source URLs, retrieval dates, document versions and reviewed excerpts. Keep full PDFs in a local cache. Extract the original Vietnamese product label, site, building, revision, measure, unit, value and source location. Preserve both columns of each comparison. A blank cell is unknown unless the source defines it.
3. Compare like with like in code. For this product, D4 goes from 10 to 0 lines and D9 goes from 20 to 30. Use the transfer note in Table 1.18 to explain why. Check Table 1.1 separately for annual capacity. Line counts alone cannot tell us throughput.
4. Generate a short Markdown answer with the finding, an arithmetic breakdown, original-language evidence, limitations, and the next document to request. Verify the answer before adding a web interface.

## Agent behavior

Given a company, product, site and question, look up candidate filings in HKEX and Vietnamese provincial sources. Select documents by operator and project, not brand alone. Retrieve related rows when a building count changes. If records disagree, seek an amendment or an independent source. If the mismatch remains, show both readings. Stop when the question is answered or the search budget is exhausted.

Record tool actions, source IDs and failure reasons. Replay from saved inputs without network access, distinguishing cached evidence from a fresh search. Use the same pipeline on unfamiliar documents; keep expected answers outside runtime inputs.

## Done when

A reviewer can reproduce each number from its citation, see which claims are unresolved, and identify the next useful question. Removing the capacity table must change the answer to “capacity unverified” even if the line counts remain visible.

## Status (2026-12-24)

Hand check of the sources:

- HKEX interim report 2026, printed p. 302 (PDF p. 303): the subsidiaries table lists “Luxshare-ICT (Nghe An) Limited”, USD180 million, Vietnam, 100.00%. The HKEX report gives no Vietnamese identifier, so the link to the operator rests on the name alone.
- Permit application, printed p. 1 (PDF p. 11): operator “Công ty TNHH Luxshare – ICT (Nghệ An)”, enterprise code 2901993406, project “Luxshare – ICT (Nghệ An) 2”, project code 2010091588. Investment certificate amendments: 31/10/2022 (initial), then 17/10/2023, 27/8/2024, 22/11/2024, 15/05/2025 and 07/8/2025.
- Table 1.1 (printed pp. 4–5, PDF pp. 14–15) compares amendment #3 (with GPMT 12/GPMT-XDMT) to amendment #5. It skips amendment #4 (15/05/2025).
- Table 1.18 (printed pp. 133–135, PDF pp. 143–145) has three columns: approved (ĐTM 386/QĐ-BTNMT and GPMT 12), the adjusted project, and the whole factory after adjustment.

Findings the brief does not mention:

- Table 1.18 numbers its rows 1.1–1.5 and then 1.10–1.12. Rows 1.6–1.9 are absent, so line totals cover only the buildings the table lists.
- “Phụ kiện âm thanh, vỏ tai nghe” in D9 reads 20 lines in the adjusted-project column (with the same 10-line transfer from D4) and 30 lines in the whole-factory column. The case is recorded as a conflict, not resolved.
- Table 1.1 has two headphone-related rows: “Tai nghe/cấu kiện âm thanh” (code 2640) and “Vỏ tai nghe” (code 2610), each 12,000,000 → 12,000,000. Neither is merged with the Table 1.18 label “Phụ kiện âm thanh, vỏ tai nghe”.
- In Table 1.1, the listed rows sum to 108,830,000 before, which matches the printed total. After, they sum to 118,189,000 if two cells printed “60.0000” and “80.0000” are left out. Counting those cells as 60,000 and 80,000 gives the printed 118,329,000. That reading is an interpretation and is not yet stored as a fact.
- Table 1.17 names workshops D4A/D4B/D4C, while Table 1.18 says “D4”. The original labels are kept and not mapped.
