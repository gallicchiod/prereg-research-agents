# Plan: does a factor tilt (value, profitability/quality, momentum) still pay over 2005-2024, net of factor-ETF fees and after publication?

Plan id: `french_factors_v1`. Type: **REPLICATION on already-studied, already-published data** (not a discovery).
Written by the proposer on 2026-11-22, before any return file was downloaded or read. The proposer did not download,
open or look up any factor return for any window. To be sealed by the executor with
`python -m prereg_validation seal examples/french_factors/plan.md` before stage 0. From the seal on, this file is
never edited; a change is a new, separately sealed note (skill `sealed-plan`, point 4).

> **This is a worked example of a method. It is not investment advice, it is not a recommendation to buy, hold or
> sell any fund, and it decides nothing about anybody's savings.** Whatever the outcome, it says something about one
> statistical procedure on one public data set, under the assumptions written below, and nothing more.

## 0. Machine fields

```json
{
  "id": "french_factors_v1",
  "title": "Factor tilt (HML, RMW, UMD) net of factor-ETF fee difference, post-publication decay, US 2005-01..2024-12",
  "mandate": "owner mandate: second worked example of the toolkit, free public data, replication, power first",
  "family": "us_equity_factor_premia_replication",
  "keywords": ["value", "HML", "profitability", "quality", "RMW", "momentum", "UMD", "Mom", "factor ETF",
               "post-publication decay", "replication", "Kenneth French data library", "power gate"],
  "family_fdr_n": 3,
  "family_fdr_list": ["P1: HML net mean > 0", "P2: RMW net mean > 0", "P3: UMD net mean > 0"],
  "alpha_family": 0.05,
  "correction": "Holm step-down, one-sided; rank-1 threshold 0.05/3",
  "cumulative_n": 3,
  "cumulative_n_note": "the example ledger starts empty; the cumulative perimeter is this family only",
  "gate_type": "confirmation",
  "literature_effect": "McLean and Pontiff (2016, J. Finance 71(1), p. 5 abstract and p. 7 Sec. C): long-short portfolio returns are 26% lower out-of-sample and 58% lower post-publication than in-sample (average over 97 predictors)",
  "effect_sought": "per factor f: delta_f = m_f * (1 - d_f) * kappa - c_f, with m_f = calibration-window mean monthly factor return, d_f = declared decay (Sec. 8), kappa = 1.0 (optimistic capture), c_f = monthly fee drag from the fee book",
  "mde80": "computed at stage 1 from the calibration window only (reported, not a gate)",
  "power_mde80_pct": "computed at stage 1 from the calibration window only; gate: power >= 60% at 0.05/3 under delta_f",
  "universe": "US equity long-short factors of the Kenneth R. French Data Library: HML, RMW (2x3), Mom (UMD)",
  "granularity": "monthly",
  "windows": {
    "discovery": "none (replication). Calibration window: series start .. 2004-12 (HML 1926-07, RMW 1963-07, UMD 1927-01)",
    "oos": "test window 2005-01 .. 2024-12 (240 months), loaded only for factors that pass the power gate",
    "holdout_start": "2025-01 (never read by anybody in this example)"
  },
  "data": [
    {"catalog_id": "french:F-F_Research_Data_Factors_CSV.zip", "column": "HML", "sha256": "recorded at download (stage 0)", "required": true},
    {"catalog_id": "french:F-F_Research_Data_5_Factors_2x3_CSV.zip", "column": "RMW", "sha256": "recorded at download (stage 0)", "required": true},
    {"catalog_id": "french:F-F_Momentum_Factor_CSV.zip", "column": "Mom", "sha256": "recorded at download (stage 0)", "required": true}
  ],
  "cost_book": "examples/french_factors/costs_factor_etf.json (schema fund_fee_book_v1, Sec. 6; NOT cost_book_v1)",
  "cost_missing_policy": "FAIL_CLOSED",
  "null": {
    "type": "sign-flip by 12-month blocks (calendar years in the test window), centred at zero, on net monthly returns",
    "preserves_exposure": true,
    "n_draws": 9999,
    "question": "is the mean net monthly return of a constant one-unit factor tilt larger than a sign-symmetric series with the same monthly magnitudes and the same within-year dependence would give by chance?"
  },
  "power_simulation": {"method": "moving-block bootstrap of the recentred calibration series, block 12, non-circular", "n_sims": 2000, "n": 240},
  "seeds": {"power": {"HML": 11, "RMW": 12, "UMD": 13}, "size_canary": {"HML": 21, "RMW": 22, "UMD": 23},
            "planted_canary": {"HML": 31, "RMW": 32, "UMD": 33}, "test_null": {"HML": 41, "RMW": 42, "UMD": 43}},
  "kills": ["K1 power < 60% -> factor NOT EXAMINABLE FOR POWER, test window never loaded for it",
            "K2 delta_f <= 0 -> factor NOT EXAMINABLE FOR POWER",
            "K3 any row dated >= 2005-01 parsed before power_gate.json exists -> whole example INVALID",
            "K4 any row dated >= 2025-01 parsed at any time -> whole example INVALID",
            "K5 a canary fails -> whole example INVALID",
            "K6 fee book missing or invalid -> FAIL CLOSED, nothing runs",
            "K7 examinable factor, test-window net mean <= 0 -> FALSIFIED for that factor",
            "K8 examinable factor, Holm-adjusted p > 0.05 -> FALSIFIED at the declared effect for that factor"],
  "duplicates_checked": [{"registry": "examples/synthetic_momentum (the only other plan in this toolkit)",
                          "why_different": "synthetic intraday timing rule on a fictitious future; this is a static monthly tilt on real public factor returns, replication"}],
  "recompute_tolerance": {"calibration_moments_abs": 1e-9, "fee_drag_abs": 1e-12, "power_pp_abs": 3.0,
                          "gate_side": "must agree; on disagreement the factor is NOT EXAMINABLE",
                          "test_p_abs": "identical when the same seeds are used; else |dp| <= 0.005 and same Holm decision"},
  "canary_required": true,
  "holdout_read_policy": "never_by_executor",
  "test_window_read_policy": "only after power_gate.json is written, sha256-recorded, and the validator's stage-1 recomputation agrees; only for factors that passed",
  "not_investment_advice": true
}
```

