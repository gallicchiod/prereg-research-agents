# Note 1 to plan `french_factors_v1`: replace the uncalibrated sign-flip test by a block bootstrap-t

Note id: `french_factors_v1_note_1`. Written by the proposer on 2026-11-22, after the stage-1 stop recorded in
`BLOCKED.md`, before any test-window row was opened. To be sealed by the executor with
`python -m prereg_validation seal examples/french_factors/note_1.md` before anything below is run; the plan's seal
is re-verified at the same time and at the end of every stage.

> As in the plan: this is a worked example of a method. **It is not investment advice and decides nothing about
> anybody's savings.**

## 1. Precedence and scope

- **Precedence: note 1 > plan.** The plan is `plan.md`, sealed 2026-11-22T08:07:01Z, sha256
  `660f869c3a28a0792adceacf49e318af9043ab88aecf90a6366f5cf10564dcec`; it is not edited.
- **What it fixes:** the test (null and statistic) of plan Sec. 5, used in the power simulation (Sec. 8 step 3), in
  the canaries C2/C3 (Sec. 11) and, if ever reached, at stage 2 (Sec. 7 G2). The cause is the one recorded in
  `BLOCKED.md` (sha256 `66cd0cdbb08b349926722de3f65f7d2b66f3219672fce09960888824b620dd96`): the sign-flip-by-block
  null assumes that the net series is symmetric around zero under H0; a mean-zero momentum series is not (skew,
  crashes), and the size canary C2 caught it (UMD rejection rate above the sealed limit). The plan said that the
  null "preserves the exposure"; it did, but it also imposed a symmetry that H0 does not contain. That is a defect of
  the plan, not of the code.
- **This note is the only amendment.** There will be no note 2 on the method (Sec. 6).
- **Everything not listed in Sec. 4 stands as sealed**: rationale, data and vintage, windows, physical separation of
  the windows, frozen rule and the point statistic `T_f = mean(x_t)`, N = 3 and Holm at 0.05/3, primary effect
  `delta_f`, decay `d_f` (including the RMW time weighting), capture `kappa = 1`, fee book and drag, gate G0/G1/G2 and
  its 60 % threshold, kills K1-K4 and K6-K9, limits (a)-(c), disclaimer, literature.

## 2. Statement on data

No row dated 2005-01 or later has been converted to a number by anybody: the test window and the holdout are
unopened (`BLOCKED.md`). The downloaded vintage of stage 0 is reused as is (same zips, same sha256 as in the stage-0
manifest); nothing is downloaded again. The proposer has read `BLOCKED.md` and the coordinator's summary of it, and
nothing in `out/` or `data/`.

## 3. Not blind: what was seen before this note, and why it is tolerated

**This note is written after a canary failure on the calibration window and after two power figures under the old
null were seen.** Known to the proposer while writing it:

- C2 (size, effect 0): passed for HML and RMW; failed for UMD, rejection rate 0.0330 against the limit 0.0224.
- C3 (planted effect): passed for all three (UMD power 0.998).
- Primary power under the old (sign-flip) null, printed to the run console: HML 5.45 %, RMW 8.2 %. UMD's primary
  power was never computed. No MDE, no secondary scenario, no test-window figure exists from that run.

The amendment is therefore **not blind to the calibration data**. Why that is tolerable here:

- The gate is a **power gate** on the calibration window, not a test of the premium. Nothing about the test window,
  which is the only window a verdict could be about, is known from the run.
- The expected direction of the outcome (NOT EXAMINABLE FOR POWER as the likely outcome, decided by the decay, the
  240-month window and 0.05/3) was written in plan Sec. 8 before any data was opened; the two figures seen agree with
  it and do not suggest a change of effect, window or threshold, and none is made.
- The replacement is dictated by theory (a test that does not assume symmetry), chosen without trying alternatives on
  the data, and it is applied identically to the three factors. The test it replaces was liberal for the skewed
  series; a size-correct test is expected, as a hypothesis, to be no more powerful there, so the change does not
  work in favour of a factor passing the gate.
- The canary thresholds are not relaxed and the stop rule after a second failure is written now (Sec. 6).

What a sceptical reader may still object, and this note does not refute:

- **A second chance is a forking path.** The example had one pre-registered test; it now has two, chosen in sequence.
  The cap at one amendment limits it, it does not remove it.
- **The new test was chosen knowing which canary failed and on which factor**, i.e. knowing that the failure came from
  skewness. Its design is therefore tuned to the failure mode that was observed, not to unknown ones.
- **Knowing that HML and RMW sit far below 60 % under the old test** means that, in practice, the gate is about UMD.
  Someone who wanted UMD to pass could prefer a test that is more powerful for skewed series; the argument above (the
  new test corrects an over-rejection, hence is expected to be less powerful for UMD) is a hypothesis, not a proof.
