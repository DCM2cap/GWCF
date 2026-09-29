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
| Files | `deidScholarship22.csv` … `26.csv`, one per application cycle, 36 identical columns |
| Raw grain | one row per **student × process** — a student has one general-application row plus one row per named scholarship they were matched to |
| Students per year | 718 / 724 / 976 / 822 / 870 (submitted applications, drafts removed) |
| Applicant fields | populated for **2025–26 only**; 2022–23 have none, 2024 is 87% blank |
| Award flag | `amount_awarded` present — `request_status` is a workflow stage whose vocabulary changes by year |
| Names | pseudonyms (`fake_first`, `fake_last`); not guaranteed unique or stable across years |

Full structure, quirks, and caveats: `docs/data-notes.md`. Questions we have asked or need to ask the client: `docs/client-questions.md`.

## Quick start

```bash
git clone https://github.com/DCM2cap/GWCF.git
cd GWCF
pip3 install -r requirements.txt
python3 run_all.py
```

**Data status:** `data/raw/` and `data/processed/` are **temporarily committed** so the group can clone and run immediately. They will be removed from the repo (and its history) before it goes public. Do not commit anything under `data/` — if `git status` shows changes there, leave them out of your commit.

`run_all.py` runs load → checks → clean → checks → analysis, in about 20 seconds. Regenerates:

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
python3 src/explore_03_agi_channel.py
```

## Layout

```
gwcf/
├── run_all.py               runs the pipeline in order
├── requirements.txt         pandas, numpy, matplotlib, statsmodels, tabulate
├── CLEANING.md              generated — one row per cleaning rule
├── README.md
├── data/
│   ├── raw/                 the five CSVs; never modified; temporarily in repo (see Quick start)
│   ├── interim/             output of load.py; never in repo
│   └── processed/           output of clean.py — analysis reads ONLY this; temporarily in repo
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
    ├── explore_02_geography.py  matching vs selection; Worcester vs elsewhere
    └── explore_03_agi_channel.py  does income act at matching or at selection?
```

## Pipeline

**`load.py` — mechanical.** Only operations with one right answer: blanks (a single space in the export) → NA; column names normalized; 6 exact duplicates and 4 junk rows dropped; numeric parsing; structural flags (`is_general`, `is_draft`, `awarded`). Splits into two tables:

- `students` — one row per student-year from the general-application row, drafts removed, one row kept per name (most complete), with `n_matched`, `n_awarded`, `total_awarded`, `any_award` rolled up from matches.
- `matches` — one row per (student, named scholarship) with statuses, `awarded`, `amount_awarded`.

**`checks.py` — read-only.** Invariants: students unique on key, `n_awarded ≤ n_matched`, dollars reconcile between tables, award flag ↔ amount present, winners have follow-up fields, zip is 5 digits, household consistency. Diagnostics: grain, missingness by year, status vocabulary, awards by year, numeric ranges, categorical drift, year-in-name vs file year, orphan rows. Runs after load and again after clean.

**`clean.py` — judgment calls.** Every threshold is in `config.py`; every rule is logged. Reported columns are never overwritten. Current rules: zero-pad zips; GPA outside (0, 5] → NA; AGI < $1K → NA, > $500K flagged and kept; household size outside [1, 12] → NA; members-in-college > household → NA; SAT/ACT/AP ranges; age flagged only; "Other" dropdowns coalesced with their free-text twins (`high_school`, `town`, `state`, `major_intended`, `college_attending`); `benefits_any`; `race_grouped`; fund key with year and "NEXT AWARD" suffixes stripped and crosswalk applied.

**`explore_*.py` — analysis.** Read `data/processed/` only. Write to `output/`. One script per question.

## The two tables

They are the same data at two different grains. Pick the table by what a row should mean.

**`students_clean.csv` — one row per student per year (4,110 rows).** Who applied. Everything the student wrote on their application (GPA, income, school, town, demographics, with cleaned versions and flags) plus a summary of what happened to them: `n_matched` (funds they were considered for), `n_awarded` (funds that paid), `total_awarded` (dollars), `any_award` (yes/no). Use this for anything about **people**: share of low-income applicants who got money, who applies and gets nothing, the logit.

**`matches_clean.csv` — one row per student × scholarship (26,709 rows).** Which funds each student was considered for. Only the student's name, the `fund`, workflow statuses, and whether that specific fund paid that student and how much. No demographics — join to `students_clean` on `(year, fake_first, fake_last)` when you need them. Use this for anything about **funds**: which scholarships select on need, how many students a fund considers, dollars per fund per year.

How they relate: `students.n_matched` is the count of that student's rows in `matches`; `students.total_awarded` is the sum of their `amount_awarded` in `matches`. An invariant in `checks.py` verifies this every run.

Why two tables: in the raw export the demographics were copied onto every match row, so a student matched to 13 funds appeared 13 times. Counting from that gives "13 women applied" when it was one woman. Separating the grains makes that mistake impossible to make by accident.

## Key columns

`students_clean.csv`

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

`matches_clean.csv`

| column | meaning |
|---|---|
| `year`, `fake_first`, `fake_last` | join key to `students_clean` |
| `fund` | stable fund name across years (158 funds) |
| `awarded`, `amount_awarded` | outcome for this student at this fund |
| `multi_year_fund` | fund's name says it does not award every cycle |
| `cycle_year_in_name` | year embedded in the process name; not always the file year |
| `request_status`, `submission_status` | workflow fields, kept for reference |

## Conventions

- **Don't commit data.** `data/raw` and `data/processed` are in the repo only as a one-time bootstrap; never commit changes to them, and never commit `data/interim`. Aggregated tables in `output/` are fine; row-level data is not.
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
- Data is temporarily committed for team setup; to be purged from history before the repo goes public.
- Toolchain note: the seminar description says R. The pipeline is Python; final figures can be rebuilt in R from `students_clean.csv` if required.