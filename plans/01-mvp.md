# 01. Build the first investigation

## Steps

- [ ] Confirm the analyst's question and check the source documents by hand.
- [ ] Reproduce the two-building comparison from a fixed document set.
- [ ] Let the agent select and retrieve evidence for a new question.
- [ ] Deliver a reviewable report and replay the investigation locally.

## The question

“Did the revised plan for Luxshare–ICT (Nghệ An) 2 increase annual headphone and audio component capacity?” Start with this historical comparison. A question about current output needs different evidence.

Ask a credit analyst how they checked the last overseas expansion they reviewed, what they could not verify, and which document they asked for next. Treat time savings as a hypothesis until measured.

## First working version

1. Follow the two sources in [the brief](../GroundTruth.md). Verify the parent–subsidiary link in the HKEX report and the local operator, project ID, and amendment dates in the Vietnamese application. Record page and table references before automating extraction.
2. Save source URLs, retrieval dates, document versions and reviewed excerpts. Keep full PDFs in a local cache. Extract the original Vietnamese product label, site, building, revision, measure, unit, value and source location. Preserve both columns of each comparison. A blank cell is unknown unless the source defines it.
3. Compare like with like in code. For this product, D4 goes from 10 to 0 lines and D9 goes from 20 to 30. Use the transfer note in Table 1.18 to explain why. Check Table 1.1 separately for annual capacity. Line counts alone cannot tell us throughput.
4. Generate a short Markdown answer with the finding, an arithmetic breakdown, original-language evidence, limitations, and the next document to request. Verify the answer before adding a web interface.

## Agent behavior

Given a company, product, site and question, look up candidate filings in HKEX and Vietnamese provincial sources. Select documents by operator and project, not brand alone. Retrieve related rows when a building count changes. If records disagree, seek an amendment or an independent source. If the mismatch remains, show both readings. Stop when the question is answered or the search budget is exhausted.

Record tool actions, source IDs and failure reasons. Replay from saved inputs without network access, distinguishing cached evidence from a fresh search. Use the same pipeline on unfamiliar documents; keep expected answers outside runtime inputs.

## Done when

A reviewer can reproduce each number from its citation, see which claims are unresolved, and identify the next useful question. Removing the capacity table must change the answer to “capacity unverified” even if the line counts remain visible.