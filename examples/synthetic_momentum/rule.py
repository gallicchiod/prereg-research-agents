"""The frozen rule of the example: an intraday momentum rule with a small declared grid, walk-forward selection.

Decision clock (this is the causal contract of the plan):

* lookback ``L`` minutes: the decision is taken at the CLOSE of bar ``L-1`` of the session, using ``close[L-1]`` and
  ``open[0]`` only; the side is ``sign(close[L-1] / open[0] - 1)``;
* entry at ``open[L]`` (first bar after the decision), exit at ``close[L-1+H]`` (the exit time is fixed by the clock,
  declared in advance), ``H`` in minutes;
* grid: ``L in {15, 30, 60}`` x ``H in {30, 60}``, six variants, ONE selection per walk-forward fold: the variant
  with the best mean net P&L in the training days;
* the round trip is charged from the cost book (fees plus half the spread at its floor, twice), at the entry price.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from prereg_validation.costs import CostBook
from prereg_validation.walkforward import Split

LOOKBACKS = (15, 30, 60)
HOLDS = (30, 60)
COMBOS = [(lb, h) for lb in LOOKBACKS for h in HOLDS]
INSTRUMENT = "EXAMPLE"
BARS_PER_DAY = 390


@dataclass(frozen=True)
class Study:
    """Per-day, per-variant arrays: ``side`` in {-1,0,1}, simple forward return ``fwd`` and round-trip cost in bps."""

    side: np.ndarray   # (D, 6)
    fwd: np.ndarray    # (D, 6)  close[L-1+H] / open[L] - 1
    cost: np.ndarray   # (D, 6)  round-trip cost in bps at the entry price

    @property
    def n_days(self) -> int:
        """Number of days."""
        return self.side.shape[0]

    def net_bps(self) -> np.ndarray:
        """Net P&L per day and variant in bps."""
        return self.side * self.fwd * 1e4 - self.cost * (self.side != 0)


def build_study(open_: np.ndarray, close: np.ndarray, book: CostBook) -> Study:
    """Compute the study arrays from ``(D, M)`` open/close arrays (M >= 120)."""
    sides, fwds, costs = [], [], []
    for lb, h in COMBOS:
        sides.append(np.sign(close[:, lb - 1] / open_[:, 0] - 1.0))
        fwds.append(close[:, lb - 1 + h] / open_[:, lb] - 1.0)
        costs.append(book.round_trip_bps(INSTRUMENT, open_[:, lb]))
    return Study(np.column_stack(sides), np.column_stack(fwds), np.column_stack(costs))


def permute_days(study: Study, rng: np.random.Generator) -> Study:
    """Null: permute whole days of the forward returns among days (the day is the block), keep sides and costs.

    Positions (and so exposure) are untouched; only the link between the morning signal and the later return is cut.
    """
    return replace(study, fwd=study.fwd[rng.permutation(study.n_days)])


@dataclass(frozen=True)
class WalkForwardRun:
    """Outcome of selection + evaluation: chosen variant per fold, OOS days, variants and net P&L per OOS day."""

    chosen: list[int]
    days: np.ndarray
    variant: np.ndarray
    pnl: np.ndarray


def run_walk_forward(study: Study, splits: list[Split]) -> WalkForwardRun:
    """Select the best variant on each training block, then trade it on the test block."""
    net = study.net_bps()
    chosen, days, variant, pnl = [], [], [], []
    for s in splits:
        g = int(np.argmax(net[s.train].mean(axis=0)))
        chosen.append(g)
        days.append(s.test)
        variant.append(np.full(s.test.size, g))
        pnl.append(net[s.test, g])
    return WalkForwardRun(chosen, np.concatenate(days), np.concatenate(variant), np.concatenate(pnl))


def statistics(study: Study, splits: list[Split]) -> np.ndarray:
    """The two declared statistics: [mean net P&L per trade (bps), share of winning trades]."""
    r = run_walk_forward(study, splits)
    return np.array([r.pnl.mean(), float((r.pnl > 0).mean())])


def build_trades(
    bars: pd.DataFrame, days: np.ndarray, variant: np.ndarray, side: np.ndarray, book: CostBook,
) -> pd.DataFrame:
    """Trade table straight from the bar table (independent of ``Study``): timestamps, prices, side, costs, P&L.

    ``days`` are session indices, ``variant`` indexes ``COMBOS``, ``side`` is +1/-1 (flat days are dropped).
    """
    keep = side != 0
    days, variant, side = days[keep], variant[keep], side[keep]
    lb = np.array([COMBOS[v][0] for v in variant])
    hold = np.array([COMBOS[v][1] for v in variant])
    base = days * BARS_PER_DAY
    op, cl, ix = bars["open"].to_numpy(), bars["close"].to_numpy(), bars.index
    entry_px, exit_px = op[base + lb], cl[base + lb - 1 + hold]
    gross = side * (exit_px / entry_px - 1.0) * 1e4
    cost = book.round_trip_bps(INSTRUMENT, entry_px)
    return pd.DataFrame({
        "trade_id": np.arange(days.size), "day": days, "variant": variant, "side": side,
        "decision_ts": ix[base + lb - 1], "entry_ts": ix[base + lb], "entry_price": entry_px,
        "exit_decision_ts": ix[base + lb - 1 + hold], "exit_ts": ix[base + lb - 1 + hold], "exit_price": exit_px,
        "gross_bps": gross, "cost_bps": cost, "pnl": gross - cost,
    })
