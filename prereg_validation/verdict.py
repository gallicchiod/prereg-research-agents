"""Verdict vocabulary and a deterministic decision function.

CONFIRMED / FALSIFIED / INCONCLUSIVE / INVALID. The function encodes a strict reading: a measurement that is not
valid is INVALID whatever its numbers say; CONFIRMED needs every mechanical check to pass and always lists what
would still be missing.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path


class Verdict(str, Enum):
    """The four allowed verdicts."""

    CONFIRMED = "CONFIRMED"
    FALSIFIED = "FALSIFIED"
    INCONCLUSIVE = "INCONCLUSIVE"
    INVALID = "INVALID"


@dataclass(frozen=True)
class VerdictInputs:
    """Mechanical facts a validator establishes before judging."""

    seal_ok: bool
    holdout_untouched: bool
    canary_passed: bool
    costs_present: bool
    prices_causal: bool
    recompute_matches: bool
    power_pct: float
    primary_p: float
    gate_p_threshold: float          # threshold of the declared gate (e.g. Holm on the plan's N)
    cumulative_pass: bool            # does the primary p survive Holm over the cumulative ledger perimeter
    net_effect_positive: bool
    exposure_share_pct: float        # share of P&L explained by static exposure
    min_power_pct: float = 60.0
    max_exposure_share_pct: float = 50.0


@dataclass(frozen=True)
class Decision:
    """Verdict plus the reasons and what is still missing for CONFIRMED."""

    verdict: Verdict
    reasons: list[str] = field(default_factory=list)
    missing_for_confirmed: list[str] = field(default_factory=list)


def decide(x: VerdictInputs) -> Decision:
    """Apply the decision table. ``missing_for_confirmed`` is always populated (empty only for CONFIRMED)."""
    invalid = [name for name, ok in (
        ("seal violated", x.seal_ok), ("holdout touched", x.holdout_untouched), ("canary failed", x.canary_passed),
        ("costs absent", x.costs_present), ("inadmissible prices", x.prices_causal),
        ("recomputation differs", x.recompute_matches),
        (f"power below {x.min_power_pct:g}%", x.power_pct >= x.min_power_pct)) if not ok]
    if invalid:
        return Decision(Verdict.INVALID, invalid, [f"fix: {n}" for n in invalid])
    gate = x.primary_p <= x.gate_p_threshold and x.net_effect_positive
    if not gate:
        return Decision(Verdict.FALSIFIED, ["declared gate not passed on a valid, sufficiently powered measurement"],
                        ["the declared gate would have to pass"])
    missing = []
    if not x.cumulative_pass:
        missing.append("p must also pass the cumulative Holm threshold over all trials on the perimeter")
    if x.exposure_share_pct >= x.max_exposure_share_pct:
        missing.append("P&L must not be explained mostly by static exposure")
    if missing:
        return Decision(Verdict.INCONCLUSIVE, ["gate passed locally but not against the cumulative record"], missing)
    return Decision(Verdict.CONFIRMED, ["all mechanical checks pass; this remains a research hypothesis"], [])


def write_verdict(path: str | Path, decision: Decision, inputs: VerdictInputs, title: str = "Verdict") -> None:
    """Write ``VERDICT.md`` and a machine-readable ``verdict.json`` next to it."""
    p = Path(path)
    lines = [f"# {title}", "", f"**{decision.verdict.value}**", "", "## Reasons", *[f"- {r}" for r in decision.reasons],
             "", "## Missing for CONFIRMED", *([f"- {m}" for m in decision.missing_for_confirmed] or ["- nothing"]),
             "", "## Inputs", "```json", json.dumps(asdict(inputs), indent=2), "```", ""]
    p.write_text("\n".join(lines), encoding="utf-8")
    p.with_suffix(".json").write_text(
        json.dumps({"verdict": decision.verdict.value, "reasons": decision.reasons,
                    "missing_for_confirmed": decision.missing_for_confirmed, "inputs": asdict(inputs)}, indent=2) + "\n",
        encoding="utf-8")
