# The random forest against the logistic model

Script: `model_04_forest.py` · tables `tables/m04_*.csv` · figures `figures/m04_*.png` · 2026-11-19.
Run from the repo root: `python "Random Forest/model_04_forest.py"` (about 2 hours on 2 cores, almost all of it the bootstrap).

**Significance rule** (`testing_rules.py`): α = 0.003, two-sided, family-wise, Bonferroni within each family of tests.

**Result in one line:** the random forest does not beat the logistic model. On 2026 it scores Brier 0.1242 against the logistic model's 0.1196 (skill 0.237 against 0.265, AUC 0.83 against 0.84), a difference that is not statistically significant (adjusted p = 0.42; 93% of bootstrap replicates favour the logistic model). Giving the forest every candidate predictor changes nothing.

Method follows ISLP chapter 8 (James, Witten, Hastie, Tibshirani & Taylor, *An Introduction to Statistical Learning with Applications in Python*, 2023), with four departures explained in section 2.

## 1. What a random forest is

A random forest is many classification trees, each grown on a bootstrap resample of the training students (bagging, ISLP 8.2.1, p. 343). At each split a tree may choose only among a random subset of *m* of the *p* predictors, which makes the trees less alike, so averaging them cuts variance further (ISLP 8.2.2, p. 346). With *m* = *p* the forest is plain bagging.

A student's predicted probability is the average, over all trees, of the award rate in the leaf they land in. Trees split on thresholds, so AGI and expected awards enter raw: log, square-root and spline versions give the same trees.

**Two input sets:**

| set | inputs | the question it answers |
|---|---|---|
| A | AGI, expected awards, GPA percentile, GPA-missing flag | Same information as the final logistic model. Any gain is nonlinearity and interactions the logistic model can't represent |
| B | A + match count, Worcester, woman, HS senior, prior award | Does the forest find value in predictors the logistic tests dropped? |

Features come from `model_03`'s `add_features()`, so both models see identical data.

## 2. Departures from ISLP's approach

1. **Probabilities, not votes.** ISLP classifies by majority vote and scores error rate (p. 344). With a 21% award rate, predicting "no award" for everyone is 79% accurate and useless. The forest's `predict_proba` is scored by Brier, like every other model here.
2. **Leaf size is tuned.** ISLP grows bagged trees deep and unpruned (p. 344), which suits class votes. For probabilities, one-student leaves make every tree vote 0 or 1. The minimum leaf size is tuned for calibrated probabilities.
3. **Permutation importance alongside Gini importance.** ISLP reports the mean decrease in Gini index (p. 345, lab p. 361), which favours predictors with many distinct values. Permutation importance (how much 2026 Brier worsens when one predictor is shuffled) is reported next to it, and the two disagree in an instructive way (section 8).
4. **An out-of-time test.** ISLP splits observations at random. Here the model is tuned and fitted on 2025 and tested on 2026.

## 3. Tuning inside 2025

Grid: minimum leaf size {5, 10, 20, 40, 80} × predictors per split (set A: 1, 2, 3, 4; set B: 1, 3, 5, 9). The largest value in each is bagging. Scored by Brier in 5-fold cross-validation grouped by person, repeated with 4 seeds (20 fits per setting, 300 trees). 2026 is not used.

**Set A**, CV Brier (base rate 0.1668):

| leaf size \ per split | 1 | 2 | 3 | 4 (bagging) |
|---|---|---|---|---|
| 5 | 0.1291 | 0.1290 | 0.1311 | 0.1320 |
| 10 | 0.1288 | 0.1269 | 0.1278 | 0.1288 |
| 20 | 0.1312 | **0.1266** | 0.1267 | 0.1272 |
| 40 | 0.1363 | 0.1293 | *0.1284* | 0.1287 |
| 80 | 0.1438 | 0.1346 | 0.1322 | 0.1325 |

**Set B**, CV Brier:

| leaf size \ per split | 1 | 3 | 5 | 9 (bagging) |
|---|---|---|---|---|
| 5 | 0.1335 | 0.1287 | 0.1297 | 0.1323 |
| 10 | 0.1368 | 0.1288 | 0.1284 | 0.1298 |
| 20 | 0.1414 | 0.1297 | **0.1276** | 0.1282 |
| 40 | 0.1482 | 0.1335 | *0.1299* | 0.1291 |
| 80 | 0.1525 | 0.1395 | 0.1342 | 0.1326 |

Bold = best; italic = chosen.

