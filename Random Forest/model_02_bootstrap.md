# The proper bootstrap: out-of-sample uncertainty with refitting

Script: `model_02_bootstrap.py` · tables `tables/m02_*.csv` (replicates in `m02_replicates_person_*.csv.gz`) · figure `figures/m02_bootstrap.png` · 2026-11-10.
Run from the repo root: `python "Random Forest/model_02_bootstrap.py"` (about 15 minutes).

**Significance (rule changed 2026-11-11):** α = 0.003, two-sided, family-wise, Bonferroni within each family (`testing_rules.py`); it replaces α = 0.05 with Holm and was tightened after the results had been seen. Families here: comparisons against the base rate (3), drop-one comparisons (4), all four vs only matches (1). The run was redone with **B = 10,000** replicates, because the smallest $p$ a bootstrap can report is $1/B$: with a family of 4, significance at 0.003 needs $p$ < 0.00075, which 2,000 replicates cannot show. No call changed.

## 1. Why a new bootstrap

The bootstrap in `model_01_methods.md` §10 held the 2025 fit fixed and resampled only the 2026 test students. That captures one source of uncertainty (which students happened to be in the test set) and ignores the other (which students happened to be in the training set, and so what coefficients were fitted). Its intervals were too narrow.

## 2. Design

One replicate:

