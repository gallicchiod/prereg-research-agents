import numpy as np
import pytest

from prereg_validation import power


def _sim(effect, n, rng):
    return rng.normal(effect, 1.0, n)


def _ztest_p(x):
    z = x.mean() / (x.std(ddof=1) / np.sqrt(x.size))
    return 0.5 * (1 - __import__("math").erf(z / 2 ** 0.5))


def test_simulated_power_matches_analytic():
    sim = power.simulated_power(_sim, _ztest_p, effect=0.2, n=100, alpha=0.05, n_sims=1500, seed=1)
    ana = power.analytic_mean_power(0.2, 1.0, 100, 0.05)
    assert abs(sim - ana) < 0.05


def test_size_is_alpha_under_zero_effect():
    sim = power.simulated_power(_sim, _ztest_p, effect=0.0, n=100, alpha=0.05, n_sims=1500, seed=2)
    assert abs(sim - 0.05) < 0.025


def test_mde_and_sample_size():
    f = lambda e: power.simulated_power(_sim, _ztest_p, effect=e, n=100, alpha=0.05, n_sims=800, seed=3)
    mde = power.minimum_detectable_effect(f, [0.05, 0.1, 0.2, 0.3, 0.4])
    assert 0.2 < mde < 0.35
    n80 = power.required_sample_size(
        lambda n: power.simulated_power(_sim, _ztest_p, effect=0.2, n=n, alpha=0.05, n_sims=500, seed=4),
        [25, 50, 100, 200, 400])
    assert n80 in (200, 400)
    with pytest.raises(power.PowerError):
        power.minimum_detectable_effect(f, [0.0, 0.01])


def test_power_from_null_needs_enough_draws():
    null = np.random.default_rng(0).normal(size=999)
    alt = np.random.default_rng(1).normal(3.0, 1.0, 400)
    assert power.power_from_null(null, alt, 0.01) > 0.7
    with pytest.raises(power.PowerError):
        power.power_from_null(null[:50], alt, 0.01)
