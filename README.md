# GWCF scholarship analysis

Regenerates every table, figure, check, and the cleaning log from the five raw CSVs.

## Setup (once)

```bash
pip3 install -r requirements.txt
```

Put `deidScholarship22.csv` … `deidScholarship26.csv` in `data/raw/`. They are git-ignored.

## Run

```bash
python3 run_all.py              # load -> checks -> clean -> checks -> explore
python3 run_all.py --no-explore # just rebuild the clean tables
python3 src/checks.py processed # re-run checks alone on the processed tables
```

Outputs: `data/processed/students_clean.csv` and `matches_clean.csv`, `output/figures/*.png`,
`output/tables/*.csv`, `output/run.log`, and `CLEANING.md` (one row per cleaning rule with rows affected).

## Layout

```
data/raw/          the five CSVs, never modified          (git-ignored)
data/interim/      output of load.py                       (git-ignored)
data/processed/    output of clean.py — analysis reads ONLY this
crosswalks/        hand-edited lookup tables (fund name changes)
src/config.py      every path and threshold; change a number here, rerun
src/load.py        mechanical: blanks, names, dups, junk rows, numeric parsing, table structure
src/checks.py      invariants (fail the run) + diagnostics (tables to look at); never writes data
src/clean.py       judgment calls; adds <col>_clean + <col>_flag, never overwrites; writes CLEANING.md
src/explore_*.py   analysis; one script per question; read processed, write output/
src/plotstyle.py   chart chrome
run_all.py         runs the above in order
```

## Tables

`students_clean.csv` — one row per student-year (the general-application row), drafts dropped.
Key columns: `year`, `fake_first`, `fake_last`, `n_matched`, `n_awarded`, `total_awarded`, `any_award`,
`agi` / `agi_flag`, `gpa_c` / `gpa_flag`, `zip5`, `high_school`, `town`, `hs_senior`, `benefits_any`,
`race_grouped`, `agi_bin`, `match_bin`. Reported columns keep their original names.

`matches_clean.csv` — one row per (student, named scholarship). Key columns: `fund` (name with year
and "NEXT AWARD" suffixes stripped, crosswalk applied), `awarded`, `amount_awarded`, `multi_year_fund`,
`cycle_year_in_name`.

Applicant fields (demographics, GPA, income, school) exist for 2025–26 only. See `checks_*_missingness.csv`.

## Adding an analysis

Copy `src/explore_02_geography.py`, read from `C.PROCESSED_DIR`, write to `C.FIG_DIR` / `C.TABLE_DIR`,
add it to `run_all.py`. Don't read `data/raw` or `data/interim` from an analysis script.
