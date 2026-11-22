# Code of the first run under the plan's original sign-flip null, superseded by note 1. Kept only so the erratum
# can be re-examined; not imported by anything. This is the exact file that ran (no edit after the run).
"""Stage 1 of the plan: calibration statistics, canaries C1-C3 and the power gate (plan Sec. 7, 8, 11).

The p-value of the plan is the exact sign-flip-by-block p of ``prereg_validation.nulls.reselection_null``
(procedure = mean, 12-month blocks, 9999 draws). Running that function 2000 times per power estimate would take
hours, so ``sign_flip_p`` reproduces it with the same generators (same ``SeedSequence`` children, same
``rng.choice`` call) in chunks; ``tests/test_french_factors.py`` shows it returns the same p as ``reselection_null``
on five fixed series and seeds (plan Sec. 8, point 3). With ``stop_above`` set, it stops as soon as the count of
null draws at or above the observed mean makes ``p > stop_above`` certain and returns the lower bound reached; every
p at or below ``stop_above`` is exact.
"""
from __future__ import annotations

import math
from concurrent.futures import Executor
from typing import Any, Callable

import numpy as np

from prereg_validation import nulls, power

BLOCK = 12
N_TEST = 240
N_SIMS = 2000
N_DRAWS = 9999
ALPHA_FAMILY = 0.05
N_FAMILY = 3
ALPHA1 = ALPHA_FAMILY / N_FAMILY
KAPPA = 1.0
GATE_POWER_PCT = 60.0
MDE_GRID = [round(0.05 * i, 2) for i in range(31)]
SEEDS = {"power": {"HML": 11, "RMW": 12, "UMD": 13}, "size_canary": {"HML": 21, "RMW": 22, "UMD": 23},
         "planted_canary": {"HML": 31, "RMW": 32, "UMD": 33}, "test_null": {"HML": 41, "RMW": 42, "UMD": 43}}
# McLean and Pontiff (2016): 26% lower out of sample, 58% lower post publication (plan Sec. 8).
DECAY = {"HML": 0.58, "UMD": 0.58, "RMW": (96 * 0.26 + 144 * 0.58) / 240}
_CHUNK = 512


# ---------------------------------------------------------------- the p-value of the plan, vectorised

