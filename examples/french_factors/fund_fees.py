"""Loader and fail-closed validator of the fund fee book (schema ``fund_fee_book_v1``, plan Sec. 6).

The toolkit's ``cost_book_v1`` is built for futures and does not fit an annual fund expense ratio, so this example
has its own minimal single-source file. The monthly drag of a factor is
``(annual fee of the factor fund - annual fee of the broad fund) / 12``, in percent per month.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA = "fund_fee_book_v1"
FACTOR_NAMES = ("HML", "RMW", "UMD")


class FeeBookError(ValueError):
    """Raised for a missing or invalid fee book (the example then fails closed)."""


@dataclass(frozen=True)
class FeeBook:
    """A validated fee book."""

    data: dict[str, Any]
    sha256: str

    @classmethod
    def load(cls, path: str | Path) -> "FeeBook":
        """Read and validate; raises ``FeeBookError`` (never returns a partial book)."""
        try:
            raw = Path(path).read_bytes()
            data = json.loads(raw)
        except (OSError, ValueError) as exc:
            raise FeeBookError(f"cannot read fee book {path}: {exc}") from exc
        errs = validate(data)
        if errs:
            raise FeeBookError("; ".join(errs))
        return cls(data=data, sha256=hashlib.sha256(raw).hexdigest())

    def monthly_drag_pct(self, factor: str) -> float:
        """Monthly drag of ``factor`` in percent per month: (factor fund - broad fund) annual / 12."""
        pair = self.data["pairs"][factor]
        funds = self.data["funds"]
        return (float(funds[pair["factor_fund"]]["annual_fee_pct"])
                - float(funds[pair["broad_fund"]]["annual_fee_pct"])) / 12.0


def validate(data: Any) -> list[str]:
    """Return every problem found (empty list = valid)."""
    errs: list[str] = []
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        return [f"schema must be {SCHEMA!r}"]
    funds, pairs = data.get("funds"), data.get("pairs")
    if not isinstance(funds, dict) or not funds or not isinstance(pairs, dict):
        return ["'funds' and 'pairs' must be non-empty objects"]
    for name, f in funds.items():
        fee = f.get("annual_fee_pct") if isinstance(f, dict) else None
        if isinstance(fee, bool) or not isinstance(fee, (int, float)) or not 0 <= fee <= 2:
            errs.append(f"{name}: annual fee must be a number in [0, 2]")
        src = f.get("source") if isinstance(f, dict) else None
        if not (isinstance(src, dict) and str(src.get("url", "")).startswith("https://")
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(src.get("consulted", "")))):
            errs.append(f"{name}: source needs an https URL and an ISO consultation date")
    for fac in FACTOR_NAMES:
        pr = pairs.get(fac)
        if not isinstance(pr, dict) or pr.get("factor_fund") not in funds or pr.get("broad_fund") not in funds:
            errs.append(f"pair {fac}: missing or names a fund that does not exist")
    return errs
