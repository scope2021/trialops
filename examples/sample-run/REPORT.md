# trialops run report

**Synthetic data only.** This report is produced by a protocol-as-code kernel.
It is not a clinical study report, not a validated output, and not suitable
for submission.

## Protocol

- File: `examples/oncology-phase2.yaml`
- Trial id: `TOPS-ONC-201`
- Title: A Randomized, Open-label Phase 2 Study of TOPS-X versus Investigator's Choice in Previously Treated Advanced Solid Tumors
- Phase: 2
- Indication: Advanced or metastatic solid tumors (histology-agnostic Phase 2)
- Primary endpoint (metadata): PFS
- Randomization: 2:1 permuted blocks of 6, stratified by ECOG (0 vs 1+)
- Seed: `7`

## Counts

| Item | N |
| --- | ---: |
| Screened | 120 |
| Randomized | 71 |
| Screen failure | 49 (40.8%) |
| DM queries | 55 |
| Audit events | 200 |

### Randomized by arm

- Experimental (`EXP`): **48**
- Control (`CTRL`): **23**

### Randomized by stratum

- `ecog=0`: 43
- `ecog=1+`: 28

## Queries

- `missing_visit`: 27
- `out_of_window`: 28

`ineligible_but_randomized` is a kernel invariant and should be 0.

## TLFs

R TLFs written (r/make_tlf.R)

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
