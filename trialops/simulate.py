"""Synthetic screened population and end-to-end ops pipeline.

All subjects are invented. No PHI, no real sites, no real investigators.
"""

from __future__ import annotations

import csv
import random
import shutil
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from trialops.audit import AuditLog
from trialops.calendar import planned_visits, visit_window
from trialops.eligibility import evaluate
from trialops.protocol import Protocol, load_protocol
from trialops.queries import generate_queries
from trialops.randomize import StratifiedBlockRandomizer, stratum_key

STUDY_ORIGIN = date(2026, 1, 6)


@dataclass
class RunResult:
    n_screened: int
    n_randomized: int
    n_screen_fail: int
    n_queries: int
    arm_counts: dict[str, int]
    stratum_counts: dict[str, int]
    query_counts: dict[str, int]
    r_status: str
    out_dir: Path
    protocol_id: str
    seed: int
    audit_events: int = 0
    notes: list[str] = field(default_factory=list)


def generate_screened(n: int, seed: int, protocol: Protocol) -> list[dict[str, Any]]:
    """Draw a screened population with plausible labs and a minority of screen fails."""
    rng = random.Random(seed)
    trial_id = protocol.trial.id
    subjects: list[dict[str, Any]] = []
    for i in range(1, n + 1):
        if rng.random() < 0.03:
            age = rng.randint(12, 17)
        else:
            age = int(round(rng.gauss(63.0, 10.5)))
            age = min(85, max(18, age))

        sex = "F" if rng.random() < 0.47 else "M"

        u = rng.random()
        if u < 0.48:
            ecog = 0
        elif u < 0.90:
            ecog = 1
        else:
            ecog = 2

        if rng.random() < 0.08:
            anc = round(rng.uniform(0.4, 1.49), 2)
        else:
            anc = round(max(0.2, rng.gauss(3.4, 1.05)), 2)

        if rng.random() < 0.06:
            platelets = int(rng.uniform(40, 99))
        else:
            platelets = int(max(20, rng.gauss(230, 65)))

        if rng.random() < 0.07:
            crcl = round(rng.uniform(22.0, 49.5), 1)
        else:
            crcl = round(max(15.0, rng.gauss(88.0, 22.0)), 1)

        prior_cpi = rng.random() < 0.42
        if prior_cpi:
            if rng.random() < 0.18:
                washout = rng.randint(7, 27)
            else:
                washout = rng.randint(28, 180)
        else:
            washout = 0

        scr_offset = int((i - 1) * 1.15) + rng.randint(0, 2)
        rfict = STUDY_ORIGIN + timedelta(days=scr_offset)

        subjects.append(
            {
                "usubjid": f"{trial_id}-{i:03d}",
                "age": age,
                "sex": sex,
                "ecog": ecog,
                "anc": anc,
                "platelets": platelets,
                "crcl": crcl,
                "prior_cpi": prior_cpi,
                "cpi_washout_days": washout,
                "rfict": rfict,
            }
        )
    return subjects


def _simulate_actual(
    rng: random.Random,
    visit_id: str,
    planned,
    win_start,
    win_end,
    rfict: date,
    c1d1: date,
):
    """Return (actual_date | None). SCREEN and C1D1 always complete in-window."""
    if visit_id == "C1D1":
        return c1d1
    if visit_id == "SCREEN":
        # Keep screening on or after RFIC and inside the window when possible.
        latest = min(win_end, c1d1 - timedelta(days=1))
        earliest = max(win_start, rfict)
        if earliest > latest:
            return latest
        span = (latest - earliest).days
        return earliest + timedelta(days=rng.randint(0, max(0, span)))
    if rng.random() < 0.06:
        return None
    if rng.random() < 0.10:
        if rng.random() < 0.5:
            return win_start - timedelta(days=rng.randint(1, 4))
        return win_end + timedelta(days=rng.randint(1, 5))
    span = (win_end - win_start).days
    return win_start + timedelta(days=rng.randint(0, max(0, span)))


