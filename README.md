# GWCF Scholarship Data Analysis

Client project for a statistics seminar. The Greater Worcester Community Foundation (GWCF) provided five years of de-identified scholarship application data (2022–2026 cycles). We act as consultants: clean the data, answer the client's questions, and build a defensible thesis about who applies, who is matched to funds, and who receives money.

## Client questions

1. What patterns exist among applicants who apply but do not receive a scholarship?
2. How does adjusted gross income (AGI) vary among applicants and recipients, and has it changed over time?
3. What are the trends among awarded students — field of study, hometown, college attended?
4. Can GWCF data be connected to DESE or other external education data?

Working thesis (not yet a conclusion): the award process is two stages with different drivers. **Stage 1, matching/eligibility**, is driven by geography and student status. **Stage 2, selection given eligibility**, is driven by need (AGI) and merit (GPA), not geography. See `docs/exploration-findings.md`.

## Data at a glance

| | |
|---|---|
| Files | `deidScholarship22.csv` … `26.csv`, one per application cycle, 36 identical columns. **Not in the repo** — see Quick start. |
| Raw grain | one row per **student × process** — a student has one general-application row plus one row per named scholarship they were matched to |
| Students per year | 718 / 724 / 976 / 822 / 870 (submitted applications, drafts removed) |
| Applicant fields | populated for **2025–26 only**; 2022–23 have none, 2024 is 87% blank |
| Award flag | `amount_awarded` present — `request_status` is a workflow stage whose vocabulary changes by year |
| Names | pseudonyms (`fake_first`, `fake_last`); not guaranteed unique or stable across years |

Full structure, quirks, and caveats: `docs/data-notes.md`. Questions we have asked or need to ask the client: `docs/client-questions.md`.

## Quick start

Client data is not committed. Get the five CSVs from the group's shared drive and put them in `data/raw/`. Everything else, including `data/processed/`, is regenerated:

```bash
pip3 install -r requirements.txt
python3 run_all.py
```

Runs load → checks → clean → checks → analysis, in about 20 seconds. Regenerates:

- `data/processed/students_clean.csv`, `matches_clean.csv` — the analysis tables
- `output/figures/*.png`, `output/tables/*.csv` — every figure and table
- `output/run.log` — the full console output; read the `WARN` and `Invariants` lines
- `CLEANING.md` — every cleaning rule with its threshold and rows affected

The run stops if any invariant fails after cleaning. Expected first table: students 718 / 724 / 976 / 822 / 870.

Run one layer at a time:

```bash
python3 src/load.py
python3 src/checks.py interim
python3 src/clean.py
python3 src/checks.py processed
python3 src/explore_01_income.py
python3 src/explore_02_geography.py
```

## Layout

```
gwcf/
├── run_all.py               runs the pipeline in order
├── requirements.txt         pandas, numpy, matplotlib, statsmodels, tabulate
├── CLEANING.md              generated — one row per cleaning rule
├── README.md
├── data/
│   ├── raw/                 the five CSVs; never modified; NOT in repo
│   ├── interim/             output of load.py; NOT in repo
│   └── processed/           output of clean.py — analysis reads ONLY this; NOT in repo
├── crosswalks/
│   └── fund_names.csv       hand-edited: scholarship name changes across years
├── docs/
│   ├── data-notes.md        structure, quirks, caveats, open questions
│   ├── exploration-findings.md   dated findings log
│   └── client-questions.md  questions for GWCF, prioritized
├── output/
│   ├── figures/             png
│   ├── tables/              csv (checks_*, e01_*, e02_*)
│   └── run.log
└── src/
    ├── config.py            every path and every threshold
    ├── load.py              mechanical: blanks, names, duplicates, junk, types, table structure
    ├── checks.py            invariants (fail the run) + diagnostics (tables to read); never writes data
    ├── clean.py             judgment calls: adds <col>_clean + <col>_flag, never overwrites; writes CLEANING.md
    ├── plotstyle.py         chart chrome
    ├── explore_01_income.py     Q2 income, Q1 non-recipients
    └── explore_02_geography.py  matching vs selection; Worcester vs elsewhere
```