## 1. Economic rationale

Who pays: for value, investors who overpay for growth/glamour stocks (behavioural) or who refuse distress risk
(risk-based); for profitability, investors who underweight the future earnings of dull, profitable firms; for
momentum, investors who under-react to news and then chase it. Why they would keep paying after publication: limits
to arbitrage (short-sale costs, noise-trader risk, career risk of long drawdowns, crashes in momentum), and, in the
risk-based reading, a premium that is compensation and need not disappear. McLean and Pontiff (2016) find partial,
not total, decay after publication: the question is whether what is left survives fees in a 20-year window.

## 2. Universe, data, granularity, windows

**Source.** Kenneth R. French Data Library, `https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html`,
consulted 2026-11-22. Files (CSV links on that page, relative `ftp/` path, verified on 2026-11-22):

| hypothesis | file (zip) | column | monthly series start (description page, 2026-11-22) |
|---|---|---|---|
| P1 value | `ftp/F-F_Research_Data_Factors_CSV.zip` | `HML` | July 1926 (`Data_Library/f-f_factors.html`) |
| P2 profitability | `ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip` | `RMW` | July 1963 (`Data_Library/f-f_5_factors_2x3.html`) |
| P3 momentum | `ftp/F-F_Momentum_Factor_CSV.zip` | `Mom` (called UMD below) | January 1927 (`Data_Library/det_mom_factor.html`) |

The pages stated, on 2026-11-22, that the monthly series run to September 2026. Values are percent per month.

**Redistribution.** The library page carries only the line "Copyright Eugene F. Fama and Kenneth R. French" and no
licence, terms of use or redistribution permission (description pages: none either). Therefore the example
**downloads at run time and never bundles** the files: the download folder `examples/french_factors/data/` and the
output folder `examples/french_factors/out/` are added to `.gitignore` before the first download. Nothing derived
row by row from the files is committed either; only aggregates (means, power, p-values) appear in outputs.

**Vintage.** The library states that it reconstructs the full history every month and that historical returns can
change (for example after CRSP revisions; it also lists method changes, e.g. operating profitability revised in
August 2018, CRSP CIZ format after December 2024). The vintage used is the one downloaded at stage 0: URL, UTC time,
HTTP status, zip sha256, member file names and member sha256 go into `out/manifest.json` before any parsing. The
files are downloaded **once**; every later step reads the local copy; a missing or changed file is a hard error, and
a re-download is not a fix (it is a new vintage and needs a new sealed note).

**Parsing.** Each CSV has text header lines, then a monthly table whose first field is a six-digit `YYYYMM`, then a
blank line and an annual table. The monthly table is the first contiguous block of lines whose first field matches
`^\d{6}$`; the annual table is ignored. Column names are stripped of spaces. Missing-value codes (`-99.99`, `-999`)
or a gap in the month sequence are hard errors.

