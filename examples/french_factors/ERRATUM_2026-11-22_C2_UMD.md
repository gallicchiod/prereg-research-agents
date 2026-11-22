# BLOCKED at stage 1: kill K5 (canary C2 failed for UMD)

Executor, 2026-11-22. Facts only; no result of the example was produced and none is interpreted here.

- Plan: `plan.md`, sealed (seal verified at the start of the run). Fee book: identical to plan Sec. 6.
- Stage 0 completed: three zips downloaded once, manifest written before parsing (`out/manifest.json`, git-ignored).
- Stage 1 ran the factors in the order HML, RMW, UMD, each with C2 and C3 first (plan Sec. 11, Sec. 13 step 5).
  - HML: C2 and C3 passed (the run went on to compute its statistics).
  - RMW: C2 and C3 passed (same).
  - UMD: **C2 failed.** Size canary (effect 0, seed 23, 2000 simulations, threshold 0.05/3): rejection rate 0.0330
    against the plan's limit 0.0224 (0.05/3 + 2 standard errors). C3 passed (power 0.998).
- By kill K5 the example is INVALID and no numbers are produced. The run stopped with an exception before
  `power_gate.json`, `OUTCOME.md`, the ledger rows and `RESULT_STAGE1.md` were written; the HML and RMW statistics were
  not saved. The test window was never loaded; the maximum month ever converted to a number in this run is before 2005-01
  (the loader's access log is `out/access_log.json` only if written; it was not, because of the exception).
- Nothing was re-run, no seed was changed, no threshold was relaxed, no line of the plan or of the canary was edited.

## Where the defect is (for the supervisor, not a decision)

The plan's C2 uses the sign-flip-by-block null on a bootstrap of the recentred calibration series. That series is
mean-zero but not sign-symmetric (momentum is strongly skewed with crashes), and the sign-flip null assumes symmetry
around zero. A rejection rate of 0.033 at nominal 0.0167 is about five Monte-Carlo standard errors above nominal; the
code path was checked against `nulls.reselection_null` on five series and seeds (same p), so this is a property of the
declared null on this series, not an arithmetic slip. Whether it is a defect of the plan (a null not calibrated for a
skewed series) is for the proposer and the validator to say; any change is a new, separately sealed note.

## Not delivered because of the stop

`RESULT_STAGE1.md`, `result_stage1.json` (the README of the example lists them; they are produced by
`run_example.py` when it completes), `out/power_gate.json`, `out/OUTCOME.md`, `out/ledger.csv`.

Runtime before the stop: about 43 minutes on 14 cores (the plan's 20-minute guideline was exceeded: the full-null
simulation is 9999 draws per replica and 2000 replicas per power figure, plus the 31-point MDE grid).
