# GWCF Scholarship Data Analysis

Client project for a statistics seminar. The Greater Worcester Community Foundation (GWCF) provided five years of de-identified scholarship application data (2022–2026 cycles). We act as consultants: clean the data, answer the client's questions, and build a defensible thesis about who applies, who is matched to funds, and who receives money.

## Client questions

1. What patterns exist among applicants who apply but do not receive a scholarship?
2. How does adjusted gross income (AGI) vary among applicants and recipients, and has it changed over time?
3. What are the trends among awarded students — field of study, hometown, college attended?
4. Can GWCF data be connected to DESE or other external education data?

Working thesis (not yet a conclusion): the award process is two stages with different drivers. **Stage 1, matching/eligibility**, is driven by geography and student status: Worcester students win more because they are matched to more funds. **Stage 2, selection given a match**, is where income enters: matches are flat across income, but higher-income students win less often (clearest among students matched to 8+ funds), and the tilt is spread across most funds rather than a few. Descriptive, not causal.

**Start with `docs/decision-log.md`:** the story in 90 seconds, every decision and why, every claim we later corrected, and answers to the questions we expect.

## Data at a glance

| | |
|---|---|
| Files | `deidScholarship22.csv` … `26.csv`, one per application cycle, 36 identical columns |
| Raw grain | one row per **student × process** — a student has one general-application row plus one row per named scholarship they were matched to |
| Students per year | 718 / 724 / 849 / 822 / 870 (submitted general applications; drafts and rows from other years' cycles removed) |
| Applicant fields | populated for **2025–26 only**; 2022–24 have none |
| Award flag | `amount_awarded` present — `request_status` is a workflow stage whose vocabulary changes by year |
| Names | pseudonyms (`fake_first`, `fake_last`); one known collision; stable across years as far as the data shows (unconfirmed by client) |

Full structure, quirks, and caveats: `docs/data-notes.md`. Questions we have asked or need to ask the client: `docs/client-questions.md`.

## Quick start

```bash
git clone https://github.com/DCM2cap/GWCF.git
cd GWCF
pip3 install -r requirements.txt
python3 run_all.py
```

**Data status:** `data/raw/` and `data/processed/` are **temporarily committed** so the group can clone and run immediately. They will be removed from the repo (and its history) before it goes public. Do not commit anything under `data/` — if `git status` shows changes there, leave them out of your commit.

`run_all.py` runs load → checks → clean → checks → analysis, in under a minute. Regenerates:

- `data/processed/students_clean.csv`, `matches_clean.csv` — the analysis tables
- `output/figures/*.png`, `output/tables/*.csv` — every figure and table
- `output/run.log` — the full console output; read the `WARN` and `Invariants` lines
- `CLEANING.md` — every cleaning rule with its threshold and rows affected

The run stops if any invariant fails after cleaning. Expected first table: students 718 / 724 / 849 / 822 / 870.

Run one layer at a time:

```bash
python3 src/load.py
python3 src/checks.py interim
python3 src/clean.py
python3 src/checks.py processed
python3 src/explore_01_income.py
python3 src/explore_02_geography.py
python3 src/explore_03_agi_channel.py
python3 src/explore_04_cleaning_sensitivity.py
python3 src/explore_05_agi_correlates.py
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
├── crosswalks/              hand-edited name merges, one file per field
│   ├── fund_names.csv       scholarship name changes across years
│   ├── school_names.csv     free-text high school spellings
│   ├── town_names.csv, state_names.csv, college_names.csv
├── report/
│   └── progress_report.tex  LaTeX progress report for GWCF (+ compiled .pdf); build: cd report && pdflatex progress_report.tex (twice)
├── docs/
│   ├── decision-log.md      START HERE: the story, every decision and why, corrections, Q&A
│   ├── data-notes.md        structure, quirks, caveats, open questions
│   ├── exploration-findings.md   dated findings log
│   ├── figure-rationale.md  why each figure looks the way it does
│   ├── talking-points.md    progress-report talking points on income, each number sourced
│   └── client-questions.md  questions for GWCF, prioritized
├── output/
│   ├── figures/             png
│   ├── tables/              csv (checks_* diagnostics, e01_* … e04_* analysis)
│   └── run.log
└── src/
    ├── config.py            every path and every threshold
    ├── load.py              mechanical: blanks, names, duplicates, junk, types, table structure
    ├── checks.py            invariants (fail the run) + diagnostics (tables to read); never writes data
    ├── clean.py             judgment calls: adds <col>_clean + <col>_flag, never overwrites; writes CLEANING.md
    ├── plotstyle.py         chart chrome
    ├── explore_01_income.py     Q2 income, Q1 non-recipients
    ├── explore_02_geography.py  matching vs selection; Worcester vs elsewhere
    ├── explore_03_agi_channel.py  does income act at matching or at selection?
    ├── explore_04_cleaning_sensitivity.py  does any cleaning choice move the income result?
    └── explore_05_agi_correlates.py  what else moves with income: GPA, award size, 2026 shortlist, groups
```

## Pipeline

**`load.py` — mechanical.** Only operations with one right answer: blanks (a single space in the export) → NA; column names normalized; 6 exact duplicates and 4 junk rows dropped; 253 rows exported into the wrong year's file dropped (each is a copy of a row in its own year's file); numeric parsing; structural flags (`is_general`, `is_draft`, `awarded`). Splits into two tables:

