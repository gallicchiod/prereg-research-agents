"""Simulation-based power, minimum detectable effect and required sample size.

The user supplies a generator of synthetic data under a given effect and the decision rule (a test returning a
p-value, or a statistic with a critical value from a null). Everything is seeded; there is no closed-form shortcut
except ``analytic_mean_power``, kept as a cross-check.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

import numpy as np

from prereg_validation.logging_utils import get_logger, kv
from prereg_validation.nulls import spawn_rngs

_log = get_logger("power")


class PowerError(ValueError):
    """Raised for inconsistent power requests (for instance a target that no effect in the grid reaches)."""


Simulator = Callable[[float, int, np.random.Generator], object]
PTest = Callable[[object], float]


def simulated_power(
    simulate: Simulator, test: PTest, *, effect: float, n: int, alpha: float, n_sims: int, seed: int
) -> float:
    """Fraction of ``n_sims`` synthetic datasets (effect ``effect``, size ``n``) whose p-value is ``<= alpha``."""
    if not 0 < alpha < 1 or n_sims < 1:
        raise PowerError("alpha must be in (0,1) and n_sims >= 1")
    hits = 0
    for rng in spawn_rngs(seed, n_sims):
        if test(simulate(effect, n, rng)) <= alpha:
            hits += 1
    return hits / n_sims


def power_from_null(null_stats: Sequence[float], alt_stats: Sequence[float], alpha: float) -> float:
    """Power of a one-sided test whose p-value is read from a null sample.

    Each alternative statistic gets the same exact p-value it would get in a real run, ``(1 + #{null >= s}) / (m + 1)``;
    power is the share with ``p <= alpha``. Needs ``m + 1 >= 1/alpha`` null draws, otherwise ``PowerError``.
    """
    ns = np.sort(np.asarray(null_stats, dtype=float))
    m = ns.size
    if m + 1 < 1.0 / alpha:
        raise PowerError(f"{m} null draws cannot resolve alpha={alpha}")
    alt = np.asarray(alt_stats, dtype=float)
    n_ge = m - np.searchsorted(ns, alt, side="left")  # number of null draws >= each alternative statistic
    p = (1 + n_ge) / (m + 1)
    return float((p <= alpha).mean())


def minimum_detectable_effect(
    power_at: Callable[[float], float], effects: Sequence[float], *, target: float = 0.8
) -> float:
    """Smallest effect in ``effects`` (ascending) whose power reaches ``target``, linearly interpolated.

    ``power_at(effect)`` returns the simulated power. ``PowerError`` if even the largest effect falls short.
    """
    grid = sorted(float(e) for e in effects)
    prev_e, prev_p = None, None
    for e in grid:
        p = power_at(e)
        if p >= target:
            if prev_e is None or p == prev_p:
                return e
            return prev_e + (target - prev_p) * (e - prev_e) / (p - prev_p)
        prev_e, prev_p = e, p
    raise PowerError(f"target power {target} not reached by any effect up to {grid[-1]}")


def required_sample_size(
    power_at_n: Callable[[int], float], sizes: Sequence[int], *, target: float = 0.8
) -> int:
    """Smallest sample size in ``sizes`` (ascending) whose simulated power reaches ``target``."""
    for n in sorted(int(s) for s in sizes):
        if power_at_n(n) >= target:
            return n
    raise PowerError(f"target power {target} not reached up to n={max(sizes)}")


@dataclass(frozen=True)
class PowerReport:
    """What the sealed plan must state about power."""

    power_pct: float
    effect_sought: float
    mde80: float | None
    alpha: float
    n: int


def analytic_mean_power(effect: float, sigma: float, n: int, alpha: float) -> float:
    """Normal-approximation power of a one-sided z-test on a mean (cross-check for the simulator)."""
    if sigma <= 0 or n < 1:
        raise PowerError("sigma > 0 and n >= 1 required")
    z_alpha = _norm_ppf(1 - alpha)
    return 1.0 - _norm_cdf(z_alpha - effect * math.sqrt(n) / sigma)


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    lo, hi = -10.0, 10.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if _norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)
