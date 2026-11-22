from prereg_validation.verdict import Verdict, VerdictInputs, decide, write_verdict


def _x(**kw):
    base = dict(seal_ok=True, holdout_untouched=True, canary_passed=True, costs_present=True, prices_causal=True,
                recompute_matches=True, power_pct=90.0, primary_p=0.0005, gate_p_threshold=0.025,
                cumulative_pass=True, net_effect_positive=True, exposure_share_pct=5.0)
    base.update(kw)
    return VerdictInputs(**base)


def test_vocabulary_and_table(tmp_path):
    assert decide(_x()).verdict is Verdict.CONFIRMED
    assert decide(_x(canary_passed=False)).verdict is Verdict.INVALID
    assert decide(_x(power_pct=40.0)).verdict is Verdict.INVALID
    assert decide(_x(primary_p=0.4)).verdict is Verdict.FALSIFIED
    d = decide(_x(primary_p=0.01, cumulative_pass=False))
    assert d.verdict is Verdict.INCONCLUSIVE and d.missing_for_confirmed
    assert decide(_x(exposure_share_pct=80.0)).verdict is Verdict.INCONCLUSIVE
    write_verdict(tmp_path / "VERDICT.md", d, _x(primary_p=0.01, cumulative_pass=False))
    assert "INCONCLUSIVE" in (tmp_path / "VERDICT.md").read_text()
    assert (tmp_path / "VERDICT.json").exists()
