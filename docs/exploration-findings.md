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
