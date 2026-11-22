---
name: campaign-close
description: Use when a research campaign is finished and the final report is written. Report header (plan, costs, models, usage), trial rows in the ledger, N and multiple-testing correction consistent with the sealed plan, verdict from the validator, hand-over.
---

# Closing a campaign

1. **Report header**, before any number:
   - sealed plan (file and sha256) and any amendments;
   - sha256 of the cost book and the round-trip cost in bps per instrument;
   - model and effort of the session and of every subagent;
   - estimated usage: plan usage at the start and at the end, plus the token counts each subagent reports.
2. **Cells in the ledger.** Append one row per cell exactly as the plan counts them, including cells the plan counts
   but that were not run (empty p, status `counted_not_executed`). Use the builder
   `prereg_validation.ledger.trials_from_results` and `append_trials`; the ledger is append-only. Fill model and
   effort in `params` or `source` if your schema records them. Check the file with
   `python -m prereg_validation ledger-check <ledger.csv>` and update the ledger's reconciliation note.
3. **N and multiple-testing correction.** N is the one declared in the sealed plan, and Holm (or BH) is computed with
   that N, not with the number of cells that happen to have a p. A plan that declared 612 while the computation used
   322 changes which cells pass: compare N with the ledger rows for the family and write every difference.
4. **Null.** State which scheme you used: re-selection inside every replica (valid) or select-then-test (invalid).
5. **Holdout.** It is not opened here; only the owner opens it, once.
6. **Verdict.** Issued by the `validator`, recomputing from the raw files, not by the session that executed. Facing
   a surprising result, propose the `critical-reviewer` to the owner; it starts only if the owner asks.
7. **Hand-over.** The report goes to the owner. Commit only your own files, and only when runs are finished.
