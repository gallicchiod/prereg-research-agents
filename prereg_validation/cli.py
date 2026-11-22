"""Command-line interface: ``python -m prereg_validation <command>``.

Commands: ``seal``, ``verify``, ``holm``, ``ledger-check``, ``cost-check``, ``causality-check``.
Exit code 0 = pass, 1 = check failed, 2 = usage or input error. Results go to stdout; diagnostics to the log.
"""
from __future__ import annotations

import argparse
import logging
import sys
from typing import Sequence

import pandas as pd

from prereg_validation import causality, costs, holm, ledger, seal
from prereg_validation.logging_utils import configure


def _out(msg: str) -> None:
    sys.stdout.write(msg + "\n")


def _build() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="prereg_validation", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seal", help="seal a plan file (sha256 + UTC time)")
    s.add_argument("plan")
    s.add_argument("--seal-file")
    v = sub.add_parser("verify", help="verify a plan against its seal")
    v.add_argument("plan")
    v.add_argument("--seal-file")
    h = sub.add_parser("holm", help="cumulative Holm over a ledger")
    h.add_argument("--ledger", required=True)
    h.add_argument("--instrument", action="append")
    h.add_argument("--campaign")
    h.add_argument("--alpha", type=float, default=0.05)
    h.add_argument("--extra-p", type=float, action="append", default=[])
    lc = sub.add_parser("ledger-check", help="validate a ledger file")
    lc.add_argument("ledger")
    c = sub.add_parser("cost-check", help="validate the cost book and scan a repository (fails closed)")
    c.add_argument("--book", required=True)
    c.add_argument("--repo", action="append", default=[])
    c.add_argument("--allowlist")
    c.add_argument("--exclude", action="append", default=[])
    k = sub.add_parser("causality-check", help="check entry/exit prices of a trade table against a bar table")
    k.add_argument("--trades", required=True)
    k.add_argument("--bars", required=True)
    k.add_argument("--tol", type=float, default=1e-9)
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the exit code."""
    configure(logging.WARNING)
    a = _build().parse_args(argv)
    try:
        if a.cmd == "seal":
            r = seal.seal_file(a.plan, a.seal_file)
            _out(f"sealed {r.file} sha256={r.sha256} at {r.sealed_utc}")
            return 0
        if a.cmd == "verify":
            r = seal.verify_seal(a.plan, a.seal_file)
            _out(f"OK {r.file} sha256={r.sha256} sealed {r.sealed_utc}")
            return 0
        if a.cmd == "holm":
            rep = holm.cumulative_holm_from_csv(
                a.ledger, instruments=a.instrument, campaign_contains=a.campaign, extra_p=a.extra_p, alpha=a.alpha)
            _out(f"N cumulative {rep.n_total} (ledger {rep.n_ledger}, extra {rep.n_extra}, without p {rep.n_missing_p})"
                 f" | alpha {a.alpha} | rank-1 threshold {rep.rank1_threshold:.3g} | passing {len(rep.passing)}")
            _out(f"perimeter rows marked outside the cumulative N, not counted: {rep.n_outside}")
            if rep.excluded is not None:
                for _, r in rep.excluded.iterrows():
                    _out(f"  outside N  {r['trial_id']}  reason: {r[ledger.OUTSIDE_COLUMN]}")
            for _, r in rep.passing.iterrows():
                _out(f"  p_holm {r['p_holm']:.3g}  p {r['p_value']}  {r['trial_id']}")
            return 0
        if a.cmd == "ledger-check":
            n = len(ledger.read_ledger(a.ledger))
            _out(f"OK {n} rows")
            return 0
        if a.cmd == "cost-check":
            book = costs.CostBook.load(a.book)
            book.check()
            _out(f"cost book OK sha256={book.sha256}")
            bad = [v for repo in a.repo for v in costs.scan_repository(
                repo, cost_book=a.book, allowlist=a.allowlist, exclude=a.exclude)]
            for v in bad:
                _out(f"VIOLATION {v.file}:{v.line} [{v.line_hash}] {v.text}")
            return 1 if bad else 0
        if a.cmd == "causality-check":
            bars = pd.read_csv(a.bars, index_col=0, parse_dates=True)
            tr = pd.read_csv(a.trades, parse_dates=["decision_ts", "entry_ts", "exit_decision_ts", "exit_ts"])
            viol = causality.check_trade_prices(tr, bars, tol=a.tol)
            for x in viol:
                _out(f"VIOLATION trade {x.trade} {x.leg}: {x.reason}")
            _out(f"{len(tr)} trades, {len(viol)} violations")
            return 1 if viol else 0
    except (seal.SealError, costs.CostError, ledger.LedgerError, holm.HolmError, causality.CausalityError,
            OSError, ValueError, KeyError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
