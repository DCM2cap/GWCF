# GWCF exploration — findings log

**Read the 2026-10-01 entry first.** The cleaning audit changed several descriptive numbers quoted in the two earlier entries (2024 student count, award rate by year, names across years, school counts for GPA). The earlier entries are left as written; the 10-01 entry has a table of what each number was and is. The income findings did not change.

Companion to `data-notes.md`. Each entry: date, what was looked at, what it showed, and what it does NOT show. Scripts: `src/explore_01_income.py`, `src/explore_02_geography.py`; tables in `output/tables/e0*_*.csv`, figures in `output/figures/`.

## 2026-09-22 — first pass (Q2 income, Q1 non-recipients, geography)

Scope: 2025–26 for anything using applicant fields (n≈1,640 with usable AGI after dropping ≤0 and <$1K); all five years for award/matching structure.

### Income (Q2)
- Median AGI: awarded ~$109K vs not awarded ~$150K, both years. 10th percentile ~$30–40K for both.
- Award rate by AGI: flat ~23–29% up to $150K, then 16–17% (150–250K), 11% (250K+). A step, not a gradient — possibly fund income caps. Ask client.
- Dollar share: <$50K = 16% of applicants, 25–28% of dollars. $250K+ = 15% of applicants, 3–5% of dollars.
- 2025 and 2026 are indistinguishable. Q2's "over time" has no support in this data (income exists for two near-identical years only).
- Logit (any award ~ log AGI + GPA + n_matched + year), HS seniors, n=1,464: doubling AGI → ~23% lower odds; +1 GPA → ~2× odds; +1 match → +15% odds. Public benefits: no effect after AGI. Year: no effect.

### Non-recipients (Q1)
- `n_matched` is the dominant predictor. 0 matches → 0% (30–50 students/year). 11+ matches → ~40%.
- At every match count, 2024–26 award rate is below 2022–23.
- College students 10% vs HS seniors 22%.
- Field of study, Hispanic/Latino, gender: winners mirror applicants (±2pp). No selection on these.

### Geography (explore_02)
- Town: Worcester 31–34% vs suburbs 5–20%. Entirely a matching effect: Worcester students matched to ~13 funds vs ~7 elsewhere; conditional on n_matched, Worcester dummy is negative (OR 0.59). Income effect is the same size inside and outside Worcester.
- Town-level award rate tracks mean matches per student, with three outliers: Dudley, Douglas, Spencer win at 40%+ on ~7 matches. Probably town-restricted funds with small pools — check fund eligibility.

### Fund level (2025–26)
- Most funds' winners have median AGI 0.6–0.9× their matched pool's median. Mary T. Cocaine most need-selective among large funds (0.56). Becker is the exception (1.4× — its pool is poor, median $56K; its winners median $78K).

### Working thesis (to be tested, not yet a conclusion)
Two-stage process with different drivers: Stage 1 (eligibility/matching) driven by geography and student status; Stage 2 (selection given eligibility) driven by need (AGI) and merit (GPA), not geography. Client can act on stage 1 via fund eligibility terms, stage 2 via rubrics.
Alternatives: (a) the $150K threshold as the object; (b) the 2024 regime change (more matches, fewer/larger awards).

### Caveats
Self-reported unverified AGI; GPA scales inconsistent across schools; logit is descriptive; two years of demographics.

### Next
1. Get fund eligibility criteria from client (geography, income cap, school, field).
2. Pull ACS median household income by `zip5` for regional comparison.
3. Repeat town analysis at school level.
4. Profile the zero-match students.
5. Look at Dudley / Douglas / Spencer funds.

## 2026-09-29 — income: matching or selection? (`explore_03_agi_channel.py`)

Scope: 2025–26 students with usable AGI (n=1,637, all statuses). Tables `output/tables/e03_*.csv`, figure `e03_rate_by_agi_within_matches.png`.

Question: the award rate falls with income (26% below $150K → 11% above $250K). Is that because high-income students are matched to fewer funds (income caps at stage 1), or because they win less often per match (stage 2)?

