import json
import shutil
from pathlib import Path

import pytest

from prereg_validation import costs
from prereg_validation.cli import main

BOOK = Path(__file__).resolve().parents[1] / "examples" / "synthetic_momentum" / "costs_example.json"


def test_book_loads_and_checks():
    b = costs.CostBook.load(BOOK)
    b.check()
    assert len(b.sha256) == 64
    fee_bps = b.fee_bps_per_side("EXAMPLE", 4000.0)
    assert fee_bps == pytest.approx((0.85 + 0.60) / (4000 * 10) * 1e4)
    assert 0.2 <= fee_bps <= 0.8
    # spread floor: a measured half tick is raised to one tick
    assert b.half_spread_usd("EXAMPLE", 0.5) == b.half_spread_usd("EXAMPLE", 1.0) == pytest.approx(1.25)
    assert b.half_spread_usd("EXAMPLE", 3.0) == pytest.approx(3.75)
    assert b.round_trip_bps("EXAMPLE", 4000.0) == pytest.approx(2 * b.cost_bps_per_side("EXAMPLE", 4000.0))


def test_out_of_band_price_and_unknown_instrument_refused():
    b = costs.CostBook.load(BOOK)
    with pytest.raises(costs.CostError):
        b.fee_bps_per_side("EXAMPLE", 346.75)  # e.g. the price of a different instrument
    with pytest.raises(costs.CostError):
        b.fee_bps_per_side("NOPE", 4000.0)


def _book(tmp_path, mutate):
    d = json.loads(BOOK.read_text())
    mutate(d["instruments"]["EXAMPLE"])
    p = tmp_path / "b.json"
    p.write_text(json.dumps(d))
    return costs.CostBook.load(p)


def test_invalid_books_fail(tmp_path):
    with pytest.raises(costs.CostError):
        _book(tmp_path, lambda i: i["sources"].pop("commission")).check()
    with pytest.raises(costs.CostError):
        _book(tmp_path, lambda i: i["sources"]["commission"].update(consulted="yesterday")).check()
    with pytest.raises(costs.CostError):
        _book(tmp_path, lambda i: i.update(commission_per_side=50.0)).check()  # bps outside expected range
    with pytest.raises(costs.CostError):
        _book(tmp_path, lambda i: i.update(commission_per_side=None)).check()
    unusable = _book(tmp_path, lambda i: i.update(commission_per_side=None, unusable=True))
    unusable.check()
    with pytest.raises(costs.CostError):
        unusable.fee_bps_per_side("EXAMPLE", 4000.0)
    with pytest.raises(costs.CostError):
        costs.CostBook.load(tmp_path / "missing.json")


def test_scanner_fails_on_planted_literals_and_respects_allowlist(tmp_path):
    shutil.copy(BOOK, tmp_path / "costs.json")
    (tmp_path / "ok.py").write_text("x = 1\nbook_path = 'costs.json'\n")
    assert costs.scan_repository(tmp_path, cost_book=tmp_path / "costs.json") == []
    (tmp_path / "bad.py").write_text("import os\ncommission_per_side = 2.5\nRATES = {'fee': 3}\nslippage_bps: float = 1\n")
    (tmp_path / "bad.json").write_text(json.dumps({"fees": {"commission": 1.2}}))
    v = costs.scan_repository(tmp_path, cost_book=tmp_path / "costs.json")
    assert {(x.file, x.line) for x in v} >= {("bad.py", 2), ("bad.py", 3), ("bad.py", 4), ("bad.json", 1)}
    rc = main(["cost-check", "--book", str(tmp_path / "costs.json"), "--repo", str(tmp_path)])
    assert rc == 1
    al = tmp_path / "allow.json"
    costs.write_allowlist(v, al)
    assert costs.scan_repository(tmp_path, cost_book=tmp_path / "costs.json", allowlist=al) == []
    assert main(["cost-check", "--book", str(tmp_path / "costs.json"), "--repo", str(tmp_path), "--allowlist", str(al)]) == 0
    # a NEW literal after the allow-list is written still fails
    (tmp_path / "new.py").write_text("exchange_fee = 0.4\n")
    assert [x.file for x in costs.scan_repository(tmp_path, cost_book=tmp_path / "costs.json", allowlist=al)] == ["new.py"]
    # a changed line no longer matches its hash
    (tmp_path / "bad.py").write_text("import os\ncommission_per_side = 2.6\n")
    assert any(x.file == "bad.py" for x in costs.scan_repository(tmp_path, cost_book=tmp_path / "costs.json", allowlist=al))


def test_derived_marker_only_counts_in_files_importing_the_module(tmp_path):
    (tmp_path / "a.py").write_text("from prereg_validation import costs\nfee_total = 2 * 3  # cost-derived\n")
    (tmp_path / "b.py").write_text("fee_total = 2 * 3  # cost-derived\n")
    v = costs.scan_repository(tmp_path)
    assert [x.file for x in v] == ["b.py"]


def test_this_repository_is_clean():
    root = Path(__file__).resolve().parents[1]
    assert costs.scan_repository(root, cost_book=BOOK, exclude=("tests/", "examples/french_factors/costs_factor_etf.json")) == []
