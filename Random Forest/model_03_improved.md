# The improved logistic model: AGI spline, expected awards, GPA

Script: `model_03_improved.py` · tables `tables/m03_*.csv` · figure `figures/m03_improved.png` · 2026-11-11.
Run from the repo root: `python "Random Forest/model_03_improved.py"` (about 12 minutes; most of it is the bootstrap).

**Significance rule** (`testing_rules.py`): α = 0.003, two-sided, family-wise, Bonferroni within each family of tests. Adjusted $p = \min(1, m\,p)$ for a family of $m$ tests. Confidence intervals are 95% and descriptive.

## Why this model

The four-predictor model (`model_01_methods.md`) had three problems: two predictors that weren't significant (Worcester given matches, gender), a bent AGI effect fitted with a straight line, and a match count that treats a match to a 12-student fund the same as a match to Halvey's 667. This model fixes all three, and it becomes the bar the random forest has to beat.

**Result in one line:** Brier skill on 2026 goes from 0.108 to 0.265, and AUC from 0.72 to 0.84, almost all of it from one new predictor.

## 1. New predictors

All are known before any award is made.

**Expected awards.** For student $i$ in cycle $t$, over the funds $f$ the student is matched to:

$$
\text{EA}_{i} = \sum_{f \in \text{matches}(i)} \frac{k_{f}^{\text{last}}}{n_{f,t}}
$$

where $n_{f,t}$ is the number of general applicants matched to fund $f$ this cycle (its pool), and $k_f^{\text{last}}$ is the number of awards the fund made in its most recent earlier cycle on file (2022 onward). A fund never seen before counts as 1 award, which is what the median fund makes; that applies to 7 of 123 funds in 2025 and 6 of 124 in 2026. If every fund repeated last cycle's number of awards and picked at random from its pool, EA would be the student's expected number of awards. It enters the model as $\sqrt{\text{EA}}$, the form chosen by cross-validation inside 2025.

*What it is not:* this cycle's awards ÷ pool. That version uses the outcome, including the student's own, and would leak. It looks better (single-predictor AUC 0.83) for exactly that reason.

| fifth of expected awards | n | mean EA | mean matches | award rate |
|---|---|---|---|---|
| lowest | 321 | 0.01 | 2.5 | 1.9% |
| 2 | 321 | 0.06 | 6.0 | 5.3% |
| 3 | 319 | 0.16 | 8.3 | 19.7% |
| 4 | 320 | 0.27 | 10.8 | 23.1% |
| highest | 321 | 0.62 | 10.7 | 53.9% |

The top two fifths have the same number of matches (10.7) and award rates of 23% and 54%. The count cannot see that difference. Correlation of EA with the match count: 0.47.

**GPA.** Percentile among HS-senior applicants from the same school (`gpa_pct_school`, 0–1), the scale-free measure from `data-notes.md`. It is missing for 408 students (college students and schools with fewer than 15 applicants): set to 0.5, with a `gpa_missing` flag so the model estimates their level separately.

**HS senior** (1/0). Tested, and dropped: see section 3.

**AGI spline.** Natural cubic spline on $\log_2(\text{AGI})$, 3 basis columns, knots from the 2025 students only so nothing about 2026 shapes the basis. A natural spline is a smooth curve made of cubic pieces that is forced to be linear beyond the outer knots; it is continuous, with no buckets.

## 2. Choosing the model inside 2025

Cross-validation on 2025 alone (5 folds, repeated 20 times); 2026 is not used. Base-rate CV Brier 0.1674. The SD of a model's CV Brier across the 20 repeats is about 0.001, or about 0.006 in skill.

| model | terms | CV Brier | CV skill |
|---|---|---|---|
| A: original four (AGI line, matches, Worcester, woman) | 4 | 0.1552 | 0.073 |
| B: A with the AGI spline | 6 | 0.1550 | 0.074 |
| C: spline + matches + expected awards | 5 | 0.1289 | 0.230 |
| D: C + GPA + HS senior | 8 | 0.1250 | 0.253 |
| E: D + Worcester + woman (everything) | 10 | 0.1259 | 0.248 |
| **F: AGI spline + expected awards + GPA** | 6 | 0.1245 | 0.256 |
| F with an AGI line instead of the spline | 4 | 0.1236 | 0.261 |

- The jump is at C: expected awards triples the skill.
- GPA adds a little more (C → D).
- Worcester and gender make it slightly worse (D → E).
- D, E, F and F-with-a-line are within noise of each other. **F is the final model**: the simplest one within noise of the best, with the spline kept by design. The line version scores marginally better in CV; see section 3 for what the tests say about the bend.

## 3. Does each term matter? (pooled 2025–26)

Drop-one likelihood-ratio tests in model E, which has every candidate term, plus a year dummy. Family of 8, so the per-test cutoff is 0.003/8 = 0.000375.

