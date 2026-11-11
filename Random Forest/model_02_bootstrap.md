# The proper bootstrap: out-of-sample uncertainty with refitting

Script: `model_02_bootstrap.py` · tables `tables/m02_*.csv` (replicates in `m02_replicates_person_*.csv.gz`) · figure `figures/m02_bootstrap.png` · 2026-11-10.
Run from the repo root: `python "Random Forest/model_02_bootstrap.py"` (about 3 minutes).

**Significance:** α = 0.05, two-sided, family-wise, Holm within each family (the folder's rule). Families here: comparisons against the base rate (3), drop-one comparisons (4), all four vs only matches (1).

## 1. Why a new bootstrap

The bootstrap in `model_01_methods.md` §10 held the 2025 fit fixed and resampled only the 2026 test students. That captures one source of uncertainty (which students happened to be in the test set) and ignores the other (which students happened to be in the training set, and so what coefficients were fitted). Its intervals were too narrow.

## 2. Design

One replicate:

1. Draw people with replacement from all 1,575 people in the sample. A person brings **all** their rows: the 27 who applied in both years bring a 2025 row and a 2026 row. Keeping each person whole keeps the link between their training row and their test row, so the repeat-applicant structure is reproduced in every replicate.
2. The drawn 2025 rows are the training set (714–838 rows across replicates) and the drawn 2026 rows the test set (760–887).
3. Refit every model on the training set and score it on the test set: Brier, Brier skill score (against the training set's award rate), AUC.
4. Record each model's scores, and the **paired** differences between models on the same resampled students.

$B = 2{,}000$ replicates. 95% percentile intervals. For a difference $\Delta^{*}_b$ (replicate $b$), the two-sided bootstrap $p$-value is

$$
p = 2\min\Big(\tfrac{1}{B}\textstyle\sum_b \mathbf{1}[\Delta^{*}_b > 0],\ \tfrac{1}{B}\sum_b \mathbf{1}[\Delta^{*}_b < 0]\Big),
$$

floored at $1/B$, then Holm-adjusted within each family.

Run twice: on all students, and on students with 1+ match (the 75 zero-match students won nothing, by construction, and are free points for any model).

**Two comparisons alongside:**

- **The old bootstrap** (fit fixed, test students resampled), on the same models, to show how much it understated.
- **A town-level cluster bootstrap**, as a sensitivity check for geographic dependence: town-restricted funds would make students in the same town win or lose together, which the person bootstrap treats as independent. Towns are drawn whole. Worcester is one town holding 23% of the sample, so a plain town bootstrap draws no Worcester at all in about $(125/126)^{126} \approx 37\%$ of replicates; the Worcester column is then all zeros and the models can't be fit. (The first run failed 373 of 1,000 times for exactly this reason; dropping those replicates would have biased the result.) So the town bootstrap is **stratified**: Worcester is its own stratum, resampled by person, and the other 125 towns are resampled as clusters. $B = 1{,}000$.

## 3. Each model on 2026

Trained on 2025, scored on 2026, 95% person-bootstrap intervals.

**All students** (test n = 827):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1626 | 0 | 0.50 |
| only AGI | 0.1614 | 0.008 (−0.020 to 0.027) | 0.60 (0.56–0.65) |
| only Worcester | 0.1585 | 0.026 (0.005 to 0.047) | 0.58 (0.55–0.62) |
| only matches | 0.1466 | 0.099 (0.061 to 0.138) | 0.72 (0.67–0.76) |
| **all four** | **0.1450** | **0.108 (0.060 to 0.150)** | **0.72 (0.67–0.76)** |

**1+ match** (test n = 777):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1702 | 0 | 0.50 |
| only AGI | 0.1684 | 0.010 (−0.018 to 0.030) | 0.61 (0.56–0.65) |
| only matches | 0.1558 | 0.085 (0.047 to 0.123) | 0.70 (0.65–0.74) |
| **all four** | **0.1542** | **0.094 (0.043 to 0.133)** | **0.70 (0.65–0.74)** |

The skill intervals are wide: 0.06 to 0.15 for the full model. One test year of 827 students pins the model's out-of-sample skill down only to within about ±0.045.

## 4. Paired differences: which comparisons hold up

Difference in 2026 Brier, first model minus second; positive means the second model is better. All students:

| family | comparison | Δ Brier | 95% CI | $p_{\text{Holm}}$ | significant |
|---|---|---|---|---|---|
| vs base rate | base rate − all four | 0.0176 | 0.0098 to 0.0247 | 0.002 | yes |
| vs base rate | base rate − only matches | 0.0161 | 0.0098 to 0.0229 | 0.002 | yes |
| vs base rate | base rate − only AGI | 0.0013 | −0.0032 to 0.0045 | 0.49 | no |
| drop one | without matches − all four | 0.0133 | 0.0077 to 0.0193 | 0.002 | yes |
| drop one | without AGI − all four | 0.0016 | −0.0022 to 0.0044 | 1 | no |
| drop one | without Worcester − all four | 0.0002 | −0.0028 to 0.0019 | 1 | no |
| drop one | without woman − all four | −0.0000 | −0.0018 to 0.0009 | 1 | no |
| — | only matches − all four | 0.0016 | −0.0032 to 0.0044 | 0.57 | no |

The 1+ match sample gives the same pattern and the same significance calls (`m02_diffs_1plus.csv`). The town bootstrap does too (`m02_diffs_all.csv`, rows "town (refit)").

What this says:

- **Matches is the only predictor with out-of-sample value we can detect.** The full model beats the base rate, and so does matches alone, by about the same amount.
- **AGI, Worcester and gender together add nothing detectable beyond matches.** The full model beats matches alone by 0.0016 in Brier, with an interval from −0.003 to +0.004 ($p$ = 0.57).
- **AGI alone doesn't beat the base rate on Brier** ($p$ = 0.49), although its AUC interval (0.56–0.65) excludes 0.5. It ranks students a little better than chance but moves their probabilities too little to matter for Brier. In-sample AGI is strongly significant (`model_01_methods.md` §9); the difference is between "real" and "useful for prediction from one year to the next".

## 5. How much the old bootstrap understated

Width of the 95% interval for each difference, all students (`m02_widths_all.csv`):

| comparison | old (fit fixed) | person (refit) | person ÷ old | town ÷ person |
|---|---|---|---|---|
| without matches − all four | 0.0108 | 0.0115 | 1.06 | 1.04 |
| base rate − all four | 0.0132 | 0.0149 | 1.12 | 1.03 |
| without AGI − all four | 0.0054 | 0.0065 | 1.20 | 1.00 |
| only matches − all four | 0.0057 | 0.0076 | 1.34 | 1.02 |
| without Worcester − all four | 0.0033 | 0.0047 | 1.45 | 0.94 |
| without woman − all four | 0.00006 | 0.0027 | 47 | 0.93 |

- The old intervals were **6–45% too narrow** for the comparisons that matter. No significance call changes: the old bootstrap had the same conclusions, but stated them with more certainty than the data supports.
- **Gender is the extreme case.** With the fit held fixed, dropping a coefficient of almost exactly zero changes the predictions by almost nothing, so the difference barely varies across test resamples (width 0.00006). Refitting shows that the gender coefficient itself is uncertain (2025 odds ratio 1.01, 95% CI 0.67–1.53), so the honest interval is 47 times wider. The fit-fixed bootstrap is worst exactly where a predictor is weak.
- **Town clustering adds almost nothing** (town ÷ person between 0.93 and 1.13 across all comparisons). Geographic dependence among the 125 non-Worcester towns doesn't widen the intervals, so treating students outside Worcester as independent is reasonable for this purpose. This says nothing about dependence *within* Worcester, which a single cluster cannot measure.

## 6. Check on the coefficients

Bootstrapping the 2025 fit alone (people resampled, $B = 2{,}000$) and comparing with the model's Wald intervals:

| | odds ratio | Wald 95% CI | bootstrap 95% CI |
|---|---|---|---|
| AGI (per doubling) | 0.78 | 0.68–0.90 | 0.67–0.90 |
| matches | 1.19 | 1.13–1.26 | 1.13–1.26 |
| Worcester | 0.62 | 0.37–1.04 | 0.34–1.04 |
| woman | 1.01 | 0.68–1.49 | 0.67–1.53 |

They agree closely, so the model's standard errors are trustworthy at the person level. (These are the 2025-only fit; the pooled 2025–26 numbers are in `model_01_methods.md` §8.)

## 7. The bar for the random forest

On all students, the full logistic model scores Brier 0.1450, skill 0.108 (0.060–0.150), AUC 0.72 (0.67–0.76). On 1+ match: skill 0.094, AUC 0.70.

The forest's own skill interval will be about as wide, so comparing the two intervals side by side says little. The test is the **paired** difference, forest vs logistic, on the same resampled students. Comparisons of similar models here have intervals about ±0.004 wide, so for the forest to be **shown** better its Brier would need to be roughly 0.004 lower than 0.1450, around 0.141, a skill score of about 0.13. A forest landing anywhere between 0.141 and 0.149 is a tie.

`bootstrap()` takes models as fit-and-predict functions, so the forest can be added to `MODELS` and run through the same machinery. A forest fit is much slower than a logistic one, so that run will likely use fewer replicates (500–1,000).

## 8. What this still doesn't capture

- **Students competing for the same fund's fixed awards.** A student sits in many funds' pools at once, so funds can't be resampled as clusters. The town bootstrap captures part of this (town-restricted funds), and it adds nothing; fund-wide dependence needs the match-level model.
- **Year-to-year change.** Every replicate treats 2026 students as a sample of "2026-like" applicants. If 2027 differs (another Halvey-style broad fund, say), the real error can be larger than any of these intervals. Only the year-by-year tests on 2022–26 address that.
- **Percentile intervals** are the simplest bootstrap interval. With 2,000 replicates and roughly symmetric distributions (figure, panel a), they're adequate; a bias-corrected interval would change the second decimal at most.

![](figures/m02_bootstrap.png)