**Windows (fixed, calendar-deterministic).**

| window | HML | RMW | UMD | use |
|---|---|---|---|---|
| calibration | 1926-07..2004-12 (942 months) | 1963-07..2004-12 (498 months) | 1927-01..2004-12 (936 months) | all power inputs; nothing else |
| test | 2005-01..2024-12 (240) | same | same | only for factors that passed the gate |
| holdout | from 2025-01 | same | same | never read in this example |

Month counts are calendar arithmetic; the executor asserts them.

**Physical separation.** The loader has two modes. `calibration` mode parses rows strictly before `200501` and stops
reading at the first row `>= 200501` without converting it to a number. `test` mode raises unless
`out/power_gate.json` exists, its sha256 is in the manifest, the factor is marked `examinable: true` in it, and the
validator's stage-1 agreement file exists; it then returns only rows `200501..202412` for that factor's column. No
mode ever converts a row `>= 202501`. The sha256 of a zip is computed on bytes, without parsing.

## 3. Frozen rules

No grid, no parameter, no selection. For each factor f and each month t:

- gross tilt return `F_t` = the library's factor return for month t (percent), with capture `kappa = 1.0`;
- net tilt return `x_t = kappa * F_t - c_f`, with `c_f` the monthly fee drag from the fee book (Sec. 6);
- statistic `T_f = mean(x_t)` over the window (arithmetic mean, percent per month), one-sided, alternative "greater".

