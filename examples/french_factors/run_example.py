"""Orchestrator of the french_factors example, stages 0 and 1 (plan Sec. 13 under note 1): ``python examples/french_factors/run_example.py``.

Stage 0: seals of plan and note verified, fee book validated and scanned, three zips downloaded once (or the local copy re-verified),
manifest written before any parsing. Stage 1: calibration load, canaries C1-C3, statistics, power gate. Stage 2
(test window) is NOT part of this script: it needs the validator's written agreement on stage 1 first.

Re-running reuses ``data/`` (never downloads again) and refuses to overwrite a gate file with different content.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import french_data as fd  # noqa: E402
import stage1 as s1  # noqa: E402
from fund_fees import FACTOR_NAMES, FeeBook  # noqa: E402
from synthetic_layout import loader_poison_canary  # noqa: E402

from prereg_validation import __version__, costs, ledger, seal  # noqa: E402

PLAN = HERE / "plan.md"
NOTE = HERE / "note_1.md"
RUN_NAME = "run2_note1"
ERRATUM = "ERRATUM_2026-11-22_C2_UMD.md"
BOOK = HERE / "costs_factor_etf.json"
CAMPAIGN = "french_factors_v1"
DISCLAIMER = ("This is a worked example of a method. It is not investment advice, it is not a recommendation to buy, "
              "hold or sell any fund, and it decides nothing about anybody's savings.")


def _dump(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def stage0(out: Path, data: Path, book: FeeBook, run: Path) -> dict[str, Any]:
    """Seals, fee book, scanner, download-once, manifests. Returns the manifest of this run."""
    s = seal.verify_seal(PLAN)
    sn = seal.verify_seal(NOTE)
    viol = costs.scan_repository(HERE, cost_book=BOOK)
    if viol:
        raise SystemExit("scanner found hand-written cost literals: " + "; ".join(f"{v.file}:{v.line}" for v in viol))
    fd.assert_calendar_counts()
    root_p = out / "manifest.json"
    if root_p.exists():
        root = json.loads(root_p.read_text(encoding="utf-8"))
        fd.verify_local_copy(data, root["downloads"])
    else:
        root = seal.begin_run(PLAN, out, seed=0, extra={"fee_book_sha256": book.sha256})
        root["downloads"] = fd.download_all(data)   # bytes only; nothing parsed before this manifest exists
        root_p.write_text(_dump(root), encoding="utf-8")
    run_p = run / "manifest.json"
    if run_p.exists():
        return json.loads(run_p.read_text(encoding="utf-8"))
    man = seal.begin_run(PLAN, run, seed=0, extra={
        "seeds": s1.SEEDS, "seed_note": "per-factor seeds are in 'seeds'; 'seed' is unused",
        "fee_book_sha256": book.sha256, "plan_seal_sha256": s.sha256, "note_1_seal_sha256": sn.sha256,
        "note_1_sealed_utc": sn.sealed_utc, "downloads": root["downloads"],
        "stage0_manifest": "out/manifest.json (download records, shared by all runs)"})
    return man


def _record_gate(out: Path, man: dict[str, Any], gate: dict[str, Any]) -> None:
    gp, mp = out / "power_gate.json", out / "manifest.json"
    text = _dump(gate)
    if gp.exists() and gp.read_text(encoding="utf-8") != text:
        raise SystemExit("power_gate.json exists with different content: a changed gate is not silently replaced")
    gp.write_text(text, encoding="utf-8")
    man["power_gate_sha256"] = fd.sha256_bytes(gp.read_bytes())
    mp.write_text(_dump(man), encoding="utf-8")


def _header(man: dict[str, Any], book: FeeBook) -> list[str]:
    data = "; ".join(f"{d['zip_file']} sha256={d['zip_sha256']}" for d in man["downloads"])
    drag = ", ".join(f"{f}={book.monthly_drag_pct(f) * 100:.4g}" for f in FACTOR_NAMES)
    return [f"> {DISCLAIMER}", "",
            f"- plan seal sha256: {man['plan_seal_sha256']}", f"- note 1 seal sha256: {man['note_1_seal_sha256']}", f"- fee book sha256: {book.sha256}",
            f"- monthly drag per factor, bps: {drag}", f"- data (downloaded {man['downloads'][0]['downloaded_utc']}): {data}",
            f"- toolkit version: {__version__}", ""]


def _fmt(v: Any, nd: int = 4) -> str:
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    if isinstance(v, list):
        return "[" + ", ".join(_fmt(x, 2) for x in v) + "]"
    return str(v)


def _canary_table(res: dict[str, Any]) -> list[str]:
    fs = FACTOR_NAMES
    c = {f: res["canaries"][f] for f in fs}
    return ["| canary | " + " | ".join(fs) + " |", "|---|" + "---|" * len(fs),
            "| C2 size: reject rate / limit / pass | " + " | ".join(
                f"{c[f]['c2_size_reject_rate']:.4f} / {c[f]['c2_limit']:.4f} / {c[f]['c2_pass']}" for f in fs) + " |",
            "| C3 planted: power / limit / pass | " + " | ".join(
                f"{c[f]['c3_planted_power']:.4f} / {c[f]['c3_limit']:.2f} / {c[f]['c3_pass']}" for f in fs) + " |"]


def write_reports(out: Path, man: dict[str, Any], book: FeeBook, res: dict[str, Any]) -> None:
    """Write OUTCOME.md in the run folder and the committed aggregates-only summary (no monthly rows)."""
    head = _header(man, book)
    can = _canary_table(res)
    c1 = ", ".join(f"{k}={v}" for k, v in res["canary_c1_loader_poison"].items())
    body = ["# Stage 1 result (aggregates only)", ""] + head + [
        f"Erratum: `{ERRATUM}` (sha256 {res['erratum_sha256']}); amendment: `note_1.md`, which replaces the sign-flip "
        "null by a block bootstrap-t.", "", f"Outcome by the note's rule: **{res['outcome']}**", ""]
    if res["factors"]:
        rows = ["| quantity | " + " | ".join(FACTOR_NAMES) + " |", "|---|" + "---|" * len(FACTOR_NAMES)]
        keys = [("calibration months", "calibration_months"), ("mean gross, pct/month", "mean_gross_pct_per_month"),
                ("sd, pct/month", "sd_pct_per_month"), ("monthly drag, bps", "drag_bps_per_month"),
                ("decay d", "decay"), ("declared effect, pct/month", "declared_effect_pct_per_month"),
                ("power primary, %", "power_primary_pct"), ("power primary Wilson 95 %, %", "power_primary_wilson95_pct"),
                ("power secondary (undecayed), %", "power_secondary_pct"),
                ("undecayed effect, pct/month", "undecayed_effect_pct_per_month"),
                ("MDE80, pct/month", "mde80_pct_per_month"), ("analytic power, %", "analytic_power_pct"),
                ("autocorrelation lags 1..12", "acf_lag1_to_12"), ("examinable", "examinable"),
                ("reason", "reason_not_examinable")]
        for label, k in keys:
            rows.append(f"| {label} | " + " | ".join(_fmt(res["factors"][f][k]) for f in FACTOR_NAMES) + " |")
        body += rows + [""]
    else:
        body += ["No power figure was computed: a canary failed first (note 1 Sec. 6).", ""]
    body += can + ["", f"C1 (loader poison): {c1}", "",
                   f"Maximum YYYYMM converted to numbers in this run: {res['max_yyyymm_parsed']}. Holdout read: no. "
                   "Test window loaded: no.",
                   f"Wall-clock runtime of stage 1: {res['runtime_seconds']:.0f} s with {res['workers']} worker processes "
                   f"on a machine with {res['cpu_count']} cores.", f"Gate file sha256: {res['power_gate_sha256']}.", ""]
    (HERE / "RESULT_STAGE1.md").write_text("\n".join(body), encoding="utf-8")
    (HERE / "result_stage1.json").write_text(_dump(res), encoding="utf-8")
    if res["outcome"].startswith("A"):
        text = (["# OUTCOME: NOT EXAMINABLE FOR POWER", ""] + head + [
            "No factor passes the power gate (power >= 60 % at 0.05/3 under the declared net, decayed effect). The test "
            "window was never loaded.", "",
            "This is not a negative result. It says that 240 months cannot distinguish the declared effect from zero "
            "with adequate probability. It says nothing about whether the premium exists.", "",
            "Per-factor figures are in RESULT_STAGE1.md and power_gate.json.", ""])
    elif res["outcome"].startswith("INVALID"):
        text = (["# OUTCOME: INVALID (method reason)", ""] + head + [
            "The declared test is not calibrated for at least one series of the family (a canary failed under note 1). "
            "By note 1 Sec. 6 the example closes as INVALID; there is no further note, no new test and no new seed. "
            "The test window stays unopened.", "",
            f"See `{ERRATUM}` and `note_1.md`. Canary results are in RESULT_STAGE1.md.", ""])
    else:
        return
    (out / "OUTCOME.md").write_text("\n".join(text), encoding="utf-8")


def main(argv: list[str] | None = None) -> dict[str, Any]:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--data", type=Path, default=HERE / "data")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    a = ap.parse_args(argv)
    out, data = a.out, a.data
    run = out / RUN_NAME
    run.mkdir(parents=True, exist_ok=True)
    book = FeeBook.load(BOOK)                       # fails closed (K6)
    man = stage0(out, data, book, run)
    t0 = time.time()
    loader = fd.FrenchLoader(data, run)
    res: dict[str, Any] = {}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            c1 = loader_poison_canary(Path(tmp))
        if not all(c1.values()):
            raise SystemExit(f"C1 loader poison canary failed: {c1}")
        res = {"plan_seal_sha256": man["plan_seal_sha256"], "note_1_seal_sha256": man["note_1_seal_sha256"],
               "fee_book_sha256": book.sha256, "erratum_file": ERRATUM,
               "erratum_sha256": fd.sha256_bytes((HERE / ERRATUM).read_bytes()),
               "data": [{"zip_file": d["zip_file"], "zip_sha256": d["zip_sha256"], "members": d["members"],
                         "downloaded_utc": d["downloaded_utc"], "http_status": d["http_status"]}
                        for d in man["downloads"]],
               "toolkit_version": __version__, "canary_c1_loader_poison": c1, "canaries": {}, "factors": {}}
        gross = {f: loader.load(f, "calibration").to_numpy() for f in FACTOR_NAMES}
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            for f in FACTOR_NAMES:                  # all canaries of all factors before any power figure
                res["canaries"][f] = s1.factor_canaries(f, gross[f], book.monthly_drag_pct(f), ex)
                print(f"{f}: canaries {res['canaries'][f]}", flush=True)
            valid = all(res["canaries"][f]["c2_pass"] and res["canaries"][f]["c3_pass"] for f in FACTOR_NAMES)
            if valid:
                for f in FACTOR_NAMES:
                    res["factors"][f] = s1.factor_power(f, gross[f], book.monthly_drag_pct(f), ex)
                    print(f"{f}: power {res['factors'][f]['power_primary_pct']}", flush=True)
    finally:
        loader.write_access_log()                   # exists even when the run stops on an exception
    res["max_yyyymm_parsed"] = loader.max_parsed()
    if res["max_yyyymm_parsed"] >= fd.TEST_START:
        raise SystemExit("K3: a row dated 2005-01 or later was converted before the gate existed")
    any_ok = valid and any(res["factors"][f]["examinable"] for f in FACTOR_NAMES)
    if valid:
        _record_gate(run, man, {"plan": CAMPAIGN, "factors": res["factors"]})
        res["power_gate_sha256"] = man["power_gate_sha256"]
        res["outcome"] = ("B: at least one factor examinable; waiting for the validator's stage-1 agreement"
                          if any_ok else "A: NOT EXAMINABLE FOR POWER (no factor passes the gate)")
    else:
        res["power_gate_sha256"] = None
        res["outcome"] = "INVALID (method reason): a canary failed under note 1; the example closes"
    res["runtime_seconds"] = time.time() - t0
    res["workers"], res["cpu_count"] = a.workers, os.cpu_count()
    if not any_ok and not (run / "ledger.csv").exists():
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        pairs = {"HML": "P1", "RMW": "P2", "UMD": "P3"}
        rows = [{"trial_id": f"{CAMPAIGN}:{pairs[f]}_{f}", "date": today, "campaign": CAMPAIGN,
                 "instrument": f"US_factor_{f}", "variant": f"{pairs[f]}_{f}_net_mean_gt_0",
                 "params": json.dumps({"window": "2005-01..2024-12"}), "seed": str(s1.SEEDS["test_null"][f]),
                 "data_hash": next(d["zip_sha256"] for d in man["downloads"] if d["factor"] == f),
                 "metric": "", "p_value": "", "status": "counted_not_executed", "source": "stage 1"}
                for f in FACTOR_NAMES]
        ledger.append_trials(run / "ledger.csv", rows)
    write_reports(run, man, book, res)
    seal.verify_seal(PLAN)
    seal.verify_seal(NOTE)
    seal.finish_run(PLAN, run)                       # seal re-verified, outputs hashed
    print(res["outcome"])
    return res


if __name__ == "__main__":
    main()
