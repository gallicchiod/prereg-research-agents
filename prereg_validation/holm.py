"""Holm step-down correction, plain and cumulative over a ledger of all trials on a declared perimeter."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np
import pandas as pd

from prereg_validation.ledger import OUTSIDE_COLUMN, read_ledger
from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("holm")


class HolmError(ValueError):
    """Raised for invalid p-values or an empty perimeter."""


def holm_adjust(p: Sequence[float], alpha: float = 0.05) -> tuple[np.ndarray, np.ndarray]:
    """Holm step-down adjusted p-values and rejection flags, in the input order.

    Ties are broken deterministically by input position (stable sort), so equal p-values are ranked in the order
    given and the result never depends on comparing anything but numbers.
    """
    arr = np.asarray(p, dtype=float)
    if arr.ndim != 1 or arr.size == 0:
        raise HolmError("p must be a non-empty 1-D sequence")
    if not np.isfinite(arr).all() or (arr < 0).any() or (arr > 1).any():
        raise HolmError("p-values must be finite and in [0, 1]")
    if not 0 < alpha < 1:
        raise HolmError("alpha must be in (0, 1)")
    n = arr.size
    order = np.argsort(arr, kind="stable")
    adj = np.empty(n)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (n - rank) * arr[i]))
        adj[i] = running
    return adj, adj < alpha


@dataclass(frozen=True)
class HolmReport:
    """Result of a cumulative Holm run."""

    n_total: int
    n_ledger: int  # perimeter rows that count in N (rows marked outside the cumulative N are not included)
    n_extra: int
    n_missing_p: int
    alpha: float
    rank1_threshold: float
    table: pd.DataFrame  # counted perimeter rows plus p_used, p_holm, passes
    ledger_path: str | None
    n_outside: int = 0
    excluded: pd.DataFrame | None = None  # perimeter rows marked outside the cumulative N, with their reason

    @property
    def passing(self) -> pd.DataFrame:
        """Rows that survive the correction."""
        return self.table[self.table["passes"]]


def select_perimeter(
    ledger: pd.DataFrame,
    *,
    instruments: Sequence[str] | None = None,
    campaign_contains: str | None = None,
    equals: Mapping[str, str] | None = None,
) -> pd.DataFrame:
    """Rows of the ledger inside the declared perimeter (all conditions are ANDed; none given = whole ledger)."""
    mask = pd.Series(True, index=ledger.index)
    if instruments is not None:
        mask &= ledger["instrument"].isin(list(instruments))
    if campaign_contains is not None:
        mask &= ledger["campaign"].str.contains(campaign_contains, case=False, regex=False)
    for col, val in (equals or {}).items():
        if col not in ledger.columns:
            raise HolmError(f"unknown ledger column {col!r}")
        mask &= ledger[col] == val
    return ledger[mask]


def cumulative_holm(
    ledger: pd.DataFrame,
    *,
    instruments: Sequence[str] | None = None,
    campaign_contains: str | None = None,
    equals: Mapping[str, str] | None = None,
    extra_p: Sequence[float] = (),
    alpha: float = 0.05,
    ledger_path: str | None = None,
) -> HolmReport:
    """Holm over every ledger row in the perimeter plus ``extra_p`` (trials not yet appended).

    A ledger row without a p-value (a cell counted by a plan but never run) enters the count with p = 1: the
    correction must use the true N spent, not only the cells that happen to have a p.

    A row leaves N only when it is marked explicitly: a non-empty ``outside_cumulative_n`` column, whose value is the
    written reason (a measurement or a power computation logged in the ledger, a trial that a sealed plan took out of
    the count). Excluded rows are never dropped silently: they are returned in ``HolmReport.excluded`` with their
    reason, counted in ``n_outside`` and logged. A perimeter made only of excluded rows (and no extra p) is an error,
    not N = 0.
    """
    perim_all = select_perimeter(ledger, instruments=instruments, campaign_contains=campaign_contains, equals=equals)
    if OUTSIDE_COLUMN in perim_all.columns:
        out_mask = perim_all[OUTSIDE_COLUMN].fillna("").astype(str).str.strip() != ""
    else:
        out_mask = pd.Series(False, index=perim_all.index)
    excluded = perim_all[out_mask].copy()
    perim = perim_all[~out_mask]
    if len(perim) == 0 and len(extra_p) == 0 and len(excluded):
        raise HolmError(f"the perimeter holds only rows marked outside the cumulative N ({len(excluded)}): no trial")
    p_ledger = pd.to_numeric(perim["p_value"], errors="coerce")
    missing = p_ledger.isna()
    used = p_ledger.fillna(1.0).to_numpy(dtype=float)
    p_all = np.concatenate([used, np.asarray(list(extra_p), dtype=float)])
    if p_all.size == 0:
        raise HolmError("empty perimeter: no ledger rows and no extra p-values")
    adj, rej = holm_adjust(p_all, alpha)
    table = perim.copy()
    table["p_used"] = used
    table["p_holm"] = adj[: len(perim)]
    table["passes"] = rej[: len(perim)]
    if len(extra_p):
        extra = pd.DataFrame(
            {
                "trial_id": [f"extra_{i}" for i in range(len(extra_p))],
                "p_value": list(extra_p),
                "p_used": list(extra_p),
                "p_holm": adj[len(perim):],
                "passes": rej[len(perim):],
            }
        )
        table = extra if table.empty else pd.concat([table, extra], ignore_index=True)
    rep = HolmReport(
        n_total=int(p_all.size), n_ledger=len(perim), n_extra=len(extra_p), n_missing_p=int(missing.sum()),
        alpha=alpha, rank1_threshold=alpha / p_all.size, table=table, ledger_path=ledger_path,
        n_outside=len(excluded), excluded=excluded,
    )
    _log.info(kv(event="cumulative_holm", n=rep.n_total, missing=rep.n_missing_p, outside=rep.n_outside,
                 passing=len(rep.passing)))
    for _, r in excluded.iterrows():
        _log.info(kv(event="outside_cumulative_n", trial_id=r.get("trial_id", ""), reason=r[OUTSIDE_COLUMN]))
    return rep


def cumulative_holm_from_csv(path: str, **kwargs: object) -> HolmReport:
    """Read and validate a CSV ledger, then run ``cumulative_holm`` on it."""
    return cumulative_holm(read_ledger(path), ledger_path=str(path), **kwargs)  # type: ignore[arg-type]