| term | LR χ² | df | raw $p$ | adjusted $p$ | significant |
|---|---|---|---|---|---|
| expected awards | 242.7 | 1 | 1 × 10⁻⁵⁴ | 8 × 10⁻⁵⁴ | yes |
| AGI (spline, all 3 columns) | 42.7 | 3 | 3 × 10⁻⁹ | 2 × 10⁻⁸ | yes |
| GPA (percentile + missing flag) | 35.9 | 2 | 2 × 10⁻⁸ | 1 × 10⁻⁷ | yes |
| AGI bend (spline vs straight line) | 10.2 | 2 | 0.0062 | 0.049 | **no** |
| HS senior | 0.57 | 1 | 0.45 | 1 | no |
| Worcester | 0.24 | 1 | 0.62 | 1 | no |
| woman | 0.24 | 1 | 0.62 | 1 | no |
| matches count | 0.12 | 1 | 0.73 | 1 | no |

Three things to read off this:

- **The match count is redundant once expected awards is in** (χ² = 0.12, odds ratio 1.000 in model D). What mattered was never how many funds a student was matched to, but which ones.
- **Worcester, gender and HS senior add nothing.** Worcester's apparent effect, in either direction, was a stand-in for which funds Worcester students are matched to.
- **AGI matters; its bend is not established at this threshold.** AGI as a whole is strongly significant. The test of the spline against a straight line has raw $p$ = 0.006: significant at 0.05, not at 0.003 after correction (adjusted 0.049 in this family; 0.030 within model F). The spline is kept in the final model because the same bend has appeared in every analysis since 09-29 and it costs two parameters, but under the folder's rule **the honest statement is "AGI lowers the odds; the curve looks bent, and that is not proven."** The line version is carried alongside in every comparison below.

Within the final model F (family of 4): expected awards χ² = 347, AGI 47.3, GPA 36.5, all adjusted $p$ < 10⁻⁷; AGI bend adjusted $p$ = 0.030, not significant.

**Final model F**, pooled, standard errors clustered by person, n = 1,602:

| term | coefficient | SE | odds ratio (95% CI) | $z$ |
|---|---|---|---|---|
| √(expected awards) | 5.62 | 0.35 | see probabilities below | 16.2 |
| GPA percentile (0 to 1) | 1.75 | 0.30 | 5.8 (3.2–10.4) bottom to top of a school | 5.8 |
| GPA missing | 0.26 | 0.19 | 1.30 (0.90–1.87) | 1.4 |
| AGI spline (3 columns) | — | — | jointly significant; no single column has a meaning | — |
| 2026 | −0.16 | 0.15 | 0.85 (0.64–1.13) | −1.1 |

Tjur R² = 0.279 (model_01: 0.102). McFadden R² = 0.264 (model_01: 0.096).

## 4. Effects as probabilities

Average predicted award chance if every student had the given value, everything else as it is:

| set every student's… | to | award chance |
|---|---|---|
| AGI | $40K / $80K / $140K / $200K / $300K | 30.4% / 25.1% / 19.1% / 15.8% / 13.4% |
| expected awards | 0.04 (25th pct) / 0.16 (median) / 0.30 (75th) / 0.53 (90th) | 5.7% / 14.8% / 27.2% / 49.2% |
| GPA percentile in school | 25th / 50th / 75th / 95th | 14.8% / 19.4% / 24.9% / 29.9% |

With the fund mix accounted for, income moves the award chance by about 17 points across $40K–$300K, the same order as GPA from the 25th to the 95th percentile (15 points). (model_01 gave 23.7% at $60K and 17.2% at $250K; the ranges differ, so compare loosely.) Expected awards moves it by 44 points from the 25th to the 90th percentile.

## 5. Out of sample: train on 2025, test on 2026

Person bootstrap from `model_02_bootstrap.md` (people resampled, every model refit), B = 10,000.

**All students** (test n = 827):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1626 | 0 | 0.50 |
| A: original four | 0.1450 | 0.108 (0.059–0.148) | 0.72 (0.67–0.76) |
| B: A with spline | 0.1434 | 0.119 (0.065–0.159) | 0.73 (0.68–0.77) |
| C: spline + matches + expected awards | 0.1219 | 0.251 (0.173–0.306) | 0.83 (0.79–0.86) |
| D: C + GPA + HS senior | 0.1206 | 0.259 (0.166–0.317) | 0.84 (0.80–0.87) |
| E: everything | 0.1205 | 0.259 (0.163–0.316) | 0.84 (0.80–0.86) |
| **F: final** | **0.1196** | **0.265 (0.177–0.325)** | **0.84 (0.80–0.87)** |
| F with AGI line | 0.1212 | 0.255 (0.171–0.318) | 0.84 (0.80–0.87) |

**1+ match** (test n = 777): A 0.094 skill / 0.70 AUC → **F 0.253 (0.162–0.315) / 0.83 (0.79–0.86)**.

Paired differences in 2026 Brier (first minus second; positive = second is better), all students:

