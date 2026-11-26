# EDA around the award model

Script: `eda_01_regression.py` · tables `tables/e01_*.csv` · figures `figures/e01_*.png` · 2026-11-10.
Model under study: award ~ log₂(AGI) + matches + Worcester + woman (+ year), from `model_01_methods.md`. Sample n = 1,602.

**Significance (rule changed 2026-11-11):** α = 0.003, two-sided, family-wise, Bonferroni within each family of tests (`testing_rules.py`); it replaces α = 0.05 with Holm, and was tightened after the results had been seen. Families: the six chi-square tests in part 1, each grouping table in part 3 (20 towns, 28 schools, 8 match bins, and so on), the two shape tests in part 5. Every table carries the raw $p$, the family size $m$ and the adjusted $p_{\text{adj}} = \min(1, m\,p)$; "significant" means $p_{\text{adj}} < 0.003$. Under this rule **no group-level residual is significant**, including Dudley and Douglas, which were significant at 0.05.

Five parts. Part 1 is the raw bivariate EDA that should have come before the model. Parts 2–5 are EDA *on* the model: what it says, where it's wrong, whether a few students drive it, and what the AGI curve really looks like.

## 1. Raw bivariate: award rate by each predictor

![](figures/e01_bivariate.png)

| variable | levels | χ² | df | p | p (adjusted, m = 6) | Cramér's V |
|---|---|---|---|---|---|---|
| matches | 8 | 142.3 | 7 | <0.001 | <0.001 | 0.30 |
| AGI (10 bands) | 10 | 43.3 | 9 | <0.001 | <0.001 | 0.16 |
| Worcester | 2 | 34.3 | 1 | <0.001 | <0.001 | 0.15 |
| HS senior vs college | 2 | 6.8 | 1 | 0.009 | 0.055 | 0.07 |
| gender | 2 | 1.2 | 1 | 0.27 | 1 | 0.03 |
| year | 2 | 0.1 | 1 | 0.77 | 1 | 0.01 |

Cramér's V is the effect size (0 = no association, 1 = perfect). Matches, AGI and Worcester are significant; HS senior vs college is not at this threshold (it was at 0.05). Matches is twice as strong as anything else; gender and year are nothing. Same ranking the model gave.

- **AGI:** 23–29% in every band up to $137.5K, then 21%, 20%, 12%, 15%, 9%. Flat then falling, as expected. Bin edges sit between round numbers so the $150K/$200K heaps are mid-bin.
- **Matches:** 0% at 0 (75 students), 7–8% at 1–4, 15–18% at 5–8, 29–30% at 9–13, 45% at 14+.
- **Worcester** 31.7% vs 17.5%. But Worcester students average 11.5 matches vs 6.5 elsewhere, and their median AGI is $73K vs $155K. The raw Worcester gap is mostly those two things.
- **College students** win 12% vs 22% for HS seniors (n = 142). Not in the model.
- **Predictors barely correlate with each other** apart from Worcester: Spearman AGI vs matches is −0.08.

Two-way tables (`e01_twoway_*.csv`): the AGI × matches cells are 3–45 students each, too thin to read individually, which is why a model is needed at all. The Worcester × matches table shows the problem with a raw Worcester comparison: 146 of 168 students with 14+ matches are from Worcester, and only 2 Worcester students have 0 matches.

## 2. What the model says, against what happened

![](figures/e01_model_curves.png)

Lines are the fitted model (outside Worcester); points are observed rates in bins. Numbers in `e01_obs_vs_pred_agi_matches.csv`.

- **The matches curve fits well** through the whole range. Observed points sit on or near the $140K line at every count from 1 to 18.
- **The AGI curve misses in a specific way.** For students with 5–9 and 10+ matches, observed rates sit *above* the line at $62K–$137K (gaps of +0.10 to +0.16) and *below* it at $187K–$312K (−0.10 to −0.14). The straight line in log₂(AGI) is too shallow in the middle: it under-predicts middle incomes and over-predicts upper-middle incomes. That is the bend from the spline test, seen directly.
- **1–4 match students** are over-predicted at almost every income (observed 3–4% vs predicted 9–10% at $37K–$137K). The model gives them more chance than they have.

## 3. Where the model is wrong

Mean residual (observed − predicted) by group, with a z-score: if the model is right, the sum of residuals in a group is roughly N(0, Σp(1−p)). Two-sided $p$ from z, then Bonferroni within each table.

