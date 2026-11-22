"""End-to-end example: sealed plan -> data -> canary -> walk-forward -> null with re-selection -> ledger -> cumulative
Holm -> independent recomputation -> verdict. Run: ``python examples/synthetic_momentum/run_example.py``.

Order of operations mirrors real use: (1) power is computed from assumptions only, before any data exists;
(2) the plan, with those numbers, is sealed; (3) only then is the synthetic data generated and the run started
(the seal is verified at the start and again at the end).
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generate_data import generate_prior_ledger_rows, generate_world, simulate_days  # noqa: E402
from recompute import recompute  # noqa: E402
import rule  # noqa: E402

from prereg_validation import causality, costs, holm, ledger, nulls, power, seal, verdict  # noqa: E402
from prereg_validation.logging_utils import configure, get_logger  # noqa: E402
from prereg_validation.walkforward import assert_no_leakage, walk_forward_splits  # noqa: E402

_log = get_logger("example")

BOOK = HERE / "costs_example.json"
N_DAYS = 600
FOLDS = dict(n_splits=4, test_size=100, min_train=150, embargo=1, label_horizon=0)
N_DRAWS = 1999
ALPHA = 0.05
N_PLAN = 2                      # declared p-values: P1 mean net P&L, P2 share of winning trades
EFFECT_SOUGHT_BPS = 5.0         # gross bps per trade the plan is designed to detect (and the planted size)
POWER_SIMS = 150
WORLDS = {"no_effect": (11, 0.0), "planted_effect": (12, EFFECT_SOUGHT_BPS)}
MIN_POWER_PCT = 60.0


def _splits() -> list:
    sp = walk_forward_splits(N_DAYS, **FOLDS)
    assert_no_leakage(sp, np.arange(N_DAYS) + FOLDS["label_horizon"])
    return sp


def compute_power(book: costs.CostBook, n_prior: int) -> dict[str, Any]:
    """Power against the cumulative rank-1 threshold, from simulated data only (no dataset exists yet)."""
    sp = _splits()
    n_cum = n_prior + N_PLAN
    thr = ALPHA / n_cum
    def study_of(rng: np.random.Generator, eff: float) -> rule.Study:
        o, c = simulate_days(N_DAYS, rng, eff, n_minutes=120)
        return rule.build_study(o, c, book)
    h0 = study_of(np.random.default_rng(np.random.SeedSequence([1, 303])), 0.0)
    null = nulls.reselection_null(h0, lambda s: rule.statistics(s, sp)[0], rule.permute_days,
                                  n_draws=N_DRAWS, seed=1, min_threshold=thr)
    null_stats = null.null_stats[:, 0]

    def power_at(effect: float) -> float:
        alt = [rule.statistics(study_of(g, effect), sp)[0] for g in nulls.spawn_rngs(404, POWER_SIMS)]
        return power.power_from_null(null_stats, alt, thr)

    pw = power_at(EFFECT_SOUGHT_BPS)
    mde = power.minimum_detectable_effect(power_at, [1, 2, 3, 4, 5, 6, 8], target=0.8)
    return {"power_pct": 100 * pw, "effect_sought": EFFECT_SOUGHT_BPS, "mde80": mde, "alpha_cumulative": thr,
            "n_cumulative": n_cum, "n_sims": POWER_SIMS, "n_null_draws": N_DRAWS}


PLAN = """# Sealed plan: intraday momentum on a fictitious instrument (synthetic data)

Plan id: synthetic_momentum_v1. Written and sealed BEFORE any bar is generated.

## 1. Economic rationale
Purely illustrative. The planted world embeds a continuation effect so the machinery can be seen to work; the other
world has none. No claim about any real market.

## 2. Universe, data, windows
- Instrument: EXAMPLE (fictitious). Data: seeded synthetic 1-minute bars, {n_days} sessions of 390 minutes.
- Walk-forward: {n_splits} expanding folds of {test_size} sessions, first test block after {first_test} sessions,
  embargo {embargo} session, label horizon 0 (every label lives inside its own session).
- No holdout: synthetic data. `holdout_accessed` is reported as false.

