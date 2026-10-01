# GWCF scholarship data — structure and caveats

Last revised 2026-10-01 after the cleaning audit (see `exploration-findings.md`, entry of the same date, for the evidence behind each change and the list of earlier numbers it replaces).

Files: `deidScholarship22.csv` … `deidScholarship26.csv`, 36 identical columns, one file per application cycle. Pipeline: `python3 run_all.py` (see README). Tables: `data/processed/students_clean.csv` (3,983 rows), `matches_clean.csv` (26,527 rows).

Every cleaning rule with its threshold and row count is in `CLEANING.md`, regenerated on every run. This file explains why the rules exist.

## Grain
- One raw row = one (student × process). NOT one row per student.
- Each student has one `YYYY GWCF Scholarship Application` row (the general application; carries all applicant fields) plus one row per named scholarship they were matched to.
- Raw rows per file: 4,083 / 4,699 / 7,328 / 7,514 / 8,452.
- Students who submitted a general application: **718 / 724 / 849 / 822 / 870**. Matches per student: 4.6 / 5.4 / 7.3 / 8.1 / 7.2. Row growth is more matches per student, not more applicants.
- Student key `(year, fake_first, fake_last)`. There is no applicant ID. Seven students have two general rows: one name collision (two different "Xai Amdur" in 2025, flagged `id_collision`, matches cannot be separated), five resubmissions with different answers (`general_rows_differ`; e.g. one student reports income of $510,000 on one row and $300,000 on the other), one identical resubmission. The most-complete row is kept.
- Junk: 2 rows named "Show the Debugger Trace Report" (platform artifact), 2 with no process name, 6 exact duplicates. Dropped in load.

## Rows in the wrong year's file (fixed in load)
The 2024 export contains 253 rows that belong to other cycles, each an exact second copy of a row in its own year's file:
- 129 general-application rows named `2025 GWCF Scholarship Application` (128 students). Every applicant field on them is identical to the same student's row in the 2025 file.
- 123 rows of three funds labeled 2025 (Carrick, Burgholzer, Hugo): same students, same statuses, same amounts as in the 2025 file.
- 1 award labeled 2023 (Debbie Anne Johnson), identical to the row in the 2023 file.

Consequences of leaving them in, all now removed: 2024 had 976 students instead of 849; $26,000 of awards were counted in two years; 2024 looked like a "transition year" with applicant fields for 13% of students, when in fact **2024 has no applicant fields at all**; 128 students looked like 2024→2025 repeat applicants.

Rule: a row whose process name carries a cycle year different from its file's year, and whose (student, process name) also exists in that cycle's own file, is dropped. An invariant in `checks.py` fails the run if a misfiled row survives.

## Repeated student × fund rows (fixed in load)
54 match rows were a second row for the same student, same fund, same cycle: each resubmitted general application spawns its own set of matches, and one fund (John N. Engelsted 2026) has two rows per applicant. They inflated `n_matched` for those students (one student showed 28 matches; the real number is 16). One row is kept per student × fund × cycle, the one furthest along. No pair had two awards, so no dollars change.

## Which years have which data
- 2022, 2023, 2024: no applicant fields (demographics, GPA, income, school 100% blank). Names, process, status, award amount, and college attending for 30–40% of winners.
- 2025, 2026: full applicant fields. Applicant fields are copied onto every match row, so never count demographics from raw rows — use `students`.
- 2025 is missing two things 2026 has: `residence_zip_code` is 100% blank in 2025, and the free-text high school name (`high_school_name_other`) is 100% blank in 2025. So zip-level work (ACS merge) is 2026 only, and the 37 students who chose "Other" as their high school in 2025 have no school name at all. In 2026 all 72 "Other" students typed one.
- 2026: 1,084 abandoned general-application drafts (`request_status == "Application Draft"`), dropped. A further 158 fund-specific rows are drafts belonging to students who did submit the general application; they left that fund's own application unfinished, so they are not counted as matches.

## Awards made outside the general application (2022–24)
45 / 42 / 47 students per year have exactly one row, an awarded one, and no general-application row (mostly Middlesex Savings Charitable Foundation). They never applied through the general application; they are awards made by another route. They stay in `matches` (flag `has_general_app = False`) so dollars are complete, and are never in `students`.

This matters for any award rate. There are two populations and they must not be mixed:

| | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| general applicants | 718 | 724 | 849 | 822 | 870 |
| of whom awarded | 172 | 193 | 179 | 174 | 175 |
| **award rate** | **24.0%** | **26.7%** | **21.1%** | **21.2%** | **20.1%** |
| awardees with no general application | 45 | 42 | 47 | 0 | 0 |
| all awardees | 217 | 235 | 226 | 174 | 175 |

