"""Single-source cost book, a reader that refuses out-of-band prices, and a repository scanner that fails closed.

Rules enforced here:

* Every cost lives in ONE JSON file (the cost book): instrument, multiplier, tick, commission, exchange fee,
  source URL and consultation date for each component, expected cost range in bps and a plausible price band.
* A cost is never invented: a component without a source is ``null`` and the instrument is marked ``unusable``;
  using it raises ``CostError``.
* The notional is ``price of THAT instrument x multiplier``. A price outside the declared band (for example the
  price of a different instrument) is refused at read time.
* Python (and JSON) files in a repository must not contain hand-written cost literals; the scanner exits non-zero
  on any, except historical lines listed by hash in an allow-list.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from prereg_validation.logging_utils import get_logger, kv

_log = get_logger("costs")

SCHEMA = "cost_book_v1"
_SOURCE_PARTS = ("commission", "exchange_fee", "multiplier")


class CostError(ValueError):
    """Raised for an invalid book, an unusable instrument or an out-of-band price."""


def _is_iso_date(s: Any) -> bool:
    return isinstance(s, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) is not None


@dataclass(frozen=True)
class CostBook:
    """A validated cost book loaded from a JSON file."""

    data: dict[str, Any]
    sha256: str
    path: str

    @classmethod
    def load(cls, path: str | Path) -> "CostBook":
        """Load and schema-check a cost book. Raises ``CostError`` (never returns a partial book)."""
        p = Path(path)
        try:
            raw = p.read_bytes()
            data = json.loads(raw)
        except (OSError, ValueError) as exc:
            raise CostError(f"cannot read cost book {p}: {exc}") from exc
        if data.get("schema") != SCHEMA or not isinstance(data.get("instruments"), dict) or not data["instruments"]:
            raise CostError(f"{p}: expected schema {SCHEMA!r} and a non-empty 'instruments' object")
        return cls(data=data, sha256=hashlib.sha256(raw).hexdigest(), path=str(p))

    def instrument(self, name: str) -> dict[str, Any]:
        """Entry for ``name``; ``CostError`` if absent or marked unusable."""
        inst = self.data["instruments"].get(name)
        if inst is None:
            raise CostError(f"instrument {name!r} is not in the cost book")
        if inst.get("unusable"):
            raise CostError(f"instrument {name!r} is marked unusable (missing sourced cost)")
        return inst

    def validate(self) -> list[str]:
        """Return every schema/consistency problem (empty list = book is valid)."""
        errs: list[str] = []
        for name, s in self.data["instruments"].items():
            if s.get("unusable"):
                continue
            before = len(errs)
            for k in ("multiplier", "tick", "commission_per_side", "exchange_fee_per_side", "reference_price",
                      "price_band", "expected_bps_per_side", "sources"):
                if s.get(k) is None:
                    errs.append(f"{name}: missing {k!r} (use \"unusable\": true if it cannot be sourced)")
            if len(errs) > before:
                continue
            for part in _SOURCE_PARTS:
                src = s["sources"].get(part)
                if not (isinstance(src, dict) and str(src.get("url", "")).startswith(("http://", "https://"))
                        and _is_iso_date(src.get("consulted"))):
                    errs.append(f"{name}: source for {part!r} needs a URL and a consultation date (YYYY-MM-DD)")
            lo, hi = s["price_band"]
            if not (lo <= s["reference_price"] <= hi):
                errs.append(f"{name}: reference price outside its own price band")
            elo, ehi = s["expected_bps_per_side"]
            try:
                bps = self.fee_bps_per_side(name, s["reference_price"])
                if not (elo <= bps <= ehi):
                    errs.append(f"{name}: {bps:.4f} bps per side at the reference price outside [{elo}, {ehi}]")
            except CostError as exc:
                errs.append(f"{name}: {exc}")
        return errs

    def check(self) -> None:
        """Raise ``CostError`` listing every problem found by ``validate``."""
        errs = self.validate()
        if errs:
            raise CostError("; ".join(errs))

    def _notional(self, name: str, price: Any) -> Any:
        """Notional(s) = price(s) x multiplier of THIS instrument; every price must lie in the declared band."""
        s = self.instrument(name)
        lo, hi = s["price_band"]
        arr = np.asarray(price, dtype=float)
        if not np.isfinite(arr).all() or not ((arr >= lo) & (arr <= hi)).all():
            raise CostError(
                f"price(s) for {name!r} outside the plausible band [{lo}, {hi}] (or not finite): "
                "wrong instrument or unit?"
            )
        out = arr * float(s["multiplier"])
        return float(out) if out.ndim == 0 else out

    def fee_usd_per_side(self, name: str) -> float:
        """Commission plus exchange fee per contract per side, in USD."""
        s = self.instrument(name)
        return float(s["commission_per_side"]) + float(s["exchange_fee_per_side"])

    def fee_bps_per_side(self, name: str, price: Any) -> Any:
        """(commission + fee) / (price x multiplier), in bps. Refuses out-of-band prices."""
        return self.fee_usd_per_side(name) / self._notional(name, price) * 1e4

    def half_spread_usd(self, name: str, spread_ticks: float | None = None) -> float:
        """Half the quoted spread in USD per contract; a measured spread below the declared floor is raised to it."""
        s = self.instrument(name)
        floor = float(s.get("spread_ticks_floor", 1))
        ticks = floor if spread_ticks is None else max(float(spread_ticks), floor)
        return 0.5 * ticks * float(s["tick"]) * float(s["multiplier"])

    def cost_bps_per_side(self, name: str, price: Any, spread_ticks: float | None = None) -> Any:
        """Total cost per side in bps: fees plus half the spread (floored at the declared minimum). Accepts arrays."""
        notional = self._notional(name, price)
        return (self.fee_usd_per_side(name) + self.half_spread_usd(name, spread_ticks)) / notional * 1e4

    def round_trip_bps(self, name: str, price: Any, spread_ticks: float | None = None) -> Any:
        """Round-trip cost in bps (two sides)."""
        return 2.0 * self.cost_bps_per_side(name, price, spread_ticks)


# ---------------------------------------------------------------- repository scanner

_NUM = r"[-+]?\d+(?:\.\d+)?(?:e[-+]?\d+)?"
_KEYWORDS = r"(?:cost|commiss|fee|tariff|slippage|spread_bps)"
_P_ASSIGN = re.compile(
    rf"(?i)\b\w*{_KEYWORDS}\w*(?:\s*:\s*[\w\[\], .|]+)?\s*=(?!=)\s*(?:{_NUM}\b|[\{{\[\(][^#\n]*\d)"
)
_P_KEY = re.compile(rf"(?i)[\"']\w*{_KEYWORDS}\w*[\"']\s*:\s*[\(\[]?\s*{_NUM}\b")
_DERIVED = "# cost-derived"
_SKIP_DIRS = {".git", "venv", ".venv", "node_modules", "__pycache__", "site-packages", ".pytest_cache"}


@dataclass(frozen=True)
class Violation:
    """A hand-written cost literal found by the scanner."""

    file: str
    line: int
    line_hash: str
    text: str


def line_hash(line: str) -> str:
    """Stable 16-hex-digit hash of a stripped source line (used by the allow-list)."""
    return hashlib.sha1(line.strip().encode("utf-8")).hexdigest()[:16]


def _candidate_files(root: Path) -> list[Path]:
    if (root / ".git").exists():
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
            capture_output=True, text=True, check=False,
        )
        if out.returncode != 0:
            raise CostError(f"{root}: git ls-files failed: {out.stderr.strip()}")
        files = [root / f for f in out.stdout.splitlines()]
    else:
        files = [p for p in root.rglob("*") if p.is_file() and not (set(p.relative_to(root).parts) & _SKIP_DIRS)]
    return sorted(p for p in files if p.suffix in (".py", ".json") and p.is_file())


def _code_part(line: str) -> str:
    cut = line.find("#")
    if cut == -1:
        return line
    return line[:cut] if not re.search(r"[\"']", line[:cut]) else line


def _json_number_under_cost_key(obj: Any, path: str = "") -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if re.search(_KEYWORDS, str(k), re.I) and isinstance(v, (int, float)) and not isinstance(v, bool):
                return True
            if _json_number_under_cost_key(v, f"{path}/{k}"):
                return True
    elif isinstance(obj, list):
        return any(_json_number_under_cost_key(v, path) for v in obj)
    return False


def load_allowlist(path: str | Path | None) -> set[tuple[str, str]]:
    """Read ``{"entries": [{"file", "line_hash"}]}`` as a set of (file, hash). ``None`` = empty allow-list."""
    if path is None:
        return set()
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return {(e["file"], e["line_hash"]) for e in d["entries"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CostError(f"unreadable allow-list {path}: {exc}") from exc


def write_allowlist(violations: Iterable[Violation], path: str | Path, note: str = "historical") -> None:
    """Record current violations as the historical allow-list (use once, and review the diff)."""
    entries = [{"file": v.file, "line_hash": v.line_hash, "note": note} for v in violations]
    Path(path).write_text(json.dumps({"schema": "cost_allowlist_v1", "entries": entries}, indent=2) + "\n",
                          encoding="utf-8")


def scan_repository(
    root: str | Path,
    *,
    cost_book: str | Path | None = None,
    allowlist: str | Path | None = None,
    exclude: Iterable[str] = (),
) -> list[Violation]:
    """Return hand-written cost literals under ``root`` that are not allow-listed.

    ``cost_book`` (the single source file) and any path containing an ``exclude`` fragment are skipped. A ``.py``
    line ending in ``# cost-derived`` is accepted only in a file that imports this module.
    """
    base = Path(root).resolve()
    if not base.is_dir():
        raise CostError(f"{root} is not a directory")
    book = Path(cost_book).resolve() if cost_book else None
    allowed = load_allowlist(allowlist)
    excl = tuple(exclude)
    found: list[Violation] = []
    for f in _candidate_files(base):
        rel = f.relative_to(base).as_posix()
        if (book and f.resolve() == book) or any(e in rel for e in excl):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        if f.suffix == ".json":
            try:
                if _json_number_under_cost_key(json.loads(text)):
                    h = line_hash(text)
                    if (rel, h) not in allowed:
                        found.append(Violation(rel, 1, h, "<json file with a numeric cost value>"))
            except ValueError:
                continue
            continue
        imports_self = bool(re.search(r"prereg_validation(\.costs| import costs)", text))
        for i, raw in enumerate(lines, 1):
            if imports_self and raw.rstrip().endswith(_DERIVED):
                continue
            code = _code_part(raw)
            if _P_ASSIGN.search(code) or _P_KEY.search(code):
                h = line_hash(raw)
                if (rel, h) not in allowed:
                    found.append(Violation(rel, i, h, raw.strip()))
    _log.info(kv(event="scan_done", root=str(base), violations=len(found)))
    return found