The "tilt" is read as: hold the factor fund instead of the broad fund; with `kappa = 1` the excess return of the
tilt is the full academic long-short factor return minus the fee difference. No beta adjustment, no timing, no
rebalancing choice of our own (the library's construction is taken as given). Because there is no selection, the
re-selection requirement of the toolkit is trivially met: the procedure in every null replica is `mean`.

## 4. FDR family

Exactly **3** p-values, one-sided, family alpha 0.05, Holm step-down:

1. P1 — HML: `T_HML > 0`
2. P2 — RMW: `T_RMW > 0`
3. P3 — UMD: `T_UMD > 0`

Rank-1 Holm threshold `alpha1 = 0.05/3`. Every one of the three counts in N whether or not it passes the power gate:
a factor that is not examinable enters Holm with p = 1 and enters the ledger as `counted_not_executed`. The example
ledger (`out/ledger.csv`, schema of `prereg_validation.ledger`) starts empty, so the cumulative N on the perimeter
`campaign = french_factors_v1` is also 3; the cumulative rank-1 threshold equals `alpha1`. (In real work the
perimeter would include every earlier trial on these factors, which is far larger and unknown: see Sec. 12, limit c.)

## 5. Null

Sign-flip by blocks (`prereg_validation.nulls.sign_flip_by_block`), centred at zero, applied to the net series
`x_t`; blocks are 12 consecutive months (in the test window: calendar years 2005..2024, 20 blocks);
`n_draws = 9999`; exact p `(1 + #{null >= T}) / (n_draws + 1)` via `reselection_null(procedure=mean,
permute=sign_flip_by_block, n_draws=9999, seed=<test_null seed>, min_threshold=alpha1)`. Smallest attainable p =
1/10000, below `alpha1` (`nulls.min_draws_for(alpha1)` = 60 draws would be the minimum).

**What it preserves, and why the exposure is not removed.** The README pitfall (a net-long position beats a
zero-centred sign-flip by drift alone) concerns *timing* strategies, where the static exposure is a nuisance. Here
the hypothesis **is** the static exposure: a constant one-unit tilt and its mean. The null keeps the position (one
unit every month), the absolute monthly magnitudes, the volatility path and the dependence within each year; it
removes only the sign, i.e. the premium. `exposure_neutral_mean` would be identically zero for a constant position
and is not used.

**Question it answers:** is the average net monthly return of a constant factor tilt larger than what a
sign-symmetric series with the same magnitudes and within-year dependence would give by chance? It does **not**
answer whether the tilt beats the market on a risk-adjusted basis, nor anything about ETF returns.

**Block length 12, justified a priori:** HML and RMW are re-formed once a year (July, on fiscal-year t-1 data) and
UMD has volatility clustering and crash episodes; one year covers the formation cycle and short-range dependence, and
gives 20 blocks in the test window (2^20 sign patterns, far more than 9999 draws). Autocorrelations at lags 1..12 of
the calibration series are reported as a diagnostic only; they do not change the block length.

## 6. Costs

**The toolkit's cost-book schema does not fit.** `cost_book_v1` (`prereg_validation/costs.py`) is built for futures:
multiplier, tick, per-side commission and exchange fee, price band, bps per side computed on a notional. An annual
fund expense ratio has none of these, and filling them with invented values (multiplier 1, a made-up price) would
break rule 5 of the cost rules. The executor therefore writes a separate single-source file with its own minimal
schema, exactly as below, and a small loader/validator in the example folder that fails closed.

**Sources opened by the proposer on 2026-11-22** (issuer: iShares / BlackRock; one issuer so that the three factor
funds and the broad fund come from the same fee schedule). Each page showed one figure, labelled "Expense Ratio" /
"Fees as stated in the prospectus", with no gross/net split and no as-of date:

| role | fund | ticker | benchmark (page) | expense ratio | URL |
|---|---|---|---|---|---|
| value tilt (HML) | iShares MSCI USA Value Factor ETF | VLUE | MSCI USA Enhanced Value Index | 0.15 % | https://www.ishares.com/us/products/251616/ishares-msci-usa-value-factor-etf |
| quality tilt (RMW) | iShares MSCI USA Quality Factor ETF | QUAL | MSCI USA Sector Neutral Quality Index | 0.15 % | https://www.ishares.com/us/products/256101/ishares-msci-usa-quality-factor-etf |
| momentum tilt (UMD) | iShares MSCI USA Momentum Factor ETF | MTUM | MSCI USA Momentum SR Variant Index | 0.15 % | https://www.ishares.com/us/products/251614/ishares-msci-usa-momentum-factor-etf |
| broad fund | iShares Core S&P Total U.S. Stock Market ETF | ITOT | S&P Total Market Index (TMI) | 0.03 % | https://www.ishares.com/us/products/239724/ishares-core-sp-total-us-stock-market-etf |

A second issuer (Vanguard factor ETF pages) was tried and could not be read (the fee is rendered client-side); it is
not used and no figure is taken from memory.

**File the executor must write**, `examples/french_factors/costs_factor_etf.json`, byte content equivalent to:

```json
{
  "schema": "fund_fee_book_v1",
  "note": "Annual fund expense ratios read on the issuer pages on the consultation date. Single source of every fee used by the french_factors example. Not investment advice.",
  "funds": {
    "VLUE": {"name": "iShares MSCI USA Value Factor ETF", "issuer": "iShares (BlackRock)", "benchmark": "MSCI USA Enhanced Value Index",
             "annual_fee_pct": 0.15,
             "source": {"url": "https://www.ishares.com/us/products/251616/ishares-msci-usa-value-factor-etf", "consulted": "2026-11-22", "label": "Expense Ratio (fees as stated in the prospectus)"}},
    "QUAL": {"name": "iShares MSCI USA Quality Factor ETF", "issuer": "iShares (BlackRock)", "benchmark": "MSCI USA Sector Neutral Quality Index",
             "annual_fee_pct": 0.15,
             "source": {"url": "https://www.ishares.com/us/products/256101/ishares-msci-usa-quality-factor-etf", "consulted": "2026-11-22", "label": "Expense Ratio (fees as stated in the prospectus)"}},
    "MTUM": {"name": "iShares MSCI USA Momentum Factor ETF", "issuer": "iShares (BlackRock)", "benchmark": "MSCI USA Momentum SR Variant Index",
             "annual_fee_pct": 0.15,
             "source": {"url": "https://www.ishares.com/us/products/251614/ishares-msci-usa-momentum-factor-etf", "consulted": "2026-11-22", "label": "Expense Ratio (fees as stated in the prospectus)"}},
    "ITOT": {"name": "iShares Core S&P Total U.S. Stock Market ETF", "issuer": "iShares (BlackRock)", "benchmark": "S&P Total Market Index (TMI)",
             "annual_fee_pct": 0.03,
             "source": {"url": "https://www.ishares.com/us/products/239724/ishares-core-sp-total-us-stock-market-etf", "consulted": "2026-11-22", "label": "Expense Ratio (fees as stated in the prospectus)"}}
  },
  "pairs": {
    "HML": {"factor_fund": "VLUE", "broad_fund": "ITOT"},
    "RMW": {"factor_fund": "QUAL", "broad_fund": "ITOT"},
    "UMD": {"factor_fund": "MTUM", "broad_fund": "ITOT"}
  }
}
```

The executor re-opens the four URLs on the run day. If a fee shown differs from the table above, the executor
**stops** (FAIL CLOSED) and reports; a changed fee is a new sealed note, never a silent edit.

**Validation (fail closed).** The loader refuses the file unless: `schema == "fund_fee_book_v1"`; every fund has a
numeric `annual_fee_pct` in [0, 2], an `https://` URL and an ISO consultation date; every pair names existing funds;
all three pairs are present. **Drag:** `c_f = (annual_fee_pct[factor_fund] - annual_fee_pct[broad_fund]) / 12`,
percent per month, simple division, constant over the window. The output header reports the book's sha256 and
`c_f` per factor in bps per month.

**Scanner.** The key `annual_fee_pct` contains `fee`, so the repository scanner catches any copy of these numbers
elsewhere. The example runner calls `costs.scan_repository(examples/french_factors, cost_book=costs_factor_etf.json)`
and stops on any violation. The repository-wide test `tests/test_costs.py::test_this_repository_is_clean` skips only
the synthetic book; the executor adds exactly the relative path `examples/french_factors/costs_factor_etf.json` to
its `exclude` tuple (one-line change outside the example folder, listed in the run report for the validator). No other
change to the toolkit's code is allowed by this plan.

**What the drag leaves out (all make the net premium look better than a real investor would get):** fund-internal
trading costs from turnover (not in the expense ratio; largest for momentum), bid-ask on fund shares, taxes,
tracking error, and the fact that 2026 fees are applied to 2005-2024 (fees were generally higher earlier; the factor
funds did not exist before 2013).

## 7. Gate

**Type: confirmation (replication).** The hypotheses come from published work, the data have been studied
extensively, and the windows are fixed in advance; nothing is searched. A discovery gate would be wrong here.

Item by item, nothing left to interpretation:

- **G0 (stage 0) — inputs.** Seal verifies; fee book valid and identical to Sec. 6 on the run day; three files
  downloaded with sha256 recorded; scanner clean. Any failure: stop, nothing else runs.
- **G1 (stage 1) — power, per factor, measured on the calibration window only.** Factor f is **examinable** iff
  `delta_f > 0` **and** the simulated power (Sec. 8) at `alpha1 = 0.05/3` under `delta_f` is **>= 60.0 %** (point
  estimate from the declared seed; no re-run with other seeds; the 95 % Wilson interval is reported, not used).
- **G1 outcome A — no factor examinable:** outcome **"NOT EXAMINABLE FOR POWER"** for the example. Write
  `out/OUTCOME.md` with the per-factor power, `delta_f`, the secondary (undecayed) scenario, the MDE80 and the
  explanation of Sec. 8. Three ledger rows `counted_not_executed`, p empty. **Stop. The test window is never loaded.**
  This is **not** a negative result: it says that 240 months cannot distinguish the declared effect from zero with
  adequate probability; it says nothing about whether the premium exists.
- **G1 outcome B — one or more examinable:** only those proceed to stage 2, and only after the validator has
  recomputed stage 1 within tolerance (machine field `recompute_tolerance`) and written its agreement. The others stay
  in N with p = 1 and their OUTCOME line reads "NOT EXAMINABLE FOR POWER".
- **G2 (stage 2) — per examinable factor, measured on the 240 test-window months.** p from Sec. 5; Holm on the three
  p-values (non-examinable: p = 1). The factor's verdict comes from `prereg_validation.verdict.decide` with:
  `primary_p` = its Holm-adjusted p, `gate_p_threshold` = 0.05, `net_effect_positive` = (`T_f > 0`),
  `cumulative_pass` = same as the local gate (cumulative N = 3), `power_pct` = its stage-1 power, `prices_causal` =
  the checks of Sec. 11 pass, `holdout_untouched` = no row `>= 202501` parsed, `canary_passed` = C1..C3 pass,
  `exposure_share_pct` = 0.0 **with the written statement in VERDICT.md that the static-exposure check of `decide` is
  not applicable by design (the hypothesis is the static tilt itself)**.
  Reading: CONFIRMED = the net premium, with optimistic capture and fee-only costs, was detected in this window;
  FALSIFIED = with at least 60 % power against the declared effect, it was not detected (it does not prove the
  premium is zero); INVALID = a mechanical check failed.

## 8. Power

**Declared effect (primary, the gate):** `delta_f = m_f * (1 - d_f) * kappa - c_f`.

- `m_f` = mean monthly factor return over f's calibration window (computed by the executor; the proposer does not
  know it and writes no value).
