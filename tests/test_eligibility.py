from trialops.eligibility import evaluate, treatment_keys_ignored

from tests.helpers import eligible_subject


def test_known_pass(protocol):
    result = evaluate(eligible_subject(), protocol)
    assert result.passed is True
    assert result.failed_rules == []
    assert result.ieorres == "PASS"


def test_age_fail(protocol):
    result = evaluate(eligible_subject(age=16), protocol)
    assert result.passed is False
    assert "I01" in result.failed_rules


def test_ecog_fail(protocol):
    result = evaluate(eligible_subject(ecog=2), protocol)
    assert result.passed is False
    assert "I02" in result.failed_rules


def test_anc_fail(protocol):
    result = evaluate(eligible_subject(anc=1.2), protocol)
    assert result.passed is False
    assert "I03" in result.failed_rules


def test_platelets_fail(protocol):
    result = evaluate(eligible_subject(platelets=90), protocol)
    assert result.passed is False
    assert "I04" in result.failed_rules


def test_crcl_fail(protocol):
    result = evaluate(eligible_subject(crcl=40), protocol)
    assert result.passed is False
    assert "I05" in result.failed_rules


def test_cpi_washout_fail(protocol):
    result = evaluate(
        eligible_subject(prior_cpi=True, cpi_washout_days=14), protocol
    )
    assert result.passed is False
    assert "E01" in result.failed_rules


def test_cpi_washout_not_applied_without_prior(protocol):
    result = evaluate(
        eligible_subject(prior_cpi=False, cpi_washout_days=0), protocol
    )
    assert result.passed is True
    assert "E01" not in result.failed_rules


def test_adequate_cpi_washout_passes(protocol):
    result = evaluate(
        eligible_subject(prior_cpi=True, cpi_washout_days=42), protocol
    )
    assert result.passed is True


def test_multiple_failures_collect_ids(protocol):
    result = evaluate(eligible_subject(age=15, ecog=3, anc=0.8), protocol)
    assert set(result.failed_rules) >= {"I01", "I02", "I03"}
