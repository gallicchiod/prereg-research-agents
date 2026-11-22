"""Causality checks for entry and exit prices, a clairvoyant canary, and a parity check on prices and P&L.

Convention: ``bars`` is indexed by the OPEN time of each bar and has columns ``open`` and ``close`` (``high`` and
``low`` are needed only to accept declared limit orders). A decision taken at the close of bar ``j`` may only be
filled at ``close[j]`` (same timestamp) or ``open[j+1]`` (next bar). ``open[j]`` precedes the decision and is never
admissible. The one exception is a limit level declared at decision time: the fill is then allowed in a later bar
whose range contains the level.

Trade table columns: ``decision_ts``, ``entry_ts``, ``entry_price``, ``exit_decision_ts``, ``exit_ts``,
``exit_price``; optional ``entry_limit`` and ``exit_limit`` (declared limit prices, NaN if none).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
import pandas as pd

from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("causality")


class CausalityError(AssertionError):
    """Raised when a trade table contains an inadmissible price or a canary fails."""


@dataclass(frozen=True)
class PriceViolation:
    """One inadmissible price: which trade, which leg, and why."""

    trade: int
    leg: str
    reason: str


def _need(df: pd.DataFrame, cols: Sequence[str], name: str) -> None:
    miss = [c for c in cols if c not in df.columns]
    if miss:
        raise CausalityError(f"{name} lacks columns {miss}")


def _check_leg(
    leg: str, i: int, dec: pd.Timestamp, ts: pd.Timestamp, price: float, limit: float,
    bars: pd.DataFrame, pos: pd.Index, tol: float,
) -> list[PriceViolation]:
    out: list[PriceViolation] = []
    if dec not in bars.index or ts not in bars.index:
        return [PriceViolation(i, leg, "timestamp_not_in_bar_table")]
    if ts < dec:
        return [PriceViolation(i, leg, "fill_before_decision")]
    j, k = pos.get_loc(dec), pos.get_loc(ts)
    is_limit = not np.isnan(limit)
    if is_limit and abs(price - limit) <= tol:
        if k <= j:
            return [PriceViolation(i, leg, "limit_filled_not_after_decision")]
        if not {"high", "low"} <= set(bars.columns):
            raise CausalityError("high/low columns are required to check declared limit fills")
        if not (bars["low"].iloc[k] - tol <= limit <= bars["high"].iloc[k] + tol):
            return [PriceViolation(i, leg, "limit_outside_bar_range")]
        return out
    if k == j:
        if abs(price - bars["close"].iloc[j]) <= tol:
            return out
        if abs(price - bars["open"].iloc[j]) <= tol:
            return [PriceViolation(i, leg, "open_of_decision_bar")]
        return [PriceViolation(i, leg, "price_not_close_of_decision_bar")]
    if k == j + 1:
        if abs(price - bars["open"].iloc[k]) <= tol:
            return out
        return [PriceViolation(i, leg, "price_not_open_of_next_bar")]
    return [PriceViolation(i, leg, "fill_too_late_without_declared_limit")]


def check_trade_prices(trades: pd.DataFrame, bars: pd.DataFrame, *, tol: float = 1e-9) -> list[PriceViolation]:
    """Return every inadmissible entry/exit price in ``trades`` given the decision clock (see module docstring)."""
    _need(bars, ["open", "close"], "bars")
    _need(trades, ["decision_ts", "entry_ts", "entry_price", "exit_decision_ts", "exit_ts", "exit_price"], "trades")
    if not bars.index.is_monotonic_increasing or not bars.index.is_unique:
        raise CausalityError("bar index must be strictly increasing and unique")
    pos = bars.index
    el = trades["entry_limit"] if "entry_limit" in trades else pd.Series(np.nan, index=trades.index)
    xl = trades["exit_limit"] if "exit_limit" in trades else pd.Series(np.nan, index=trades.index)
    out: list[PriceViolation] = []
    for n, (idx, r) in enumerate(trades.iterrows()):
        out += _check_leg("entry", n, pd.Timestamp(r["decision_ts"]), pd.Timestamp(r["entry_ts"]),
                          float(r["entry_price"]), float(el.loc[idx]), bars, pos, tol)
        out += _check_leg("exit", n, pd.Timestamp(r["exit_decision_ts"]), pd.Timestamp(r["exit_ts"]),
                          float(r["exit_price"]), float(xl.loc[idx]), bars, pos, tol)
    _log.info(kv(event="price_check", trades=len(trades), violations=len(out)))
    return out


def assert_prices_causal(trades: pd.DataFrame, bars: pd.DataFrame, *, tol: float = 1e-9) -> None:
    """Raise ``CausalityError`` listing the first violations; silent if every price is admissible."""
    v = check_trade_prices(trades, bars, tol=tol)
    if v:
        head = "; ".join(f"trade {x.trade} {x.leg}: {x.reason}" for x in v[:5])
        raise CausalityError(f"{len(v)} inadmissible price(s): {head}")


# ------------------------------------------------------------------ canaries

def z_mean(x: Sequence[float] | pd.Series) -> float:
    """t-like z of the mean (mean / (std / sqrt(n))), NaNs dropped; 0 if the series is constant or too short."""
    a = pd.Series(x, dtype=float).dropna().to_numpy()
    if a.size < 2:
        return 0.0
    sd = a.std(ddof=1)
    return 0.0 if sd == 0 else float(a.mean() / (sd / np.sqrt(a.size)))


@dataclass(frozen=True)
class CanaryResult:
    """Both sides of the canary: the causal oracle must not cash, the look-ahead oracle must."""

    causal_z: float
    lookahead_z: float
    passed: bool
    reasons: list[str] = field(default_factory=list)


def clairvoyant_canary(
    backtest: Callable[[pd.Series], pd.Series],
    returns: pd.Series,
    *,
    causal_z_max: float = 4.0,
    lookahead_z_min: float = 3.0,
) -> CanaryResult:
    """Run a two-sided canary through the real pipeline.

    ``returns[t]`` is the return earned by a position decided at ``t``. ``backtest(signal)`` takes a +1/-1/0 signal
    indexed like ``returns`` and returns the net P&L per period, going through the pipeline's own execution.

    * The causal oracle ``sign(returns[t-1])`` uses only the past: its z must stay below ``causal_z_max`` in
      absolute value. If it cashes, the pipeline leaks the future into the price it trades at.
    * The look-ahead oracle ``sign(returns[t])`` peeks one period ahead: its z must exceed ``lookahead_z_min``.
      If it does not, the measurement is blind and any "clean" result is worthless.
    """
    oracle = np.sign(returns)
    causal = pd.Series(backtest(oracle.shift(1).fillna(0.0)), index=returns.index)
    look = pd.Series(backtest(oracle), index=returns.index)
    zc, zl = z_mean(causal), z_mean(look)
    reasons = []
    if abs(zc) >= causal_z_max:
        reasons.append(f"causal oracle cashes (|z|={abs(zc):.2f} >= {causal_z_max})")
    if zl <= lookahead_z_min:
        reasons.append(f"look-ahead oracle does not cash (z={zl:.2f} <= {lookahead_z_min}): blind measurement")
    res = CanaryResult(causal_z=zc, lookahead_z=zl, passed=not reasons, reasons=reasons)
    _log.info(kv(event="canary", causal_z=round(zc, 3), lookahead_z=round(zl, 3), passed=res.passed))
    return res


def require_canary(result: CanaryResult) -> None:
    """Raise ``CausalityError`` if the canary failed (no numbers may be produced)."""
    if not result.passed:
        raise CausalityError("; ".join(result.reasons))


def shifted_feature_z(backtest: Callable[[pd.DataFrame], pd.Series], features: pd.DataFrame, bars_ahead: int = 1) -> float:
    """z of the pipeline when every feature is advanced by ``bars_ahead`` (peeks into the future).

    Compare with the z of the unshifted run: a causal pipeline should improve a lot only if the features carry
    real information, and a pipeline whose z does not move at all is insensitive to the data it is given.
    """
    return z_mean(backtest(features.shift(-bars_ahead)))


# ------------------------------------------------------------------ parity

@dataclass(frozen=True)
class ParityReport:
    """Result of comparing two implementations on prices and P&L (not only signals)."""

    n: int
    max_abs_price_diff: float
    max_abs_pnl_diff: float
    n_mismatch: int
    ok: bool


def parity_check(
    a: pd.DataFrame, b: pd.DataFrame, *, key: str,
    price_cols: Sequence[str] = ("entry_price", "exit_price"), pnl_col: str = "pnl", tol: float = 1e-9,
) -> ParityReport:
    """Compare two trade tables row by row on ``key``: prices AND P&L must agree within ``tol``.

    Same signals with different prices is not parity. The trade sets must be identical; otherwise ``CausalityError``.
    """
    for name, df in (("a", a), ("b", b)):
        _need(df, [key, pnl_col, *price_cols], f"table {name}")
    if set(a[key]) != set(b[key]) or a[key].duplicated().any() or b[key].duplicated().any():
        raise CausalityError("tables do not contain the same unique set of trade keys")
    m = a.set_index(key).sort_index().add_suffix("_a").join(b.set_index(key).sort_index().add_suffix("_b"))
    pdiff = max(float(np.abs(m[f"{c}_a"] - m[f"{c}_b"]).max()) for c in price_cols)
    ldiff = float(np.abs(m[f"{pnl_col}_a"] - m[f"{pnl_col}_b"]).max())
    bad = np.zeros(len(m), dtype=bool)
    for c in (*price_cols, pnl_col):
        bad |= (np.abs(m[f"{c}_a"] - m[f"{c}_b"]) > tol).to_numpy()
    return ParityReport(n=len(m), max_abs_price_diff=pdiff, max_abs_pnl_diff=ldiff, n_mismatch=int(bad.sum()),
                        ok=not bad.any())
