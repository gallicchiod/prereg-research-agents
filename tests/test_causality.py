import numpy as np
import pandas as pd
import pytest

from prereg_validation import causality as C


@pytest.fixture
def bars():
    idx = pd.date_range("2026-01-05 09:30", periods=40, freq="min")
    rng = np.random.default_rng(0)
    close = 100 + np.cumsum(rng.normal(0, 0.1, 40))
    open_ = np.r_[close[0], close[:-1]] + rng.normal(0, 0.02, 40)
    return pd.DataFrame({"open": open_, "close": close, "high": np.maximum(open_, close) + 0.05,
                         "low": np.minimum(open_, close) - 0.05}, index=idx)


def _trade(bars, j, entry="next_open", exit_="close", hold=10):
    ts = bars.index
    e_ts, e_px = (ts[j + 1], bars["open"].iloc[j + 1]) if entry == "next_open" else \
                 (ts[j], bars["close"].iloc[j]) if entry == "close" else (ts[j], bars["open"].iloc[j])
    k = j + hold
    return {"decision_ts": ts[j], "entry_ts": e_ts, "entry_price": e_px,
            "exit_decision_ts": ts[k], "exit_ts": ts[k], "exit_price": bars["close"].iloc[k]}


def test_admissible_entries_pass(bars):
    t = pd.DataFrame([_trade(bars, 3, "next_open"), _trade(bars, 5, "close")])
    assert C.check_trade_prices(t, bars) == []
    C.assert_prices_causal(t, bars)


def test_open_of_decision_bar_is_caught(bars):
    t = pd.DataFrame([_trade(bars, 3, "next_open"), _trade(bars, 7, "open")])
    v = C.check_trade_prices(t, bars)
    assert [(x.trade, x.leg, x.reason) for x in v] == [(1, "entry", "open_of_decision_bar")]
    with pytest.raises(C.CausalityError):
        C.assert_prices_causal(t, bars)


def test_other_violations(bars):
    t = pd.DataFrame([_trade(bars, 3)])
    t.loc[0, "entry_price"] += 0.5
    assert C.check_trade_prices(t, bars)[0].reason == "price_not_open_of_next_bar"
    t = pd.DataFrame([_trade(bars, 3)])
    t.loc[0, "entry_ts"] = bars.index[1]
    assert C.check_trade_prices(t, bars)[0].reason == "fill_before_decision"
    t = pd.DataFrame([_trade(bars, 3)])
    t.loc[0, "entry_ts"] = bars.index[9]
    assert C.check_trade_prices(t, bars)[0].reason == "fill_too_late_without_declared_limit"
    t = pd.DataFrame([_trade(bars, 3)]).drop(columns=["exit_price"])
    with pytest.raises(C.CausalityError):
        C.check_trade_prices(t, bars)


def test_declared_limit_is_the_only_exception(bars):
    lvl = float(bars["close"].iloc[3] + 0.0)
    t = pd.DataFrame([_trade(bars, 3)])
    k = 6
    lim = float((bars["low"].iloc[k] + bars["high"].iloc[k]) / 2)
    t.loc[0, ["entry_ts", "entry_price"]] = [bars.index[k], lim]
    t["entry_limit"] = lim
    t["exit_limit"] = np.nan
    assert C.check_trade_prices(t, bars) == []
    t["entry_limit"] = lim + 10  # declared level differs from the fill price: not an exception
    assert C.check_trade_prices(t, bars)[0].reason == "fill_too_late_without_declared_limit"
    t["entry_limit"] = lim
    t.loc[0, ["entry_price"]] = bars["high"].iloc[k] + 1
    t["entry_limit"] = bars["high"].iloc[k] + 1
    assert C.check_trade_prices(t, bars)[0].reason == "limit_outside_bar_range"


def _bt(returns, lookahead_bug=False, cost=0.0):
    """Toy pipeline: P&L of period t is signal[t] * returns[t]; the bug adds a peek at the realised return."""
    def f(sig):
        s = sig.copy()
        if lookahead_bug:
            s = np.sign(returns) * 0.5 + s * 0.5  # the pipeline itself leaks the future
        return s * returns - cost * s.abs()
    return f


def test_canary_passes_on_clean_pipeline_and_flags_leaky_one():
    r = pd.Series(np.random.default_rng(4).normal(0, 1, 3000))
    ok = C.clairvoyant_canary(_bt(r), r)
    assert ok.passed and abs(ok.causal_z) < 4 and ok.lookahead_z > 3
    C.require_canary(ok)
    leaky = C.clairvoyant_canary(_bt(r, lookahead_bug=True), r)
    assert not leaky.passed and any("causal oracle cashes" in x for x in leaky.reasons)
    with pytest.raises(C.CausalityError):
        C.require_canary(leaky)


def test_canary_flags_blind_measurement():
    r = pd.Series(np.random.default_rng(4).normal(0, 1, 3000))
    blind = C.clairvoyant_canary(lambda s: pd.Series(np.random.default_rng(0).normal(size=len(s))), r)
    assert not blind.passed and any("blind" in x for x in blind.reasons)


def test_shifted_feature_z_moves_with_information():
    rng = np.random.default_rng(1)
    ret = pd.Series(rng.normal(size=4000))
    feat = pd.DataFrame({"f": ret.shift(-1).fillna(0)})  # feature at t = return of t+1 (it IS the future)
    bt = lambda f: np.sign(f["f"]) * ret.shift(-1)  # position at t earns the return of t+1
    assert C.shifted_feature_z(bt, feat, 0) > 10
    assert abs(C.shifted_feature_z(bt, feat, -1)) < 4  # pushed back by one bar: no information left


def test_parity_compares_prices_and_pnl_not_just_signals():
    a = pd.DataFrame({"id": [1, 2, 3], "entry_price": [100.0, 101, 102], "exit_price": [101.0, 100, 103],
                      "pnl": [1.0, -1, 1]})
    assert C.parity_check(a, a.copy(), key="id").ok
    b = a.copy()
    b["entry_price"] = a["entry_price"] - 0.5  # same signals, optimistic fills
    b["pnl"] = a["pnl"] + 0.5
    r = C.parity_check(a, b, key="id")
    assert not r.ok and r.max_abs_price_diff == pytest.approx(0.5) and r.n_mismatch == 3
    with pytest.raises(C.CausalityError):
        C.parity_check(a, b.iloc[:2], key="id")
