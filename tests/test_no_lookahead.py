"""Eligibility must not consult treatment. Randomization happens after screen."""

from trialops.eligibility import evaluate, treatment_keys_ignored
from trialops.randomize import StratifiedBlockRandomizer

from tests.helpers import eligible_subject


def test_arm_key_does_not_change_eligibility(protocol):
    base = eligible_subject()
    with_arm = dict(base, ARM="Experimental", ARMCD="EXP", TRT01P="Experimental")
    assert evaluate(base, protocol) == evaluate(with_arm, protocol)
    assert treatment_keys_ignored(with_arm, protocol)


def test_failed_subject_is_not_randomized(protocol):
    rnd = StratifiedBlockRandomizer(protocol, seed=1)
    fail = eligible_subject(usubjid="X-FAIL", age=12)
    from trialops.eligibility import evaluate as ev

    assert ev(fail, protocol).passed is False
    # Pipeline contract: caller must not assign. The randomizer itself has no
    # eligibility check; the integration test below enforces the pipeline.
    pass_s = eligible_subject(usubjid="X-PASS")
    rec = rnd.assign(pass_s["usubjid"], pass_s)
    assert rec.arm_id in {"EXP", "CTRL"}
    assert rnd.get("X-FAIL") is None


def test_pipeline_does_not_randomize_screen_fails(protocol, tmp_path):
    from trialops.simulate import run_pipeline
    from pathlib import Path

    proto = Path(__file__).resolve().parents[1] / "examples" / "oncology-phase2.yaml"
    result = run_pipeline(proto, n=40, seed=11, out_dir=tmp_path)
    import csv

    with (tmp_path / "subjects.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        if row["IEORRES"] != "PASS":
            assert row["RANDFL"] == "N"
            assert row["ARMCD"] == ""
            assert row["ARM"] == "Screen Failure"
        else:
            assert row["RANDFL"] == "Y"
            assert row["ARMCD"] in {"EXP", "CTRL"}
    assert result.n_randomized == sum(r["RANDFL"] == "Y" for r in rows)