- **The calibration window is itself not virgin** (limit c of the plan): long-run factor histories were known to
  everybody before the first run.

## 4. Sealed criteria that change, one by one

| # | where in the plan | sealed text (short) | under note 1 |
|---|---|---|---|
| 1 | Sec. 0 `null.type`, Sec. 5 | sign-flip by 12-month blocks, centred at zero | **block bootstrap-t on the 20 yearly block means** (Sec. 5 below) |
| 2 | Sec. 0 `null.n_draws`, Sec. 5 | 9999 | **1999** bootstrap replicas, in the power simulation, in the canaries and at stage 2 (smallest attainable p = 1/2000, below 0.05/3) |
| 3 | Sec. 0 `null.question` | sign-symmetric series with same magnitudes | **"Is the mean net monthly return larger than zero, judged against the sampling variability of the studentised mean of yearly block means, estimated from the window's own blocks without assuming symmetry?"** |
| 4 | Sec. 3 last sentence | procedure in every replica is `mean` | the procedure is the **studentised statistic** `t` of Sec. 5; the reported point statistic stays `T_f = mean(x_t)` |
| 5 | Sec. 8 step 3 | test = exact p of the sign-flip null, 9999 draws | test = exact p of Sec. 5, 1999 replicas, seed `null_seed` drawn inside `simulate` exactly as in Sec. 8 step 2 |
| 6 | Sec. 0 `seeds` | power 11-13, size 21-23, planted 31-33, test 41-43 | **power 111/112/113, size canary 121/122/123, planted canary 131/132/133, test 141/142/143** (HML/RMW/UMD); old seeds are not reused |
| 7 | Sec. 8 step 5 | MDE grid 0.00..1.50 step 0.05 (31 points) | **0.00..1.50 step 0.10 (16 points)**, simulated with the power seed per factor and `n_sims = 2000`; reported only, as before |
| 8 | Sec. 11 / Sec. 13 step 5 order | per factor: C2, C3, then its statistics | **all canaries for all three factors first** (C1, then C2 and C3 for HML, RMW, UMD); only if all pass is any power figure computed. A canary failure therefore no longer leaks power figures |
| 9 | Sec. 9 K5 | canary fails -> whole example INVALID | unchanged in scope (whole example, Sec. 6), and made **final**: no further note |
| 10 | Sec. 0 `recompute_tolerance.test_p_abs` | same seeds -> identical; else \|dp\| <= 0.005 | same seeds -> identical; else **\|dp\| <= 0.01** (Monte-Carlo sd of a p near 0.0167 with 1999 replicas is about 0.003) **and the same Holm decision** |
| 11 | Sec. 11 K3 evidence | loader access log "if written" | the loader's access log (maximum `YYYYMM` converted, per call) is **written in a `finally` block**, so it exists even when a run stops on an exception |
| 12 | output paths | `out/` | the blocked run's outputs are kept unchanged in `out/run1_blocked/` (moved, never deleted); the run under note 1 writes to `out/run2_note1/` (`power_gate.json`, `OUTCOME.md`, `ledger.csv`, access log); the loader's test mode looks for `out/run2_note1/power_gate.json` |

Not changed, explicitly: C2's limit `0.05/3 + 2 * sqrt((0.05/3)(1 - 0.05/3) / 2000)` with `n_sims = 2000`; C3's
`effect = 0.5 * sd(x_cal)` and `>= 99 %`; `n_sims = 2000` for the primary power, the secondary scenario and both
canaries; the bootstrap of the calibration series in Sec. 8 steps 1-2 (block 12, non-circular, 20 blocks); the 60 %
gate at 0.05/3 under `delta_f`; the analytic cross-check (reported).

## 5. The new test

For a 240-month net series `x` (test window, or one synthetic window of the power simulation):

1. **Yearly block means** `b_k = mean(x[12(k-1) : 12k])`, `k = 1..20` (calendar years 2005..2024 in the test window;
   the 20 consecutive 12-month chunks of a synthetic window).
2. **Statistic** `t(b) = mean(b) / (sd(b, ddof=1) / sqrt(20))`. (Since every block has 12 months, `mean(b) = T_f`.)
3. **Reference under H0, imposed by recentring:** each replica draws 20 indices with replacement from `1..20` and
   forms `b* = b[idx] - mean(b)`; the replica statistic is `t(b*)`. This is the percentile-t (bootstrap-t) reference:
   `t(b*) = (mean(b[idx]) - mean(b)) / (sd(b[idx]) / sqrt(20))`.
