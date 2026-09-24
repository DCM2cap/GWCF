# GWCF scholarship data — structure and caveats

Files: `deidScholarship22.csv` … `deidScholarship26.csv`, 36 identical columns, one file per application cycle. Pipeline: `python3 run_all.py` (see README). Tables: `data/processed/students_clean.csv`, `matches_clean.csv`.

## Grain
- One row = one (student × process). NOT one row per student.
- Each student has one `YYYY GWCF Scholarship Application` row (the general app; carries all applicant fields) plus one row per named scholarship they were matched to.
- Rows per year: 4083 / 4699 / 7328 / 7514 / 8452. Submitted students per year: 718 / 724 / 976 / 822 / 870. Row growth is more matches per student (4.7 → 7.5), not more applicants.
- 2022–24: ~45 student-years per year (~6%) have match rows but no general-application row. They are in `matches` but not `students`. Ask client why.
- Student key `(year, fake_first, fake_last)` is NOT strictly unique: one confirmed name collision (two different "Xai Amdur" in 2025) and ~8 resubmissions (same person, two general rows). Ask client for an anonymous applicant ID column.
- Junk: 2 rows named "Show the Debugger Trace Report" (platform artifact) and 2 with no process name. Dropped in load.

## Which years have which data
- 2022, 2023: no applicant fields at all (demographics, GPA, income, school 100% blank). Only names, process, status, award amount, college attending for ~30% of winners.
- 2024: 87% blank on applicant fields (128 students with data). Transition year; `request_status` vocabulary is also different. The 2024 file also contains three funds labeled 2025 (Carrick, Burgholzer, Hugo — 123 rows) and one labeled 2023. Ask client whether funds label by award year.
- 2025, 2026: full applicant fields (0% blank on core fields once drafts are removed). Applicant fields are also copied onto every match row, so never count demographics from raw rows — use `students`.
- 2026: 1,084 abandoned drafts (`request_status == "Application Draft"`), dropped in `students`/`matches`. Including them makes 2026 look like applications doubled and makes income look 48% missing.

## Structural missingness (not data quality problems)
- `ap_courses`, `class_rank`: asked of high-school seniors only (0% for college students).
- `college_university_attending`, `major`, `out_of_pocket_costs`: filled ONLY for award winners (100% of winners in 2025–26, 0% of non-winners). These are post-award follow-up fields. `out_of_pocket_costs` has selection bias — winners only.

## Status and awards
- `request_status` is a workflow stage whose vocabulary changes by year ("Denied", "Closed", "Application Complete", "Application Submitted" all mean not awarded). Not an outcome variable.
- Reliable award flag: `amount_awarded` is non-blank. Lines up 100% with `Follow Up(s) Assigned` / `Closed` / `Approved` statuses.
- Award dollars by year: $634K / $551K / $454K / $895K / $1.36M; 217 / 235 / 230 / 174 / 175 students awarded; median award $1,500 → $4,000 from 2025.
- Award rate (students awarded ÷ students applying): 30% / 32% / 24% / 21% / 20%. Fewer, larger awards from 2025 while matches per student nearly doubled.
- Largest single fund's share of the year: 15% / 13% / 10% / 10% / 31%. 2026: Becker Scholarship (new that year) = 9 awards, $418K, max $104K. Likely multi-year/full-tuition. Confirm with client before reporting trends.
- Funds: 158 after stripping the year and "NEXT AWARD 2029" / "AWARD AGAIN in 2027" suffixes from `process_name` and applying `crosswalks/fund_names.csv` (two renames: Harold R. Jensen, Greg's Grant). Some funds do not award every cycle (`multi_year_fund` flag, 150 rows).

## Data quality (2025–26 applicant fields, drafts removed)
- Blanks are a single space `" "`, not empty — must be treated as NA on read.
- Zip codes lost their leading zero (842/870 are 4 digits; MA zips start with 0). `zip5` is the padded version.
- 6 exact-duplicate rows; 9 students have two general rows (mostly resubmissions; one collision).
- GPA not comparable across schools: Medway HS reports on a 5+ scale (9 of 23 GPAs > 5); Algonquin 59% over 4.0 vs Wachusett 12%. Weighted/unweighted unknown per student. Use within-school rank/z-score or don't compare across schools.
- Income: 41 ≤ 0, 16 in the hundreds (likely $K), 50 over $500K, 15 report SNAP/Medicaid with income > $150K; median reported ~$135K.
- Household: 11 rows with members-in-college > household size; sizes of 0 and 52.
- Scores: 2 SATs of 0, one ACT of 43, 19 students with 20+ AP courses (max 495).
- `Other` is the most common high school (109 students); a third of those never typed the school name. Dropdowns are Worcester-centric.
- Every dropdown has an `_other` free-text twin — coalesced in clean.py (`high_school`, `town`, `state`, `major_intended`, `college_attending`).
- Multi-select fields (`race_ethnicity` 112 rows, `public_benefits` 74 rows) are semicolon-delimited.
- Small cells: 2026 has 4 transgender and 1 intersex applicants, 4 schools with one student. Suppress cells < 5 in any shared output (`SMALL_CELL` in config).
- Nearly all applicants are Massachusetts residents.

## Every cleaning rule, with rows affected: see CLEANING.md (regenerated on each run).

## Open questions for client / instructor
- Can the export include an anonymous applicant ID? Names collide and people resubmit.
- Are fake names a stable pseudonym per real person across years (190 names appear in 2 years, 19 in 3)?
- Are large 2026 Becker awards annual amounts or multi-year commitments?
- Why do ~6% of 2022–24 students have match rows but no general-application row?
- Why does the 2024 file contain funds labeled 2025?
- Is GPA weighted or unweighted, and is the scale school-specific?
- Do funds have income caps or geographic restrictions? (Explains the $150K step and the Worcester matching advantage.)
- What is `submission_status` (semicolon list of Submitted/Assigned/Complete/Draft tokens)?
- Seminar description says coding in R — confirm a Python pipeline is acceptable for deliverables.