## 3. Frozen rule
- Decision at the close of bar L-1 of the session, side = sign(close[L-1]/open[0] - 1); grid L in 15,30,60 and
  H in 30,60 (six variants); entry at open[L]; exit at close[L-1+H] (exit time fixed by the clock).
- One selection per fold: best mean net P&L on the training sessions; the test block trades that variant only.

## 4. Family: exactly {n_plan} p-values
- P1 (primary): mean net P&L per trade over all out-of-sample trades, one-sided (greater).
- P2: share of winning trades, one-sided (greater).

## 5. Null
Whole sessions of forward returns are permuted among sessions (block = session); sides and costs stay in place, so
the exposure is preserved. The full selection + evaluation is repeated inside each replica ({n_draws} draws,
exact p with the +1 correction). Question: does the morning signal predict the later return beyond what selecting
the best of six variants would find in noise?

## 6. Costs
Single source: `costs_example.json`, sha256 `{book_sha}` (synthetic numbers, instrument EXAMPLE). Round trip = two
sides of commission + exchange fee + half spread at a floor of one tick, at the entry price. Fail closed.

## 7. Gate (discovery)
Verdict CONFIRMED needs: P1 <= {gate:.3f} (Holm rank-1 threshold of this family), positive mean net P&L, P1 passing
Holm over the cumulative ledger perimeter (instrument EXAMPLE; N = {n_cum} = {n_prior} earlier trials, of which 4
counted but never run, plus the {n_plan} new ones), static exposure explaining < 50 % of the P&L, canary passed,
every entry/exit price admissible, independent recomputation equal. FALSIFIED if the gate fails on a valid,
sufficiently powered measurement. INCONCLUSIVE if the gate passes locally but not against the cumulative record.

## 8. Power (computed before any data, simulation of the generator, against the cumulative rank-1 threshold {alpha_cum:.5f})
- Effect sought: {effect:.1f} bps gross per trade. Simulated power: {power_pct:.1f} % ({n_sims} simulations).
- Minimum detectable effect at 80 % power: {mde80:.2f} bps gross. Below {min_power:.0f} % the plan would be INVALID.

## 9. Kill
Mean net P&L per out-of-sample trade <= 0, or P1 > {gate:.3f}: the hypothesis is closed.

