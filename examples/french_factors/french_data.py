"""Download step and two-mode loader for the Kenneth R. French Data Library files used by this example.

Plan Sec. 2. The files are downloaded ONCE (bytes only, nothing parsed), hashed, and recorded in a manifest. Every
later step reads the local copy. The loader has two modes:

* ``calibration``: converts to numbers only rows strictly before ``200501``; it stops reading at the first row
  ``>= 200501`` without converting it.
* ``test``: refuses to run unless the power gate file exists, its sha256 is in the manifest, the factor is marked
  examinable in it and the validator's stage-1 agreement file exists; returns only ``200501..202412``.

No mode ever converts a row ``>= 202501``. Every call appends to an access log (maximum ``YYYYMM`` converted).
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

BASE_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
USER_AGENT = "prereg-research-agents-example/1.0 (public worked example)"

CALIBRATION_END = 200412          # last calibration month
TEST_START = 200501
TEST_END = 202412
HOLDOUT_START = 202501
MISSING_CODES = (-99.99, -999.0)

# factor -> (zip file, column, first month of the calibration window, calibration months, test months)
FACTORS: dict[str, dict[str, Any]] = {
    "HML": {"zip": "F-F_Research_Data_Factors_CSV.zip", "column": "HML", "start": 192607, "n_cal": 942},
    "RMW": {"zip": "F-F_Research_Data_5_Factors_2x3_CSV.zip", "column": "RMW", "start": 196307, "n_cal": 498},
    "UMD": {"zip": "F-F_Momentum_Factor_CSV.zip", "column": "Mom", "start": 192701, "n_cal": 936},
}
N_TEST = 240

_ROW = re.compile(r"^\d{6}$")


class DataError(RuntimeError):
    """Raised for any defect in the downloaded files, the manifest or a forbidden read."""


def sha256_bytes(b: bytes) -> str:
    """sha256 hex digest of a byte string."""
    return hashlib.sha256(b).hexdigest()


def months_between(first: int, last: int) -> int:
    """Number of calendar months from ``first`` to ``last`` inclusive (both ``YYYYMM``)."""
    return (last // 100 - first // 100) * 12 + (last % 100 - first % 100) + 1


def next_month(ym: int) -> int:
    """Calendar month after ``ym``."""
    y, m = divmod(ym, 100)
    return (y + 1) * 100 + 1 if m == 12 else ym + 1


def utc_now() -> str:
    """Current UTC time, ISO format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- download (bytes only, nothing parsed)

def download_all(data_dir: Path) -> list[dict[str, Any]]:
    """Download the three zips once over https into ``data_dir`` and return one manifest record per file.

    Refuses to run if ``data_dir`` already holds any zip: a re-download is a new vintage and needs a new sealed note.
    The sha256 of the zip and of every member is computed on bytes, without parsing.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    if any(data_dir.glob("*.zip")):
        raise DataError(f"{data_dir} already holds data: a re-download is a new vintage, not a fix")
    records = []
    for name, spec in FACTORS.items():
        url = BASE_URL + spec["zip"]
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 (fixed https URL)
                status, body = resp.status, resp.read()
        except OSError as exc:
            raise DataError(f"download failed for {url}: {exc}") from exc
        if status != 200 or not url.startswith("https://"):
            raise DataError(f"{url}: unexpected HTTP status {status}")
        (data_dir / spec["zip"]).write_bytes(body)
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            members = [{"name": i.filename, "sha256": sha256_bytes(zf.read(i.filename))} for i in zf.infolist()]
        records.append({"factor": name, "url": url, "downloaded_utc": utc_now(), "http_status": status,
                        "zip_file": spec["zip"], "zip_sha256": sha256_bytes(body), "zip_bytes": len(body),
                        "members": members})
    return records


def verify_local_copy(data_dir: Path, records: list[dict[str, Any]]) -> None:
    """Hard error unless every local zip is present and has exactly the manifest's sha256."""
    for rec in records:
        p = data_dir / rec["zip_file"]
        if not p.is_file():
            raise DataError(f"missing local file {p}: a re-download is a new vintage, not a fix")
        if sha256_bytes(p.read_bytes()) != rec["zip_sha256"]:
            raise DataError(f"{p} differs from the manifest: not the vintage recorded at download")


# ---------------------------------------------------------------- loader