### Answer: selection, not matching
- Matches barely move with income. Median `n_matched` = 7 in every bin from $50K up; mean 8.5 (<$50K) → 7.1 ($250K+); zero-match rate flat at 4–6%. Income caps at the matching stage cannot explain the award-rate gap.
- Within a match stratum the income gradient persists. 11+ matches: 44% / 41% / 47% / 19% / 26% across the five AGI bins (n = 95/87/76/95/34). 8–10 matches: 35/33/28/24/16. Same pattern for HS seniors only.
- Decomposition: if each AGI bin faced the pooled per-stratum award rates (i.e. only match counts differed), predicted rates would run 22% → 19%. Actual: 26% → 11%. Of the 15-point gap between <$50K and $250K+, matching accounts for ~3 points; ~12 points arise after matching.
- Direction holds outside Worcester (11+: 62/33/57/17/22). Inside Worcester cells are 6–82 and too noisy to read separately.

### It is a gradient, not a step at $150K
The 5-bin table made it look like a cliff at $150K. At $25K bins it is flat ~25–29% up to $125K, then declines steadily: 22% (125–150K), 21%, 16%, 13%, 11% (225–250K), ~8% above $300K. Mean matches are flat across all of these (7.2–8.6). The earlier "possibly fund income caps" reading in the 09-22 entry is not supported. Do not report a $150K threshold.

### Heaping in reported AGI
47% of AGIs are round thousands, 25% round ten-thousands. The single most common values are exactly $150,000 (45 students) and $200,000 (44). Any bin edge at a round number puts a heap on one side arbitrarily (`pd.cut` is right-closed, so $150,000 lands in 100–150K). Use bins with edges at non-round values, or report a smoothed curve, before showing this to the client.

### What this does not tell us
- Whether the selection-stage income effect is a written rubric, an unwritten committee norm, or per-fund income rules applied at award time rather than at matching. Client question #3 (who decides, is there a rubric) is now the key one for Q2. Question #1 (how matching works) matters less for income than it does for geography.
- AGI is self-reported and unverified; the heaping is consistent with people entering a guess. Client question #4.
- 34 students in the $250K+ / 11+ cell; don't read the 26% as a rebound.

### Working thesis, updated
Geography acts at stage 1 (matching); income acts at stage 2 (selection). Both halves of the two-stage picture now have direct support, but the mechanism behind stage 2 (rule vs judgment) is unknown until the client answers.

### Next
1. Client questions #3 and #4 are now the priority for the AGI question, alongside #1 and #2 for geography.
2. Redo the AGI curve with non-round bin edges (or a loess on log AGI) and a sensitivity check that drops exact-round-number reporters.
3. Fund-level: for the 10 largest funds, award rate by AGI bin within the fund's own matched pool. If a few funds carry the whole income gradient, that points to fund rules; if it's diffuse, that points to committee norms.

## 2026-09-29 — GPA normalization and whether it matters (`clean.py::normalize_gpa`, `explore_03` §7)

The group proposed rescaling GPA to 100 (×25 on a 4-point scale, ×20 on a 5-point). The export doesn't record the scale, and school maxima run continuously from 4.0 to 7.0, so there is no 4-vs-5 partition to apply. Implemented instead: per-school inferred scale (`gpa_scale`), the resulting `gpa_100`, and a scale-free within-school percentile (`gpa_pct_school`). `GPA_MAX` raised 5.0 → 7.0 so Medway/St. Paul GPAs above 5 are kept (23 students recovered).

- **The income effect is robust to the merit control.** HS seniors, identical n=1,276: AGI odds ratio per doubling = 0.748 (raw), 0.749 (`gpa_100`), 0.748 (percentile). GPA OR per SD ≈ 1.42–1.46 under all three. Nothing about Q2 depends on this choice.
- **School comparisons are not robust.** Ranking schools by median `gpa_100` vs median raw GPA: Spearman 0.58 across 26 schools with ≥20 applicants. Shrewsbury (highest raw median, 4.5) drops to 74.7/100 because its max 5.2 implies a 6-point scale. Any Q3 statement about "which schools" must use `gpa_pct_school` or raw within-school rank, never `gpa_100`.
- Earlier logit "+1 GPA ≈ 2× odds" is now 1.83× on the wider raw scale — another reason to quote per-SD or per-percentile effects rather than per-point.
- School names: 16 free-text spelling variants merged via `crosswalks/school_names.csv` (Marianapolis ×5, St./Saint Paul, etc.). 127 distinct schools after; the 39 with ≥15 applicants cover 1,551 of 1,817 GPAs.

