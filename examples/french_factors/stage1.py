"""Stage 1 of the plan under note 1: calibration statistics, canaries C1-C3 and the power gate.

Plan Sec. 7, 8, 11, with the test replaced by note 1 Sec. 5: the block bootstrap-t on the 20 yearly block means.
``bootstrap_t_p`` reproduces ``nulls.reselection_null(data=b, procedure=t, permute=recentred_block_resample, ...)``
with the same generators (same ``SeedSequence`` children, same ``rng.integers`` call) in chunks;
``tests/test_french_factors.py`` shows it returns the same p on five fixed series and seeds (plan Sec. 8 step 3).
With ``stop_above`` set it stops once ``p > stop_above`` is certain and returns the lower bound reached; every p at or
below ``stop_above`` is exact.
"""
from __future__ import annotations

import math
from concurrent.futures import Executor
from typing import Any, Callable

import numpy as np

from prereg_validation import nulls, power

BLOCK = 12
N_TEST = 240
N_UNITS = N_TEST // BLOCK
N_SIMS = 2000
N_DRAWS = 1999
ALPHA_FAMILY = 0.05
N_FAMILY = 3
ALPHA1 = ALPHA_FAMILY / N_FAMILY
KAPPA = 1.0
GATE_POWER_PCT = 60.0
MDE_GRID = [round(0.10 * i, 2) for i in range(16)]
SEEDS = {"power": {"HML": 111, "RMW": 112, "UMD": 113}, "size_canary": {"HML": 121, "RMW": 122, "UMD": 123},
         "planted_canary": {"HML": 131, "RMW": 132, "UMD": 133}, "test_null": {"HML": 141, "RMW": 142, "UMD": 143}}
# McLean and Pontiff (2016): 26% lower out of sample, 58% lower post publication (plan Sec. 8).
DECAY = {"HML": 0.58, "UMD": 0.58, "RMW": (96 * 0.26 + 144 * 0.58) / 240}
_CHUNK = 500


# ---------------------------------------------------------------- the test of note 1 Sec. 5

def block_means(x: np.ndarray, block: int = BLOCK) -> np.ndarray:
    """Means of the consecutive ``block``-month chunks (yearly block means)."""
    x = np.asarray(x, dtype=float)
    if len(x) % block:
        raise ValueError("length must be a multiple of the block length")
    return x.reshape(-1, block).mean(axis=1)


def studentised(b: np.ndarray) -> np.ndarray:
    """``mean(b) / (sd(b, ddof=1) / sqrt(n))`` along the last axis."""
    b = np.asarray(b, dtype=float)
    return b.mean(axis=-1) / (b.std(axis=-1, ddof=1) / math.sqrt(b.shape[-1]))


