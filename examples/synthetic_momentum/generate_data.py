"""Seeded generator of synthetic 1-minute bars for ONE fictitious instrument ("EXAMPLE"), and of a prior ledger.

No market data is used anywhere in this example. Generator, per day and per minute:

* returns ``r[d, m] ~ N(0, vol_bps)`` (default 2 bps per minute, independent);
* the open of a bar is the previous close times ``exp(g)`` with ``g ~ N(0, 0.3 bps)`` inside a day and
  ``N(0, 10 bps)`` for the first bar (an overnight gap); the close is ``open * exp(r)``;
* PLANTED EFFECT (``effect_bps > 0``): after the first 30 minutes of a day, a drift totalling ``effect_bps`` basis
  points is added, spread evenly over minutes 30..89, in the direction of the sign of the sum of the first 30
  minute-returns. With ``effect_bps = 0`` there is no relationship between the morning and the afternoon.

Everything is derived from ``numpy.random.SeedSequence``; the same seed gives bit-identical bars.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

MINUTES_PER_DAY = 390
START_PRICE = 4000.0


def simulate_days(
    n_days: int, rng: np.random.Generator, effect_bps: float, *, n_minutes: int = MINUTES_PER_DAY,
    vol_bps: float = 2.0, start_price: float = START_PRICE,
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(open, close)`` arrays of shape ``(n_days, n_minutes)``. ``n_minutes >= 90`` is required."""
    if n_minutes < 90:
        raise ValueError("n_minutes must be at least 90 (the planted effect lives in minutes 30..89)")
    r = rng.normal(0.0, vol_bps * 1e-4, (n_days, n_minutes))
    side = np.where(r[:, :30].sum(axis=1) >= 0, 1.0, -1.0)
    r[:, 30:90] += (side * effect_bps * 1e-4 / 60.0)[:, None]
    g = rng.normal(0.0, 0.3e-4, (n_days, n_minutes))
    g[:, 0] = rng.normal(0.0, 10e-4, n_days)
    log_close = np.log(start_price) + np.cumsum((g + r).ravel()).reshape(n_days, n_minutes)
    log_open = log_close - r
    return np.exp(log_open), np.exp(log_close)


def bars_frame(open_: np.ndarray, close: np.ndarray) -> pd.DataFrame:
    """DataFrame indexed by bar OPEN time (``ts``) with open/high/low/close (high/low = extremes of open/close)."""
    n_days, n_min = open_.shape
    days = pd.bdate_range("2024-01-02", periods=n_days)
    offsets = pd.to_timedelta(9.5 * 60 + np.arange(n_min), unit="m").to_numpy()
    idx = (days.to_numpy().astype("datetime64[ns]")[:, None] + offsets[None, :]).ravel()
    o, c = open_.ravel(), close.ravel()
    return pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c},
                        index=pd.DatetimeIndex(idx, name="ts"))


def generate_world(seed: int, n_days: int, effect_bps: float) -> pd.DataFrame:
    """Full-day bars for one world. ``seed`` fixes the bars; ``effect_bps`` is 0 (no effect) or the planted effect."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, 101]))
    o, c = simulate_days(n_days, rng, effect_bps)
    return bars_frame(o, c)


def generate_prior_ledger_rows(seed: int = 5, n: int = 20) -> list[dict[str, str]]:
    """Synthetic 'already spent' trials on the same fictitious instrument: n rows, 4 counted but never run.

    p-values are drawn uniformly in [0.05, 1] so that none of them passes on its own; they only widen N.
    """
    rng = np.random.default_rng(np.random.SeedSequence([seed, 202]))
    p = rng.uniform(0.05, 1.0, n)
    rows = []
    for i in range(n):
        run = i >= 4
        rows.append({
            "trial_id": f"prior:{i:02d}", "date": "2026-01-15", "campaign": "prior-sweeps", "instrument": "EXAMPLE",
            "variant": f"earlier-variant-{i:02d}", "params": "{}", "seed": str(seed), "data_hash": "",
            "metric": "", "p_value": f"{p[i]:.4f}" if run else "",
            "status": "executed" if run else "counted_not_executed", "source": "synthetic",
        })
    return rows


def main() -> None:
    """CLI: write bars of one world to a CSV file."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--days", type=int, default=600)
    ap.add_argument("--effect-bps", type=float, default=0.0)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    generate_world(a.seed, a.days, a.effect_bps).to_csv(a.out)


if __name__ == "__main__":
    main()