- `d_f`, from McLean and Pontiff (2016), read at the source (published version, J. Finance 71(1), abstract p. 5 and
  introduction Sec. C "Findings" p. 7): "Portfolio returns are 26% lower out-of-sample and 58% lower
  post-publication." The test window is entirely post-publication for value (published 1992) and momentum (1993):
  `d_HML = d_UMD = 0.58`. For profitability the earliest publication is Novy-Marx (2013); test months 2005-01..2012-12
  (96) are out-of-sample but pre-publication and 2013-01..2024-12 (144) are post-publication, so
  `d_RMW = (96 * 0.26 + 144 * 0.58) / 240`. **Change from the initial frame of the mandate, with reason:** McLean and Pontiff
  measure the two periods separately; applying 0.58 to the pre-publication months would overstate the decay and push
  RMW towards "not examinable". Using Novy-Marx (2013) rather than Fama and French (2015) as the publication date
  gives more post-publication months, i.e. the more conservative of the two defensible dates.
- `kappa = 1.0`: capture of the full long-short premium by a long-only fund. **Deliberately optimistic upper
  bound** (limit a): a realistic long-only capture is lower and would lower power further, so a "below 60 %" outcome
  is robust to this choice.
- `c_f` from Sec. 6.

**Secondary scenario (reported only, never the gate):** undecayed, `delta'_f = m_f * kappa - c_f`.