def recentred_block_resample(b: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """One bootstrap replica under H0: draw n indices with replacement, recentre at the observed mean."""
    return b[rng.integers(0, len(b), size=len(b))] - b.mean()


def bootstrap_t_p(series: np.ndarray, seed: int, *, n_draws: int = N_DRAWS, stop_above: float | None = None) -> float:
    """Exact bootstrap-t p of note 1 Sec. 5 for a 240-month net series; vectorised, same generators as the toolkit."""
    b = block_means(series)
    n = len(b)
    t_obs = float(studentised(b))
    ss = np.random.SeedSequence(seed)
    k_max = None if stop_above is None else math.floor(stop_above * (n_draws + 1)) - 1  # p<=stop_above <=> k<=k_max
    k, done = 0, 0
    mean_b = b.mean()
    while done < n_draws:
        c = min(_CHUNK, n_draws - done)
        idx = np.empty((c, n), dtype=np.int64)
        for i, child in enumerate(ss.spawn(c)):
            idx[i] = np.random.default_rng(child).integers(0, n, size=n)
        star = b[idx] - mean_b
        sd = star.std(axis=1, ddof=1)
        if (sd == 0).any():
            raise nulls.NullError("a replica has zero standard deviation: hard error, not a skipped replica")
        k += int((studentised(star) >= t_obs).sum())
        done += c
        if k_max is not None and k > k_max:
            break
    return (1 + k) / (n_draws + 1)  # if stopped early, a lower bound already above stop_above


def reference_p(series: np.ndarray, seed: int, *, n_draws: int = N_DRAWS) -> float:
    """The same p through the toolkit's ``reselection_null`` (used by the equivalence test)."""
    res = nulls.reselection_null(block_means(series), lambda d: float(studentised(d)), recentred_block_resample,
                                 n_draws=n_draws, seed=seed, min_threshold=ALPHA1, alternative="greater")
    return res.p_of(0)


# ---------------------------------------------------------------- power simulation (plan Sec. 8)

def make_simulator(base: np.ndarray, *, n: int = N_TEST, block: int = BLOCK) -> Callable[..., Any]:
    """``simulate(effect, n, rng)``: moving-block bootstrap (non-circular) of ``base + effect``; also draws the seed."""
    base = np.asarray(base, dtype=float)

    def simulate(effect: float, n_obs: int, rng: np.random.Generator) -> tuple[np.ndarray, int]:
        starts = rng.integers(0, len(base) - block + 1, size=n_obs // block)
        series = np.concatenate([base[s:s + block] for s in starts]) + effect
        return series, int(rng.integers(0, 2**32))

    return simulate


def make_test(alpha: float = ALPHA1, *, n_draws: int = N_DRAWS) -> Callable[[Any], float]:
    """``test((series, null_seed))``: the exact p of note 1 Sec. 5 (early-stopped once p > alpha is certain)."""
    def test(pair: Any) -> float:
        series, null_seed = pair
        return bootstrap_t_p(series, null_seed, n_draws=n_draws, stop_above=alpha)
    return test


def _hits(args: tuple) -> int:
    base, effect, n_obs, alpha, seed, n_sims, lo, hi, n_draws = args
    simulate, test = make_simulator(base), make_test(alpha, n_draws=n_draws)
    rngs = nulls.spawn_rngs(seed, n_sims)[lo:hi]
    return sum(1 for rng in rngs if test(simulate(effect, n_obs, rng)) <= alpha)


def power_of(base: np.ndarray, effect: float, *, seed: int, ex: Executor | None, n_sims: int = N_SIMS,
             n_obs: int = N_TEST, alpha: float = ALPHA1, n_draws: int = N_DRAWS, n_parts: int = 14) -> tuple[int, float]:
    """``simulated_power`` split over processes: same generators, same hits. Returns (hits, power)."""
    edges = np.linspace(0, n_sims, n_parts + 1).astype(int)
    jobs = [(base, effect, n_obs, alpha, seed, n_sims, int(a), int(b), n_draws) for a, b in zip(edges[:-1], edges[1:])]
    hits = sum(ex.map(_hits, jobs)) if ex is not None else sum(_hits(j) for j in jobs)
    return hits, hits / n_sims


def wilson(hits: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95 % Wilson score interval for a proportion."""
    p = hits / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def acf(x: np.ndarray, lags: int = 12) -> list[float]:
    """Autocorrelation at lags 1..``lags`` (diagnostic only)."""
    d = np.asarray(x, dtype=float) - np.mean(x)
    den = float(np.dot(d, d))
    return [float(np.dot(d[:-k], d[k:]) / den) for k in range(1, lags + 1)]


# ---------------------------------------------------------------- per-factor stage 1

def calibration_series(gross_pct: np.ndarray, drag_pct: float) -> tuple[np.ndarray, np.ndarray, float]:
    """Net series ``x``, its recentred copy ``base`` (the bootstrap world) and sd (ddof=1)."""
    x = KAPPA * np.asarray(gross_pct, dtype=float) - drag_pct
    return x, x - x.mean(), float(x.std(ddof=1))


def factor_canaries(factor: str, gross_pct: np.ndarray, drag_pct: float, ex: Executor | None,
                    *, n_sims: int = N_SIMS) -> dict[str, Any]:
    """C2 (size, effect 0) and C3 (planted, half a monthly sd) for one factor. Never raises: the caller decides."""
    _, base, sd = calibration_series(gross_pct, drag_pct)
    _, r2 = power_of(base, 0.0, seed=SEEDS["size_canary"][factor], ex=ex, n_sims=n_sims)
    limit = ALPHA1 + 2 * math.sqrt(ALPHA1 * (1 - ALPHA1) / n_sims)
    _, r3 = power_of(base, 0.5 * sd, seed=SEEDS["planted_canary"][factor], ex=ex, n_sims=n_sims)
    return {"c2_size_reject_rate": r2, "c2_limit": limit, "c2_pass": r2 <= limit,
            "c3_planted_power": r3, "c3_limit": 0.99, "c3_pass": r3 >= 0.99, "c3_effect_pct_per_month": 0.5 * sd}


def factor_power(factor: str, gross_pct: np.ndarray, drag_pct: float, ex: Executor | None,
                 *, n_sims: int = N_SIMS) -> dict[str, Any]:
    """Calibration statistics, power (primary, secondary), MDE80 and the analytic cross-check. Call only after
    every canary of every factor has passed."""
    f = np.asarray(gross_pct, dtype=float)
    x, base, sd = calibration_series(f, drag_pct)
    m = float(f.mean())
    d = DECAY[factor]
    delta = m * (1 - d) * KAPPA - drag_pct
    delta_sec = m * KAPPA - drag_pct
    out: dict[str, Any] = {
        "calibration_months": len(f), "mean_gross_pct_per_month": m, "sd_pct_per_month": sd,
        "drag_bps_per_month": drag_pct * 100, "decay": d, "kappa": KAPPA,
        "declared_effect_pct_per_month": delta, "undecayed_effect_pct_per_month": delta_sec,
        "acf_lag1_to_12": acf(x), "n_sims": n_sims, "alpha": ALPHA1,
        "analytic_power_pct": 100 * power.analytic_mean_power(delta, sd, N_TEST, ALPHA1),
    }
    seed = SEEDS["power"][factor]
    if delta > 0:
        hits, pw = power_of(base, delta, seed=seed, ex=ex, n_sims=n_sims)
        lo, hi = wilson(hits, n_sims)
        out.update({"power_primary_pct": 100 * pw, "power_primary_wilson95_pct": [100 * lo, 100 * hi]})
    else:
        out.update({"power_primary_pct": None, "power_primary_wilson95_pct": None})
    out["power_secondary_pct"] = (100 * power_of(base, delta_sec, seed=seed, ex=ex, n_sims=n_sims)[1]
                                  if delta_sec > 0 else None)
    cache: dict[float, float] = {}

    def power_at(e: float) -> float:
        if e not in cache:
            cache[e] = power_of(base, e, seed=seed, ex=ex, n_sims=n_sims)[1]
        return cache[e]

    try:
        out["mde80_pct_per_month"] = power.minimum_detectable_effect(power_at, MDE_GRID, target=0.8)
    except power.PowerError:
        out["mde80_pct_per_month"] = "> 1.50"
    out["examinable"] = bool(delta > 0 and out["power_primary_pct"] is not None
                             and out["power_primary_pct"] >= GATE_POWER_PCT)
    out["reason_not_examinable"] = (None if out["examinable"] else
                                    ("K2: declared effect <= 0" if delta <= 0 else "K1: power below 60 %"))
    return out