## Pipeline

**`load.py` — mechanical.** Only operations with one right answer: blanks (a single space in the export) → NA; column names normalized; 6 exact duplicates and 4 junk rows dropped; numeric parsing; structural flags (`is_general`, `is_draft`, `awarded`). Splits into two tables:

- `students` — one row per student-year from the general-application row, drafts removed, one row kept per name (most complete), with `n_matched`, `n_awarded`, `total_awarded`, `any_award` rolled up from matches.
- `matches` — one row per (student, named scholarship) with statuses, `awarded`, `amount_awarded`.

**`checks.py` — read-only.** Invariants: students unique on key, `n_awarded ≤ n_matched`, dollars reconcile between tables, award flag ↔ amount present, winners have follow-up fields, zip is 5 digits, household consistency. Diagnostics: grain, missingness by year, status vocabulary, awards by year, numeric ranges, categorical drift, year-in-name vs file year, orphan rows. Runs after load and again after clean.

**`clean.py` — judgment calls.** Every threshold is in `config.py`; every rule is logged. Reported columns are never overwritten. Current rules: zero-pad zips; GPA outside (0, 5] → NA; AGI < $1K → NA, > $500K flagged and kept; household size outside [1, 12] → NA; members-in-college > household → NA; SAT/ACT/AP ranges; age flagged only; "Other" dropdowns coalesced with their free-text twins (`high_school`, `town`, `state`, `major_intended`, `college_attending`); `benefits_any`; `race_grouped`; fund key with year and "NEXT AWARD" suffixes stripped and crosswalk applied.

**`explore_*.py` — analysis.** Read `data/processed/` only. Write to `output/`. One script per question.

## Key columns

`students_clean.csv` (4,110 rows)

| column | meaning |
|---|---|
| `year`, `fake_first`, `fake_last` | key (not strictly unique — one known collision) |
| `n_matched`, `n_awarded`, `total_awarded`, `any_award` | outcomes rolled up from matches |
| `agi`, `agi_flag` | cleaned AGI and why it was changed (`ok`, `below_range`, `high_kept`, `missing`) |
| `gpa_c`, `gpa_flag` | cleaned GPA; **not comparable across schools** (weighting differs) |
| `zip5`, `high_school`, `town`, `state` | cleaned location fields |
| `hs_senior`, `benefits_any`, `worcester`, `race_grouped` | derived categoricals |
| `agi_bin`, `match_bin` | standard bins used in every table |
| original column names | untouched reported values |

`matches_clean.csv` (26,709 rows)

| column | meaning |
|---|---|
| `fund` | stable fund name across years (158 funds) |
| `awarded`, `amount_awarded` | outcome |
| `multi_year_fund` | fund's name says it does not award every cycle |
| `cycle_year_in_name` | year embedded in the process name; not always the file year |
| `request_status`, `submission_status` | workflow fields, kept for reference |

## Conventions

- **No client data in the repo.** `data/raw`, `data/interim`, and `data/processed` are all git-ignored. Aggregated tables in `output/` are fine; row-level data is not.
- **Never edit `data/raw/`.** If the client sends new files, replace them and rerun.
- **Change thresholds in `config.py`, not in scripts.** `CLEANING.md` regenerates with the new counts.
- **Never overwrite a reported column.** Add `_clean` and `_flag`.
- **Analysis reads `data/processed/` only.** A new analysis is a new `src/explore_NN_topic.py` plus one line in `run_all.py`.
- **Small cells.** Any table that leaves the repo suppresses cells under `SMALL_CELL` (5). The data is de-identified but small-cell cross-tabs (gender × school × award) can re-identify.
- **Date findings.** Append to `docs/exploration-findings.md` with the date and the script that produced them.

## Status

- Pipeline runs end to end; all invariants hold.
- First exploration pass done (Q1, Q2, geography). See `docs/exploration-findings.md`.
- Waiting on client for fund eligibility criteria, award multi-year status, pseudonym stability, and an applicant ID. See `docs/client-questions.md`.
- Toolchain note: the seminar description says R. The pipeline is Python; final figures can be rebuilt in R from `students_clean.csv` if required.