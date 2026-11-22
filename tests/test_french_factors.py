"""Offline tests of the french_factors example: synthetic CSVs in the library layout are generated here; no real data."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from prereg_validation import costs, nulls, power, seal

EX = Path(__file__).resolve().parents[1] / "examples" / "french_factors"
sys.path.insert(0, str(EX))
import french_data as fd  # noqa: E402
import fund_fees as ff  # noqa: E402
import stage1 as s1  # noqa: E402
import synthetic_layout as sl  # noqa: E402

BOOK = EX / "costs_factor_etf.json"


def _gate(out: Path, data: Path, examinable=True, agree=True, tamper=False):
    out.mkdir(parents=True, exist_ok=True)
    gate = out / "power_gate.json"
    gate.write_text(json.dumps({"factors": {f: {"examinable": examinable} for f in fd.FACTORS}}))
    sha = fd.sha256_bytes(gate.read_bytes())
    (out / "manifest.json").write_text(json.dumps({"power_gate_sha256": "0" * 64 if tamper else sha}))
    if agree:
        (out / "validator_stage1_agreement.json").write_text("{}")


# ---------------------------------------------------------------- calendar and loader

def test_calendar_month_counts():
    fd.assert_calendar_counts()
    assert [fd.FACTORS[f]["n_cal"] for f in ("HML", "RMW", "UMD")] == [942, 498, 936]
    assert fd.months_between(fd.TEST_START, fd.TEST_END) == fd.N_TEST == 240


def test_c1_loader_poison_canary(tmp_path):
    res = sl.loader_poison_canary(tmp_path)
    assert res and all(res.values())


def test_calibration_never_converts_rows_from_200501_and_counts_match(tmp_path):
    sl.write_all(tmp_path / "data", last=202612, poison_from=200501)
    ld = fd.FrenchLoader(tmp_path / "data", tmp_path / "out")
    for f, spec in fd.FACTORS.items():
        s = ld.load(f, "calibration")
        assert len(s) == spec["n_cal"] and s.index[0] == spec["start"] and s.index[-1] == 200412
    assert ld.max_parsed() == 200412


def test_test_mode_returns_only_the_test_window_and_never_reads_holdout(tmp_path):
    sl.write_all(tmp_path / "data", last=202612, poison_from=202501)
    _gate(tmp_path / "out", tmp_path / "data")
    ld = fd.FrenchLoader(tmp_path / "data", tmp_path / "out")
    s = ld.load("HML", "test")
    assert len(s) == 240 and s.index[0] == 200501 and s.index[-1] == 202412
    assert ld.max_parsed() == 202412


@pytest.mark.parametrize("kw", [dict(examinable=False), dict(agree=False), dict(tamper=True)])
def test_test_mode_refuses_without_gate_conditions(tmp_path, kw):
    sl.write_all(tmp_path / "data", last=202412)
    _gate(tmp_path / "out", tmp_path / "data", **kw)
    with pytest.raises(fd.DataError):
        fd.FrenchLoader(tmp_path / "data", tmp_path / "out").load("HML", "test")


def test_test_mode_refuses_when_no_gate_file(tmp_path):
    sl.write_all(tmp_path / "data", last=202412)
    with pytest.raises(fd.DataError):
        fd.FrenchLoader(tmp_path / "data", tmp_path / "out").load("UMD", "test")


def test_gap_and_short_series_and_missing_codes_are_hard_errors(tmp_path):
    sl.write_fixture(tmp_path / "a", "HML", drop_month=199001)
    with pytest.raises(fd.DataError):
        fd.FrenchLoader(tmp_path / "a", tmp_path).load("HML", "calibration")
    sl.write_fixture(tmp_path / "b", "HML", last=200406)
    with pytest.raises(fd.DataError):
        fd.FrenchLoader(tmp_path / "b", tmp_path).load("HML", "calibration")
    import zipfile
    sl.write_fixture(tmp_path / "c", "UMD")
    p = tmp_path / "c" / fd.FACTORS["UMD"]["zip"]
    with zipfile.ZipFile(p) as zf:
        name = zf.namelist()[0]
        txt = zf.read(name).decode()
    lines = txt.split("\n")
    i = next(k for k, l in enumerate(lines) if l.startswith("192701"))
    lines[i] = "192701,  -99.99"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr(name, "\n".join(lines))
    with pytest.raises(fd.DataError):
        fd.FrenchLoader(tmp_path / "c", tmp_path).load("UMD", "calibration")


def test_verify_local_copy_detects_changed_file(tmp_path):
    sl.write_all(tmp_path)
    recs = [{"zip_file": s["zip"], "zip_sha256": fd.sha256_bytes((tmp_path / s["zip"]).read_bytes())}
            for s in fd.FACTORS.values()]
    fd.verify_local_copy(tmp_path, recs)
    sl.write_fixture(tmp_path, "HML", seed=99)
    with pytest.raises(fd.DataError):
        fd.verify_local_copy(tmp_path, recs)
    with pytest.raises(fd.DataError):
        fd.download_all(tmp_path)  # refuses: existing data means a re-download is a new vintage


# ---------------------------------------------------------------- fee book

def test_fee_book_real_file_is_valid_and_drag_is_the_difference():
    b = ff.FeeBook.load(BOOK)
    assert b.data["schema"] == "fund_fee_book_v1"
    assert all(abs(b.monthly_drag_pct(f) - (0.15 - 0.03) / 12) < 1e-12 for f in ff.FACTOR_NAMES)
    assert costs.scan_repository(EX, cost_book=BOOK) == []


def _book(tmp_path, mutate):
    d = json.loads(BOOK.read_text())
    mutate(d)
    p = tmp_path / "b.json"
    p.write_text(json.dumps(d))
    return p


@pytest.mark.parametrize("mutate", [
    lambda d: d.update(schema="cost_book_v1"),
    lambda d: d["funds"]["VLUE"].update(annual_fee_pct=-0.1),
    lambda d: d["funds"]["VLUE"].update(annual_fee_pct=3),
    lambda d: d["funds"]["VLUE"].update(annual_fee_pct="0.15"),
    lambda d: d["funds"]["QUAL"]["source"].update(url="http://x"),
    lambda d: d["funds"]["QUAL"]["source"].update(consulted="22/11/2026"),
    lambda d: d["pairs"].pop("RMW"),
    lambda d: d["pairs"]["UMD"].update(broad_fund="NOPE"),
    lambda d: d.pop("funds"),
])
def test_fee_book_fails_closed(tmp_path, mutate):
    with pytest.raises(ff.FeeBookError):
        ff.FeeBook.load(_book(tmp_path, mutate))


def test_fee_book_missing_file_fails_closed(tmp_path):
    with pytest.raises(ff.FeeBookError):
        ff.FeeBook.load(tmp_path / "absent.json")


# ---------------------------------------------------------------- p-value and power machinery

@pytest.mark.parametrize("i", range(5))
def test_vectorised_p_equals_reselection_null(i):
    rng = np.random.default_rng(100 + i)
    x = rng.standard_t(4, size=240) * 3 + 0.1 * i
    seed = 1000 + 17 * i
    p = s1.reference_p(x, seed)
    assert s1.bootstrap_t_p(x, seed) == p
    stopped = s1.bootstrap_t_p(x, seed, stop_above=s1.ALPHA1)
    assert (stopped <= s1.ALPHA1) == (p <= s1.ALPHA1)
    if p <= s1.ALPHA1:
        assert stopped == p


def test_early_stop_decision_on_a_clear_effect_and_a_null():
    rng = np.random.default_rng(5)
    big = rng.normal(2.0, 3.0, 240)
    assert s1.bootstrap_t_p(big, 3, stop_above=s1.ALPHA1) == s1.reference_p(big, 3) <= s1.ALPHA1
    zero = rng.normal(0, 3.0, 240)
    assert s1.bootstrap_t_p(zero, 3, stop_above=s1.ALPHA1) > s1.ALPHA1


def test_statistic_is_the_studentised_mean_of_yearly_blocks():
    x = np.random.default_rng(2).normal(0.3, 3, 240)
    b = s1.block_means(x)
    assert b.shape == (20,) and abs(b.mean() - x.mean()) < 1e-12
    assert abs(float(s1.studentised(b)) - b.mean() / (b.std(ddof=1) / np.sqrt(20))) < 1e-12


def test_zero_sd_replica_is_a_hard_error():
    with pytest.raises(nulls.NullError):
        nulls.reselection_null(np.ones(20), lambda d: float(s1.studentised(d)), s1.recentred_block_resample,
                               n_draws=99, seed=1)


def test_parallel_power_equals_toolkit_simulated_power():
    rng = np.random.default_rng(8)
    base = rng.normal(0, 3, 400)
    base -= base.mean()
    kw = dict(effect=0.8, n=240, alpha=s1.ALPHA1, n_sims=28, seed=7)
    sim = s1.make_simulator(base)
    p_ref = power.simulated_power(sim, s1.make_test(s1.ALPHA1, n_draws=1999), **kw)
    hits, p = s1.power_of(base, 0.8, seed=7, ex=None, n_sims=28, n_parts=4)
    assert p == p_ref and hits == round(p_ref * 28)


def test_grid_wilson_and_acf():
    assert s1.N_UNITS == 20 and len(s1.MDE_GRID) == 16 and s1.N_DRAWS == 1999
    lo, hi = s1.wilson(60, 100)
    assert lo < 0.6 < hi
    r = np.random.default_rng(1).normal(size=5000)
    assert max(abs(v) for v in s1.acf(r)) < 0.06


def test_planted_effect_is_found_and_noise_is_not():
    rng = np.random.default_rng(11)
    base = rng.normal(0, 3, 600)
    base -= base.mean()
    _, pw0 = s1.power_of(base, 0.0, seed=21, ex=None, n_sims=60, n_draws=499)
    _, pw1 = s1.power_of(base, 1.5, seed=31, ex=None, n_sims=60, n_draws=499)
    assert pw0 <= 0.1 and pw1 >= 0.9


def test_plan_and_note_seals_are_intact():
    seal.verify_seal(EX / "plan.md")
    seal.verify_seal(EX / "note_1.md")


def test_erratum_is_byte_identical_to_the_recorded_hash():
    h = "66cd0cdbb08b349926722de3f65f7d2b66f3219672fce09960888824b620dd96"
    assert fd.sha256_bytes((EX / "ERRATUM_2026-11-22_C2_UMD.md").read_bytes()) == h


def _runner():
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_example_mod", EX / "run_example.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _synthetic_run_setup(rn, tmp_path, monkeypatch):
    sl.write_all(tmp_path / "data", last=202612)
    out = tmp_path / "out"
    out.mkdir()
    recs = [{"factor": f, "zip_file": s["zip"], "members": [], "downloaded_utc": "x", "http_status": 200,
             "zip_sha256": fd.sha256_bytes((tmp_path / "data" / s["zip"]).read_bytes())} for f, s in fd.FACTORS.items()]
    (out / "manifest.json").write_text(json.dumps({"downloads": recs}))
    rep = tmp_path / "reports"                       # reports must not touch the repository copy
    rep.mkdir()
    monkeypatch.setattr(rn, "HERE", rep)
    (rep / rn.ERRATUM).write_text("x")
    return out


def test_all_canaries_run_before_any_power_figure(tmp_path, monkeypatch):
    """Canary order (note 1 Sec. 4 row 8): a failed canary of any factor leaves no power figure; example INVALID."""
    rn = _runner()
    calls = []
    fail = {"c2_size_reject_rate": 0.9, "c2_limit": 0.02, "c2_pass": False,
            "c3_planted_power": 1.0, "c3_limit": 0.99, "c3_pass": True}
    monkeypatch.setattr(rn.s1, "factor_canaries", lambda f, *a, **k: calls.append(("canary", f)) or fail)
    monkeypatch.setattr(rn.s1, "factor_power", lambda f, *a, **k: calls.append(("power", f)) or {})
    out = _synthetic_run_setup(rn, tmp_path, monkeypatch)
    res = rn.main(["--out", str(out), "--data", str(tmp_path / "data"), "--workers", "1"])
    assert calls == [("canary", f) for f in ("HML", "RMW", "UMD")]
    assert res["outcome"].startswith("INVALID") and res["max_yyyymm_parsed"] == 200412
    assert "INVALID" in (out / rn.RUN_NAME / "OUTCOME.md").read_text()
    assert not (out / rn.RUN_NAME / "power_gate.json").exists()


def test_access_log_is_written_even_when_the_run_raises(tmp_path, monkeypatch):
    """Note 1 Sec. 4 row 11: the loader's access log lives in a finally block."""
    rn = _runner()
    def boom(*a, **k):
        raise RuntimeError("stop")
    monkeypatch.setattr(rn.s1, "factor_canaries", boom)
    out = _synthetic_run_setup(rn, tmp_path, monkeypatch)
    with pytest.raises(RuntimeError):
        rn.main(["--out", str(out), "--data", str(tmp_path / "data"), "--workers", "1"])
    log = json.loads((out / rn.RUN_NAME / "access_log.json").read_text())
    assert max(r["max_yyyymm_parsed"] for r in log) == 200412
