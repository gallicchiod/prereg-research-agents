"""Null distributions by block, with re-selection inside every replica.

Two ideas are enforced by the API shape:

* A null replica must repeat the *whole* procedure (selection of parameters, features, thresholds, followed by the
  evaluation) on the permuted input. ``reselection_null`` accepts one callable that does exactly that; there is no
  way to pass an already-selected configuration. Select-then-test (choosing the winner on the real data and only
  then asking how often a permuted series beats it) is invalid and inflates false positives.
* The p-value is exact with the +1 correction: ``(1 + #{null >= observed}) / (n_draws + 1)``.

Pitfall (see ``exposure_neutral_mean``): a sign-flip null centred at zero will "reject" a net-long strategy on a
drifting asset by drift alone. Use a statistic that is neutral to static exposure, or a null that preserves the
exposure (permute positions, not returns).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence, Union

import numpy as np
import pandas as pd

from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("nulls")

Stat = Union[float, np.ndarray]


class NullError(ValueError):
    """Raised when a null cannot be built as declared (too few draws, ragged blocks...)."""


def spawn_rngs(seed: int, n: int) -> list[np.random.Generator]:
    """Return ``n`` independent generators derived from ``seed`` through ``SeedSequence.spawn``."""
    return [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(n)]


def min_draws_for(threshold: float) -> int:
    """Smallest ``n_draws`` such that the smallest attainable p, ``1/(n_draws+1)``, is below ``threshold``."""
    if not 0 < threshold < 1:
        raise NullError("threshold must be in (0, 1)")
    return int(math.floor(1.0 / threshold))


def exact_p(observed: float, null_stats: Sequence[float], alternative: str = "greater") -> float:
    """Exact Monte-Carlo p with the +1 correction. ``alternative`` is 'greater', 'less' or 'two-sided'."""
    ns = np.asarray(null_stats, dtype=float)
    if ns.size == 0 or not np.isfinite(ns).all() or not math.isfinite(observed):
        raise NullError("null statistics and the observed statistic must be finite and non-empty")
    if alternative == "greater":
        k = int((ns >= observed).sum())
    elif alternative == "less":
        k = int((ns <= observed).sum())
    elif alternative == "two-sided":
        k = int((np.abs(ns) >= abs(observed)).sum())
    else:
        raise NullError(f"unknown alternative {alternative!r}")
    return (1 + k) / (ns.size + 1)


def session_ids(index: pd.DatetimeIndex, tz: str | None = None) -> np.ndarray:
    """Integer block label per timestamp: the calendar day (optionally after converting to ``tz``)."""
    idx = index.tz_convert(tz) if (tz and index.tz is not None) else index
    return pd.factorize(idx.normalize())[0]


def sign_flip_by_block(x: np.ndarray, blocks: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Flip the sign of whole blocks with probability 1/2 (keeps within-block structure and magnitudes)."""
    x = np.asarray(x, dtype=float)
    blocks = np.asarray(blocks)
    uniq, inv = np.unique(blocks, return_inverse=True)
    signs = rng.choice([-1.0, 1.0], size=uniq.size)
    return x * signs[inv]


def permute_within_blocks(x: np.ndarray, blocks: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Shuffle values inside each block independently (keeps each block's marginal distribution)."""
    x = np.asarray(x)
    out = x.copy()
    blocks = np.asarray(blocks)
    for b in np.unique(blocks):
        pos = np.flatnonzero(blocks == b)
        out[pos] = x[rng.permutation(pos)]
    return out


def permute_block_order(x: np.ndarray, blocks: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Permute whole blocks among each other (blocks must have equal length; keeps intra-block paths)."""
    x = np.asarray(x)
    blocks = np.asarray(blocks)
    uniq = np.unique(blocks)
    pos = [np.flatnonzero(blocks == b) for b in uniq]
    if len({p.size for p in pos}) != 1:
        raise NullError("permute_block_order needs blocks of equal length")
    perm = rng.permutation(len(uniq))
    out = x.copy()
    for dst, src in enumerate(perm):
        out[pos[dst]] = x[pos[src]]
    return out


@dataclass(frozen=True)
class NullResult:
    """Observed statistic(s), the null draws and the exact p-value(s)."""

    observed: np.ndarray
    null_stats: np.ndarray  # shape (n_draws, k)
    p: np.ndarray
    n_draws: int
    seed: int
    calls: int

    def p_of(self, i: int = 0) -> float:
        """p-value of statistic ``i``."""
        return float(self.p[i])


def reselection_null(
    data: object,
    procedure: Callable[[object], Stat],
    permute: Callable[[object, np.random.Generator], object],
    *,
    n_draws: int,
    seed: int,
    min_threshold: float | None = None,
    alternative: str = "greater",
) -> NullResult:
    """Null with re-selection inside every replica.

    ``procedure(data)`` must run the complete pipeline (selection of every tunable choice, then evaluation) and
    return the statistic (a float, or a 1-D array for several declared statistics). It is called once on the real
    data and once per replica on ``permute(data, rng)``; the number of calls is recorded and checked. If
    ``min_threshold`` is given (for example the rank-1 Holm threshold), ``n_draws`` must be large enough for
    ``1/(n_draws+1) < min_threshold``; otherwise ``NullError`` (a null that cannot reach the bar is not run).
    """
    if n_draws < 1:
        raise NullError("n_draws must be >= 1")
    if min_threshold is not None and 1.0 / (n_draws + 1) >= min_threshold:
        raise NullError(
            f"n_draws={n_draws} cannot resolve threshold {min_threshold}: need >= {min_draws_for(min_threshold)}"
        )
    calls = 0

    def run(d: object) -> np.ndarray:
        nonlocal calls
        calls += 1
        v = np.atleast_1d(np.asarray(procedure(d), dtype=float))
        if v.ndim != 1 or not np.isfinite(v).all():
            raise NullError("procedure must return a finite float or a finite 1-D array")
        return v

    observed = run(data)
    rngs = spawn_rngs(seed, n_draws)
    null = np.empty((n_draws, observed.size))
    for i, rng in enumerate(rngs):
        null[i] = run(permute(data, rng))
    if calls != n_draws + 1:  # structural guard: every replica re-ran the procedure
        raise NullError(f"expected {n_draws + 1} procedure calls, got {calls}")
    p = np.array([exact_p(float(observed[j]), null[:, j], alternative) for j in range(observed.size)])
    _log.info(kv(event="null_done", n_draws=n_draws, seed=seed, p=p.tolist()))
    return NullResult(observed=observed, null_stats=null, p=p, n_draws=n_draws, seed=seed, calls=calls)


def exposure_neutral_mean(position: np.ndarray, returns: np.ndarray) -> float:
    """Mean of ``(position - mean(position)) * returns``: zero for any constant position, whatever the drift.

    A net-long strategy on a drifting asset has a positive plain mean P&L; against a zero-centred sign-flip null it
    looks significant by drift alone. This statistic removes the static-exposure component, so only timing counts.
    """
    pos = np.asarray(position, dtype=float)
    r = np.asarray(returns, dtype=float)
    return float(np.mean((pos - pos.mean()) * r))
