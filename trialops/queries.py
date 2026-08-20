"""Data-management query generation from subjects + visits.

Query types
-----------
missing_visit              required visit with no actual date
out_of_window              actual date outside [WINSTART, WINEND]
ineligible_but_randomized  RANDFL=Y but eligibility failed (should be 0)
duplicate_subject_id       the same USUBJID appears more than once
"""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable


def generate_queries(
    subjects: Iterable[dict[str, Any]],
    visits: Iterable[dict[str, Any]],
) -> list[dict[str, Any]]:
    subjects = list(subjects)
    visits = list(visits)
    rows: list[dict[str, Any]] = []

    counts = Counter(s["USUBJID"] for s in subjects)
    for uid, n in sorted(counts.items()):
        if n > 1:
            rows.append(
                _query(
                    uid,
                    "duplicate_subject_id",
                    "",
                    f"USUBJID {uid} occurs {n} times in the subject listing",
                )
            )

    for subj in subjects:
        if subj.get("RANDFL") == "Y" and subj.get("IEORRES") != "PASS":
            rows.append(
                _query(
                    subj["USUBJID"],
                    "ineligible_but_randomized",
                    "",
                    "Subject was randomized after a screen failure; "
                    "this is a kernel invariant violation",
                )
            )

    for vis in visits:
        if vis.get("REQUIRED") == "N":
            continue
        status = vis.get("STATUS", "")
        uid = vis["USUBJID"]
        visit = vis.get("VISITID") or vis.get("VISIT")
        if status == "MISSING" or (not vis.get("ADT") and status != "COMPLETED"):
            if status == "MISSING" or not vis.get("ADT"):
                rows.append(
                    _query(
                        uid,
                        "missing_visit",
                        visit,
                        f"Required visit {visit} has no actual date",
                    )
                )
        if vis.get("ADT") and status == "OUT_OF_WINDOW":
            rows.append(
                _query(
                    uid,
                    "out_of_window",
                    visit,
                    f"Visit {visit} actual {vis['ADT']} is outside "
                    f"[{vis['WINSTART']}, {vis['WINEND']}]",
                )
            )

    for i, row in enumerate(rows, start=1):
        row["QID"] = f"Q-{i:04d}"
    return rows


def _query(usubjid: str, qtype: str, visit: str, message: str) -> dict[str, Any]:
    return {
        "QID": "",
        "USUBJID": usubjid,
        "QTYPE": qtype,
        "VISIT": visit,
        "MESSAGE": message,
        "STATUS": "OPEN",
    }