1. Draw people with replacement from all 1,575 people in the sample. A person brings **all** their rows: the 27 who applied in both years bring a 2025 row and a 2026 row. Keeping each person whole keeps the link between their training row and their test row, so the repeat-applicant structure is reproduced in every replicate.
2. The drawn 2025 rows are the training set (714–838 rows across replicates) and the drawn 2026 rows the test set (760–887).
3. Refit every model on the training set and score it on the test set: Brier, Brier skill score (against the training set's award rate), AUC.
4. Record each model's scores, and the **paired** differences between models on the same resampled students.

$B = 10{,}000$ replicates. 95% percentile intervals (descriptive). For a difference $\Delta^{*}_b$ (replicate $b$), the two-sided bootstrap $p$-value is

$$
p = 2\min\Big(\tfrac{1}{B}\textstyle\sum_b \mathbf{1}[\Delta^{*}_b > 0],\ \tfrac{1}{B}\sum_b \mathbf{1}[\Delta^{*}_b < 0]\Big),
$$

floored at $1/B$, then Bonferroni-adjusted within each family ($p_{\text{adj}} = \min(1, m\,p)$).

Run twice: on all students, and on students with 1+ match (the 75 zero-match students won nothing, by construction, and are free points for any model).

**Two comparisons alongside:**

- **The old bootstrap** (fit fixed, test students resampled), on the same models, to show how much it understated.
- **A town-level cluster bootstrap**, as a sensitivity check for geographic dependence: town-restricted funds would make students in the same town win or lose together, which the person bootstrap treats as independent. Towns are drawn whole. Worcester is one town holding 23% of the sample, so a plain town bootstrap draws no Worcester at all in about $(125/126)^{126} \approx 37\%$ of replicates; the Worcester column is then all zeros and the models can't be fit. (The first run failed 373 of 1,000 times for exactly this reason; dropping those replicates would have biased the result.) So the town bootstrap is **stratified**: Worcester is its own stratum, resampled by person, and the other 125 towns are resampled as clusters. $B = 4{,}000$.

## 3. Each model on 2026

Trained on 2025, scored on 2026, 95% person-bootstrap intervals.

**All students** (test n = 827):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1626 | 0 | 0.50 |
| only AGI | 0.1614 | 0.008 (−0.022 to 0.026) | 0.60 (0.56–0.65) |
| only Worcester | 0.1585 | 0.026 (0.005 to 0.048) | 0.58 (0.55–0.62) |
| only matches | 0.1466 | 0.099 (0.061 to 0.139) | 0.72 (0.68–0.76) |
| **all four** | **0.1450** | **0.108 (0.060 to 0.149)** | **0.72 (0.67–0.76)** |

**1+ match** (test n = 777):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1702 | 0 | 0.50 |
| only AGI | 0.1684 | 0.010 (−0.018 to 0.029) | 0.61 (0.56–0.65) |
| only matches | 0.1558 | 0.085 (0.047 to 0.123) | 0.70 (0.65–0.74) |
| **all four** | **0.1542** | **0.094 (0.045 to 0.133)** | **0.70 (0.65–0.74)** |

The skill intervals are wide: 0.06 to 0.15 for the full model. One test year of 827 students pins the model's out-of-sample skill down only to within about ±0.045.

## 4. Paired differences: which comparisons hold up

Difference in 2026 Brier, first model minus second; positive means the second model is better. All students:

| family (m) | comparison | Δ Brier | 95% CI | $p_{\text{adj}}$ | significant |
|---|---|---|---|---|---|
| vs base rate (3) | base rate − all four | 0.0176 | 0.0096 to 0.0246 | 0.0003 | yes |
| vs base rate (3) | base rate − only matches | 0.0161 | 0.0098 to 0.0227 | 0.0003 | yes |
| vs base rate (3) | base rate − only AGI | 0.0013 | −0.0035 to 0.0044 | 1 | no |
| drop one (4) | without matches − all four | 0.0133 | 0.0078 to 0.0192 | 0.0004 | yes |
| drop one (4) | without AGI − all four | 0.0016 | −0.0023 to 0.0043 | 1 | no |
| drop one (4) | without Worcester − all four | 0.0002 | −0.0026 to 0.0019 | 1 | no |
| drop one (4) | without woman − all four | −0.0000 | −0.0019 to 0.0008 | 1 | no |
| (1) | only matches − all four | 0.0016 | −0.0034 to 0.0043 | 0.56 | no |

In the three significant comparisons, 1 replicate or none out of 10,000 went the other way.

The 1+ match sample gives the same pattern and the same significance calls (`m02_diffs_1plus.csv`). The town bootstrap does too (`m02_diffs_all.csv`, rows "town (refit)").

What this says:

- **Matches is the only predictor with out-of-sample value we can detect.** The full model beats the base rate, and so does matches alone, by about the same amount.
- **AGI, Worcester and gender together add nothing detectable beyond matches.** The full model beats matches alone by 0.0016 in Brier, with an interval from −0.003 to +0.004 ($p$ = 0.56).
- **AGI alone doesn't beat the base rate on Brier** (raw $p$ = 0.52), although its AUC interval (0.56–0.65) excludes 0.5. It ranks students a little better than chance but moves their probabilities too little to matter for Brier. In-sample AGI is strongly significant (`model_01_methods.md` §9); the difference is between "real" and "useful for prediction from one year to the next".

## 5. How much the old bootstrap understated

Width of the 95% interval for each difference, all students (`m02_widths_all.csv`):

| comparison | old (fit fixed) | person (refit) | person ÷ old | town ÷ person |
|---|---|---|---|---|
| without matches − all four | 0.0106 | 0.0114 | 1.08 | 1.11 |
| base rate − all four | 0.0136 | 0.0149 | 1.10 | 1.04 |
| without AGI − all four | 0.0055 | 0.0066 | 1.19 | 1.03 |
| only matches − all four | 0.0058 | 0.0076 | 1.32 | 0.99 |
| without Worcester − all four | 0.0033 | 0.0045 | 1.38 | 1.00 |
| without woman − all four | 0.00006 | 0.0027 | 49 | 0.86 |

- The old intervals were **6–38% too narrow** for the comparisons that matter. No significance call changes: the old bootstrap had the same conclusions, but stated them with more certainty than the data supports.
- **Gender is the extreme case.** With the fit held fixed, dropping a coefficient of almost exactly zero changes the predictions by almost nothing, so the difference barely varies across test resamples (width 0.00006). Refitting shows that the gender coefficient itself is uncertain (2025 odds ratio 1.01, 95% CI 0.68–1.52), so the honest interval is 49 times wider. The fit-fixed bootstrap is worst exactly where a predictor is weak.
- **Town clustering adds almost nothing** (town ÷ person between 0.86 and 1.11 across all comparisons). Geographic dependence among the 125 non-Worcester towns doesn't widen the intervals, so treating students outside Worcester as independent is reasonable for this purpose. This says nothing about dependence *within* Worcester, which a single cluster cannot measure.

## 6. Check on the coefficients

Bootstrapping the 2025 fit alone (people resampled, $B = 10{,}000$) and comparing with the model's Wald intervals:

| | odds ratio | Wald 95% CI | bootstrap 95% CI |
|---|---|---|---|
| AGI (per doubling) | 0.78 | 0.68–0.90 | 0.67–0.89 |
| matches | 1.19 | 1.13–1.26 | 1.13–1.26 |
| Worcester | 0.62 | 0.37–1.04 | 0.34–1.04 |
| woman | 1.01 | 0.68–1.49 | 0.68–1.52 |

They agree closely, so the model's standard errors are trustworthy at the person level. (These are the 2025-only fit; the pooled 2025–26 numbers are in `model_01_methods.md` §8.)

## 7. The bar for the random forest

**Superseded.** The four-predictor model is no longer the bar. `model_03_improved.md` adds an expected-awards measure, GPA and the AGI spline, and scores Brier 0.1196, skill 0.265, AUC 0.84 on the same test. That is what the forest has to beat, through the same paired bootstrap: `bootstrap()` takes models as fit-and-predict functions, so the forest can be added and run through the same machinery (with fewer replicates, since a forest fit is slow).

## 8. What this still doesn't capture

- **Students competing for the same fund's fixed awards.** A student sits in many funds' pools at once, so funds can't be resampled as clusters. The town bootstrap captures part of this (town-restricted funds), and it adds nothing; fund-wide dependence needs the match-level model.
- **Year-to-year change.** Every replicate treats 2026 students as a sample of "2026-like" applicants. If 2027 differs (another Halvey-style broad fund, say), the real error can be larger than any of these intervals. Only the year-by-year tests on 2022–26 address that.
- **Percentile intervals** are the simplest bootstrap interval. With 10,000 replicates and roughly symmetric distributions (figure, panel a), they're adequate; a bias-corrected interval would change the second decimal at most.

![](figures/m02_bootstrap.png)