4. **p** `= (1 + #{t(b*) >= t(b)}) / (1999 + 1)`, one-sided, through
   `nulls.reselection_null(data=b, procedure=t, permute=recentred_block_resample, n_draws=1999, seed=<seed>,
   min_threshold=0.05/3, alternative="greater")`. A vectorised numpy version is allowed only with the unit test of
   plan Sec. 8 step 3 (same p on five fixed series and seeds). A replica with `sd(b*) = 0` (all 20 indices equal;
   probability about 1e-24 per replica) makes the procedure non-finite and `reselection_null` raises: that is a hard
   error, not a skipped replica.

**Why it does not assume symmetry.** The reference distribution is the bootstrap distribution of the studentised
mean of the window's own yearly means: whatever skew they have is carried into the reference. Nothing is flipped.

**Why it should hold its size under skew and within-year dependence.** (i) Within-year dependence and volatility
clustering are kept inside each `b_k`; the bootstrap treats years as the exchangeable units. (ii) Studentising and
bootstrapping the studentised statistic is the textbook correction for skewness: the one-sided error in rejection
probability of the bootstrap-t is of order `1/n` in the number of independent units, against `1/sqrt(n)` for a
normal or Student-t reference and for a symmetric null applied to a skewed statistic (Hall 1992, *The Bootstrap and
Edgeworth Expansion*, Springer, Ch. 3; Efron and Tibshirani 1993, *An Introduction to the Bootstrap*, Chapman & Hall,
Ch. 12). These references are cited for the standard result, not for a figure; the proposer did not reopen them for this note (chapter numbers from the proposer's knowledge, to be checked by the validator). (iii) It uses numpy only and the
toolkit's `reselection_null`, so the replica logic and the exact p are the toolkit's own.

**Known weaknesses, stated now.**

- **Only 20 units.** The `1/n` result is asymptotic; with 20 yearly means and a heavy crash year the bootstrap-t can
  still be liberal (or erratic). This is exactly what C2 checks, and C2 may fail again: then Sec. 6 applies.
- **Independence across years is assumed.** Dependence between years (regimes, momentum's long-run reversals) is not
  modelled; if strong, the size is off in a direction this note cannot sign in advance.
- **Loss of power.** Aggregating to 20 yearly means discards within-year information about the variance, and the
  reference has fat tails with so few units; the test is expected to be less powerful than a correctly sized test on
  240 monthly observations would be.
- **C2 tests the method in a bootstrap world.** The canary draws synthetic windows from the recentred calibration
  series; it checks size on distributions like the calibration window's, not on the true distribution of 2005-2024.
- **Discreteness.** With 20 units there are finitely many resamples; with 1999 replicas this is far below the
  resolution needed at 0.05/3, but it is a property of the test, not a free parameter.

## 6. If a canary fails again

If C2 or C3 fails for **any** factor under note 1, the example closes as **INVALID for a method reason** ("the
declared test is not calibrated for at least one series of the family"), with no further note, no new test and no
new seed. The test window stays unopened. `OUTCOME.md` in `out/run2_note1/` says so and points to the two errata.

**Scope: one failure invalidates all three**, as in the plan's K5. Reason, independent of which factor might fail:
the canary checks the *method*, and the method is one test applied identically to a family that is corrected
jointly (Holm, N = 3); a test shown to be uncalibrated on one member of the family cannot be trusted to be calibrated
on the others merely because their canaries happened to pass, and the Holm correction is only meaningful if all
three p-values come from a valid test. Keeping the plan's scope also avoids choosing a scope after a failure.

## 7. Runtime

Target: **under 5 minutes on one core of an ordinary laptop** for the whole of stage 1 (three factors: C1, C2, C3,
primary and secondary power, 16-point MDE grid, analytic cross-check). Reason: a public worked example has to be run
by users in a few minutes; 43 minutes on 14 cores is not that. The cost now is per synthetic window a 1999 x 20
resample of block means (instead of 9999 sign patterns over 240 months), with `n_sims = 2000` per power figure. The
executor reports the measured runtime and the machine; exceeding the target is reported, it is not a kill and does
not change any parameter.

## 8. The failure stays in the example

`BLOCKED.md` is kept, byte for byte (sha256 above), and renamed by the executor with `git mv` to
`examples/french_factors/ERRATUM_2026-11-22_C2_UMD.md`; the executor checks that the sha256 is unchanged after the
rename. The example README gets a short section, "A canary caught an uncalibrated null before any result was read",
that links this erratum and this note and says, in substance: the sealed sign-flip null was liberal for a skewed
series; the size canary stopped the run on the calibration window; the test window was never opened; one amendment,
written after the failure and declaring what was seen, replaced the test; a second failure would close the example
as INVALID. The README must not reproduce any power figure beyond those already declared in Sec. 3 of this note.