- `students` — one row per student-year from the general-application row, drafts removed, one row kept per name (most complete), with `n_matched`, `n_awarded`, `total_awarded`, `any_award` rolled up from matches.
- `matches` — one row per (student, named scholarship, cycle) with statuses, `awarded`, `amount_awarded`. Repeated rows for the same student and fund are collapsed to one.

**`checks.py` — read-only.** Invariants: students unique on key, matches unique on student × fund × cycle, no row filed under the wrong year, no applicant fields before 2025, `n_awarded ≤ n_matched`, dollars reconcile between tables, award flag ↔ amount present, winners have follow-up fields, zip is 5 digits, household consistency, only HS seniors at named schools get a within-school GPA percentile. Diagnostics: grain, missingness by year, status vocabulary, awards by year (two populations kept apart), numeric ranges, categorical drift, year-in-name vs file year, awards with no general application, name overlap across years vs chance, repeat awards, whether the latest cycle is finished, who each AGI flag removed, GPA by school. Runs after load and again after clean.

**`clean.py` — judgment calls.** Every threshold is in `config.py`; every rule is logged. Reported columns are never overwritten. Current rules: zero-pad zips; GPA outside (0, 7] → NA; AGI < $1K → NA with the reason in `agi_flag`, $1K–$10K and > $500K flagged and kept; household size outside [1, 12] → NA; members-in-college > household → NA; SAT/ACT/AP ranges; age flagged only; "Other" dropdowns coalesced with their free-text twins and spelling variants merged by crosswalk (`high_school`, `town`, `state`, `major_intended`); `college_attending` split, de-duplicated; GPA scale and within-school percentile from HS seniors at named schools only; `benefits_any`; `race_grouped`; identity flags (`id_collision`, `general_rows_differ`) and cross-year links (`prior_applicant`, `prior_award`); fund key with year and "NEXT AWARD" suffixes stripped and crosswalk applied. `CLEANING.md` has every rule with its row count; `docs/data-notes.md` says why each exists.

**`explore_*.py` — analysis.** Read `data/processed/` only. Write to `output/`. One script per question.

## The two tables

They are the same data at two different grains. Pick the table by what a row should mean.

**`students_clean.csv` — one row per student per year (3,983 rows).** Who applied. Everything the student wrote on their application (GPA, income, school, town, demographics, with cleaned versions and flags) plus a summary of what happened to them: `n_matched` (funds they were considered for), `n_awarded` (funds that paid), `total_awarded` (dollars), `any_award` (yes/no). Use this for anything about **people**: share of low-income applicants who got money, who applies and gets nothing, the logit.