## 10. Canary (before any number is produced)
Clairvoyant oracle through the real trade builder: the causal oracle must have |z| < 4 and the one-session look-ahead
oracle z > 3. Failure = the run is BLOCKED and no result is written.
"""


def write_plan(out: Path, pw: dict[str, Any], book: costs.CostBook, n_prior: int) -> Path:
    """Render the plan with the pre-data numbers and seal it."""
    first_test = N_DAYS - FOLDS["n_splits"] * FOLDS["test_size"]
    text = PLAN.format(
        n_days=N_DAYS, n_splits=FOLDS["n_splits"], test_size=FOLDS["test_size"], first_test=first_test,
        embargo=FOLDS["embargo"], n_plan=N_PLAN, n_draws=N_DRAWS, book_sha=book.sha256, gate=ALPHA / N_PLAN,
        n_cum=pw["n_cumulative"], n_prior=n_prior, alpha_cum=pw["alpha_cumulative"], effect=pw["effect_sought"],
        power_pct=pw["power_pct"], n_sims=pw["n_sims"], mde80=pw["mde80"], min_power=MIN_POWER_PCT)
    plan = out / "plan.md"
    plan.write_text(text, encoding="utf-8")
    seal.seal_file(plan)
    return plan


def run_world(name: str, seed: int, effect: float, out: Path, plan: Path, pw: dict[str, Any],
              book: costs.CostBook, prior_csv: Path) -> verdict.Decision:
    """Execute the sealed plan on one synthetic world and write every artefact in ``out/<name>``."""
    wd = out / name
    if wd.exists():
        shutil.rmtree(wd)
    seal.begin_run(plan, wd, seed=seed, extra={"world": name, "planted_effect_bps": effect})
    bars = generate_world(seed, N_DAYS, effect)
    bars_csv = wd / "bars.csv"
    bars.to_csv(bars_csv)
    seal.add_data(wd, bars_csv, "ts")
    book.check()
    viol = costs.scan_repository(HERE, cost_book=BOOK)
    if viol:
        raise SystemExit(f"cost scan failed closed: {viol[:3]}")

    o = bars["open"].to_numpy().reshape(N_DAYS, rule.BARS_PER_DAY)
    c = bars["close"].to_numpy().reshape(N_DAYS, rule.BARS_PER_DAY)
    study = rule.build_study(o, c, book)
    sp = _splits()

    # --- canary through the real bar-based trade builder (gross: it isolates causality from costs)
    combo = rule.COMBOS.index((30, 60))
    rets = pd.Series(study.fwd[:, combo] * 1e4)

    def backtest(sig: pd.Series) -> pd.Series:
        s = sig.to_numpy()
        days = np.flatnonzero(s != 0)
        t = rule.build_trades(bars, days, np.full(days.size, combo), s[days], book)
        return pd.Series(t["gross_bps"].to_numpy(), index=days).reindex(range(N_DAYS), fill_value=0.0)

    canary = causality.clairvoyant_canary(backtest, rets)
    if not canary.passed:
        (wd / "BLOCKED.md").write_text("canary failed: " + "; ".join(canary.reasons))
        raise SystemExit(f"{name}: canary failed, no numbers produced: {canary.reasons}")

    # --- the declared tests: whole pipeline (selection + evaluation) repeated in each replica
    res = nulls.reselection_null(study, lambda s: rule.statistics(s, sp), rule.permute_days,
                                 n_draws=N_DRAWS, seed=seed, min_threshold=pw["alpha_cumulative"])
    np.save(wd / "null_draws.npy", res.null_stats)

    run = rule.run_walk_forward(study, sp)
    side = study.side[run.days, run.variant]
    trades = rule.build_trades(bars, run.days, run.variant, side, book)
    trades.to_csv(wd / "trades.csv", index=False)
    causality.assert_prices_causal(trades, bars)

    # --- independent recomputation and parity on prices and P&L
    table, rec = recompute(bars_csv, wd / "trades.csv", BOOK)
    parity = causality.parity_check(trades[["trade_id", "entry_price", "exit_price", "pnl"]], table, key="trade_id")
    metrics = {"n_trades": int(len(trades)), "mean_net_bps": float(trades["pnl"].mean()),
               "hit_rate": float((trades["pnl"] > 0).mean()), "total_net_bps": float(trades["pnl"].sum()),
               "study_mean_net_bps": float(run.pnl.mean()), "chosen_variants": [rule.COMBOS[g] for g in run.chosen]}
    recompute_ok = parity.ok and abs(rec["mean_net_bps"] - metrics["mean_net_bps"]) < 1e-9 \
        and abs(metrics["study_mean_net_bps"] * run.pnl.size - metrics["total_net_bps"]) < 1e-6 * max(1, run.pnl.size)

    # --- attribution
    gross = trades["gross_bps"].to_numpy()
    static = float(trades["side"].mean() * (trades["gross_bps"] * trades["side"]).mean())  # mean side x mean fwd (bps)
    mean_gross = float(gross.mean())
    exposure_share = 100.0 if mean_gross <= 0 else 100.0 * abs(static) / mean_gross
    month = trades["entry_ts"].dt.to_period("M").astype(str)
    pnl_by_month = trades.groupby(month)["pnl"].sum()
    tot = pnl_by_month.abs().sum()
    attribution = {
        "per_asset_share_pct": {"EXAMPLE": 100.0},
        "per_month_share_pct": {k: float(100 * abs(v) / tot) for k, v in pnl_by_month.items()},
        "exposure_share_pct": float(exposure_share),
    }

    # --- ledger: prior trials + this run's declared p-values, then cumulative Holm
    pvals = [{"name": "P1_mean_net_bps", "p": float(res.p[0]), "n_null": N_DRAWS, "primary": True,
              "stat": float(res.observed[0])},
             {"name": "P2_hit_rate", "p": float(res.p[1]), "n_null": N_DRAWS, "primary": False,
              "stat": float(res.observed[1])}]
    results_path = wd / "results.json"
    results_path.write_text(json.dumps({"pvalues": pvals}, indent=2))
    ledger_path = wd / "ledger.csv"
    shutil.copy(prior_csv, ledger_path)
    rows = ledger.trials_from_results(
        results_path, campaign=f"synthetic_momentum_v1/{name}", instrument="EXAMPLE", date="2026-02-01",
        data_hash=f"sha256:{seal.file_sha256(bars_csv)}", seed=str(seed), source="results.json",
        params={"grid": "L15-30-60 x H30-60", "folds": FOLDS["n_splits"]})
    ledger.append_trials(ledger_path, rows)
    local_adj, _ = holm.holm_adjust([x["p"] for x in pvals], ALPHA)
    rep = holm.cumulative_holm_from_csv(str(ledger_path), instruments=["EXAMPLE"], alpha=ALPHA)
    primary_row = rep.table[rep.table["variant"] == "P1_mean_net_bps"].iloc[0]

    # --- verdict (the role of the validator; here a deterministic function of the recomputed facts)
    seal.verify_seal(plan)
    vin = verdict.VerdictInputs(
        seal_ok=True, holdout_untouched=True, canary_passed=canary.passed, costs_present=True,
        prices_causal=True, recompute_matches=bool(recompute_ok), power_pct=pw["power_pct"],
        primary_p=float(res.p[0]), gate_p_threshold=ALPHA / N_PLAN, cumulative_pass=bool(primary_row["passes"]),
        net_effect_positive=metrics["mean_net_bps"] > 0, exposure_share_pct=float(exposure_share),
        min_power_pct=MIN_POWER_PCT)
    decision = verdict.decide(vin)

    results = {
        "schema": "research_results_v1",
        "pvalues": pvals,
        "canary": {"causal_z": canary.causal_z, "lookahead_z": canary.lookahead_z},
        "power": {"power_pct": pw["power_pct"], "effect_sought": pw["effect_sought"], "mde80": pw["mde80"]},
        "attribution": attribution,
        "costs": {"book": BOOK.name, "sha256": book.sha256, "present": True,
                  "round_trip_bps_at_reference": book.round_trip_bps(rule.INSTRUMENT, 4000.0)},
        "holdout_accessed": False,
        "metrics": {**metrics, "parity_max_abs_price_diff": parity.max_abs_price_diff,
                    "parity_max_abs_pnl_diff": parity.max_abs_pnl_diff,
                    "holm_local_p_adjusted": local_adj.tolist(), "cumulative_n": rep.n_total,
                    "cumulative_rank1_threshold": rep.rank1_threshold,
                    "cumulative_p_holm_primary": float(primary_row["p_holm"]),
                    "ledger_sha256": ledger.ledger_sha256(ledger_path)},
        "verdict": decision.verdict.value,
    }
    results_path.write_text(json.dumps(results, indent=2, default=float) + "\n")
    verdict.write_verdict(wd / "VERDICT.md", decision, vin, title=f"Verdict: {name}")
    seal.finish_run(plan, wd)
    _log.info("world=%s verdict=%s p1=%.4f", name, decision.verdict.value, res.p[0])
    return decision


def main(argv: list[str] | None = None) -> dict[str, str]:
    """Run the whole example; returns the verdict per world."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--world", choices=[*WORLDS, "both"], default="both")
    a = ap.parse_args(argv)
    configure(logging.INFO)
    out: Path = a.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    book = costs.CostBook.load(BOOK)
    book.check()
    prior_csv = out / "prior_ledger.csv"
    ledger.append_trials(prior_csv, generate_prior_ledger_rows())
    n_prior = len(ledger.read_ledger(prior_csv))
    pw = compute_power(book, n_prior)           # step 1: power, before any data
    (out / "power_before_data.json").write_text(json.dumps(pw, indent=2) + "\n")
    plan = write_plan(out, pw, book, n_prior)   # step 2: seal
    verdicts: dict[str, str] = {}
    for name, (seed, effect) in WORLDS.items():  # step 3: data, run, verdict
        if a.world in (name, "both"):
            verdicts[name] = run_world(name, seed, effect, out, plan, pw, book, prior_csv).verdict.value
    for k, v in verdicts.items():
        sys.stdout.write(f"{k}: {v}  ({out / k / 'VERDICT.md'})\n")
    return verdicts


if __name__ == "__main__":
    main()