**Simulation (per factor, using `prereg_validation.power.simulated_power`):**
1. `y = x_cal - mean(x_cal) + delta_f`, where `x_cal = kappa * F_cal - c_f` on the calibration window (recentring
   keeps the calibration volatility, skewness and short-range dependence, and sets the mean to the declared effect).
2. `simulate(effect, n=240, rng)`: moving-block bootstrap of `y - delta_f + effect` with block length 12,
   non-circular, 20 block starts drawn uniformly on `0..len(y)-12`, concatenated; it also draws
   `null_seed = rng.integers(0, 2**32)` and returns `(series, null_seed)`.
3. `test((series, null_seed))`: the exact p of Sec. 5 (sign-flip by the 20 consecutive 12-month blocks of the
   synthetic window, 9999 draws, seed `null_seed`, alternative "greater"). A vectorised implementation is allowed
   only if a unit test shows it returns the same p as `reselection_null` on five fixed series and seeds.
4. `simulated_power(simulate, test, effect=delta_f, n=240, alpha=0.05/3, n_sims=2000, seed=<power seed>)`.
   Monte-Carlo standard error at 60 % power is about 1.1 percentage points.
5. **MDE80** (reported): `power.minimum_detectable_effect` on the effect grid 0.00, 0.05, ..., 1.50 percent per
   month (31 points), same seed per factor (common random numbers); if 80 % is not reached, reported as "> 1.50".
6. **Cross-check** (reported): `power.analytic_mean_power(delta_f, sigma=sd(x_cal), n=240, alpha=0.05/3)`.

**What the gate requires, as pure arithmetic of the declared rule (no data):** under the normal i.i.d.
approximation, power >= 60 % at one-sided 0.05/3 with n = 240 needs `delta_f / sigma_f >= (z_{1-0.05/3} + z_{0.60})
/ sqrt(240) = (2.128 + 0.253) / 15.49 = 0.154` per month, i.e. an annualised Sharpe ratio of the **net, decayed**
premium of about 0.53; with `d = 0.58` the undecayed calibration Sharpe would have to be about 0.37 per month (about
1.27 annualised). The proposer writes, as a hypothesis to verify and not as a measurement, that published long-run
factor Sharpe ratios are generally below that level, so outcome A (NOT EXAMINABLE FOR POWER) is the expected outcome;
the rules that decide it are the decay factor, the 240-month window and the 0.05/3 threshold, all fixed by the
mandate. The plan is written anyway because showing a properly stopped example is the purpose (owner condition 1).

**Why this plan is written although its power is unknown to the proposer.** The toolkit's proposer rule says a plan
under 60 % power is not written. Here the power inputs are calibration-window statistics, which the proposer does
not read; the owner's mandate makes the power computation the first executed stage and the stop rule part of the
plan. The plan is therefore a plan **up to the power gate**, and beyond it only for factors that pass.

## 9. Kill

Written before any data, applied by the executor and checked by the validator:

- **K1** power < 60 % at 0.05/3 under `delta_f` -> factor NOT EXAMINABLE FOR POWER; its test-window rows are never
  parsed.