def run_pipeline(
    protocol_path: Path,
    n: int,
    seed: int,
    out_dir: Path,
) -> RunResult:
    protocol = load_protocol(protocol_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    audit = AuditLog(out_dir / "audit.jsonl", reset=True)
    audit.append(
        "protocol.loaded",
        {
            "path": str(protocol_path),
            "trial_id": protocol.trial.id,
            "n_arms": len(protocol.arms),
            "block_size": protocol.randomization.block_size,
        },
    )
    audit.append("run.start", {"n": n, "seed": seed, "out": str(out_dir)})

    raw = generate_screened(n, seed, protocol)
    audit.append("population.simulated", {"n": len(raw)})

    rng = random.Random(seed ^ 0xA5A5)
    randomizer = StratifiedBlockRandomizer(protocol, seed)
    subjects_out: list[dict[str, Any]] = []
    visits_out: list[dict[str, Any]] = []
    adsl: list[dict[str, Any]] = []

    n_pass = 0
    for raw_s in raw:
        ie = evaluate(raw_s, protocol)
        uid = raw_s["usubjid"]
        audit.append(
            "eligibility.evaluated",
            {"USUBJID": uid, "passed": ie.passed, "failed_rules": ie.failed_rules},
            actor="trialops.eligibility",
        )

        arm_id = ""
        arm_name = "Screen Failure"
        stratum = ""
        c1d1: Optional[date] = None
        randfl = "N"

        if ie.passed:
            n_pass += 1
            rec = randomizer.assign(uid, raw_s)
            arm_id = rec.arm_id
            arm_name = rec.arm_name
            stratum = rec.stratum
            randfl = "Y"
            gap = rng.randint(5, 21)
            c1d1 = raw_s["rfict"] + timedelta(days=gap)
            audit.append(
                "randomization.assigned",
                {"USUBJID": uid, "ARMCD": arm_id, "STRATUM": stratum},
                actor="trialops.randomize",
            )
            actuals = {}
            for visit in protocol.visits:
                planned, start, end = visit_window(c1d1, visit)
                actuals[visit.id] = _simulate_actual(
                    rng, visit.id, planned, start, end, raw_s["rfict"], c1d1
                )
            visits_out.extend(planned_visits(uid, c1d1, protocol, actuals=actuals))
        else:
            stratum = stratum_key(raw_s, protocol)

        failed = ";".join(ie.failed_rules)
        subjects_out.append(
            {
                "USUBJID": uid,
                "AGE": raw_s["age"],
                "SEX": raw_s["sex"],
                "ECOG": raw_s["ecog"],
                "ANC": raw_s["anc"],
                "PLAT": raw_s["platelets"],
                "CRCL": raw_s["crcl"],
                "PRIORCPI": "Y" if raw_s["prior_cpi"] else "N",
                "CPIWASH": raw_s["cpi_washout_days"],
                "RFICDT": raw_s["rfict"].isoformat(),
                "IEORRES": ie.ieorres,
                "IESTRESC": failed,
                "RANDFL": randfl,
                "SAFFL": "Y" if randfl == "Y" else "N",
                "ARMCD": arm_id,
                "ARM": arm_name,
                "STRATUM": stratum,
                "C1D1DT": c1d1.isoformat() if c1d1 else "",
            }
        )
        adsl.append(
            {
                "USUBJID": uid,
                "ARM": arm_name,
                "TRT01P": arm_name if randfl == "Y" else "",
                "ECOG": raw_s["ecog"],
                "AGE": raw_s["age"],
                "SEX": raw_s["sex"],
                "SAFFL": "Y" if randfl == "Y" else "N",
                "RANDFL": randfl,
                "ARMCD": arm_id,
                "STRATUM": stratum,
                "DCSREAS": "" if ie.passed else failed,
            }
        )

    audit.append(
        "eligibility.summary",
        {"n_pass": n_pass, "n_fail": n - n_pass},
    )
    audit.append("calendar.built", {"n_visits": len(visits_out)})

    queries = generate_queries(subjects_out, visits_out)
    qcounts = Counter(q["QTYPE"] for q in queries)
    audit.append(
        "queries.generated",
        {"n": len(queries), "by_type": dict(qcounts)},
    )

    _write_csv(out_dir / "subjects.csv", subjects_out)
    _write_csv(out_dir / "visits.csv", visits_out)
    _write_csv(out_dir / "queries.csv", queries)
    _write_csv(out_dir / "adsl.csv", adsl)
    audit.append(
        "artifacts.written",
        {
            "files": [
                "subjects.csv",
                "visits.csv",
                "queries.csv",
                "adsl.csv",
                "audit.jsonl",
            ]
        },
    )

    r_status = _try_rscript(out_dir)
    audit.append("tlf.status", {"status": r_status})

    arm_counts = Counter(
        s["ARMCD"] for s in subjects_out if s["RANDFL"] == "Y"
    )
    stratum_counts = Counter(
        s["STRATUM"] for s in subjects_out if s["RANDFL"] == "Y"
    )
    audit.append("run.complete", {"n_randomized": n_pass, "n_queries": len(queries)})
    result = RunResult(
        n_screened=n,
        n_randomized=n_pass,
        n_screen_fail=n - n_pass,
        n_queries=len(queries),
        arm_counts=dict(arm_counts),
        stratum_counts=dict(stratum_counts),
        query_counts=dict(qcounts),
        r_status=r_status,
        out_dir=out_dir,
        protocol_id=protocol.trial.id,
        seed=seed,
        audit_events=audit.n_events,
    )
    write_report(out_dir / "REPORT.md", protocol, result, protocol_path)
    return result


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _try_rscript(out_dir: Path) -> str:
    rscript = shutil.which("Rscript")
    script = _repo_root() / "r" / "make_tlf.R"
    if rscript is None:
        _write_python_tlf(out_dir)
        return "Rscript not on PATH; wrote Python fallback TLFs"
    if not script.is_file():
        _write_python_tlf(out_dir)
        return f"make_tlf.R not found at {script}; wrote Python fallback TLFs"
    try:
        proc = subprocess.run(
            [rscript, str(script), str(out_dir)],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        _write_python_tlf(out_dir)
        return f"Rscript failed to launch ({exc}); wrote Python fallback TLFs"
    if proc.returncode != 0:
        _write_python_tlf(out_dir)
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = err[-1] if err else f"exit {proc.returncode}"
        return f"Rscript failed ({tail}); wrote Python fallback TLFs"
    return "R TLFs written (r/make_tlf.R)"


def _write_python_tlf(out_dir: Path) -> None:
    """Minimal markdown TLFs used only when R is unavailable."""
    adsl_path = out_dir / "adsl.csv"
    with adsl_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    rand = [r for r in rows if r.get("RANDFL") == "Y"]
    preferred = ["Experimental", "Control"]
    seen = []
    for r in rand:
        if r["ARM"] not in seen:
            seen.append(r["ARM"])
    arms = [a for a in preferred if a in seen] + [a for a in seen if a not in preferred]
    cols = arms + ["Total"]

    def n_for(arm: str) -> list[dict[str, str]]:
        if arm == "Total":
            return rand
        return [r for r in rand if r["ARM"] == arm]

    lines = [
        "# Table 14.1.1 Demographics and Baseline Characteristics",
        "",
        "Population: Randomized subjects (Python fallback; prefer R when available)",
        "",
        "|  | " + " | ".join(f"{c} (N={len(n_for(c))})" for c in cols) + " |",
        "| --- |" + " --- |" * len(cols),
    ]
    # Age mean
    def mean_sd(vals: list[float]) -> str:
        if not vals:
            return "—"
        m = sum(vals) / len(vals)
        var = sum((x - m) ** 2 for x in vals) / max(len(vals) - 1, 1)
        return f"{m:.1f} ({var ** 0.5:.1f})"

    age_cells = []
    for c in cols:
        vals = [float(r["AGE"]) for r in n_for(c)]
        age_cells.append(mean_sd(vals))
    lines.append("| Age, mean (SD) | " + " | ".join(age_cells) + " |")
    for sex in ("F", "M"):
        cells = []
        for c in cols:
            sub = n_for(c)
            k = sum(1 for r in sub if r["SEX"] == sex)
            n = len(sub)
            pct = 0.0 if n == 0 else 100.0 * k / n
            cells.append(f"{k} ({pct:.1f}%)")
        label = "Female" if sex == "F" else "Male"
        lines.append(f"| Sex: {label}, n (%) | " + " | ".join(cells) + " |")
    (out_dir / "tlf_demog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    n_scr = len(rows)
    n_rand = len(rand)
    disp = [
        "# Table 14.1.2 Subject Disposition",
        "",
        "Population: All screened subjects (Python fallback)",
        "",
        f"Screened: {n_scr}",
        f"Randomized: {n_rand}",
        f"Not randomized (screen failure): {n_scr - n_rand}",
        "",
        "| Arm | N randomized |",
        "| --- | ---: |",
    ]
    for arm in arms:
        disp.append(f"| {arm} | {len(n_for(arm))} |")
    disp.append(f"| Total | {n_rand} |")
    (out_dir / "tlf_disposition.md").write_text("\n".join(disp) + "\n", encoding="utf-8")


def write_report(
    path: Path, protocol: Protocol, result: RunResult, protocol_path: Path
) -> None:
    arms_lines = []
    for arm in protocol.arms:
        n = result.arm_counts.get(arm.id, 0)
        arms_lines.append(f"- {arm.name} (`{arm.id}`): **{n}**")
    q_lines = (
        [f"- `{k}`: {v}" for k, v in sorted(result.query_counts.items())]
        if result.query_counts
        else ["- (none)"]
    )
    strat_lines = [
        f"- `{k}`: {v}" for k, v in sorted(result.stratum_counts.items())
    ] or ["- (none)"]
    fail_pct = (
        100.0 * result.n_screen_fail / result.n_screened if result.n_screened else 0.0
    )
    md = f"""# trialops run report

**Synthetic data only.** This report is produced by a protocol-as-code kernel.
It is not a clinical study report, not a validated output, and not suitable
for submission.

## Protocol

- File: `{protocol_path}`
- Trial id: `{protocol.trial.id}`
- Title: {protocol.trial.title}
- Phase: {protocol.trial.phase}
- Indication: {protocol.trial.indication}
- Primary endpoint (metadata): {protocol.endpoints.primary.name}
- Randomization: {protocol.randomization.ratio[0]}:{protocol.randomization.ratio[1]} permuted blocks of {protocol.randomization.block_size}, stratified by ECOG (0 vs 1+)
- Seed: `{result.seed}`

## Counts

| Item | N |
| --- | ---: |
| Screened | {result.n_screened} |
| Randomized | {result.n_randomized} |
| Screen failure | {result.n_screen_fail} ({fail_pct:.1f}%) |
| DM queries | {result.n_queries} |
| Audit events | {result.audit_events} |

### Randomized by arm

{chr(10).join(arms_lines)}

### Randomized by stratum

{chr(10).join(strat_lines)}

## Queries

{chr(10).join(q_lines)}

`ineligible_but_randomized` is a kernel invariant and should be 0.

## TLFs

{result.r_status}

- `tlf_demog.md`
- `tlf_disposition.md`

## Artifacts

- `subjects.csv` — screened population, eligibility, arm, stratum
- `visits.csv` — planned windows from C1D1 plus simulated actuals
- `queries.csv` — data-management queries
- `adsl.csv` — ADaM-lite subject-level analysis dataset
- `audit.jsonl` — append-only UTC audit trail

## What this run did not do

No survival model was fit for PFS. No SDTM domains were produced. No
blinding, kit assignment, or safety database reconciliation was performed.
"""
    path.write_text(md, encoding="utf-8")
