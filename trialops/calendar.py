"""Visit windows relative to C1D1.

Study day 1 is C1D1. Positive days use date = C1D1 + (day - 1).
Negative days (pre-C1D1) use date = C1D1 + day. There is no day 0.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from trialops.protocol import Protocol, Visit


def study_day_to_date(c1d1: date, day: int) -> date:
    if day == 0:
        raise ValueError("study day 0 is undefined")
    if day >= 1:
        return c1d1 + timedelta(days=day - 1)
    return c1d1 + timedelta(days=day)


def visit_window(c1d1: date, visit: Visit) -> tuple[date, date, date]:
    """Return (planned_date, window_start, window_end)."""
    planned = study_day_to_date(c1d1, visit.day)
    start = planned - timedelta(days=visit.window_minus)
    end = planned + timedelta(days=visit.window_plus)
    return planned, start, end


def planned_visits(
    usubjid: str,
    c1d1: date,
    protocol: Protocol,
    actuals: Optional[dict[str, Optional[date]]] = None,
) -> list[dict[str, Any]]:
    """Emit one row per protocol visit for a randomized subject."""
    rows: list[dict[str, Any]] = []
    actuals = actuals or {}
    for seq, visit in enumerate(protocol.visits, start=1):
        planned, start, end = visit_window(c1d1, visit)
        actual = actuals.get(visit.id, None)
        status = _status(actual, start, end, visit.required)
        rows.append(
            {
                "USUBJID": usubjid,
                "VISITID": visit.id,
                "VISIT": visit.name,
                "VISITN": seq,
                "VISITDY": visit.day,
                "C1D1": c1d1.isoformat(),
                "PLANDT": planned.isoformat(),
                "WINSTART": start.isoformat(),
                "WINEND": end.isoformat(),
                "ADT": actual.isoformat() if actual else "",
                "STATUS": status,
                "REQUIRED": "Y" if visit.required else "N",
            }
        )
    return rows


def _status(
    actual: Optional[date], start: date, end: date, required: bool
) -> str:
    if actual is None:
        return "MISSING" if required else "NOT_DONE"
    if start <= actual <= end:
        return "COMPLETED"
    return "OUT_OF_WINDOW"
