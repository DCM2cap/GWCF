# GWCF exploration — findings log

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
