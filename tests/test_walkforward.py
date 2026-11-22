import numpy as np
import pytest

from prereg_validation.walkforward import SplitError, assert_no_leakage, purge_overlapping, walk_forward_splits


def test_expanding_covers_tail_without_overlap():
    sp = walk_forward_splits(100, n_splits=4, test_size=10, min_train=20)
    assert [s.test_start for s in sp] == [60, 70, 80, 90]
    assert all(s.train.max() < s.test_start for s in sp)
    assert sp[-1].train.size > sp[0].train.size


def test_purge_and_embargo_remove_overlapping_labels():
    sp = walk_forward_splits(100, n_splits=2, test_size=10, min_train=20, label_horizon=5, embargo=3)
    s = sp[0]  # test_start = 80
    assert s.train.max() == 80 - 5 - 3 - 1
    assert s.n_purged == 8
    assert_no_leakage(sp, np.arange(100) + 5)


def test_rolling_window_size():
    sp = walk_forward_splits(100, n_splits=2, test_size=10, min_train=10, mode="rolling", train_size=30)
    assert all(s.train.size == 30 for s in sp)


def test_explicit_label_end_purges_long_labels():
    label_end = np.arange(50) + 1
    label_end[44] = 49  # one label that spans into the test block
    sp = walk_forward_splits(50, n_splits=1, test_size=5, min_train=10, label_end=label_end)
    assert 44 not in sp[0].train and 43 in sp[0].train


def test_hard_errors():
    with pytest.raises(SplitError):
        walk_forward_splits(30, n_splits=4, test_size=10, min_train=20)
    with pytest.raises(SplitError):
        walk_forward_splits(100, n_splits=2, test_size=10, min_train=10, mode="rolling")
    with pytest.raises(SplitError):
        purge_overlapping(np.arange(5), np.arange(3), 4)