| family (m) | comparison | Δ Brier | 95% CI | adjusted $p$ | significant |
|---|---|---|---|---|---|
| final vs original (1) | A − F | 0.0255 | 0.0114 to 0.0375 | 0.0012 | **yes** |
| each step (4) | A − B: the spline | 0.0017 | −0.0014 to 0.0042 | 1 | no |
| each step (4) | B − C: expected awards | 0.0215 | 0.0107 to 0.0321 | 0.0004 | **yes** |
| each step (4) | C − D: GPA and HS senior | 0.0013 | −0.0057 to 0.0059 | 1 | no |
| each step (4) | D − E: Worcester and woman | 0.0002 | −0.0029 to 0.0014 | 1 | no |
| final model checks (2) | E − F: dropping the non-significant terms | 0.0009 | −0.0010 to 0.0057 | 0.52 | no |
| final model checks (2) | F with line − F: the spline | 0.0016 | −0.0022 to 0.0041 | 0.76 | no |

The 1+ match sample gives the same calls (A − F: adjusted $p$ = 0.0008; expected awards: 0.0008).

- **The improved model beats the original out of sample**, significantly, at α = 0.003.
- **Expected awards is the whole improvement.** It is the only step with detectable out-of-sample value.
- **GPA and AGI are real but do not detectably improve next-year prediction.** Both are strongly significant in-sample; neither step moves 2026 Brier outside its interval. Same lesson as before: significant and predictive are different questions, and one test year of 827 students cannot see gains of 0.001–0.002.
- **Dropping the non-significant terms costs nothing** (E vs F), and the spline neither helps nor hurts prediction.

## 6. Calibration, and the town residuals

Final model on 2026, by fifths of predicted probability:

| fifth | n | mean predicted | actual |
|---|---|---|---|
| Q1 | 166 | 0.025 | 0.006 |
| Q2 | 165 | 0.064 | 0.055 |
| Q3 | 165 | 0.141 | 0.109 |
| Q4 | 165 | 0.292 | 0.297 |
| Q5 | 166 | 0.607 | 0.554 |

The model now spreads students from 2.5% to 61% (model_01: 7% to 38%). It runs about 2 points high overall (22.6% predicted, 20.4% actual), mostly at the top: funds made somewhat fewer awards per pool in 2026 than their last cycle implied.

**The Dudley and Douglas residuals disappear.**

| town | n | observed | original model: predicted (z) | final model: predicted (z) |
|---|---|---|---|---|
| Dudley | 26 | 46% | 18% (+3.8) | 38% (+1.1) |
| Douglas | 22 | 45% | 17% (+3.7) | 49% (−0.3) |
| Spencer | 22 | 41% | 23% (+2.0) | 39% (+0.2) |
| Northborough | 53 | 6% | 12% (−1.5) | 6% (−0.1) |

No town is significant under the final model (every adjusted $p$ = 1), and the largest |z| across the 20 towns falls from 3.8 to 1.1. Students in those towns win more because they are matched to small funds that make several awards. That is a fund-eligibility story, not a town effect, and expected awards captures it without a town variable.

## 7. What is still assumed

- **Last cycle's award count predicts this cycle's.** The fund-level correlation is 0.75 (2024→25) and 0.91 (2025→26), but it was 0.41 for 2023→24. If GWCF changes how many awards funds make, the feature weakens. Becker (new in 2026, 9 awards) was counted as 1.
- **Pool sizes are known when the prediction is made.** True once matching is finished; not true earlier in the cycle.
- **It describes GWCF's process.** "Students matched to small, generous funds win" is close to arithmetic. That is the point of a baseline, and it is why the residual questions (AGI, GPA) are the interesting ones for the client: they are what committees do *given* the pool.
- **Students compete for fixed awards** (independence), still untested; see `model_01_methods.md` 12.1.
- **2026 is no longer a never-seen test set.** The original model's 2026 scores had been looked at many times, and a quick look at 2026 AUCs was taken on 11-11 while screening features. The feature form, the model and the transform were fixed on 2025 cross-validation alone.
- **The threshold was tightened to 0.003 after results had been seen at 0.05.**

## 8. The bar for the random forest

| | Brier | Brier skill | AUC |
|---|---|---|---|
| all students | 0.1196 | 0.265 (0.177–0.325) | 0.84 |
| 1+ match | 0.1272 | 0.253 (0.162–0.315) | 0.83 |

The forest should be given the same inputs (AGI, expected awards, GPA, plus whatever else it is allowed) and compared through the same paired bootstrap. Paired intervals between similar models here are about ±0.003–0.006 in Brier, so the forest needs roughly 0.114 or lower to be shown better. The earlier bar (0.1450) no longer means anything: a forest given expected awards would clear it easily without having learned anything a logistic model can't.

![](figures/m03_improved.png)

## References

- Harvey, C. R., Liu, Y., & Zhu, H. (2016). …and the cross-section of expected returns. *Review of Financial Studies*, 29(1), 5–68. (The |t| > 3 hurdle behind α = 0.003.)
- Harrell, F. E. (2015). *Regression Modeling Strategies*, 2nd ed., ch. 2 (restricted cubic splines).
