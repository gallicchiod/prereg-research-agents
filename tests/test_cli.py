from pathlib import Path

import numpy as np
import pandas as pd

from prereg_validation.cli import main


def test_seal_verify_cli(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text("x")
    assert main(["seal", str(plan)]) == 0
    assert main(["verify", str(plan)]) == 0
    plan.write_text("y")
    assert main(["verify", str(plan)]) == 1
    assert main(["seal", str(plan)]) == 1


def test_holm_cli_and_ledger_check(tmp_path, capsys):
    from prereg_validation import ledger
    p = tmp_path / "l.csv"
    ledger.append_trials(p, [{"trial_id": f"t{i}", "date": "2026-01-01", "campaign": "c", "instrument": "X",
                              "variant": "v", "params": "{}", "seed": "", "data_hash": "", "metric": "",
                              "p_value": "0.02", "status": "executed", "source": ""} for i in range(3)])
    assert main(["ledger-check", str(p)]) == 0
    assert main(["holm", "--ledger", str(p), "--instrument", "X", "--extra-p", "0.0001"]) == 0
    assert "N cumulative 4" in capsys.readouterr().out
    assert main(["holm", "--ledger", str(tmp_path / "none.csv")]) == 1


def test_causality_cli(tmp_path):
    idx = pd.date_range("2026-01-05 09:30", periods=10, freq="min", name="ts")
    bars = pd.DataFrame({"open": np.arange(10.0), "close": np.arange(10.0) + 0.5}, index=idx)
    bars.to_csv(tmp_path / "bars.csv")
    good = pd.DataFrame([{"decision_ts": idx[1], "entry_ts": idx[2], "entry_price": 2.0,
                          "exit_decision_ts": idx[5], "exit_ts": idx[5], "exit_price": 5.5}])
    good.to_csv(tmp_path / "good.csv", index=False)
    bad = good.assign(entry_ts=idx[1], entry_price=1.0)
    bad.to_csv(tmp_path / "bad.csv", index=False)
    assert main(["causality-check", "--trades", str(tmp_path / "good.csv"), "--bars", str(tmp_path / "bars.csv")]) == 0
    assert main(["causality-check", "--trades", str(tmp_path / "bad.csv"), "--bars", str(tmp_path / "bars.csv")]) == 1


def test_holm_cli_reports_rows_outside_n(tmp_path, capsys):
    from prereg_validation import ledger
    p = tmp_path / "l.csv"
    base = {"date": "2026-01-01", "campaign": "c", "instrument": "X", "variant": "v", "params": "{}", "seed": "",
            "data_hash": "", "metric": "", "status": "executed", "source": ""}
    ledger.append_trials(p, [{**base, "trial_id": "t0", "p_value": "0.01"},
                             {**base, "trial_id": "t1", "p_value": "0.5",
                              "outside_cumulative_n": "spread measurement, not a trial"}])
    assert main(["holm", "--ledger", str(p)]) == 0
    out = capsys.readouterr().out
    assert "N cumulative 1" in out and "not counted: 1" in out and "t1  reason: spread measurement" in out
