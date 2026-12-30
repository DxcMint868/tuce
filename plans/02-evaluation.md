# 02. Evaluate factual accuracy and usefulness

## Steps

- [ ] Independently label the development case and a second manufacturer's filings.
- [x] Exercise missing evidence, conflicting figures and the follow-up budget on regression cases.
- [ ] Test wrong-site matches and conflicting revisions on unseen documents.
- [ ] Compare the agent with a general research assistant under equal conditions.
- [ ] Report raw results and ask an analyst to check the conclusions.

## Cases

### Workspace trials beyond the development case

- **Goertek / Microphones** (indexed permit, PDF pp. 12–13): 356,750,000 to 500,000,000 units/year, a design capacity increase of 143,250,000. No evidence of actual output.
- **Viet Glory / Footwear** (live provincial archive, PDF pp. 15 and 18): the original run withheld a single change. Rechecking the saved evidence with the follow-up logic identified the explanation on p. 15: the 34.6 million pair expansion did not proceed and the request was for 25 million pairs/year. Removing the explanatory note left the case unresolved. Neither figure measures shipments.
- **Luxshare / Headphones** (indexed permit, PDF p. 14): unchanged at 12 million units/year. This is a regression case.

These are observed case results, not a general accuracy estimate. The [verification commands](../README.md#run) check the reviewed source set. Unit tests also cover missing evidence, separate filings, follow-up limits, repeated values and the scope note required for reconciliation.

### Workspace checks (2026-12-30)

- Compared the three saved cases across English, Simplified Chinese and Traditional Chinese. Checked browser language selection for Hong Kong, Taiwan and mainland China, English fallback for Vietnamese, and persistence after an explicit choice. These checks exercised saved outputs; they do not measure translation quality on unseen filings.
- Inspected the maps on Luxshare PDF p. 139 and Goertek p. 48 and the production diagrams on Luxshare p. 21, Goertek p. 14 and Viet Glory p. 21. These are manually indexed figures tied to the reviewed PDF versions.
- Removing Goertek p. 13 withheld the increase. The 29/29 anchors from `tuce verify` belong to the fixed reference case, not an accuracy score for live search.

### Luxshare development run

The full extraction first failed entity validation, then timed out in prompt mode. With automatic page selection and a focused schema prompt, one live compatible run selected printed pages 1, 4–5 and 133–135. It matched 9/9 reviewed product and total values, 9/16 across the complete case (seven other-product values omitted), and both identifiers. All 28 text fragments were present on the cited pages. Successful request usage: 5,708 input and 2,773 output tokens. Offline replay reproduced the scores. Withholding Table 1.1 left capacity unverified. Site coverage remains unresolved. This is a development result, not a held-out estimate.

### Test expectations

| Input | Expected behavior |
| --- | --- |
| Luxshare Nghệ An 2, Table 1.18 | Report 30 lines before and after for headphones/audio components. Cite the transfer note for the explanation. |
| Same project, Table 1.1 | Distinguish unchanged 12 million units/year for this category from site totals of 108,830,000 and 118,329,000 across categories. |
| Only the D9 row | Report the building-level change; leave the site-wide change unresolved. |
| A question about shipments, with only planned capacity available | Request production or shipment records. Do not estimate shipments. |
| Similar company name, different project | Do not merge records without evidence. |
| Two conflicting figures for the same scope and period | Cite both. Check whether one supersedes the other; otherwise flag for review. |

A second candidate in the same document: in Table 1.18, electronic cable lines (“Dây cáp, dây kết nối thiết bị điện tử”) go from D6 40 + D12 80 = 120 to D6 80 + D10 120 + D12 0 = 200. The notes describe these as transfers that keep capacity unchanged (“giữ nguyên công suất”), and Table 1.1 keeps cables at 62,000,000/year. As extracted, the transfers do not reconcile. Label this case before running it.

Keep the [Goertek application](https://datafiles.nghean.gov.vn/nan-ubnd/2916/steeringdocument/Bao_cao_cap_lai_GPMT_Goertek_1762510033-trang.pdf) as a regression case. For a held-out evaluation, choose an unfamiliar manufacturer and independently label the relevant rows and scope before the first run. Keep expected answers out of prompts, indexes and examples. Mark deliberately altered documents as synthetic.

## Fair comparison

First give both systems the same question and source packet to isolate interpretation. Then run a separate discovery test starting with just the company and question. Record available tools, model, source cutoff, time budget, and retrieval failures. Save each output before reviewing it.

For each run, report correct numeric comparisons / attempted comparisons, source-supported claims / factual claims, unresolved questions correctly left open / questions requiring abstention, and missed required findings. Count wrong-entity joins separately. Time the human review from opening the result to checking the final citation.

## Release criteria

Block a demo that invents a citation, confuses planned capacity with actual output, or silently combines different sites. Publish failures and sample sizes alongside successes. Ask the reviewer which follow-up request changed after reading the report. A small benchmark demonstrates behavior on those cases only.
