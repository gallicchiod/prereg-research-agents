import numpy as np
import pandas as pd
import pytest

from prereg_validation import holm, ledger


def test_holm_known_answer():
    adj, rej = holm.holm_adjust([0.01, 0.04, 0.03, 0.005], alpha=0.05)
    assert adj.tolist() == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert rej.tolist() == [True, False, False, True]


def test_holm_ties_regression():
    """The reference implementation this was derived from crashed (TypeError) when two adjusted p tied."""
    adj, rej = holm.holm_adjust([0.02, 0.02, 0.5, 0.02], alpha=0.05)
    assert adj.tolist() == pytest.approx([0.08, 0.08, 0.5, 0.08])
    assert not rej.any()
    adj2, _ = holm.holm_adjust([0.01, 0.01], alpha=0.05)
    assert adj2.tolist() == pytest.approx([0.02, 0.02])
    # deterministic: same input, same output; permuting equal values keeps values
    a, _ = holm.holm_adjust([1.0, 1.0, 1.0])
    assert a.tolist() == [1.0, 1.0, 1.0]


def test_holm_rejects_bad_input():
    for bad in ([], [0.1, float("nan")], [-0.1], [1.5]):
        with pytest.raises(holm.HolmError):
            holm.holm_adjust(bad)


def _row(i, inst, p, status="executed", campaign="c1"):
    return {"trial_id": f"t{i}", "date": "2026-01-01", "campaign": campaign, "instrument": inst, "variant": f"v{i}",
            "params": "{}", "seed": "0", "data_hash": "", "metric": "", "p_value": p, "status": status, "source": ""}


def test_cumulative_counts_missing_p_as_one_and_extra_trials(tmp_path):
    path = tmp_path / "ledger.csv"
    rows = [_row(0, "A", 0.001)] + [_row(i, "A", 0.5) for i in range(1, 9)] + \
           [_row(9, "A", "", status="counted_not_executed"), _row(10, "B", 0.0001)]
    ledger.append_trials(path, rows)
    rep = holm.cumulative_holm_from_csv(str(path), instruments=["A"], extra_p=[0.0004])
    assert rep.n_total == 11 and rep.n_missing_p == 1 and rep.n_extra == 1
    assert rep.rank1_threshold == pytest.approx(0.05 / 11)
    assert len(rep.passing) == 2  # 0.0004 and 0.001 survive; B is outside the perimeter
    rep_b = holm.cumulative_holm_from_csv(str(path), instruments=["B"])
    assert rep_b.n_total == 1 and len(rep_b.passing) == 1
    with pytest.raises(holm.HolmError):
        holm.cumulative_holm_from_csv(str(path), instruments=["ZZZ"])


def test_ties_inside_a_ledger(tmp_path):
    path = tmp_path / "l.csv"
    ledger.append_trials(path, [_row(i, "A", 0.02) for i in range(3)])
    rep = holm.cumulative_holm_from_csv(str(path))
    assert rep.table["p_holm"].tolist() == pytest.approx([0.06] * 3)


def test_rows_marked_outside_cumulative_n_are_excluded_and_reported(tmp_path):
    """A row leaves N only with an explicit written reason; a row without p and without the mark counts as p = 1."""
    path = tmp_path / "l.csv"
    rows = [_row(0, "A", 0.02), _row(1, "A", "", status="counted_not_executed"),
            {**_row(2, "A", "", status="counted_not_executed"),
             "outside_cumulative_n": "power computation, not a trial (plan sec. 4)"},
            {**_row(3, "A", 0.9), "outside_cumulative_n": "measurement of the spread, not a test"}]
    ledger.append_trials(path, rows)
    rep = holm.cumulative_holm_from_csv(str(path), instruments=["A"])
    assert rep.n_total == 2 and rep.n_ledger == 2 and rep.n_missing_p == 1 and rep.n_outside == 2
    assert rep.excluded["trial_id"].tolist() == ["t2", "t3"]
    assert rep.excluded["outside_cumulative_n"].str.len().min() >= 10
    assert set(rep.table["trial_id"]) == {"t0", "t1"}
    assert rep.rank1_threshold == pytest.approx(0.025)
    assert len(rep.passing) == 1  # 0.02 * 2 = 0.04 < 0.05


def test_perimeter_of_only_excluded_rows_is_an_error(tmp_path):
    path = tmp_path / "l.csv"
    ledger.append_trials(path, [{**_row(0, "A", ""  , status="counted_not_executed"),
                                 "outside_cumulative_n": "declared but taken out of the count by note 2"}])
    with pytest.raises(holm.HolmError, match="only rows marked outside"):
        holm.cumulative_holm_from_csv(str(path), instruments=["A"])
    rep = holm.cumulative_holm_from_csv(str(path), instruments=["A"], extra_p=[0.01])
    assert rep.n_total == 1 and rep.n_outside == 1


def test_ties_among_passing_rows_do_not_crash(tmp_path):
    """Regression mirrored from the private tool: equal corrected p among passing rows are listed, not compared."""
    path = tmp_path / "l.csv"
    ledger.append_trials(path, [_row(0, "A", 0.001), _row(1, "A", 0.001), _row(2, "A", 0.9)])
    rep = holm.cumulative_holm_from_csv(str(path))
    assert len(rep.passing) == 2
    assert rep.passing["p_holm"].tolist() == pytest.approx([0.003, 0.003])
