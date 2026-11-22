"""sha256 seal of a plan file, with UTC time, verified at the start and at the end of a run."""
from __future__ import annotations

import hashlib
import json
import platform
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import pandas as pd

from prereg_validation import __version__
from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("seal")


class SealError(RuntimeError):
    """Raised when a seal is missing, would be overwritten, or no longer matches the plan file."""


@dataclass(frozen=True)
class Seal:
    """A recorded seal: which file, its sha256 and the UTC instant it was sealed."""

    file: str
    sha256: str
    sealed_utc: str


def file_sha256(path: str | Path) -> str:
    """sha256 hex digest of a file."""
    h = hashlib.sha256()
    try:
        with Path(path).open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError as exc:
        raise SealError(f"cannot read {path}: {exc}") from exc
    return h.hexdigest()


def default_seal_path(plan: str | Path) -> Path:
    """``<plan>.seal.json`` next to the plan file."""
    p = Path(plan)
    return p.with_name(p.name + ".seal.json")


def seal_file(plan: str | Path, seal_path: str | Path | None = None) -> Seal:
    """Seal ``plan``: write its sha256 and the UTC time. Refuses to overwrite an existing seal."""
    sp = Path(seal_path) if seal_path else default_seal_path(plan)
    if sp.exists():
        raise SealError(f"seal {sp} already exists: a sealed plan is never re-sealed (write an amendment instead)")
    s = Seal(file=Path(plan).name, sha256=file_sha256(plan),
             sealed_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    sp.write_text(json.dumps(asdict(s), indent=2) + "\n", encoding="utf-8")
    _log.info(kv(event="sealed", file=s.file, sha256=s.sha256))
    return s


def load_seal(seal_path: str | Path) -> Seal:
    """Read a seal file; ``SealError`` if absent or malformed."""
    try:
        d = json.loads(Path(seal_path).read_text(encoding="utf-8"))
        return Seal(file=d["file"], sha256=d["sha256"], sealed_utc=d["sealed_utc"])
    except (OSError, ValueError, KeyError) as exc:
        raise SealError(f"cannot read seal {seal_path}: {exc}") from exc


def verify_seal(plan: str | Path, seal_path: str | Path | None = None) -> Seal:
    """Check the plan still matches its seal. Raises ``SealError`` on any mismatch."""
    s = load_seal(seal_path or default_seal_path(plan))
    now = file_sha256(plan)
    if now != s.sha256:
        raise SealError(f"plan {plan} changed after sealing: {now} != {s.sha256}")
    return s


def begin_run(plan: str | Path, run_dir: str | Path, *, seed: int, seal_path: str | Path | None = None,
              extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Verify the seal and write ``manifest.json`` (plan hash, seed, versions, start time) in ``run_dir``."""
    s = verify_seal(plan, seal_path)
    rd = Path(run_dir)
    rd.mkdir(parents=True, exist_ok=True)
    man = {
        "plan": s.file, "plan_sha256": s.sha256, "sealed_utc": s.sealed_utc, "seed": seed,
        "started_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "versions": {"prereg_validation": __version__, "python": platform.python_version(),
                     "numpy": np.__version__, "pandas": pd.__version__},
        "data": [], "finished_utc": None, "outputs": {}, **dict(extra or {}),
    }
    (rd / "manifest.json").write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    return man


def add_data(run_dir: str | Path, path: str | Path, ts_col: str | None = None) -> dict[str, Any]:
    """Register an input file in the manifest (sha256, row count, time span if ``ts_col`` is a CSV column)."""
    mp = Path(run_dir) / "manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    rec: dict[str, Any] = {"file": str(path), "sha256": file_sha256(path)}
    if str(path).endswith(".csv"):
        df = pd.read_csv(path, usecols=[ts_col] if ts_col else None)
        rec["rows"] = int(len(df))
        if ts_col:
            rec["ts_min"], rec["ts_max"] = str(df[ts_col].min()), str(df[ts_col].max())
    man["data"].append(rec)
    mp.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    return rec


def finish_run(plan: str | Path, run_dir: str | Path, seal_path: str | Path | None = None) -> dict[str, Any]:
    """Re-verify the seal, hash every file in ``run_dir`` and record the finish time. Mismatch = ``SealError``."""
    verify_seal(plan, seal_path)
    rd = Path(run_dir)
    mp = rd / "manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    man["finished_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    man["outputs"] = {p.name: file_sha256(p) for p in sorted(rd.iterdir()) if p.is_file() and p.name != "manifest.json"}
    mp.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
    return man
