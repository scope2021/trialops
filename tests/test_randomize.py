from trialops.eligibility import evaluate
from trialops.randomize import StratifiedBlockRandomizer, stratum_key

from tests.helpers import eligible_subject


def _cohort(n, protocol, seed=0):
    """n eligible subjects, mixed ECOG 0 / 1, deterministic ids."""
    subjects = []
    for i in range(n):
        subj = eligible_subject(
            usubjid=f"S-{i:03d}",
            ecog=0 if i % 2 == 0 else 1,
            age=40 + (i % 30),
        )
        assert evaluate(subj, protocol).passed
        subjects.append(subj)
    return subjects


def _assign_all(subjects, protocol, seed):
    rnd = StratifiedBlockRandomizer(protocol, seed)
    return [rnd.assign(s["usubjid"], s) for s in subjects]


def test_same_seed_same_arms(protocol):
    cohort = _cohort(30, protocol)
    a = _assign_all(cohort, protocol, seed=7)
    b = _assign_all(cohort, protocol, seed=7)
    assert [x.arm_id for x in a] == [x.arm_id for x in b]
    c = _assign_all(cohort, protocol, seed=8)
    assert [x.arm_id for x in a] != [x.arm_id for x in c]


def test_ratio_approximately_two_to_one(protocol):
    cohort = _cohort(90, protocol)
    recs = _assign_all(cohort, protocol, seed=7)
    n_exp = sum(r.arm_id == "EXP" for r in recs)
    n_ctrl = sum(r.arm_id == "CTRL" for r in recs)
    assert n_exp + n_ctrl == 90
    # 2:1 with block size 6 is exact inside complete blocks.
    assert abs(n_exp / 90 - 2 / 3) < 0.08
    assert abs((n_exp / n_ctrl) - 2.0) < 0.35


def test_screen_fails_not_randomized(protocol):
    rnd = StratifiedBlockRandomizer(protocol, seed=3)
    fails = [
        eligible_subject(usubjid="F1", age=16),
        eligible_subject(usubjid="F2", ecog=2),
    ]
    for f in fails:
        assert evaluate(f, protocol).passed is False
    ok = eligible_subject(usubjid="P1")
    rnd.assign(ok["usubjid"], ok)
    assert rnd.get("F1") is None
    assert rnd.get("F2") is None
    assert rnd.get("P1") is not None


def test_stratum_zero_vs_rest(protocol):
    s0 = eligible_subject(ecog=0)
    s1 = eligible_subject(ecog=1)
    s2 = eligible_subject(ecog=2)
    assert stratum_key(s0, protocol) == "ecog=0"
    assert stratum_key(s1, protocol) == "ecog=1+"
    assert stratum_key(s2, protocol) == "ecog=1+"


def test_cannot_rerandomize(protocol):
    rnd = StratifiedBlockRandomizer(protocol, seed=1)
    s = eligible_subject()
    rnd.assign(s["usubjid"], s)
    try:
        rnd.assign(s["usubjid"], s)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
