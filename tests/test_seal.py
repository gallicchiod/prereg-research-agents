import json

import pytest

from prereg_validation import seal


def test_seal_verify_and_tamper(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text("hypothesis\n")
    s = seal.seal_file(plan)
    assert s.sealed_utc.endswith("Z") and len(s.sha256) == 64
    assert seal.verify_seal(plan).sha256 == s.sha256
    with pytest.raises(seal.SealError):
        seal.seal_file(plan)  # never re-sealed
    plan.write_text("hypothesis, edited\n")
    with pytest.raises(seal.SealError):
        seal.verify_seal(plan)


def test_run_lifecycle_detects_edit_before_finish(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text("p\n")
    seal.seal_file(plan)
    run = tmp_path / "run"
    man = seal.begin_run(plan, run, seed=3)
    assert man["seed"] == 3 and man["versions"]["numpy"]
    data = tmp_path / "d.csv"
    data.write_text("ts,x\n2026-01-01,1\n2026-01-02,2\n")
    rec = seal.add_data(run, data, "ts")
    assert rec["rows"] == 2 and rec["ts_max"] == "2026-01-02"
    (run / "results.json").write_text("{}")
    done = seal.finish_run(plan, run)
    assert "results.json" in done["outputs"] and done["finished_utc"]
    plan.write_text("changed\n")
    with pytest.raises(seal.SealError):
        seal.finish_run(plan, run)
    assert json.loads((run / "manifest.json").read_text())["data"][0]["rows"] == 2


def test_missing_seal_is_error(tmp_path):
    plan = tmp_path / "plan.md"
    plan.write_text("x")
    with pytest.raises(seal.SealError):
        seal.verify_seal(plan)