- **K2** `delta_f <= 0` (the fee drag eats the decayed premium) -> NOT EXAMINABLE FOR POWER, power not computed.
- **K3** any row `>= 200501` converted to a number before `out/power_gate.json` exists -> the whole example is
  INVALID (detected by canary C1 in tests and by the loader's access log, which records the maximum `YYYYMM` parsed
  per call).
- **K4** any row `>= 202501` converted at any time -> INVALID.
- **K5** a canary fails (C1 loader poison, C2 size, C3 planted; Sec. 11) -> INVALID.
- **K6** fee book missing, invalid, or different from the issuer pages on the run day -> FAIL CLOSED.
- **K7** examinable factor with test-window `T_f <= 0` -> FALSIFIED for that factor: the net tilt did not pay in this
  window even with optimistic capture.
- **K8** examinable factor with Holm-adjusted p > 0.05 -> FALSIFIED at the declared effect.
- **K9** a month-count, gap or missing-value check fails, or the downloaded vintage is not the one in the manifest
  -> INVALID.

## 10. Duplicate check

This toolkit has no registry of closed ideas; the only other plan is `examples/synthetic_momentum` (synthetic
intraday continuation rule on a fictitious future, timing strategy, discovery-style example). This plan differs in
data (real, public, monthly), hypothesis (static premium of a tilt, not timing), and type (replication). Outside the
toolkit, the hypotheses are the most replicated in empirical finance (Sec. 12, limit c): this example does not claim
novelty.

## 11. Execution causality and canaries

- **Decision clock.** There is no decision inside the window: the tilt is held every month. Each monthly factor
  return is, by the library's construction, the return of portfolios formed before the month: UMD portfolios
  "formed at the end of month t-1" on prior (2-12) returns; HML and RMW for July of year t to June of t+1 use market
  equity of December t-1 and June t and accounting data for fiscal year t-1 (description pages, 2026-11-22). The
  executor verifies that the three description pages still say so on the run day and copies the sentences into the
  run report.
- **Known non-causal elements, declared:** (i) the library is not point-in-time: it is rebuilt every month with the
  current CRSP/Compustat (revisions, back-filled firms); (ii) 2026 fees applied to 2005-2024; (iii) the decay factor
  is a 2016 estimate applied to a window starting in 2005; (iv) the very choice of these three factors is informed by
  their published history (limit c). None of these can be removed in this design; they are reported as limits.
- **Power gate causality.** Every input of the gate comes from rows `< 200501`; enforced by the loader (Sec. 2).
- **C1 loader poison canary (unit test).** A synthetic CSV in the library's layout whose rows `>= 200501` contain the
  token `POISON` instead of numbers: `calibration` mode must return exactly the rows up to `200412`; `test` mode
  without a gate file must raise; any mode must refuse rows `>= 202501`.
- **C2 size canary (stage 1).** The power simulation run with `effect = 0` (seeds `size_canary`, 2000 sims) must
  reject at a rate `<= 0.05/3 + 2 * sqrt((0.05/3)(1 - 0.05/3) / 2000)`. Failure means the null is not calibrated
  for that factor's distribution -> INVALID.
- **C3 planted canary (stage 1).** With `effect = 0.5 * sd(x_cal)` per month (seeds `planted_canary`), power must
  be `>= 99 %`. Failure means the machinery cannot see a large effect -> INVALID.
- **Independent recomputation.** The validator recomputes from the downloaded zips with its own parser and its own
  bootstrap code: month counts, `m_f`, `sd`, `c_f`, `delta_f`, power (own seeds allowed), within the tolerances of
  the machine fields. Stage 2 waits for its written agreement.

## 12. Limits (stated by the owner, binding)

- **(a) Long-short vs long-only.** HML, RMW and UMD are zero-investment long-short portfolios. Factor ETFs are
  long-only, hold large and mid caps, and capture only part of the premium (no short leg, different index rules:
  MSCI "quality" is not Fama-French operating profitability). Capture `kappa = 1` is an upper bound, not an estimate.
- **(b) Different histories.** RMW starts in July 1963; HML in July 1926 and UMD in January 1927. The calibration
  windows therefore differ in length and content (RMW has no 1930s), so the three power figures are not computed on
  comparable histories.