**`matches_clean.csv` — one row per student × scholarship (26,527 rows).** Which funds each student was considered for. Only the student's name, the `fund`, workflow statuses, and whether that specific fund paid that student and how much. No demographics — join to `students_clean` on `(year, fake_first, fake_last)` when you need them. Use this for anything about **funds**: which scholarships select on need, how many students a fund considers, dollars per fund per year.

How they relate: `students.n_matched` is the count of that student's rows in `matches`; `students.total_awarded` is the sum of their `amount_awarded` in `matches`. An invariant in `checks.py` verifies this every run.

Why two tables: in the raw export the demographics were copied onto every match row, so a student matched to 13 funds appeared 13 times. Counting from that gives "13 women applied" when it was one woman. Separating the grains makes that mistake impossible to make by accident.

## Key columns

`students_clean.csv`

| column | meaning |
|---|---|
| `year`, `fake_first`, `fake_last` | key (not strictly unique — one known collision) |
| `n_matched`, `n_awarded`, `total_awarded`, `any_award` | outcomes rolled up from matches |
| `agi`, `agi_flag` | cleaned AGI and why it was changed or flagged (`ok`, `low_kept`, `high_kept`, `zero_benefits`, `zero_no_benefits`, `sub_1k`, `negative`) |
| `agi_low_income` | reports a means-tested benefit or AGI under $50K; defined even where `agi` is NA |
| `gpa_c`, `gpa_flag` | cleaned GPA; **not comparable across schools** (weighting differs) |
| `gpa_pct_school`, `gpa_100`, `gpa_scale`, `gpa_scale_flag` | within-school percentile (HS seniors, 37 schools; use this in models) and the inferred-scale version (do not compare schools with it) |
| `id_collision`, `general_rows_differ`, `n_general_rows` | two people on one pseudonym; resubmission with different answers |
| `person_years`, `prior_applicant`, `prior_award` | same pseudonym in other cycles; cluster on name in pooled models |
| `college_attending`, `college_attending_flag` | winners only; de-duplicated from the ";"-joined follow-up field |
| `zip5`, `high_school`, `town`, `state` | cleaned location fields |
| `hs_senior`, `benefits_any`, `worcester`, `race_grouped` | derived categoricals |
| `agi_bin`, `match_bin` | standard bins used in every table |
| original column names | untouched reported values |

`matches_clean.csv`

| column | meaning |
|---|---|
| `year`, `fake_first`, `fake_last` | join key to `students_clean` |
| `fund` | stable fund name across years (156 funds) |
| `awarded`, `amount_awarded` | outcome for this student at this fund |
| `award_zero` | awarded with an amount of $0 (4 rows) |
| `eval_stage` | 2026 only: status "Evaluations Assigned", no award — possibly a shortlist |
| `has_general_app` | False for 2022–24 awards made outside the general application (never in `students`) |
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
- **Date findings.** Append to `docs/exploration-findings.md` with the date and the script that produced them. Never edit an old entry to correct it; add a new one and record the correction in `docs/decision-log.md` §4.
- **New decisions go in `docs/decision-log.md`** (why, what was rejected, what it costs) in the same change that makes them.

## Status

- Pipeline runs end to end; all invariants hold.
- Cleaning audit done 2026-10-01: rows from other years removed from the 2024 file, repeated match rows collapsed, GPA normalization restricted to HS seniors, AGI drops itemized. The income result is unchanged (odds ratio 0.77 per doubling of AGI, 0.70–0.85). Several descriptive numbers changed; the table of old vs new is in `docs/exploration-findings.md`.
- First exploration pass done (Q1, Q2, geography). See `docs/exploration-findings.md`.
- Figure audit done 2026-10-06: every figure carries intervals and a title its data supports; four earlier claims sharpened or withdrawn. See `docs/figure-rationale.md`.
- Decision log written 2026-10-08: `docs/decision-log.md`.
- Waiting on client for fund eligibility criteria, award multi-year status, pseudonym stability, and an applicant ID. See `docs/client-questions.md`.
- Data is temporarily committed for team setup; to be purged from history before the repo goes public.
- Toolchain note: the seminar description says R. The pipeline is Python; final figures can be rebuilt in R from `students_clean.csv` if required.