class FrenchLoader:
    """Two-mode loader with an access log. ``gate_dir`` holds ``power_gate.json`` and the manifest."""

    def __init__(self, data_dir: Path, out_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.out_dir = Path(out_dir)
        self.access_log: list[dict[str, Any]] = []

    # -- gate checks for test mode
    def _check_test_gate(self, factor: str) -> None:
        gate_p = self.out_dir / "power_gate.json"
        agree_p = self.out_dir / "validator_stage1_agreement.json"
        man_p = self.out_dir / "manifest.json"
        if not gate_p.is_file() or not man_p.is_file():
            raise DataError("test mode refused: power_gate.json or manifest.json does not exist")
        man = json.loads(man_p.read_text(encoding="utf-8"))
        if man.get("power_gate_sha256") != sha256_bytes(gate_p.read_bytes()):
            raise DataError("test mode refused: power_gate.json sha256 is not the one recorded in the manifest")
        gate = json.loads(gate_p.read_text(encoding="utf-8"))
        if gate.get("factors", {}).get(factor, {}).get("examinable") is not True:
            raise DataError(f"test mode refused: {factor} is not marked examinable in power_gate.json")
        if not agree_p.is_file():
            raise DataError("test mode refused: the validator's stage-1 agreement file does not exist")

    def _read_lines(self, factor: str) -> list[str]:
        spec = FACTORS[factor]
        p = self.data_dir / spec["zip"]
        if not p.is_file():
            raise DataError(f"missing local file {p}")
        with zipfile.ZipFile(p) as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
            if len(names) != 1:
                raise DataError(f"{p}: expected exactly one member, found {names}")
            return zf.read(names[0]).decode("latin-1").splitlines()

    def load(self, factor: str, mode: str) -> pd.Series:
        """Return the monthly series (percent) of ``factor`` for the window of ``mode``, indexed by ``YYYYMM``.

        ``calibration``: rows ``< 200501``. ``test``: rows ``200501..202412`` (only if the gate allows).
        Month counts, gaps and missing-value codes are hard errors. A row beyond the window is never converted.
        """
        if factor not in FACTORS or mode not in ("calibration", "test"):
            raise DataError(f"unknown factor/mode: {factor!r}/{mode!r}")
        spec = FACTORS[factor]
        if mode == "test":
            self._check_test_gate(factor)
            lo, hi = TEST_START, TEST_END
        else:
            lo, hi = spec["start"], CALIBRATION_END
        stop_at = TEST_START if mode == "calibration" else HOLDOUT_START

        lines = self._read_lines(factor)
        header: list[str] | None = None
        started = False
        months: list[int] = []
        vals: list[float] = []
        max_parsed = 0
        for line in lines:
            first = line.split(",", 1)[0].strip()
            if not started:
                if _ROW.match(first):
                    started = True
                elif line.strip():
                    header = [c.strip() for c in line.split(",")]
                    continue
                else:
                    continue
            if not _ROW.match(first):
                break                          # end of the monthly block (blank line, annual table)
            ym = int(first)
            if ym >= stop_at:
                break                          # never converted to numbers
            if ym < lo:
                continue
            if header is None or spec["column"] not in header:
                raise DataError(f"{factor}: column {spec['column']!r} not found in header {header}")
            cells = line.split(",")
            try:
                v = float(cells[header.index(spec["column"])])
            except (ValueError, IndexError) as exc:
                raise DataError(f"{factor}: unparsable value in row {ym}") from exc
            if v in MISSING_CODES:
                raise DataError(f"{factor}: missing-value code in row {ym}")
            months.append(ym)
            vals.append(v)
            max_parsed = ym
        self.access_log.append({"factor": factor, "mode": mode, "max_yyyymm_parsed": max_parsed,
                                "rows_returned": len(months), "utc": utc_now()})
        self._check_months(factor, mode, months, lo, hi)
        return pd.Series(vals, index=pd.Index(months, name="yyyymm"), name=factor, dtype=float)

    @staticmethod
    def _check_months(factor: str, mode: str, months: list[int], lo: int, hi: int) -> None:
        want = months_between(lo, hi)
        if len(months) != want or (months and (months[0] != lo or months[-1] != hi)):
            raise DataError(f"{factor}/{mode}: expected {want} months {lo}..{hi}, got {len(months)}")
        for a, b in zip(months, months[1:]):
            if b != next_month(a):
                raise DataError(f"{factor}/{mode}: gap in the month sequence between {a} and {b}")

    def write_access_log(self) -> Path:
        """Write the access log to ``out/access_log.json`` (appending to an existing log) and return its path."""
        p = self.out_dir / "access_log.json"
        prev = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
        p.write_text(json.dumps(prev + self.access_log, indent=2) + "\n", encoding="utf-8")
        return p

    def max_parsed(self) -> int:
        """Largest ``YYYYMM`` converted to numbers in this loader's lifetime (0 if none)."""
        return max((r["max_yyyymm_parsed"] for r in self.access_log), default=0)


def assert_calendar_counts() -> None:
    """Calendar arithmetic of plan Sec. 2: 942 / 498 / 936 calibration months and 240 test months."""
    for f, spec in FACTORS.items():
        assert months_between(spec["start"], CALIBRATION_END) == spec["n_cal"], f
    assert months_between(TEST_START, TEST_END) == N_TEST
    assert months_between(200501, 201212) == 96 and months_between(201301, 202412) == 144