![](figures/e01_resid_by_group.png)

- **Towns (20):** none is significant at α = 0.003. Dudley (46% observed vs 18% predicted, z = +3.8) has raw $p$ = 0.00015 against a per-test cutoff of 0.003/20 = 0.00015: $p_{\text{adj}}$ = 0.0031, a miss by 3%. Douglas (45% vs 17%, z = +3.7): $p_{\text{adj}}$ = 0.0048. Both were significant at 0.05. So the Dudley–Douglas pattern is **strong but not established under this rule**; it is the closest call in the folder, and `model_03_improved.md` shows what explains it (small funds that make several awards). Spencer (z = +2.0, $p_{\text{adj}}$ = 0.86) is nowhere near. Most under-predicted: Northborough, Southborough, Fitchburg, Leominster (z ≈ −1.2 to −1.5, $p_{\text{adj}}$ = 1).
- **Schools (28):** none significant. Leicester HS comes closest (48% vs 25%, z = +2.9, $p_{\text{adj}}$ = 0.095), then Oxford HS and Shepherd Hill; Worcester Tech, Nashoba, Algonquin and Monty Tech are at the bottom (z ≈ −1.7 to −2.0). Leicester, Oxford and Shepherd Hill (Dudley/Charlton) are the same geography as the town result, so the pattern is consistent even though no single school clears the bar.
- **Match bins (8):** none significant. The largest misses are 0 matches (5.7% predicted, 0% actual, z = −2.1, $p_{\text{adj}}$ = 0.26), which is mechanical, and 9–10 matches (z = +2.1, $p_{\text{adj}}$ = 0.31).
- **College students:** 12.0% observed vs 8.7% predicted (z = +1.4, $p_{\text{adj}}$ = 0.33). Not significant; the sign says the model is slightly too pessimistic about them given their low match counts.
- **`low_kept` AGI ($1K–$10K, 26 students):** 23% observed vs 41% predicted (z = −2.0, $p_{\text{adj}}$ = 0.13). Not significant on its own, but it points the same way as the influence result in part 4: the log line extrapolates to high award chances at tiny incomes, and these students don't win at that rate.
- **Funds** (`e01_resid_by_fund.csv`, descriptive only, no test: the same student sits in many funds' pools): among funds with 20+ matched students, the pools of the Arno & Roberta Wagner, December 3rd and Leicester Savings Bank scholarships win *any* award at 50–60% against 18–32% predicted. Wagner and December 3rd each made 8–9 awards themselves, so a match to them is nearly a coin flip. This is the "every match counts the same" problem: a Wagner match is worth far more than a Halvey match and the model can't tell.
- **The 20 worst-predicted students** are all winners the model gave 4–10%: low match counts (1–5), mostly high AGI, and 12 of 20 are college students. So the big misses are students who won with few matches, which the model can't see coming from these four predictors.

What this points at: a **town/fund effect around Dudley–Douglas–Leicester** (likely town-restricted funds with small pools) and the need to **weight matches by the fund's award rate** rather than count them.

## 4. Influence

![](figures/e01_influence.png)

| | value |
|---|---|
| max leverage | 0.027 (mean k/n = 0.004); 30 students above 3k/n |
| max Cook's D | 0.012; 81 students above 4/n = 0.0025 |
| largest \|dfbeta\|, AGI / matches | 0.17 / 0.21 |

No single student matters. A dfbeta of 0.17 means removing that student moves the AGI coefficient by 0.17 standard errors; the usual worry line is 2/√n = 0.05, but 0.17 is nowhere near a change of sign or significance. The high-Cook's students are the same ones as section 3's worst-predicted list: winners with 1–4 matches, whom the model gave 4–7%. The highest-leverage point is a $1,956 AGI with 10 matches (dfbeta for AGI +0.17); the $1.1M and $1.87M incomes have dfbetas of 0.12 and −0.10.

Refits (`e01_influence_refits.csv`):

| variant | n | AGI OR | matches OR | Worcester OR |
|---|---|---|---|---|
| all students | 1,602 | 0.806 | 1.209 | 0.677 |
| drop top 1% AGI (> $694K) | 1,585 | 0.813 | 1.209 | 0.685 |
| drop AGI > $500K | 1,556 | 0.810 | 1.210 | 0.683 |
| drop AGI < $10K | 1,576 | **0.739** | 1.208 | 0.624 |
| drop matches > 15 | 1,522 | 0.817 | 1.228 | 0.633 |
| drop Cook's D > 4/n (not valid, see below) | 1,521 | 0.693 | 1.403 | 0.248 |

The high incomes don't move anything. The 26 students under $10K do (0.806 → 0.739), as found on 10-01: on a log scale $2K is as far below the median as $10M is above it, and those students win at an ordinary rate, so they flatten the line. A spline handles this; the line doesn't.

The Cook's-D refit is **not** a robustness check and is included to show why: in a logistic model the most influential points are the surprising outcomes (winners the model gave 5%). Deleting 81 of them deletes the evidence against the model, and every slope steepens. Never report that row as an estimate.

## 5. The AGI shape

Natural cubic spline on log₂(AGI), other predictors at typical values, 95% bands.

![](figures/e01_agi_shape.png)

| subset | n | $40K | $80K | $140K | $200K | $300K | $500K |
|---|---|---|---|---|---|---|---|
| all | 1,602 | 0.26 | 0.23 | 0.18 | 0.15 | 0.12 | 0.08 |
| elsewhere | 1,230 | 0.25 | 0.20 | 0.14 | 0.11 | 0.09 | 0.07 |
| Worcester | 372 | 0.32 | 0.34 | 0.30 | 0.24 | 0.16 | 0.08 |
| 1–4 matches | 299 | 0.05 | 0.06 | 0.07 | 0.07 | 0.09 | 0.11 |
| 5–9 matches | 737 | 0.28 | 0.26 | 0.22 | 0.17 | 0.10 | 0.03 |
| 10+ matches | 491 | 0.51 | 0.43 | 0.33 | 0.29 | 0.25 | 0.23 |

- **All students:** flat at about 26–27% to roughly $50K, then a steady decline, steepest around $140K (−0.06 per doubling there), down to 8% at $500K. The straight line crosses it twice: too high below $40K, too low $50K–$150K, too high above $250K. The 09-29 description ("flat to about $125K then falls") was a bit generous: on this fit the decline starts earlier, but it is gentle until $100K.
- **Worcester vs elsewhere:** Worcester's curve sits higher and stays flat to about $100K before falling. The shapes don't differ significantly (spline × Worcester LR test $p$ = 0.30, $p_{\text{adj}}$ = 0.59), and the Worcester band is wide (n = 372, almost nobody above $250K).
- **By match band:** the shapes look different, but the test is not significant (spline × match band $p$ = 0.039, $p_{\text{adj}}$ = 0.078). 1–4 matches is flat at 5–9% at every income: nothing to lose. 5–9 and 10+ both fall, the 10+ curve from 51% to 23%. The right-hand ends of all three bands are wide; the 10+ curve above $300K rests on about 60 students.

The takeaway for the next model: use the spline for AGI. The income effect *looks* concentrated among well-matched students, as on 10-06 and 10-08, but as then, the difference between bands is not established.

## What this EDA changes

1. **The AGI line should be a spline.** Part 2 shows the miss directly; part 5 shows the shape; part 4 shows the line's slope is hostage to 26 students under $10K.
2. **`n_matched` should be replaced or supplemented** by something that knows a Wagner match from a Halvey match: the sum of each matched fund's award rate (expected awards), or the match-level model with fund effects.
3. **There is a probable Dudley–Douglas effect** the model doesn't capture (Dudley and Douglas just miss α = 0.003 after Bonferroni, $p_{\text{adj}}$ = 0.0031 and 0.0048; Leicester HS and Spencer point the same way). Probably town-restricted funds. Worth a fund-eligibility question to the client and, for prediction, a town or fund-pool feature.
4. **College students** were a candidate predictor (12% vs 22%). Tested in `model_03_improved.md`: not significant once expected awards is in.
5. **Nothing here is driven by outliers.** The high incomes can go in as they are.

These are the things a random forest would find on its own if given town, fund-pool and student-status features. They are also the reason the four-predictor logistic model is a *lower* bar than the best simple model: a spline + expected-awards + status logistic model is the fairer comparison.

**Follow-up (2026-11-11):** `model_03_improved.md` acts on points 1–4. An expected-awards measure replaces the match count, the AGI spline is fitted, and GPA is added. The Dudley and Douglas residuals disappear under that model (z = +3.8 and +3.7 here; +1.1 and −0.3 there).
