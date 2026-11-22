"""Walk-forward splits with embargo and purging of overlapping labels.

Observations are positions ``0..n-1`` in time order. A label attached to observation ``i`` may look ``h``
observations into the future (a forward return, a triple-barrier outcome...). A training observation whose label
window reaches into the test block leaks information and must be purged; an additional embargo keeps a safety gap.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np

from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("walkforward")


class SplitError(ValueError):
    """Raised when split parameters are inconsistent (never silently adjusted)."""


@dataclass(frozen=True)
class Split:
    """One walk-forward fold: integer positions for train and test, plus what was purged."""

    train: np.ndarray
    test: np.ndarray
    n_purged: int

    @property
    def test_start(self) -> int:
        """First test position."""
        return int(self.test[0])


def purge_overlapping(
    train: np.ndarray, label_end: np.ndarray, test_start: int, embargo: int = 0
) -> np.ndarray:
    """Drop training positions whose label window reaches the test block (or its embargo).

    ``label_end[i]`` is the last position whose data is used by the label of observation ``i`` (inclusive).
    Position ``i`` survives only if ``label_end[i] < test_start - embargo``.
    """
    train = np.asarray(train)
    label_end = np.asarray(label_end)
    if embargo < 0:
        raise SplitError("embargo must be >= 0")
    if train.size and (train.max() >= label_end.size):
        raise SplitError("label_end shorter than the training positions")
    keep = label_end[train] < (test_start - embargo)
    return train[keep]


def walk_forward_splits(
    n: int,
    *,
    n_splits: int,
    test_size: int,
    min_train: int,
    mode: Literal["expanding", "rolling"] = "expanding",
    train_size: Optional[int] = None,
    embargo: int = 0,
    label_horizon: int = 0,
    label_end: Optional[np.ndarray] = None,
) -> list[Split]:
    """Build ``n_splits`` consecutive walk-forward folds ending at the last observation.

    Test blocks are contiguous, non-overlapping and cover the last ``n_splits * test_size`` observations.
    The training set of a fold lies strictly before its test block. Labels that overlap the test block are purged
    (``label_horizon`` observations ahead, or the explicit ``label_end`` array) and an ``embargo`` gap is left.
    ``mode='rolling'`` keeps only the last ``train_size`` observations; ``'expanding'`` keeps all of them.
    Raises ``SplitError`` if any fold would have fewer than ``min_train`` training observations.
    """
    if mode not in ("expanding", "rolling"):
        raise SplitError(f"unknown mode {mode!r}")
    if mode == "rolling" and not train_size:
        raise SplitError("rolling mode needs train_size")
    if min(n_splits, test_size, min_train) < 1 or label_horizon < 0 or embargo < 0:
        raise SplitError("n_splits, test_size, min_train must be >= 1; embargo, label_horizon >= 0")
    first_test = n - n_splits * test_size
    if first_test < min_train:
        raise SplitError(f"n={n} too small for {n_splits} folds of {test_size} with min_train={min_train}")
    if label_end is None:
        label_end = np.arange(n) + label_horizon
    elif len(label_end) != n:
        raise SplitError("label_end must have length n")
    out: list[Split] = []
    for k in range(n_splits):
        t0 = first_test + k * test_size
        base = np.arange(0, t0)
        if mode == "rolling":
            base = base[-int(train_size):]
        train = purge_overlapping(base, np.asarray(label_end), t0, embargo)
        if train.size < min_train:
            raise SplitError(f"fold {k}: {train.size} training observations after purge < min_train={min_train}")
        test = np.arange(t0, t0 + test_size)
        out.append(Split(train=train, test=test, n_purged=int(base.size - train.size)))
    _log.info(kv(event="splits_built", n=n, folds=len(out), mode=mode, embargo=embargo, horizon=label_horizon))
    return out


def assert_no_leakage(splits: list[Split], label_end: np.ndarray) -> None:
    """Hard check that every training label ends before its test block and that test blocks do not overlap."""
    seen_end = -1
    for k, s in enumerate(splits):
        if s.train.size and label_end[s.train].max() >= s.test_start:
            raise SplitError(f"fold {k}: a training label reaches the test block")
        if s.train.size and s.train.max() >= s.test_start:
            raise SplitError(f"fold {k}: training position inside the test block")
        if s.test_start <= seen_end:
            raise SplitError(f"fold {k}: test blocks overlap")
        seen_end = int(s.test[-1])
