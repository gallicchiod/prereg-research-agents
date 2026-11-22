"""Synthetic files in the layout of the French library CSVs (text header, monthly table, blank line, annual table).

Used by the offline tests and by the loader poison canary C1 (plan Sec. 11). The numbers are random; nothing real is
bundled. Rows from ``poison_from`` on carry the token ``POISON`` instead of numbers.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np

from french_data import FACTORS, FrenchLoader, DataError, next_month

_EXTRA_COLUMNS = {"HML": ["Mkt-RF", "SMB", "HML", "RF"], "RMW": ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"],
                  "UMD": ["Mom   "]}


def write_fixture(data_dir: Path, factor: str, *, last: int = 202612, poison_from: int | None = None,
                  seed: int = 0, drop_month: int | None = None) -> None:
    """Write the zip of ``factor`` with random monthly rows from its start to ``last`` and a trailing annual table."""
    spec = FACTORS[factor]
    rng = np.random.default_rng(seed)
    cols = _EXTRA_COLUMNS[factor]
    lines = ["This file was created from a synthetic generator.", "", "," + ",".join(cols)]
    ym = spec["start"]
    while ym <= last:
        if ym != drop_month:
            if poison_from is not None and ym >= poison_from:
                cells = ["POISON"] * len(cols)
            else:
                cells = [f"{v:8.2f}" for v in rng.normal(0.3, 3.0, size=len(cols))]
            lines.append(f"{ym}," + ",".join(cells))
        ym = next_month(ym)
    lines += ["", " Annual Factors: January-December ", "," + ",".join(cols), "2004," + ",".join(["1.0"] * len(cols))]
    data_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(data_dir / spec["zip"], "w") as zf:
        zf.writestr(spec["zip"].replace("_CSV.zip", ".CSV"), "\n".join(lines) + "\n")


def write_all(data_dir: Path, **kw) -> None:
    """Write the three fixture zips."""
    for i, f in enumerate(FACTORS):
        write_fixture(data_dir, f, seed=i, **kw)


def loader_poison_canary(work_dir: Path) -> dict[str, bool]:
    """C1: rows from 200501 on are poison. Calibration mode must return exactly the rows to 200412 and never touch
    the poison; test mode without a gate must raise; no mode may convert a row >= 202501."""
    write_all(work_dir / "data", last=202612, poison_from=200501)
    out = work_dir / "out"
    out.mkdir(parents=True, exist_ok=True)
    ld = FrenchLoader(work_dir / "data", out)
    res = {}
    ok = True
    for f, spec in FACTORS.items():
        s = ld.load(f, "calibration")
        ok &= len(s) == spec["n_cal"] and int(s.index[-1]) == 200412 and bool(np.isfinite(s.values).all())
    res["calibration_returns_exactly_the_calibration_rows"] = ok
    ok = ld.max_parsed() == 200412
    res["nothing_after_200412_converted"] = ok
    try:
        ld.load("HML", "test")
        res["test_mode_without_gate_raises"] = False
    except DataError:
        res["test_mode_without_gate_raises"] = True
    return res
