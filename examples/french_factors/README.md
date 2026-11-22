# French factors example: a replication, stopped by its canaries before the power gate

> This is a worked example of a method. It is not investment advice, it is not a recommendation to buy, hold or sell
> any fund, and it decides nothing about anybody's savings.

**What it is.** A *replication on already-studied, already-published data*, not a discovery. The question: does a
constant tilt towards value (HML), profitability (RMW) or momentum (UMD) still pay over 2005-2024, net of the fee
difference between a factor ETF and a broad ETF, after publication? The whole method is applied to it: the plan
(`plan.md`) is sealed before any return is downloaded; power is computed first, on a calibration window (everything
before 2005) that is physically separated from the test window; and **if the declared effect cannot be detected with
at least 60 % power at the corrected threshold, the test window is never loaded** and the outcome reads
"NOT EXAMINABLE FOR POWER". (What actually happened in the run recorded here is in the section "A canary caught an
uncalibrated null before any result was read" below.)

## A canary caught an uncalibrated null before any result was read

The sealed plan used a sign-flip-by-block null. That null assumes the net series is symmetric around zero under the
null hypothesis; a mean-zero momentum series is skewed, so the null was liberal for it. The size canary C2 (run on bootstrap samples of the calibration window; under the plan's order HML's and RMW's power under the old null had already been printed to the console, UMD's was never computed) stopped the run: the UMD rejection rate was above the sealed
limit. The failure is kept byte for byte in [`ERRATUM_2026-11-22_C2_UMD.md`](ERRATUM_2026-11-22_C2_UMD.md); the first run's stage-1 code is archived, unchanged, in `run1_archive/stage1_signflip_run1.py` (not imported by anything) so the erratum can be re-examined. The test
window was never opened.

One amendment, [`note_1.md`](note_1.md), was written after the failure and declares what had been seen (two power
figures under the old null, printed to the console of a run that was then declared INVALID, never written to any output of that run (a copy of the console text, saved afterwards, is in the git-ignored `out/run1_blocked/console.log`), and the C2/C3 results). The amendment is therefore not blind to the calibration data (note 1 Sec. 3). It replaces the test by a
block bootstrap-t on the 20 yearly block means, moves all canaries before any power figure, and declares that a second
canary failure closes the example as INVALID, with no further note. Under note 1 both the size canary C2 and the planted canary C3 failed for RMW and UMD (HML passed both), so the example is closed **INVALID for a method reason**: the declared test is not calibrated for at least one series of the
family. `RESULT_STAGE1.md` has the canary rates per factor against their limits; no power figure was computed under
note 1 and the test window is still unopened. This is a statement about the method on these series, nothing about the
premia or any fund. What a reader learns: neither declared test held its size on 20 yearly units of skewed monthly factor returns, and the sealed rule forbade a third attempt. The runtime target of note 1 (under 5 minutes on one core) was not measured on one core (77 s with 14 workers). The first run's outputs are kept unchanged in `out/run1_blocked/` (git-ignored; present only on the machine that ran the example); the second run is in
`out/run2_note1/`.

## The three limits (binding, from the plan)

1. **Long-short vs long-only.** HML, RMW and UMD are zero-investment long-short portfolios; factor ETFs are long-only
   and capture only part of the premium. Capture is set to 1.0, an optimistic upper bound, not an estimate.
2. **Different histories.** The series start in 1926 (HML), 1927 (UMD) and 1963 (RMW): the three calibration windows
   are not comparable.
3. **The period is not virgin.** Factor returns for 2005-2024 are widely published and discussed, so the protection a
   sealed plan gives against fitting to known outcomes is weaker than on unseen data. The literature-wide number of
   trials on these factors is far larger than the 3 counted here.

## Data and licence

The Kenneth R. French Data Library carries no redistribution licence, so **nothing is bundled**. `run_example.py`
downloads the three zip files over https at run time (generic User-Agent, no personal data) into `data/`, once, and
records URL, UTC time, HTTP status and sha256 of each zip and member in `out/manifest.json` before anything is parsed.
Later runs reuse the local copy and fail if a file differs from the manifest: a re-download is a new vintage and needs
a new sealed note. `data/` and `out/` are git-ignored; committed files hold only aggregates.

## Files

| file | role |
|---|---|
| `plan.md`, `plan.md.seal.json` | the sealed plan and its seal |
| `note_1.md`, `note_1.md.seal.json` | the only amendment (precedence: note 1 over the plan) and its seal |
| `ERRATUM_2026-11-22_C2_UMD.md` | the record of the first stop, unchanged |
| `costs_factor_etf.json` | single source of the fund fees (own schema `fund_fee_book_v1`; the toolkit's futures schema does not fit) |
| `fund_fees.py` | fee-book loader and fail-closed validator |
| `french_data.py` | download step and the two-mode loader (`calibration` / `test`) with an access log |
| `stage1.py` | the bootstrap-t test of note 1 (vectorised, same p as the toolkit's `reselection_null`), power simulation, canaries C2 and C3, MDE80, cross-check |
| `synthetic_layout.py` | synthetic files in the library's layout, for tests and for the loader poison canary C1 |
| `run_example.py` | one command for stages 0 and 1 |
| `RESULT_STAGE1.md`, `result_stage1.json` | committed aggregates of stage 1 (no monthly rows) |
| `RUN_NOTES_STAGE1.md` | facts from the run day (issuer pages, description-page sentences) |

## Run

```bash
python examples/french_factors/run_example.py      # needs network the first time; about 80 s on 14 cores
python -m pytest tests/test_french_factors.py      # offline, synthetic fixtures only
```

The loader refuses `test` mode unless `out/run2_note1/power_gate.json` exists, its hash is in the manifest, the factor is marked
examinable and a validator's agreement file exists. `run_example.py` does not run stage 2.

## Reading the outcome

* When all canaries pass, `RESULT_STAGE1.md` has, per factor: calibration months, mean and sd of the monthly return, the fee drag, the
  declared decay, the declared effect (mean x (1 - decay) - drag), simulated power with its Wilson interval, the
  undecayed scenario (reported only), the minimum detectable effect at 80 % power, and an analytic cross-check. In the recorded run it has only the canary table.
  Canaries C1 (loader never converts a row it should not), C2 (at zero effect it rejects no more often than 0.05/3 plus two Monte-Carlo standard errors) and C3
  (it sees a large planted effect) are listed; under note 1 they are all computed before any power figure.
* Outcome **A**: all canaries pass and no factor reaches 60 % power. `OUTCOME.md` says "NOT EXAMINABLE FOR POWER".
* Outcome **B**: all canaries pass and some factor reaches 60 %; stage 2 waits for an independent recomputation.
* Outcome **INVALID (method reason)**: a canary failed under note 1 (this is what the recorded run gave); no power
  figure exists and the example is closed.

**What "NOT EXAMINABLE FOR POWER" means:** with 240 monthly observations and the 0.05/3 threshold, this procedure
cannot tell the declared (decayed, net) effect from zero with adequate probability.
**What it does not mean:** that the premium does not exist, that it is small, or anything about any fund. It is not a
negative result about finance; it is a statement about the resolving power of one test on one window.
