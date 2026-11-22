---
name: sealed-plan
description: Use when writing a new research plan (pre-registration), an amendment or a clarification note to an already-sealed plan, before any data. Eleven fields, exact N, power, null, costs, causal entry, kill, duplicates, sha256 seal with UTC time; precedence notes written before data.
---

# Sealed plan

A new idea starts only from a sealed plan. The plan is written by the `proposer`, never by the session that will
execute it.

1. **Before writing.** Check your mandate and caps (if your project sets any), the registry of closed or falsified
   ideas near this one, and the trials already made on the same instrument (skill `cumulative-holm`). A closed idea
   reopens only with a new economic reason approved by the owner.
2. **Fields**, each one explicit:
   - **Economic rationale:** who pays the premium and why do they keep paying it (at most five lines).
   - **Universe, data, granularity, windows:** discovery, out-of-sample, holdout start.
   - **Frozen rules** or a declared grid with its cells counted.
   - **Exact N:** every cell, variant, horizon and grid point, including those the plan counts but might not run.
     This is the N the close-out will use for Holm or BH.
   - **Power** against the effect from the literature, at the rank-1 threshold of the family: below 60 % the plan is
     not written. Tool: `prereg_validation.power`.
   - **Null** that preserves the exposure, with re-selection inside every replica (never select-then-test), and
     `n_draws` such that `1/(n_draws+1)` is below the rank-1 threshold.
   - **Costs** from the single cost book only, fail closed. If the measure is in money, the break-even is on the
     realised amplitude, not the nominal one.
   - **Gate, voice by voice:** each gate says what it is measured on (entries, sides, months) with no interpretative
     margin.
   - **Execution causality:** for each rule, when is the decision born and what is the first admissible price
     (`close[j]` or `open[j+1]`, never `open[j]`); external data with the time at which it was known.
   - **Kill criteria**, written first, and the windows. The holdout is opened only by the owner, once.
   - **Duplicate check** against the registry, with the reason this is not the same hypothesis.
3. **Seal.** `python -m prereg_validation seal <plan.md>` writes `<plan>.seal.json` (sha256 and UTC time). From then
   on the file is not touched; an edit makes the run INVALID (`verify` fails). An existing seal is never overwritten.
4. **Notes and amendments after the seal.** Only before opening the data they touch. Each note is a new file that
   declares its precedence (note k > ... > plan), what it fixes, that no data has been opened, and which sealed
   criteria it changes, one by one. Seal the note with its own sha256 and time, and re-verify the older seals. A
   change to a sealed criterion also goes on the owner's list.
5. **No number in the plan** that comes from the data the plan will be judged on. If a number is needed, write it as a
   hypothesis to verify.
