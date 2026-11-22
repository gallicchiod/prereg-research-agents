---
name: stage-cycle
description: Use for EVERY stage of a multi-stage research or modelling pipeline (data, inputs, labels, models, selection, entry and exit, sizing, final judgement). Cycle A research, B analysis with a pre-written measure, C report and STOP, D integration, E clean recomputation; critical review at the end of the stage and before integrating.
---

# Stage cycle

Your project has a plan that lists the stages in order. Read it before starting and check that the stage is the next
one. A request that contradicts the plan is reported to the owner before starting. If the plan says money is judged
only at the last stage, no intermediate stage is rejected or promoted for profit.

## Who does what

The coordinating session coordinates and does not write code. Phase A: `proposer`. Code and runs: `executor`.
Recomputation and bit-level comparison: `validator`. Documentation: `archivist`. Conformity to the plan:
`critical-reviewer`. Wide reads are done by cheaper agents.

## Layout

- Research of each stage lives in `research/s<NN>_<name>/`; only what is integrated and approved goes in the
  production tree (`pipeline/s<NN>_<name>/`).
- Every stage saves its output with a **manifest**: fingerprint of input data, code commit, parameters. The next
  stage restarts without recomputing what did not change.
- Moves are done with `git mv`, tests and numbers bit-identical before and after, **no bridge files** with the old
  names. What does not enter the stages goes to `research/archive/` with the date.

## One stop per stage

The single stop is at the end of phase C. Inside the stage nothing is asked: small doubts are decided with the most
prudent option consistent with the plan and written in the plan's "decisions taken autonomously"; what needs the
owner (purchases, the final exam, the confirmation set, orders, deletions, commands a hook blocks) goes in the owner's
to-do list and work continues with the rest. Usage is reported in every report. The status box at the top of the plan
is updated at every step (stage and phase, what is running, last decision).

## A. Research

Look up documentation and literature on how this stage is best done for your purpose. Catalogue the reasonable
engineering options; for each: why it might work, cost (compute and tokens), risks (look-ahead, overfitting, power).
Decide whether a pre-sweep, a post-sweep or both are needed. Done by the `proposer`; output
`research/s<NN>_<name>/A_RESEARCH.md` with sources (URL and date).

## B. Analysis on real data

- **The right measure for the stage's purpose**, and the **fixed stand-in for the next stage**, are written and
  committed BEFORE the numbers (skill `sealed-plan`).
- Development folds with advancing windows and an embargo (`prereg_validation.walkforward`); the final exam and the
  confirmation stay closed.
- Every measure is compared with chance: shuffled labels or random columns, **with the same number of
  configurations**, with re-selection inside each replica (`prereg_validation.nulls`).
- Before launching: skill `run-launch` (cost check green first). Input columns are causal: skill `causal-audit`.
- Every configuration tried goes into the ledger (skill `cumulative-holm` for the cumulative N).
- The `validator` recomputes with its own code at every phase.

## C. Report and decision: STOP

- A short report `research/s<NN>_<name>/C_REPORT.md`: options, numbers, proposal; at most 15 plain-language lines
  up front, acronyms explained.
- **At the top, the `critical-reviewer` verdict** on conformity to the plan (CONFORMANT / NON-CONFORMANT): stage
  order, no money before the last stage, right measures written first, stops respected, documentation updated.
- The owner decides. Nothing is integrated without their go.

## After "option X, go": no further stops

1. Fine optimisation of the chosen option (sweep, research level).
2. `critical-reviewer` before integration.
3. Integration (`pipeline/s<NN>_<name>/`): input and output schemas, output manifest, tests with a known answer,
   causality audit, cost check. Written by the `executor`.
4. Clean regeneration of the stage from scratch.
5. The `validator` recomputes and the phase-B numbers must match; if not, the stage is not closed.
6. Documentation updated; then phases A and B of the next stage, up to its stop.

## At the end of every phase

The `archivist` updates README, the project map and the plan (stage status, decisions with their reasons, open
items). **Returns to earlier stages:** at most two per stage, declared in the plan with the reason; every pass counts
in the ledger.
