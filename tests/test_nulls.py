import numpy as np
import pytest

from prereg_validation import nulls


def test_exact_p_plus_one_correction():
    assert nulls.exact_p(10.0, [0.0] * 99) == pytest.approx(1 / 100)
    assert nulls.exact_p(0.0, [1.0] * 9) == pytest.approx(1.0)
    assert nulls.min_draws_for(0.01) == 100


def test_spawn_rngs_reproducible_and_independent():
    a = [g.random() for g in nulls.spawn_rngs(5, 4)]
    b = [g.random() for g in nulls.spawn_rngs(5, 4)]
    assert a == b and len(set(a)) == 4


def test_block_permutations_preserve_structure():
    rng = np.random.default_rng(0)
    x = np.arange(12.0)
    blocks = np.repeat(np.arange(3), 4)
    w = nulls.permute_within_blocks(x, blocks, rng)
    assert all(sorted(w[blocks == b]) == sorted(x[blocks == b]) for b in range(3))
    o = nulls.permute_block_order(x, blocks, rng)
    assert sorted(o) == sorted(x)
    assert all(np.diff(o[blocks == b]).tolist() == [1, 1, 1] for b in range(3))  # intra-block path intact
    f = nulls.sign_flip_by_block(x + 1, blocks, rng)
    assert all(len(set(np.sign(f[blocks == b]))) == 1 for b in range(3))
    with pytest.raises(nulls.NullError):
        nulls.permute_block_order(np.arange(5.0), np.array([0, 0, 0, 1, 1]), rng)


def test_reselection_null_calls_procedure_every_replica_and_checks_resolution():
    calls = []

    def proc(d):
        calls.append(1)
        return float(np.max(d.mean(axis=0)))

    data = np.random.default_rng(1).normal(size=(50, 5))
    res = nulls.reselection_null(data, proc, lambda d, r: r.permutation(d.ravel()).reshape(d.shape),
                                 n_draws=49, seed=3)
    assert len(calls) == 50 == res.calls
    with pytest.raises(nulls.NullError):
        nulls.reselection_null(data, proc, lambda d, r: d, n_draws=49, seed=3, min_threshold=0.01)


def test_reselection_is_calibrated_but_select_then_test_is_not():
    """Pure noise, best of 10 candidates. Re-selection in each replica gives ~uniform p; select-then-test is anti-conservative."""
    n_rep, n_draws, k = 150, 99, 10
    p_ok, p_bad = [], []
    for rep in range(n_rep):
        rng = np.random.default_rng(1000 + rep)
        data = rng.normal(size=(60, k))
        perm = lambda d, r: np.column_stack([r.permutation(d[:, j]) * r.choice([-1, 1], size=d.shape[0]) for j in range(d.shape[1])])
        best = lambda d: float(np.max(d.mean(axis=0)))
        p_ok.append(nulls.reselection_null(data, best, perm, n_draws=n_draws, seed=rep).p_of())
        j = int(np.argmax(data.mean(axis=0)))  # selection made once, on the real data
        sel = lambda d, j=j: float(d[:, j].mean())
        p_bad.append(nulls.reselection_null(data, sel, perm, n_draws=n_draws, seed=rep).p_of())
    assert np.mean(np.array(p_ok) <= 0.05) < 0.12
    assert np.mean(np.array(p_bad) <= 0.05) > 0.30  # the invalid scheme rejects far too often


def test_shuffled_labels_give_chance_accuracy():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 20000)
    pred = rng.integers(0, 2, 20000)
    blocks = np.repeat(np.arange(200), 100)
    shuffled = nulls.permute_within_blocks(y, blocks, np.random.default_rng(1))
    assert abs((pred == shuffled).mean() - 0.5) < 0.01


def test_net_long_strategy_pitfall_documented():
    """A constant long position on a drifting asset beats a zero-centred sign-flip null by drift alone.

    The exposure-neutral statistic is exactly zero for it, and a null that permutes positions cannot reject it.
    """
    rng = np.random.default_rng(0)
    r = rng.normal(0.05, 1.0, 4000)
    pos = np.ones_like(r)
    blocks = np.repeat(np.arange(400), 10)
    plain = lambda p, x: float(np.mean(p * x))
    obs = plain(pos, r)
    null = [plain(pos, nulls.sign_flip_by_block(r, blocks, g)) for g in nulls.spawn_rngs(1, 499)]
    assert nulls.exact_p(obs, null) <= 0.01  # false "edge": drift only
    assert nulls.exposure_neutral_mean(pos, r) == 0.0
    nn = [nulls.exposure_neutral_mean(nulls.permute_within_blocks(pos, blocks, g), r) for g in nulls.spawn_rngs(1, 499)]
    assert nulls.exact_p(0.0, nn) == 1.0
