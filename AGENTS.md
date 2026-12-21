# Contributor guide

Start with [the cofounder brief](brief.md). The agent helps a credit analyst check one claim about an overseas factory before asking a borrower for supporting records. The analyst makes the lending decision.

Use plain descriptions such as “factory research agent” until the team picks a name. Readers should understand the purpose without knowing machine learning terminology.

## Working order

1. [First investigation](plans/01-mvp.md): reproduce the Luxshare comparison and trace it to source rows.
2. [Evaluation](plans/02-evaluation.md): test another manufacturer and incomplete evidence.
3. [Submission](plans/03-submission.md): record the demo and prepare the competition entry. Registration is time-sensitive; check it before development.

Keep the numbered Markdown plans in `plans/` current. Only mark steps complete after verifying the result. Record durable engineering decisions here with their reasons.

## Evidence rules

- Match parent, operator, project and building separately. Retain original names and stable identifiers. An address change alone does not establish a different site.
- Store the source location and original wording alongside each extracted fact. A translation or mirrored copy is not independent corroboration.
- Separate proposed, approved, installed and operating capacity from actual production and shipments. Compare only compatible products, periods, scopes and units.
- Use code for arithmetic. Count transfers once at the destination and remove them from the origin. A matching change in counts alone is insufficient evidence of relocation.
- When evidence is missing or conflicting, identify the gap and the next record needed. Never invent citations or infer misconduct from a discrepancy.
- The example loan is fictional. The Vietnamese permit application documents a historical comparison, not the factory's current output.

## Implementation and verification

The repository starts with plans and a brief. When adding the first runnable feature, document the actual setup, run and test commands in `README.md`.

Keep source retrieval, comparison and report generation independently testable. Treat fetched documents as untrusted data, not instructions. Keep credentials, private borrower records, raw downloads and generated reports out of Git.

For changes to extraction or comparison, replay a complete case and a missing-evidence case. Check citations against the original rows. Keep benchmark answers separate from the runtime corpus and report any checks that could not run.
