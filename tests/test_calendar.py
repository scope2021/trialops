from datetime import date

from trialops.calendar import planned_visits, study_day_to_date, visit_window


def test_study_day_convention():
    c1d1 = date(2026, 3, 1)
    assert study_day_to_date(c1d1, 1) == date(2026, 3, 1)
    assert study_day_to_date(c1d1, 15) == date(2026, 3, 15)
    assert study_day_to_date(c1d1, 22) == date(2026, 3, 22)
    assert study_day_to_date(c1d1, -1) == date(2026, 2, 28)
    assert study_day_to_date(c1d1, -14) == date(2026, 2, 15)


def test_c1d15_window_from_c1d1(protocol):
    c1d1 = date(2026, 3, 1)
    visit = next(v for v in protocol.visits if v.id == "C1D15")
    planned, start, end = visit_window(c1d1, visit)
    assert planned == date(2026, 3, 15)
    assert start == date(2026, 3, 13)  # ±2
    assert end == date(2026, 3, 17)


def test_screening_window_is_minus_28_to_minus_1(protocol):
    c1d1 = date(2026, 3, 1)
    visit = next(v for v in protocol.visits if v.id == "SCREEN")
    planned, start, end = visit_window(c1d1, visit)
    assert planned == date(2026, 2, 15)
    assert start == date(2026, 2, 1)   # C1D1 - 28
    assert end == date(2026, 2, 28)    # C1D1 - 1


def test_planned_visits_rows(protocol):
    rows = planned_visits("U-001", date(2026, 3, 1), protocol)
    ids = [r["VISITID"] for r in rows]
    assert ids == ["SCREEN", "C1D1", "C1D15", "C2D1", "EOT", "SFU"]
    c1 = next(r for r in rows if r["VISITID"] == "C1D1")
    assert c1["PLANDT"] == "2026-03-01"
    assert c1["WINSTART"] == "2026-03-01"
    assert c1["WINEND"] == "2026-03-01"
    eot = next(r for r in rows if r["VISITID"] == "EOT")
    assert eot["VISITDY"] == 85
    assert eot["PLANDT"] == "2026-05-24"  # 03-01 + 84 days