- **Random forest vs bagging** (ISLP's comparison): the best random forest beats the best bagged model by 0.0006 (A) and 0.0006 (B). That is well inside the noise (one standard error ≈ 0.0022), so on this data restricting predictors per split barely matters. That fits ISLP's explanation (p. 346): decorrelation pays off when there are many correlated predictors, and here one predictor dominates.
- **Choice: the one-standard-error rule** (ISLP p. 240): the simplest setting whose CV Brier is within one standard error of the best, where simplest means the largest leaf, then the fewest predictors per split. It picks leaf 40 with 3 per split (A) and leaf 40 with 5 per split (B).
- Leaf size matters more than predictors per split, as expected: leaves of 5 overfit, leaves of 80 are too coarse.

## 4. Calibration on 2025

Out-of-bag predictions: each student scored only by the trees whose bootstrap sample left them out, which ISLP (p. 345) notes is virtually equivalent to leave-one-out cross-validation. 1,000 trees, chosen settings.

| fifth | set A predicted | set A actual | set B predicted | set B actual |
|---|---|---|---|---|
| Q1 | 0.013 | 0.013 | 0.023 | 0.013 |
| Q2 | 0.069 | 0.097 | 0.077 | 0.077 |
| Q3 | 0.162 | 0.135 | 0.172 | 0.148 |
| Q4 | 0.272 | 0.265 | 0.271 | 0.284 |
| Q5 | 0.541 | 0.548 | 0.515 | 0.535 |

Calibration is already good. Platt scaling (a one-variable logistic regression on the forest's log-odds), cross-validated on the out-of-bag predictions, makes Brier slightly worse (A: 0.1273 → 0.1277; B: 0.1294 → 0.1296), so **no recalibration** is used. The tuned leaf size did the calibration work.

## 5. A single tree

A depth-3 classification tree on 2025 (set A, at least 40 students per leaf), for a picture of the first splits (ISLP 8.1.2):

![](figures/m04_tree.png)

- **First split: expected awards at 0.29.** Below it, 12% win; above it, 54%.
- **Second split: expected awards again** on both sides (0.12 and 0.58).
- **Third: AGI on the low side, GPA on the high side.** Among students with the lowest expected awards (up to 0.12), those with AGI up to about $64K win 13% and those above win 2%. Among students with moderate expected awards (0.12–0.29), those with AGI up to about $183K win 24% and those above win 11%. Among students with high expected awards (0.29–0.58), GPA above the 46th percentile in their school raises the rate from 25% to 51%.
- The top leaf (expected awards above 0.58, 8% of students) wins 75%.

It reads as the logistic story drawn as a flowchart. On 2026 it scores skill 0.172 and AUC 0.80: well below the forest and the logistic model, as ISLP (p. 341) says of single trees.

## 6. Frozen settings

Saved to `tables/m04_frozen_settings.csv` before 2026 was scored: set A leaf 40, 3 per split; set B leaf 40, 5 per split; no recalibration; 1,000 trees; `random_state` 20261119.

## 7. One score on 2026, and the paired bootstrap

Trained on 2025, scored on 2026. Intervals from the person bootstrap of `model_02_bootstrap.md` (people resampled, every model refit, B = 2,000; forests refit with 500 trees, settings held fixed).

**All students** (test n = 827):

| model | Brier | Brier skill (95% CI) | AUC (95% CI) |
|---|---|---|---|
| base rate | 0.1626 | 0 | 0.50 |
| single tree (depth 3) | 0.1347 | 0.172 (0.056 to 0.255) | 0.80 (0.73–0.83) |
| **logistic final** (AGI spline, expected awards, GPA) | **0.1196** | **0.265 (0.175 to 0.326)** | **0.84 (0.80–0.87)** |
| forest A (same inputs) | 0.1242 | 0.237 (0.151 to 0.289) | 0.83 (0.79–0.86) |
| forest B (all inputs) | 0.1241 | 0.237 (0.168 to 0.289) | 0.83 (0.79–0.86) |

**1+ match** (test n = 777): logistic 0.253 (0.163 to 0.313), AUC 0.83; forest A 0.224 (0.137 to 0.277), AUC 0.82; forest B 0.225 (0.155 to 0.276), AUC 0.82.

**Paired differences in 2026 Brier** (first minus second; positive = second is better). Family of 3, so the per-test cutoff is 0.001:

| comparison | Δ Brier | 95% CI | share of replicates where the second is better | adjusted p | significant |
|---|---|---|---|---|---|
| logistic − forest A | −0.0046 | −0.0131 to +0.0020 | 7% | 0.42 | no |
| logistic − forest B | −0.0045 | −0.0112 to +0.0031 | 11% | 0.67 | no |
| forest A − forest B | +0.0001 | −0.0015 to +0.0039 | 76% | 1 | no |

The 1+ match sample gives the same picture (logistic − forest A: −0.0049, adjusted p = 0.42).

- **The forest does not beat the logistic model.** The logistic model is ahead by about 0.0046 in Brier, and ahead in 93% of replicates, but the interval includes zero, so the honest statement is "no better, probably slightly worse", not "worse".
- **Adding every candidate predictor changes nothing** (forest B vs A: 0.0001).
- **Both are well calibrated on 2026.** By fifths of predicted probability, the predicted and actual rates are within about 0.05 of each other for all three models (`tables/m04_calibration_2026.csv`). The logistic model runs a little high in its top fifth (0.61 predicted, 0.55 actual); forest B matches there (0.54 and 0.54) but forest A over-predicts its second fifth (0.07 and 0.04).

![](figures/m04_forest.png)

## 8. What the forest uses

**Importance** (fitted on 2025, measured on 2026):

| predictor | set B: Brier increase when shuffled | set B: Gini importance | set A: Brier increase when shuffled |
|---|---|---|---|
| expected awards | 0.0551 | 0.731 | 0.0734 |
| AGI | 0.0043 | 0.093 | 0.0057 |
| match count | 0.0021 | 0.127 | — |
| GPA percentile | 0.0013 | 0.039 | 0.0021 |
| Worcester | 0.0002 | 0.009 | — |
| GPA missing, HS senior, prior award, woman | 0.0000 | ≤ 0.001 | 0.0000 |

- Expected awards dominates by an order of magnitude, then AGI, then GPA, as in the logistic model.
- **The two importance measures disagree on match count vs AGI.** Gini ranks the match count above AGI (0.127 vs 0.093); permutation ranks AGI twice as high (0.0043 vs 0.0021). The match count is a near-duplicate of expected awards (correlation 0.47), so splits on it reduce impurity in-sample, but shuffling it barely hurts predictions because expected awards carries the same information. This is the bias ISLP's Gini measure is exposed to, and the reason to lead with permutation importance.
- Worcester, gender, HS senior and prior award contribute nothing, matching the logistic tests (`model_03_improved.md` section 3).

**Partial dependence:** each input varied over a grid for every student, the others as they are, averaged. Models fitted on 2025.

![](figures/m04_partial_dependence.png)

| | logistic | forest A | forest B |
|---|---|---|---|
| AGI $15K | 0.33 | 0.28 | 0.27 |
| AGI $68K | 0.27 | 0.26 | 0.25 |
| AGI $145K | 0.20 | 0.21 | 0.21 |
| AGI $309K | 0.15 | 0.17 | 0.17 |
| AGI $600K | 0.12 | 0.17 | 0.17 |
| expected awards 0 | 0.02 | 0.04 | 0.08 |
| expected awards 0.38 | 0.38 | 0.42 | 0.41 |
| expected awards 0.93 | 0.79 | 0.64 | 0.57 |

- **In the middle of the data the two models agree closely.** Between about $60K and $200K, and expected awards 0.1 to 0.6, the forest's curves track the logistic curves.
- **At the ends the forest goes flat.** Above about $200K the forest predicts 17% whatever the income; the logistic model keeps falling to 12%. Above expected awards of 0.6 the forest stops at 57–64%; the logistic model rises to 79%. At zero expected awards the forest predicts 4–8%, where the actual rate is 0 (no student with no matches won).
- **This is why the forest falls behind.** A tree predicts a constant beyond its last split, and leaves of at least 40 students pool the few students at the extremes with less extreme ones. The relationships here are smooth and run in one direction, which a logistic model captures with one coefficient each, and the extremes are where Brier is most sensitive. The steps in the forest's curves (for example near expected awards 0.15) are where it chases noise in 775 training students.
- **No interactions the logistic model missed.** Forest B, free to combine any predictors, matches forest A (difference 0.0001 in Brier), and the single tree's splits are the main effects already in the logistic model.

## 9. Sensitivity

The one-standard-error rule chose a deliberately simple forest. As a declared check that chooses nothing, set A at the setting with the best CV Brier (leaf 20, 2 per split) scores Brier 0.1229, skill 0.244, AUC 0.832 on 2026 (1+ match: 0.1308, 0.232, 0.820). Still behind the logistic model, by 0.0033 instead of 0.0046. The conclusion does not depend on the tuning rule.

## 10. What this means

- **The logistic model stays the model.** It predicts at least as well, it is calibrated, and it can be read: an odds ratio, a curve, a probability at a given income.
- **The forest is a check that passed.** It was free to find bends, thresholds and interactions anywhere, and found nothing the logistic model missed. That strengthens the earlier findings: expected awards dominates, AGI lowers the odds, GPA raises them, and the dropped predictors really are empty.
- **My prediction was half right.** I expected the forest to tie within 0.003 in Brier. It came out behind by 0.0046 with the chosen settings and 0.0033 at its best-CV setting, neither difference significant.

## 11. Limits

- **Settings are held fixed across bootstrap replicates**, not re-tuned, so the forest's intervals are slightly too narrow. This favours the forest, which still does not come out ahead.
- **500 trees in the bootstrap, 1,000 in the main fit.** ISLP (pp. 344–347) shows error settling well before 500; fewer trees add a little noise to the forest, against it.
- **2026 had been seen before**, through the logistic model's scores. The forest's settings were fixed on 2025 alone and recorded before it was scored.
- **One test year, 827 students.** The forest's deficit could be different in another year, especially if GWCF changes how matching works.
- **Other tree methods not tried.** Boosting (ISLP 8.2.3) fits trees in sequence and often does better than a forest on tables like this one. Given that the forest found no structure beyond the logistic model's, boosting would have little to find, but it is untested.

## References

- James, G., Witten, D., Hastie, T., Tibshirani, R., & Taylor, J. (2023). *An Introduction to Statistical Learning with Applications in Python*. Springer. Chapter 8; one-standard-error rule p. 240.
- Breiman, L. (2001). Random forests. *Machine Learning*, 45(1), 5–32.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. *Advances in Large Margin Classifiers*, 61–74.
