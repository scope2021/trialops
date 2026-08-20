# trialops

Protocol-as-code for clinical trial operations.

A small kernel a statistical programmer or data manager can drop next to an existing workflow: load a protocol YAML, evaluate eligibility, assign treatment with stratified permuted blocks, emit a visit calendar, raise data-management queries, and write an append-only audit log. A thin ADaM-lite subject-level file (`adsl.csv`) is handed to R for two TLF-style tables.

Synthetic data only. No PHI. No real patients, sites, or investigators.

## What this is

- A readable encoding of a Phase 2 oncology-ish protocol (arms, 2:1 block randomization, ECOG stratum, lab/ECOG/age/CPI-washout rules, visit windows).
- A deterministic Python pipeline that can be re-run from a seed.
- An R step that produces demographics and disposition tables a stats programmer would recognize (N, %, by ARM).

## What this is not

trialops is **not** a validated EDC, eTMF, IRT, safety database, or 21 CFR Part 11 system. It does not replace Medidata, Veeva, Oracle, or an IRT vendor. It does not claim Part 11 controls, electronic signatures, or IQ/OQ/PQ. The primary endpoint name (PFS) is metadata; no survival model is fit.

If you need a production randomization or clinical database, you need the systems listed under [What a sponsor would still need](#what-a-sponsor-would-still-need).

## Protocol as code

The protocol lives in `examples/oncology-phase2.yaml`.

| Element | Encoding |
| --- | --- |
| Trial | `TOPS-ONC-201`, Phase 2, advanced solid tumors |
| Arms | Experimental vs Control |
| Randomization | 2:1, permuted blocks of 6, stratified by ECOG (0 vs 1+) |
| Inclusion | Age ≥ 18, ECOG 0–1, ANC ≥ 1.5 × 10⁹/L, platelets ≥ 100 × 10⁹/L, CrCl ≥ 50 mL/min |
| Exclusion | Prior PD-1/PD-L1 inhibitor with washout &lt; 28 days |
| Visits | Screening, C1D1, C1D15, C2D1, EOT, safety follow-up, each with a day-window |
| Endpoint | PFS, declared only |

Eligibility rules are data (`field`, `op`, `value`, optional `when`). Adding a rule is a YAML change, not a new branch of code. Visit windows use the usual study-day convention: C1D1 is day 1; days before C1D1 are negative; there is no day 0.

## Pipeline

1. **Load** the protocol YAML and validate it against the schema.
2. **Simulate** a screened cohort (labs, ECOG, CPI history). Replace this step with an EDC extract in a real study.
3. **Eligibility** — inclusion must hold; exclusion must not. Failed rule ids are retained. Treatment is not an input.
4. **Randomize** eligible subjects only, stratified permuted block, seed-stable. Screen failures do not consume a block slot and are never re-randomized.
5. **Calendar** — for each randomized subject, planned dates and windows from that subject’s C1D1.
6. **Queries** — missing visit, out-of-window visit, ineligible-but-randomized (invariant: 0), duplicate subject id.
7. **ADSL-lite** — `USUBJID`, `ARM`, `TRT01P`, `ECOG`, `AGE`, `SEX`, `SAFFL`, `RANDFL`.
8. **Audit** — JSONL, UTC timestamps, actor, action, payload hash. Records are appended; they are not edited in place.
9. **TLF** — `Rscript r/make_tlf.R out/` writes `tlf_demog.md` and `tlf_disposition.md`. If R is missing, Python writes a simpler fallback and the run still succeeds.

## How to run

Python 3.11+ (the CLI is developed on 3.11–3.13). R is optional but preferred for TLFs.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python -m trialops run --protocol examples/oncology-phase2.yaml --n 120 --seed 7 --out out/
```

If `Rscript` is on `PATH`, the CLI invokes `r/make_tlf.R` itself. You can also run it directly:

```bash
Rscript r/make_tlf.R out/
```

Artifacts under `out/`:

| File | Contents |
| --- | --- |
| `subjects.csv` | Screened subjects, eligibility, arm, stratum |
| `visits.csv` | Planned windows and simulated actuals |
| `queries.csv` | Data-management queries |
| `audit.jsonl` | Append-only audit trail |
| `adsl.csv` | ADaM-lite subject-level dataset |
| `REPORT.md` | Counts for this run |
| `tlf_demog.md` | Table 14.1.1-style demographics |
| `tlf_disposition.md` | Table 14.1.2-style disposition |

Re-running with the same `--seed` and `--n` regenerates the same arms. Changing the seed changes assignment, as it should.

## Why Python and R

One schema, two languages, and only two.

- **Python** is a reasonable place for protocol load, rule evaluation, IRT-like assignment, visit math, and an audit file. That is the ops/data side.
- **R** is where CDISC statistical programmers already produce TLFs. The contract is a CSV that looks like a stub ADSL, not a new DSL.

A third language would not buy a cleaner randomization or a more reviewable demog table. SAS remains the submission tool of record at many sponsors; this kernel does not pretend otherwise.

## What a sponsor would still need

- 21 CFR Part 11 / Annex 11 controls: unique identity, audit review, e-signatures, validated platform, change control.
- An IRT vendor for live randomization, kit assignment, and supply.
- An EDC for eCRFs, query workflow, coding, and SDV.
- A safety database and SAE reconciliation.
- SDTM mapping, a full ADaM library, and a blinding/unblinding procedure.
- Medical monitoring, DSMB, and a statistical analysis plan that actually analyzes PFS.

trialops stops at the kernel: protocol, eligibility, assignment, calendar, queries, a stub ADSL, two tables.

## Related

The same author maintains **synadam**, an R package for synthetic ADaM built from real (de-identified) data. trialops is the ops/protocol layer; it does not clone synadam’s ADaM-from-data path and only emits a thin ADSL-like table so an R programmer can hang TLFs off a run.

## Latest run

Command:

```bash
python -m trialops run --protocol examples/oncology-phase2.yaml --n 120 --seed 7 --out out/
```

Numbers below are from that command on this tree, not illustration.

| Item | N |
| --- | ---: |
| Screened | 120 |
| Randomized | 71 |
| Screen failure | 49 (40.8%) |
| DM queries | 55 (27 missing visit, 28 out of window, 0 ineligible-but-randomized) |
| Experimental (`EXP`) | 48 |
| Control (`CTRL`) | 23 |
| ECOG 0 / 1+ (randomized) | 43 / 28 |
| R TLFs | yes (`r/make_tlf.R` wrote `out/tlf_demog.md` and `out/tlf_disposition.md`) |
| Audit events | 200 |

Arm split 48:23 is 2.09:1 against a 2:1 target (permuted blocks of 6, leftover slots in the last block per stratum). See `out/REPORT.md`.

## Tests

```bash
pytest -q
```

Coverage that is treated as contractual:

- Known eligibility pass and fail cases (age, ECOG, ANC, platelets, CrCl, CPI washout).
- 2:1 ratio approximately; same seed ⇒ same arms; screen failures not randomized.
- Visit windows computed from C1D1 (including screening = [C1D1−28, C1D1−1]).
- Audit log is append-only; event count increases; prior bytes are not rewritten.
- Treatment is not an eligibility input (no lookahead).

## License

Use it as a methods example. Do not point it at real patient data.
