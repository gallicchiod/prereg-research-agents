"""End-to-end tests of the synthetic example (no market data is involved anywhere)."""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from prereg_validation import causality, costs, nulls
from prereg_validation.walkforward import walk_forward_splits

EX = Path(__file__).resolve().parents[1] / "examples" / "synthetic_momentum"
sys.path.insert(0, str(EX))
import generate_data as gd  # noqa: E402
import rule  # noqa: E402


def _load_runner():
    spec = importlib.util.spec_from_file_location("run_example", EX / "run_example.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def full_run(tmp_path_factory):
    out = tmp_path_factory.mktemp("example_out")
    verdicts = _load_runner().main(["--out", str(out)])
    return out, verdicts


def test_no_effect_is_not_confirmed_and_planted_effect_is(full_run):
    _, v = full_run
    assert v["no_effect"] == "FALSIFIED"
    assert v["planted_effect"] == "CONFIRMED"


def test_artefacts_and_results_schema(full_run):
    out, _ = full_run
    for world in ("no_effect", "planted_effect"):
        r = json.loads((out / world / "results.json").read_text())
        assert r["schema"] == "research_results_v1" and r["holdout_accessed"] is False
        assert len(r["pvalues"]) == 2 and sum(p["primary"] for p in r["pvalues"]) == 1
        assert r["canary"]["lookahead_z"] > 3 and abs(r["canary"]["causal_z"]) < 4
        assert r["costs"]["present"] and r["metrics"]["cumulative_n"] == 22
        man = json.loads((out / world / "manifest.json").read_text())
        assert man["finished_utc"] and "results.json" in man["outputs"] and man["data"][0]["rows"] == 600 * 390
    assert (out / "plan.md.seal.json").exists()
    assert "Effect sought" in (out / "plan.md").read_text()


def test_generator_is_deterministic_and_effect_is_planted():
    a = gd.generate_world(3, 40, 5.0)
    b = gd.generate_world(3, 40, 5.0)
    assert a.equals(b)
    assert not a.equals(gd.generate_world(4, 40, 5.0))
    o, c = gd.simulate_days(4000, np.random.default_rng(0), 5.0, n_minutes=120)
    morning = np.sign(np.log(c[:, 29] / o[:, 0]))
    after = np.log(c[:, 89] / o[:, 30]) * 1e4
    assert (morning * after).mean() > 3.0
    o0, c0 = gd.simulate_days(4000, np.random.default_rng(0), 0.0, n_minutes=120)
    after0 = np.log(c0[:, 89] / o0[:, 30]) * 1e4
    assert abs((np.sign(np.log(c0[:, 29] / o0[:, 0])) * after0).mean()) < 1.5


def test_entry_at_open_of_decision_bar_is_caught_in_the_example_pipeline():
    book = costs.CostBook.load(EX / "costs_example.json")
    bars = gd.generate_world(5, 30, 0.0)
    days = np.arange(30)
    side = np.ones(30)
    trades = rule.build_trades(bars, days, np.full(30, 1), side, book)
    assert causality.check_trade_prices(trades, bars) == []
    bad = trades.copy()
    base = bad["day"].to_numpy() * rule.BARS_PER_DAY
    lb = rule.COMBOS[1][0]
    bad["entry_ts"] = bars.index[base + lb - 1]                # same bar as the decision...
    bad["entry_price"] = bars["open"].to_numpy()[base + lb - 1]  # ...at its open: a look-ahead
    assert {v.reason for v in causality.check_trade_prices(bad, bars)} == {"open_of_decision_bar"}


def test_no_effect_false_positive_rate_is_controlled():
    """Re-selection null on pure noise: the primary p-value must be roughly uniform (rate of p<=0.1 near 10 %)."""
    book = costs.CostBook.load(EX / "costs_example.json")
    sp = walk_forward_splits(600, n_splits=4, test_size=100, min_train=150, embargo=1)
    ps = []
    for k in range(60):
        o, c = gd.simulate_days(600, np.random.default_rng(np.random.SeedSequence([9, k])), 0.0, n_minutes=120)
        study = rule.build_study(o, c, book)
        ps.append(nulls.reselection_null(study, lambda s: rule.statistics(s, sp)[0], rule.permute_days,
                                         n_draws=199, seed=k).p_of())
    rate = np.mean(np.array(ps) <= 0.10)
    assert rate <= 0.25  # expected 0.10; generous bound for 60 trials