## Structural missingness (not data quality problems)
- `ap_courses`, `your_sat_score`: asked of high-school seniors only (100% blank for college students).
- `class_rank`: 57% blank, and there is no class size, so a rank cannot be turned into a percentile.
- `college_university_attending`, `major`, `out_of_pocket_costs`: filled ONLY for award winners. These are post-award follow-up fields. `out_of_pocket_costs` has selection bias (winners only), 13 zeros, one value of $25.

## Status and awards
- `request_status` is a workflow stage whose vocabulary changes by year ("Denied", "Closed", "Application Complete", "Application Submitted" all mean not awarded). Not an outcome variable.
- Award flag: `amount_awarded` is non-blank. Four awards in 2022–24 have an amount of exactly $0 (`award_zero`); they carry award statuses and are counted as awards. Ask client whether these were declined.
- Award dollars by year: $634K / $551K / $428K / $895K / $1.36M. Awards: 253 / 261 / 230 / 185 / 198. Median award $1,500 / $1,600 / $1,000 / $4,000 / $4,000.
- The change to fewer, larger awards happens in 2025. Matches per student jump a year earlier, in 2024. The award rate among general applicants moves from about 25% (2022–23) to about 21% (2024–26).
- Largest single fund's share of the year: 15% / 13% / 11% / 10% / 31%. 2026: Becker Scholarship (new that year) = 9 awards, $418K, max $104K. Confirm with client whether these are multi-year commitments before reporting dollar trends.
- **The 2026 cycle looks finished.** 120 of 124 funds have made at least one award; the four that have not account for 26 match rows. Only 4 match rows in 2026 say "Denied", but that is vocabulary: losing rows sit at "Application Submitted".
- 2026 has a status no other year has: 351 match rows across 103 funds at "Evaluations Assigned" with no award (`eval_stage`). That is three or four per fund, which looks like a shortlist that went to evaluators. 354 of 870 students reached evaluation or an award at one or more funds. Meaning unconfirmed; if the client confirms it, 2026 has an observable middle stage between matching and award.
- Repeat awards (same name wins the same fund in consecutive cycles): 4 / 1 / 5 / 6 in 2023–26, $1K–$10K a year. Renewals are not a material part of the award data. Six of the ten college students who won in 2026 are repeat winners of the same fund.
- Funds: 156 after stripping the year and "NEXT AWARD 2029" / "AWARD AGAIN in 2027" suffixes from `process_name` and applying `crosswalks/fund_names.csv` (three renames: Harold R. Jensen, Greg's Grant, Charles Hugo → Charles & Louise Hugo). Some funds do not award every cycle (`multi_year_fund`, 149 rows).
- A few funds match almost everyone, and which funds do changes by year: Joseph F. and Claire L. Halvey is matched to 667 of 870 students in 2026 for one $900 award (it had no matches in 2024 or 2025); Robert Thomson goes from 1 match a year to 345; Harold R. Jensen from 485 (2025) to 139 (2026). `n_matched` counts each of these the same as a match to a fund with six applicants.

## Names across years
- 71 names appear in two cycles and 15 in three (116 cross-year pairs). From the name frequencies in the data, about 9 pairs would occur by chance, so roughly 7% of cross-year matches may be coincidences.
- The 30 names in both 2025 and 2026: 28 report the same high school, 30 the same town and gender, 28 are exactly one year older. Pseudonyms are stable. Still worth confirming with the client.
- `person_years`, `prior_applicant`, `prior_award` link cycles by name. 79 student-years in 2025–26 are repeat applicants; 60% of them won an award in an earlier cycle and almost all are now college students. Cluster on (fake_first, fake_last) in any pooled model.

## Data quality (2025–26 applicant fields, 1,692 students)
- Blanks are a single space `" "`, not empty — must be treated as NA on read.
- Zip codes lost their leading zero (842 of 870 in 2026 are 4 digits). `zip5` is the padded version. 2025 has no zips.
- Nearly all applicants are Massachusetts residents. 37 are out of state; they are matched to almost nothing (mean 0.4 funds) and make up 22 of the 53 zero-match students in 2026.
- Every dropdown has an `_other` free-text twin, coalesced in clean.py (`high_school`, `town`, `state`, `major_intended`). Spelling variants are merged by hand-edited crosswalks (`school_names.csv`, `town_names.csv`, `state_names.csv`).
- `college_attending` (winners): the export joins one entry per award follow-up with ";", so "Boston College; Boston College" was being counted as a different college from "Boston College". 208 students had a repeated entry; 17 name more than one distinct college (first kept, `college_attending_flag = multiple_named`). 148 distinct colleges after cleaning, down from 201.
- Multi-select fields (`race_ethnicity` 104 students, `public_benefits` 70) are semicolon-delimited.
- Scores: 2 SATs out of range, one ACT of 43, 18 students with more than 20 AP courses (values from 81 to 495, set to NA).
- Small cells: 2026 has 4 transgender and 1 intersex applicants, 4 schools with one student. Suppress cells < 5 in any shared output (`SMALL_CELL` in config).

### Income (AGI)
Self-reported. Median $140,000 among kept values; $110,000 for winners, $150,000 for non-winners. 47% of values are round thousands.

`agi` is NA below $1,000. `agi_flag` says why:

| flag | n | treatment | award rate | reports a benefit |
|---|---|---|---|---|
| `ok` | 1,564 | kept | 20.9% | 14% |
| `low_kept` ($1,000–$9,999) | 27 | kept | 22.2% | 48% |
| `high_kept` (> $500,000) | 46 | kept | 10.9% | 2% |
| `zero_benefits` (AGI 0, reports SNAP/Medicaid/SSI/WIC/TANF) | 18 | NA | 27.8% | 100% |
| `zero_no_benefits` (AGI 0, no benefit) | 22 | NA | 22.7% | 0% |
| `sub_1k` ($4 to $600) | 14 | NA | 7.1% | 43% |
| `negative` | 1 | NA | — | — |

- The 55 students set to NA are not a random slice: 24 of them are low-income by the benefits question. But their award rate (about 25% for the zeros) is the same as kept students below $50,000 (27%), so dropping them does not create the income gradient. `agi_low_income` (benefit reported, or AGI below $50,000) keeps them: low-income 26.4% vs others 18.9% with all students, 26.5% vs 19.0% with AGI-kept students only.
- `sub_1k` cannot be rescued as "entered in thousands": several report SNAP, and ×1,000 would give them $262K–$535K.
- `low_kept` matters more than its size suggests. On a log scale $2,000 is as far below the median as $10 million is above it. Those 27 students win at 22%, about average, so they pull the fitted slope toward zero. See the sensitivity table in the findings log.
- `benefits_income_conflict`: 15 students report a means-tested benefit and income above $150,000 (one reports $1.87M). Flag only.
- Household size: 5 zeros, a 41 and a 52 set to NA. `household_members_currently_in_college`: 7 exceed household size, set to NA. **Do not use this field to adjust need yet.** 231 HS seniors answer 0 and 897 answer 1 for what is the same situation, so students disagree on whether to count themselves.

### GPA
The export does not record the scale, and the audit found three separate problems, not one.

1. **Weighted vs unweighted varies by student, not just by school.** 36 of 37 schools with 15+ senior applicants have students on both sides of 4.0. A GPA at or below 4.0 does not show the student reported unweighted (a weighted GPA with few AP courses is also below 4.0), so individual students cannot be classified from the data.
2. **Exactly 4.00 is heaped.** 208 of 1,528 seniors (14%) report exactly 4.00, and it is concentrated: Nipmuc 76%, Narragansett 75%, David Prouty 69%, Blackstone Valley 67%, Sutton 55%, Bay Path 35%, Wachusett 34%, Leicester 28%. Three quarters of a school's applicants cannot all hold the same GPA. At those schools GPA cannot rank students under any normalization. One hypothesis for the client: these schools grade on a 100-point scale and students convert anything in the 90s to "4.0".
3. **The inferred scale rests on a few students.** `gpa_scale` is set from the school's maximum. At 8 schools (307 students) fewer than 20% of applicants are above 4.0 yet the scale is inferred as 5. Leominster: 50 of 54 report 4.0 or below, one student reports 5.00, so every Leominster 4.0 becomes 80/100.

Columns (see `normalize_gpa`):
- `gpa_c`: reported GPA, NA if 0 or above 7.
- `gpa_scale` / `gpa_scale_flag`: scale inferred per school from its max observed GPA among HS seniors (schools with ≥15). Small schools and students with no school named: 4.0 unless the student's own GPA exceeds it. Non-seniors: 4.0 (`not_hs_assumed_4`).
- `gpa_100`: `gpa_c / gpa_scale × 100`. **Do not rank schools with it** (Spearman 0.42 against the raw-GPA school ranking), and given point 3 do not treat it as comparable across schools.
- `gpa_pct_school`: percentile among HS-senior applicants from the same school (≥15, 37 schools, 1,249 students). No scale assumption. Preferred for models, with the caveat in point 2.

Two bugs fixed on 2026-10-01: college students report a college GPA but carry their old high school's name, and were being ranked inside that high school and divided by its weighted scale (123 students); and the 24 seniors whose school is "Other" with no name were being ranked against each other as if "Other" were one school.

The income result does not depend on any of this: the AGI odds ratio per doubling is 0.75 under raw GPA, `gpa_100` and the percentile (n=1,212), 0.77 with GPA capped at 4.0 (n=1,485), and 0.82 with no GPA control at all.

## Open questions for client / instructor
See `client-questions.md`. Resolved from the data on 2026-10-01: why the 2024 file contains funds labeled 2025 (export duplication, not a labeling convention), and what the students with no general-application row are (awards made outside the general application).