- **(c) The period is not virgin.** Factor returns for 2005-2024 are widely published and discussed; the proposer,
  the owner and any reader already know roughly how these factors did after 2005. The protection a sealed plan gives
  against fitting to known outcomes is therefore **weaker than on unseen data**. The plan mitigates this only by
  fixing every choice in advance (windows, effect, decay, fees, null, seeds) and by taking the decay from a source
  published before anybody looked at this example; it cannot remove it. The literature-wide N on these factors is
  unknown and much larger than 3.

## 13. Order of execution (for an executor who never spoke to the proposer)

1. `python -m prereg_validation seal examples/french_factors/plan.md`, then `verify` at the start and at the end of
   every stage.
2. Add `examples/french_factors/data/` and `examples/french_factors/out/` to `.gitignore`.
3. Write `costs_factor_etf.json` (Sec. 6), re-open the four issuer URLs, validate, scan; update the one `exclude` line
   of the repository-wide test; run the full test suite.
4. Download the three zips once over https; write the manifest (URL, UTC, HTTP status, sha256 of zips and members)
   before parsing.
5. Stage 1: calibration load; assertions; C1..C3; `m_f`, `sd_f`, lags 1..12 autocorrelation, `c_f`, `d_f`,
   `delta_f`, `delta'_f`; power (primary and secondary), Wilson interval, MDE80, analytic cross-check; write
   `out/power_gate.json` and its sha256 in the manifest; write `out/OUTCOME.md` and the ledger rows.
6. If outcome A: stop; hand over to the validator for the stage-1 recomputation and the close. If outcome B: wait for
   the validator's agreement, then stage 2 for examinable factors only, Holm, ledger, `decide`, `VERDICT.md`.
7. Every output carries at the top: this plan's seal sha256, the fee book sha256, `c_f` per factor in bps per month,
   the data sha256s, and the sentence of the disclaimer at the top of this plan.

## 14. What this example does NOT show

- It is **not investment advice** and decides nothing about anybody's savings, whatever its outcome.
- It does not use, test or forecast the return of any fund; fees are the only fund data used.
- "NOT EXAMINABLE FOR POWER" is not evidence that a premium is absent; CONFIRMED would not be evidence that a fund
  will earn it in the future (optimistic capture, fee-only costs, non-virgin period, one country, one window).
- It does not adjust for market beta, size, or other factors, and it does not test any timing rule.

## 15. Literature (full references, checked on 2026-11-22)

- Carhart, M. M. (1997). On Persistence in Mutual Fund Performance. *Journal of Finance* 52(1), 57-82. (Bibliographic
  record checked on RePEc/EconPapers; the momentum factor in a four-factor model.)
- Fama, E. F., and French, K. R. (1992). The Cross-Section of Expected Stock Returns. *Journal of Finance* 47(2),
  427-465. (Record checked on RePEc/EconPapers; publication reference for the value premium.)
- Fama, E. F., and French, K. R. (1993). Common Risk Factors in the Returns on Stocks and Bonds. *Journal of
  Financial Economics* 33(1), 3-56. (Record checked on RePEc/EconPapers; construction of HML, cited by the library.)
- Fama, E. F., and French, K. R. (2015). A Five-Factor Asset Pricing Model. *Journal of Financial Economics* 116(1),
  1-22. doi:10.1016/j.jfineco.2014.10.010. (Record checked on RePEc/EconPapers; RMW.)
- Jegadeesh, N., and Titman, S. (1993). Returns to Buying Winners and Selling Losers: Implications for Stock Market
  Efficiency. *Journal of Finance* 48(1), 65-91. (Record checked on RePEc/EconPapers; publication reference for
  momentum.)
- McLean, R. D., and Pontiff, J. (2016). Does Academic Research Destroy Stock Return Predictability? *Journal of
  Finance* 71(1), 5-32. doi:10.1111/jofi.12365. (**Read at the source**, published version: abstract p. 5; Sec. C
  "Findings" p. 7: "The average predictor's long-short return declines by 26% out-of-sample" and "shrinks 58%
  post-publication"; lower bound on the publication effect about 32 %. Caveats from the same page: the figures are
  averages over 97 predictors using extreme-quintile long-short portfolios, not Fama-French 2x3 factors, and "the
  decay in portfolio returns is larger for predictor portfolios with higher in-sample returns".)
- Novy-Marx, R. (2013). The Other Side of Value: The Gross Profitability Premium. *Journal of Financial Economics*
  108(1), 1-28. doi:10.1016/j.jfineco.2013.01.003. (Record checked on RePEc/EconPapers; publication reference for
  profitability.)

For the six records marked "record checked", only the bibliographic data were verified at the source; no figure is
taken from those papers.