Still a client question (#11): is GPA entered weighted or unweighted, and does the form say which? Until answered, `gpa_scale_flag` tells you which students' scale is inferred vs assumed.

## 2026-10-01 — cleaning audit (`load.py`, `clean.py`, `checks.py`, `explore_04_cleaning_sensitivity.py`)

Scope: every cleaning rule and every structural assumption in `data-notes.md` was rechecked against the raw files. New diagnostics are in `output/tables/checks_processed_*.csv`; the sensitivity of the income result to each choice is in `output/tables/e04_*.csv`. Rules and row counts: `CLEANING.md`.

### What was wrong and is now fixed

1. **The 2024 file contained 253 rows from other cycles.** 129 general applications named "2025 GWCF Scholarship Application", 123 rows of three funds labeled 2025, one 2023 award. Each is an identical copy of a row in its own year's file. They are now dropped in load. This was client question 9; the data answers it.
2. **54 repeated student × fund rows** (resubmissions spawn a second set of matches). `n_matched` was overstated for 16 students, by up to 12.
3. **College students were ranked inside their old high school.** They report a college GPA, so 123 college GPAs sat in high-school distributions and were divided by high-school weighted scales. GPA normalization now uses HS seniors only.
4. **"Other" was treated as a school.** 24 seniors with no school named were ranked against each other.
5. **`college_attending` was fragmented.** "Boston College; Boston College" counted as its own college. 201 distinct values → 148. Matters for client question 3 (where winners attend).
6. **Two fund names were split.** "George W. Hanson … 2025- NEXT AWARD in 2029" kept its "2025"; "Charles Hugo" (2022) and "Charles & Louise Hugo" (2023+) were separate funds. 158 funds → 156.
7. Spelling variants in `state` (3) and `town` (10) merged by crosswalk.

### Earlier numbers this replaces

| statement in earlier entries / notes | was | is |
|---|---|---|
| students in 2024 | 976 | 849 |
| 2024 applicant fields | "87% blank, 128 students with data" | none; the 128 were 2025 applicants |
| 2024 award dollars | $454K | $428K |
| award rate by year | 30 / 32 / 24 / 21 / 20% | 24.0 / 26.7 / 21.1 / 21.2 / 20.1% |
| names appearing in 2 and 3 years | 190 and 19 | 71 and 15 |
| students with two general rows | 9 | 7 |
| schools with a within-school GPA percentile | 39 (1,551 students) | 37 (1,249 HS seniors) |
| school ranking, raw GPA vs `gpa_100` (Spearman) | 0.58 | 0.42 |
| "Other" as most common high school | 109, a third untyped | 37 in 2025 (free text not exported that year), 72 in 2026 (all typed) |
| AGI below $1,000 | 41 + 16 | 41 + 14 |

The old award-rate series divided all awardees, including 45 / 42 / 47 per year who never filed a general application, by general applicants only. On a consistent basis the fall is from about 25% to about 21%, not from 30% to 20%, and the 2024 dip to "19%" was the duplicated students in the denominator.

### What did not change: the income result

| variant | n | AGI odds ratio per doubling | 95% CI |
|---|---|---|---|
| baseline (HS seniors, log AGI + GPA + matches + year) | 1,485 | 0.77 | 0.70–0.85 |
| standard errors clustered by person | 1,485 | 0.77 | 0.70–0.85 |
| drop collision and inconsistent resubmissions | 1,479 | 0.77 | 0.70–0.85 |
| drop repeat applicants | 1,480 | 0.77 | 0.70–0.86 |
| drop AGI above $500,000 | 1,440 | 0.77 | 0.70–0.86 |
| drop benefits/income conflicts | 1,474 | 0.78 | 0.70–0.86 |
| drop AGI reported as a round $10,000 | 1,126 | 0.79 | 0.71–0.88 |
| GPA capped at 4.0 | 1,485 | 0.77 | 0.70–0.85 |
| no GPA control | 1,485 | 0.82 | 0.74–0.90 |
| **drop AGI $1,000–$9,999** | 1,458 | **0.71** | 0.63–0.80 |
| schools with a GPA percentile only | 1,212 | 0.75 | 0.67–0.83 |
| small schools / no school named only | 273 | 0.92 | 0.71–1.19 |

- The direction and rough size hold under every choice. Quote 0.77 (all HS seniors); the 0.75 in the 09-29 entry is the 1,212-student subsample.
- The one choice that moves it is 27 students reporting $1,000–$9,999. They win at 22%, about average, and on a log scale they sit as far from the median as a $10M household. Dropping them steepens the gradient to 0.71. A log-linear income term is the wrong shape at the bottom; the 09-29 finding that the rate is flat up to about $125K and then falls says the same thing. Next model should use a spline or bins, not log AGI.
- Among the 273 seniors from small schools or with no school named, the income effect is weaker and not distinguishable from zero. They are matched to fewer funds (5.8 vs 8.7) and 10% are out of state. Underpowered, but worth knowing the result is carried by the 37 large schools.

### Questions from the 10-01 list, answered

- **Is 2026 a finished cycle?** Yes as far as the data shows. 120 of 124 funds have awarded; the other four have 26 match rows between them. 2025 had 11 funds with no award. The 2025-vs-2026 comparison is not distorted by an early export.
- **Renewals?** Not material. Same name winning the same fund in consecutive years: 6 awards and $10,390 in 2026, 5 and $5,000 in 2025.
- **The dropped AGIs?** 40 zeros, of whom 18 report a means-tested benefit. Their award rate (25%) matches kept students under $50K (27%). A need indicator that keeps them (`agi_low_income`) gives 26.4% vs 18.9%, against 26.5% vs 19.0% without them. Dropping them does not bias the gradient.
- **Name stability?** 116 cross-year matches against 9 expected by chance. Of the 30 names in both 2025 and 2026, 28 keep the same high school and 28 are one year older. Stable.
- **Repeat applicants treated as independent?** Only 79 student-years in 2025–26. Clustering changes nothing. They are a distinct group though: 60% had won before, nearly all are now college students.
- **Mixed GPA reporting within school?** Present, and worse than expected. See `data-notes.md` § GPA: 14% of seniors report exactly 4.00, concentrated in eight schools where 28–76% of applicants report it.

### New, not yet used

- `eval_stage`: 351 match rows in 2026 sit at "Evaluations Assigned" with no award, three or four per fund across 103 funds. If that is a shortlist, 2026 has three observable stages (matched → evaluated → awarded) and the income question can be asked at each. 354 of 870 students reached evaluation or an award. Needs the client to confirm what the status means.
- `n_matched` is dominated by a few broad funds whose reach changes by year (Halvey: 667 matches in 2026, none in 2025). A match to Halvey is a 1-in-667 chance. This strengthens the case for a match-level model with fund fixed effects before reporting "selection, not matching" to the client.
- Out-of-state applicants (37) are matched to almost nothing and are 22 of the 53 zero-match students in 2026. Part of client question 1 is simply people outside the service area applying.

### Still open (analysis, not cleaning)
1. Match-level model with fund fixed effects, standard errors clustered by student.
2. Income relative to household size (household size is usable; members-in-college is not until the client says whether applicants count themselves).
3. Dollars conditional on winning, with and without Becker.
4. Replace log AGI with a spline or bins.
5. ACS income by zip: 2026 only, since 2025 has no zips.

## 2026-10-06 — figure audit (`docs/figure-rationale.md`)

Every figure was re-derived and its title checked against its own data. Full reasoning per figure, and the change log, is in `figure-rationale.md`. Findings that changed or sharpened:

- **The income effect at selection is concentrated among well-matched students.** With 50K bins centred on round numbers (so AGI heaps fall mid-bin) and 95% intervals: students with 8+ matches win at ~40–44% below $125K and 16–19% above $175K; students with 1–7 matches win at 5–16% at every income with no clear slope. Earlier wording ("holding matches fixed, the gradient persists") was true on average but hid this. Unresolved: need weighed only once a student is competitive, or simply no room for a gradient at low rates.
- **No individual fund is shown to select on need.** Permutation bands (random winners drawn from each fund's own pool): only 3 of 31 funds fall outside, all small. Mary T. Cocaine (0.56) is inside its band, so the 09-22 "most need-selective" note is withdrawn. But 25 of 31 funds have winners poorer than their pool (sign test p = 0.001). The tilt is diffuse across committees, which leans toward shared norms or rubric over a few funds with income rules (09-29 next step 3). Funds share students, so the sign test overstates independence somewhat.
- **The cross-year decline in award rate by match count was mostly mechanical.** Median matches went 4 → 5 → 7 → 8 → 7 with winners flat at 172–193, so fixed match-count bins lose rate by construction. Ranked within year (≥1 match): top fifth 52–56% (2022–23) → 37–40% (2024–26); middle fifth 24–28% → 19–21%; others roughly flat. The real change is that the best-matched students win less often. Candidate causes: broad low-odds funds (Halvey, Thomson, Jensen) adding matches mostly to already well-matched students; fewer, larger awards from 2025.
- **Town outliers:** only Dudley (12/27) is off the town line beyond chance (two-sided binomial, Bonferroni over 20 towns). Douglas (10/23) misses the cutoff narrowly; Spencer is not close. The 09-22 entry treated all three as outliers. Town r = 0.49 with or without Worcester, so "rises with matches," not "entirely" or "mostly."
- **Do not report a $150K threshold** (repeating 09-29). The award rate is flat to about $125K and declines steadily after. The old five-bin and within-match figures both drew the cliff; both are replaced.

## 2026-10-08 — are the figure choices driving the income result? (`explore_03` §8)

The income bins and the 8-match cutoff in the within-match figure were judgment calls made on 10-06, the cutoff after seeing the older chart. Tested here. Tables `e03_cutoff_sweep.csv`, `e03_bin_sweep_high_band.csv`.

- **Bins don't matter.** High-match band at widths 20K–60K, round or centred edges: always 40–49% in the lowest income bin, 16–17% in the highest.
- **The upper-band effect doesn't depend on the cutoff.** Award ~ log2(AGI) within band, cutoff anywhere from 4 to 12: odds ratio per doubling 0.75–0.77 for the upper band, p < 0.005 every time. Same as the full-sample model (0.77).
- **"Flat below 8 matches" is withdrawn.** Lower band: 0.92 at cutoff 8 (CI 0.78–1.08), but 0.85–0.88 and significant at cutoffs 10–12. Bin-free, 1–7 matches: 14% under $125K, 16% at $125–175K, 9% above $175K. Interaction test (slope differs by band, cutoff 8): OR 0.84, p = 0.078.
- Corrected wording for the 10-06 entry's first bullet: the gradient is **clearest** among well-matched students. Whether it is genuinely weaker below that, or just harder to see at award rates near 10%, is not established. On the odds scale the two bands are not distinguishable at conventional levels.

## 2026-10-20 — what else moves with income? (`explore_05_agi_correlates.py`)

Built for the progress-report talking points (`docs/talking-points.md`). Tables `e05_*.csv`.

- **Income vs GPA:** positive. Spearman 0.20 with raw GPA (n = 1,485 HS seniors), 0.17 with within-school percentile. Higher-income applicants have better grades yet win less, so the income gradient runs against merit, not through it.
- **Award size:** among winners, median award $4,000–5,200 below $150K vs $1,950 (150–250K) and $1,275 (250K+). Unchanged without Becker. Dollars per applicant $2,065 (<$50K) vs $377 (250K+). Spearman AGI vs dollars among winners −0.21.
- **2026 stages:** treating "Evaluations Assigned" or an award as reaching a shortlist, 50–52% of students under $150K reach it vs 39% (150–250K) and 26% (250K+). Per doubling of AGI, given matches: shortlist OR 0.83 (0.74–0.94, p = 0.003); award given shortlisted OR 0.91 (0.77–1.08, p = 0.28). In 2026 the income gap opens at the shortlist. Depends on the status meaning a shortlist (client question 7).
- **Household size:** income per person fits slightly worse than raw income (AIC 1393 vs 1389); household size adds nothing given raw AGI (OR 0.95 per doubling, p = 0.74). Awards track raw income.
- **Benefits vs income:** median AGI $45K with a benefit vs $151K without. Self-reported AGI is internally consistent, apart from 15 conflicts.
- **College students:** 2.7 matches vs 8.1 for HS seniors; award rate 11% vs 22%. Given income and matches, OR 1.15 (p = 0.63). A matching effect, like geography.
- **Groups scanned (same model: income, matches, GPA, year), each vs everyone else:**
  - White: OR 1.40 (p = 0.03)
  - Hispanic: 0.60 (p = 0.02)
  - Asian: 0.70 (p = 0.16)
  - Black: 0.78 (p = 0.25)
  - Two or more: 1.25
  - Prefer not to respond: 0.49 (p = 0.03)
  - Women: 0.92

  None passes Bonferroni for 7 groups (Hispanic 0.12, White 0.18). Hispanic robustness: 0.51–0.80 across 12 variants, not significant in 2026 alone (0.67) or outside Worcester (0.80). Treat as a pattern to investigate, not a finding. Candidate explanations: citizenship or residency requirements on some funds, which funds students are matched to, unobserved essays or recommendations.
