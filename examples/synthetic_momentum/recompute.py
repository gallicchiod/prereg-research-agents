"""Independent recomputation, the validator's way: from the raw files only, with code that shares nothing with
``rule.py`` or the library.

Inputs: ``bars.csv`` (columns ts, open, high, low, close), ``trades.csv`` (ids, timestamps, side, reported numbers)
and the cost-book JSON. Output: a table of recomputed prices and P&L per trade, plus summary metrics.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def recompute(bars_csv: Path, trades_csv: Path, book_json: Path, instrument: str = "EXAMPLE") -> tuple[pd.DataFrame, dict]:
    """Return ``(table, metrics)`` recomputed by looking prices up by timestamp in the raw bar file."""
    bars = pd.read_csv(bars_csv, parse_dates=["ts"]).set_index("ts")
    tr = pd.read_csv(trades_csv, parse_dates=["entry_ts", "exit_ts"])
    spec = json.loads(Path(book_json).read_text())["instruments"][instrument]
    entry = bars.loc[tr["entry_ts"], "open"].to_numpy()
    exit_ = bars.loc[tr["exit_ts"], "close"].to_numpy()
    mult = spec["multiplier"]
    per_side_usd = (spec["commission_per_side"] + spec["exchange_fee_per_side"]
                    + 0.5 * max(spec.get("spread_ticks_floor", 1), 1) * spec["tick"] * mult)
    round_trip_bps = 2.0 * per_side_usd / (entry * mult) * 1e4
    pnl = tr["side"].to_numpy() * (exit_ / entry - 1.0) * 1e4 - round_trip_bps
    table = pd.DataFrame({"trade_id": tr["trade_id"], "entry_price": entry, "exit_price": exit_, "pnl": pnl})
    metrics = {"n_trades": int(len(tr)), "mean_net_bps": float(pnl.mean()), "hit_rate": float((pnl > 0).mean()),
               "total_net_bps": float(pnl.sum())}
    return table, metrics
