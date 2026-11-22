import json

import pytest

from prereg_validation import ledger
from prereg_validation.ledger import LedgerError


def _row(i="t1", p="0.5", status="executed"):
    return {"trial_id": i, "date": "2026-01-01", "campaign": "c", "instrument": "X", "variant": "v", "params": "{}",
            "seed": "1", "data_hash": "", "metric": "", "p_value": p, "status": status, "source": ""}


def test_append_only_and_duplicates(tmp_path):
    p = tmp_path / "l.csv"
    ledger.append_trials(p, [_row("a"), _row("b")])
    before = p.read_text()
    ledger.append_trials(p, [_row("c")])
    assert p.read_text().startswith(before)  # history untouched
    with pytest.raises(LedgerError):
        ledger.append_trials(p, [_row("a")])
    with pytest.raises(LedgerError):
        ledger.append_trials(p, [_row("d"), _row("d")])
    assert len(ledger.read_ledger(p)) == 3  # failed batches wrote nothing


@pytest.mark.parametrize("patch", [{"p_value": "1.5"}, {"p_value": "abc"}, {"p_value": ""}, {"date": "01/02/2026"},
                                   {"status": "maybe"}, {"params": "[1]"}, {"campaign": ""}])
def test_schema_validation(patch):
    with pytest.raises(LedgerError):
        ledger.validate_row({**_row(), **patch})


def test_unexecuted_trial_may_lack_p_and_unknown_columns_fail():
    ledger.validate_row(_row(p="", status="counted_not_executed"))
    with pytest.raises(LedgerError):
        ledger.validate_row({**_row(), "extra": 1})


def test_header_mismatch_is_a_hard_error(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("a,b\n1,2\n")
    with pytest.raises(LedgerError):
        ledger.read_ledger(p)
    with pytest.raises(LedgerError):
        ledger.read_ledger(tmp_path / "missing.csv")


def test_builder_from_results(tmp_path):
    r = tmp_path / "results.json"
    r.write_text(json.dumps({"pvalues": [{"name": "P1", "p": 0.01, "stat": 1.5}, {"name": "P2", "p": None}]}))
    rows = ledger.trials_from_results(r, campaign="camp", instrument="X", date="2026-02-02", seed="7")
    assert [x["status"] for x in rows] == ["executed", "counted_not_executed"]
    p = tmp_path / "l.csv"
    ledger.append_trials(p, rows)
    assert len(ledger.read_ledger(p)) == 2
    r.write_text("{}")
    with pytest.raises(LedgerError):
        ledger.trials_from_results(r, campaign="c", instrument="X", date="2026-02-02")


@pytest.mark.parametrize("flag", ["yes", "1", "TRUE", "x", "short"])
def test_outside_cumulative_n_needs_a_written_reason(flag):
    with pytest.raises(LedgerError, match="outside_cumulative_n"):
        ledger.validate_row({**_row(), "outside_cumulative_n": flag})
    ok = ledger.validate_row({**_row(), "outside_cumulative_n": "power computation, not a trial"})
    assert ok["outside_cumulative_n"] == "power computation, not a trial"
    assert ledger.validate_row(_row())["outside_cumulative_n"] == ""  # omitted on input = counts in N


def test_legacy_header_without_outside_column_is_a_hard_error_with_hint(tmp_path):
    p = tmp_path / "old.csv"
    legacy = [c for c in ledger.COLUMNS if c != "outside_cumulative_n"]
    p.write_text(",".join(legacy) + "\n" + "t,2026-01-01,c,X,v,{},1,,,0.5,executed,\n")
    with pytest.raises(LedgerError, match="before version 1.0"):
        ledger.read_ledger(p)