def block_labels(n: int = N_TEST, block: int = BLOCK) -> np.ndarray:
    """Consecutive ``block``-month labels 0,0,..,1,1,.. (calendar years in the test window)."""
    if n % block:
        raise ValueError("n must be a multiple of the block length")
    return np.repeat(np.arange(n // block), block)


def sign_flip_p(series: np.ndarray, null_seed: int, *, n_draws: int = N_DRAWS, block: int = BLOCK,
                stop_above: float | None = None) -> float:
    """Exact sign-flip-by-block p of the mean, identical to ``reselection_null`` with the same seed (plan Sec. 5).

    Each replica draws ``rng.choice([-1, 1], size=n_blocks)`` from its own ``SeedSequence`` child, in the same order
    as ``nulls.spawn_rngs``. If ``stop_above`` is given the loop ends once ``p > stop_above`` is certain.
    """
    x = np.asarray(series, dtype=float)
    labels = block_labels(len(x), block)
    n_blocks = int(labels.max()) + 1
    observed = float(np.mean(x))
    ss = np.random.SeedSequence(null_seed)
    k_max = None if stop_above is None else math.floor(stop_above * (n_draws + 1)) - 1  # p<=stop_above <=> k<=k_max
    k, done = 0, 0
    while done < n_draws:
        c = min(_CHUNK, n_draws - done)
        signs = np.empty((c, n_blocks))
        for i, child in enumerate(ss.spawn(c)):
            signs[i] = np.random.default_rng(child).choice([-1.0, 1.0], size=n_blocks)
        stats = (x[None, :] * signs[:, labels]).mean(axis=1)
        k += int((stats >= observed).sum())
        done += c
        if k_max is not None and k > k_max:
            break
    return (1 + k) / (n_draws + 1)  # if stopped early, a lower bound already above stop_above


def reference_p(series: np.ndarray, null_seed: int, *, n_draws: int = N_DRAWS, block: int = BLOCK) -> float:
    """The same p through the toolkit's ``reselection_null`` (slow; used by the equivalence test)."""
    labels = block_labels(len(series), block)
    res = nulls.reselection_null(np.asarray(series, dtype=float), lambda d: float(np.mean(d)),
                                 lambda d, rng: nulls.sign_flip_by_block(d, labels, rng),
                                 n_draws=n_draws, seed=null_seed, min_threshold=ALPHA1)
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
    """``test((series, null_seed))``: the exact p of Sec. 5 (early-stopped once p > alpha is certain)."""
    def test(pair: Any) -> float:
        series, null_seed = pair
        return sign_flip_p(series, null_seed, n_draws=n_draws, stop_above=alpha)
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

class CanaryFailure(RuntimeError):
    """A canary failed: the example is INVALID and no number is produced (kill K5)."""


def factor_stage1(factor: str, gross_pct: np.ndarray, drag_pct: float, ex: Executor | None,
                  *, n_sims: int = N_SIMS) -> dict[str, Any]:
    """Canaries C2 and C3, then calibration statistics, power (primary, secondary), MDE80 and the cross-check."""
    f = np.asarray(gross_pct, dtype=float)
    x = KAPPA * f - drag_pct
    base = x - x.mean()
    sd = float(x.std(ddof=1))

    # C2 size canary: effect 0 must reject at most at the nominal rate plus two Monte-Carlo standard errors.
    h2, r2 = power_of(base, 0.0, seed=SEEDS["size_canary"][factor], ex=ex, n_sims=n_sims)
    c2_limit = ALPHA1 + 2 * math.sqrt(ALPHA1 * (1 - ALPHA1) / n_sims)
    # C3 planted canary: a large effect (half a monthly standard deviation) must be seen almost always.
    h3, r3 = power_of(base, 0.5 * sd, seed=SEEDS["planted_canary"][factor], ex=ex, n_sims=n_sims)
    canary = {"c2_size_reject_rate": r2, "c2_limit": c2_limit, "c2_pass": r2 <= c2_limit,
              "c3_planted_power": r3, "c3_effect_pct_per_month": 0.5 * sd, "c3_pass": r3 >= 0.99}
    if not (canary["c2_pass"] and canary["c3_pass"]):
        raise CanaryFailure(f"{factor}: canary failed {canary}")

    m = float(f.mean())
    d = DECAY[factor]
    delta = m * (1 - d) * KAPPA - drag_pct
    delta_sec = m * KAPPA - drag_pct
    out: dict[str, Any] = {
        "calibration_months": len(f), "mean_gross_pct_per_month": m, "sd_pct_per_month": sd,
        "drag_bps_per_month": drag_pct * 100, "decay": d, "kappa": KAPPA,
        "declared_effect_pct_per_month": delta, "undecayed_effect_pct_per_month": delta_sec,
        "acf_lag1_to_12": acf(x), "canary": canary, "n_sims": n_sims, "alpha": ALPHA1,
        "analytic_power_pct": 100 * power.analytic_mean_power(delta, sd, N_TEST, ALPHA1),
    }
    seed = SEEDS["power"][factor]
    if delta > 0:
        hits, pw = power_of(base, delta, seed=seed, ex=ex, n_sims=n_sims)
        lo, hi = wilson(hits, n_sims)
        out.update({"power_primary_pct": 100 * pw, "power_primary_wilson95_pct": [100 * lo, 100 * hi]})
    else:
        out.update({"power_primary_pct": None, "power_primary_wilson95_pct": None})
    if delta_sec > 0:
        _, ps = power_of(base, delta_sec, seed=seed, ex=ex, n_sims=n_sims)
        out["power_secondary_pct"] = 100 * ps
    else:
        out["power_secondary_pct"] = None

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
