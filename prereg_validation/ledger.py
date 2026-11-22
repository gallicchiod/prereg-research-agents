"""Append-only CSV ledger of trials: one row per trial, validated schema, builder from result files."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Iterable, Mapping

import pandas as pd

from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("ledger")

COLUMNS = [
    "trial_id", "date", "campaign", "instrument", "variant", "params", "seed",
    "data_hash", "metric", "p_value", "status", "source", "outside_cumulative_n",
]
STATUSES = ("executed", "counted_not_executed")
#: Column that takes a row out of the cumulative N. Empty = the row counts (the default). Non-empty = the row is
#: excluded, and the value itself is the written reason (e.g. "power computation, not a trial (plan sec. 4)").
OUTSIDE_COLUMN = "outside_cumulative_n"
#: Optional on input only: a row given without this key counts in N. The CSV header must always carry it.
OPTIONAL_INPUT_COLUMNS = (OUTSIDE_COLUMN,)
_MIN_REASON_CHARS = 10
_NOT_A_REASON = {"1", "0", "x", "y", "n", "yes", "no", "true", "false", "outside", "excluded", "-", "n/a", "na"}


class LedgerError(ValueError):
    """Raised for schema violations, duplicate ids or an attempt to rewrite history."""


def validate_row(row: Mapping[str, object]) -> dict[str, str]:
    """Validate one trial row and return it as a dict of strings in schema order.

    Required non-empty: trial_id, date (YYYY-MM-DD), campaign, instrument, variant, status. ``params`` must be a
    JSON object (or empty). ``p_value`` is empty or in [0, 1]; an ``executed`` trial must have one.
    ``outside_cumulative_n`` may be omitted from the input mapping (the row then counts in N); when given and
    non-empty it is the reason the row is not a trial of the perimeter, and it must be a written reason of at least
    ten characters, not a flag such as ``yes`` or ``1``.
    """
    missing = [c for c in COLUMNS if c not in row and c not in OPTIONAL_INPUT_COLUMNS]
    extra = [c for c in row if c not in COLUMNS]
    if missing or extra:
        raise LedgerError(f"schema mismatch: missing={missing} unexpected={extra}")
    out = {c: ("" if row.get(c) is None else str(row[c])) for c in COLUMNS}
    reason = out[OUTSIDE_COLUMN].strip()
    if reason and (reason.lower() in _NOT_A_REASON or len(reason) < _MIN_REASON_CHARS):
        raise LedgerError(
            f"{OUTSIDE_COLUMN} must be empty (row counts in N) or a written reason of at least {_MIN_REASON_CHARS} "
            f"characters, got {out[OUTSIDE_COLUMN]!r}")
    for c in ("trial_id", "date", "campaign", "instrument", "variant", "status"):
        if not out[c].strip():
            raise LedgerError(f"column {c!r} must not be empty")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", out["date"]):
        raise LedgerError(f"date must be YYYY-MM-DD, got {out['date']!r}")
    try:
        pd.Timestamp(out["date"])
    except ValueError as exc:
        raise LedgerError(f"bad date {out['date']!r}") from exc
    if out["status"] not in STATUSES:
        raise LedgerError(f"status must be one of {STATUSES}, got {out['status']!r}")
    if out["params"].strip():
        try:
            if not isinstance(json.loads(out["params"]), dict):
                raise ValueError
        except ValueError as exc:
            raise LedgerError("params must be a JSON object") from exc
    if out["p_value"].strip():
        try:
            p = float(out["p_value"])
        except ValueError as exc:
            raise LedgerError(f"p_value not numeric: {out['p_value']!r}") from exc
        if not (0.0 <= p <= 1.0) or math.isnan(p):
            raise LedgerError(f"p_value out of [0, 1]: {p}")
    elif out["status"] == "executed":
        raise LedgerError("an executed trial must have a p_value")
    return out


def read_ledger(path: str | Path) -> pd.DataFrame:
    """Read a ledger CSV, validating the header and every row. Hard error if it is unreadable or invalid."""
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise LedgerError(f"cannot read ledger {p}: {exc}") from exc
    rows = list(csv.DictReader(text.splitlines()))
    reader_fields = list(csv.reader(text.splitlines()[:1]))[0] if text.strip() else []
    if reader_fields != COLUMNS:
        hint = ""
        if reader_fields == [c for c in COLUMNS if c != OUTSIDE_COLUMN]:
            hint = (f" (ledger written before version 1.0: add an empty {OUTSIDE_COLUMN!r} column at the end; "
                    "an empty value keeps every row in the cumulative N)")
        raise LedgerError(f"ledger header {reader_fields} != expected {COLUMNS}{hint}")
    seen: set[str] = set()
    clean = []
    for i, r in enumerate(rows, start=2):
        try:
            v = validate_row(r)
        except LedgerError as exc:
            raise LedgerError(f"{p}:{i}: {exc}") from exc
        if v["trial_id"] in seen:
            raise LedgerError(f"{p}:{i}: duplicate trial_id {v['trial_id']!r}")
        seen.add(v["trial_id"])
        clean.append(v)
    return pd.DataFrame(clean, columns=COLUMNS)


def append_trials(path: str | Path, rows: Iterable[Mapping[str, object]]) -> int:
    """Append validated rows to the ledger; never rewrites existing lines. Returns the number appended.

    The whole batch is validated first (schema, duplicate ids inside the batch and against the file); nothing is
    written if any row is invalid.
    """
    p = Path(path)
    batch = [validate_row(r) for r in rows]
    existing: set[str] = set()
    new_file = not p.exists() or p.stat().st_size == 0
    if not new_file:
        existing = set(read_ledger(p)["trial_id"])
    ids = [r["trial_id"] for r in batch]
    dup = (set(ids) & existing) | {i for i in ids if ids.count(i) > 1}
    if dup:
        raise LedgerError(f"duplicate trial_id(s): {sorted(dup)}")
    with p.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        if new_file:
            w.writeheader()
        w.writerows(batch)
    _log.info(kv(event="appended", path=str(p), n=len(batch)))
    return len(batch)


def ledger_sha256(path: str | Path) -> str:
    """sha256 of the ledger file (state which ledger a correction was computed on)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def trials_from_results(
    results_path: str | Path, *, campaign: str, instrument: str, date: str, data_hash: str = "", seed: str = "",
    variant_prefix: str = "", params: Mapping[str, object] | None = None, source: str = "",
) -> list[dict[str, str]]:
    """Build ledger rows from a ``results.json`` carrying ``pvalues: [{name, p, ...}]``.

    One row per declared p-value; ``p`` null/missing marks a counted-but-not-run trial. Metric = the ``stat`` field.
    """
    try:
        res = json.loads(Path(results_path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LedgerError(f"cannot read results {results_path}: {exc}") from exc
    if "pvalues" not in res or not isinstance(res["pvalues"], list) or not res["pvalues"]:
        raise LedgerError("results file has no non-empty 'pvalues' list")
    rows = []
    for item in res["pvalues"]:
        p = item.get("p")
        rows.append(
            {
                "trial_id": f"{campaign}:{variant_prefix}{item['name']}",
                "date": date, "campaign": campaign, "instrument": instrument,
                "variant": f"{variant_prefix}{item['name']}",
                "params": json.dumps(dict(params or {}), sort_keys=True),
                "seed": seed, "data_hash": data_hash,
                "metric": "" if item.get("stat") is None else str(item.get("stat")),
                "p_value": "" if p is None else repr(float(p)),
                "status": "counted_not_executed" if p is None else "executed",
                "source": source or str(results_path),
            }
        )
    return rows
