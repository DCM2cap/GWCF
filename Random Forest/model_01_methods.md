# Award yes/no from four predictors: methods, math and results

Script: `model_01_award.py` · tables: `tables/m01_*.csv` · figures: `figures/m01_*.png` (all in this folder) · built 2026-11-05.
Run from the repo root: `python "Random Forest/model_01_award.py"`. It reads `data/processed/students_clean.csv`.

This is the simple end of the prediction-model ladder (base rate → logistic regression → random forest). Every number below is printed by the script and saved in a table.

> **Significance rule, changed 2026-11-11.** The whole folder now uses **α = 0.003, two-sided, family-wise, Bonferroni within each family of tests** (`testing_rules.py`). It replaces α = 0.05 with Holm. The threshold was tightened *after* the results had been seen at 0.05, which is disclosed here because a threshold should be set beforehand. The raw $p$-values and estimates in sections 5–11 are unchanged; the significance calls are in **12.6**. Under the new rule, of this model's 16 tests, five are significant: AGI, matches and Worcester each on their own, and AGI and matches given the others. Statements in the sections below that describe Worcester-given-matches ($p$ = 0.031–0.047) or the AGI bend ($p$ = 0.007) as significant refer to the raw $p$ and do **not** hold under the rule. This four-predictor model is superseded by `model_03_improved.md`.

---

## 1. Sample and variables

2025–26 general applicants (the only years with applicant fields).

| step | n |
|---|---|
| 2025–26 general applicants | 1,692 |
| dropped: AGI missing (reported below $1,000; see `data-notes.md`) | 55 |
| dropped: gender other than Woman or Man (Non-binary, prefer not, Transgender, Intersex) | 35 |
| **model sample** | **1,602** (775 in 2025, 827 in 2026) |
| award rate | 20.8% |
| distinct people (clusters) | 1,575 |

For student $i$:

| symbol | variable | column |
|---|---|---|
| $y_i$ | 1 if the student won at least one award, else 0 | `any_award` |
| $A_i$ | $\log_2(\text{AGI}_i)$, so one unit = a doubling of AGI | `l2agi` |
| $M_i$ | number of funds matched to | `n_matched` |
| $W_i$ | 1 if from Worcester | `worc` |
| $F_i$ | 1 if Woman, 0 if Man | `woman` |
| $Y_i$ | 1 if the 2026 cycle (pooled models only) | `yr26` |

AGI is not binned anywhere in the model.

---

## 2. Why logistic regression and not SLR / MLR

An MLR models $E[y_i] = \mathbf{x}_i^\top\boldsymbol\beta$ with errors $\varepsilon_i \sim N(0,\sigma^2)$. With $y_i \in \{0,1\}$ that fails three ways:

1. **Normality.** Given $\mathbf{x}_i$, the residual $y_i - \pi_i$ takes only two values, $1-\pi_i$ or $-\pi_i$. It cannot be normal.
2. **Equal variance.** $\operatorname{Var}(y_i) = \pi_i(1-\pi_i)$, which changes with $\pi_i$ by definition.
3. **Range.** A straight line predicts probabilities below 0 and above 1.

So the model is put on the log-odds scale instead:

$$
\operatorname{logit}(\pi_i) = \ln\frac{\pi_i}{1-\pi_i} = \eta_i = \beta_0 + \beta_1 A_i + \beta_2 M_i + \beta_3 W_i + \beta_4 F_i + \beta_5 Y_i,
\qquad
\pi_i = P(y_i = 1 \mid \mathbf{x}_i) = \frac{1}{1+e^{-\eta_i}} .
$$

How the LINE checks and SLR summaries translate:

| MLR | logistic regression | section |
|---|---|---|
| Linearity in $y$ | linearity in the **log-odds** | 6 |
| Independence | repeat applicants → standard errors clustered by person | 3 |
| Normality of residuals | randomized quantile residuals are exactly $N(0,1)$ if the model is right | 7 |
| Equal variance | binned residuals inside $\pm 2$ SE bands; quantile-residual spread flat across predicted $p$ | 7 |
| $t$-test on a slope | Wald $z$ | 3 |
| $F$-test | likelihood-ratio (deviance) test | 4 |
| $R^2$ | Tjur's $R^2$, McFadden's pseudo-$R^2$ | 5 |

---

## 3. Estimation, odds ratios, standard errors

**Likelihood.** Each $y_i$ is Bernoulli($\pi_i$), so

$$
\ell(\boldsymbol\beta) = \sum_{i=1}^{n}\Big[y_i \ln \pi_i + (1-y_i)\ln(1-\pi_i)\Big].
$$

$\hat{\boldsymbol\beta}$ maximizes $\ell$. The score is $\nabla\ell = \mathbf{X}^\top(\mathbf{y}-\boldsymbol\pi)$ and the information matrix is $\mathbf{X}^\top\mathbf{V}\mathbf{X}$ with $\mathbf{V}=\operatorname{diag}\{\pi_i(1-\pi_i)\}$. Newton's method iterates $\boldsymbol\beta \leftarrow \boldsymbol\beta + (\mathbf{X}^\top\mathbf{V}\mathbf{X})^{-1}\mathbf{X}^\top(\mathbf{y}-\boldsymbol\pi)$ (statsmodels `Logit`). The first-order condition with an intercept forces $\sum_i (y_i - \hat\pi_i) = 0$: in-sample, the mean prediction equals the award rate.

**Odds ratio.** Raising predictor $j$ by one unit, others fixed, multiplies the odds by $e^{\beta_j}$. For $A_i = \log_2 \text{AGI}$, one unit is a doubling, so $e^{\beta_1}$ is the odds ratio **per doubling of AGI**. (Per one unit of natural-log AGI it would be $e^{\beta_1/\ln 2}$.)

**Cluster-robust standard errors.** 27 people appear in both years, so rows are not all independent. With clusters $g = 1,\dots,G$ (people) and $\mathbf{s}_g = \sum_{i\in g}\mathbf{x}_i(y_i-\hat\pi_i)$:

$$
\widehat{\operatorname{Var}}(\hat{\boldsymbol\beta}) = c\,(\mathbf{X}^\top\mathbf{V}\mathbf{X})^{-1}\Big(\sum_{g=1}^{G}\mathbf{s}_g\mathbf{s}_g^\top\Big)(\mathbf{X}^\top\mathbf{V}\mathbf{X})^{-1},
\qquad c = \frac{G}{G-1}\cdot\frac{n-1}{n-k}.
$$

Here $G = 1{,}575$, $n = 1{,}602$, $k$ = number of coefficients. With so few repeats this is almost the ordinary standard error (the 10-01 audit found clustering changes nothing).

**Wald test.** $z_j = \hat\beta_j / \operatorname{SE}(\hat\beta_j)$, compared with $N(0,1)$. 95% CI for the odds ratio: $\exp(\hat\beta_j \pm 1.96\,\operatorname{SE})$.

---

## 4. Likelihood-ratio test (the F-test's replacement)

For nested models (the reduced model drops $q$ terms):

$$
G^2 = 2\big[\ell(\hat{\boldsymbol\beta}_{\text{full}}) - \ell(\hat{\boldsymbol\beta}_{\text{reduced}})\big] \;\overset{H_0}{\sim}\; \chi^2_q .
$$

This is the deviance drop, $D_{\text{reduced}} - D_{\text{full}}$, with $D = -2\ell$. Used three ways: each one-predictor model against the year-only model (section 5), the spline against the straight line (section 6), and the full model against the full model minus one predictor (section 9). The LR tests treat rows as independent; given 27 repeat people, that is a negligible approximation.

$\Delta\text{AIC} = \text{AIC}_{\text{reduced}} - \text{AIC}_{\text{full}}$ with $\text{AIC} = -2\ell + 2k$. For one dropped term, $\Delta\text{AIC} = G^2 - 2$: positive means the term is worth its parameter.

---

## 5. One predictor at a time (the yes/no version of the SLRs)

Each model: $\operatorname{logit}\pi_i = \beta_0 + \beta_1 x_i + \beta_5 Y_i$, pooled 2025–26, SEs clustered by person. The LR test and pseudo-$R^2$ are against the year-only model.

$$
R^2_{\text{Tjur}} = \bar{\hat\pi}_{\,y=1} - \bar{\hat\pi}_{\,y=0}
\qquad
R^2_{\text{McFadden}} = 1 - \frac{\ell_{\text{model}}}{\ell_{\text{null}}}
$$

Tjur's is the gap between the average predicted probability of winners and of non-winners: 0 = no separation, 1 = perfect. Both run much lower than an OLS $R^2$ for a decent model; read them relative to each other, not against 0.7.

| predictor | odds ratio | 95% CI | Wald $z$ | $p$ | LR $\chi^2_1$ | Tjur $R^2$ | McFadden $R^2$ |
|---|---|---|---|---|---|---|---|
| AGI (per doubling) | 0.80 | 0.74–0.87 | −5.16 | <0.001 | 24.0 | 0.015 | 0.015 |
| matches (per match) | 1.19 | 1.15–1.22 | 11.42 | <0.001 | 138.4 | 0.089 | 0.085 |
| Worcester | 2.19 | 1.68–2.86 | 5.76 | <0.001 | 32.8 | 0.022 | 0.020 |
| woman | 1.16 | 0.90–1.51 | 1.15 | 0.25 | 1.4 | 0.001 | 0.001 |

---

## 6. Linearity in the log-odds

The model assumes $\eta$ is a straight line in $A$ and in $M$. Two checks:

**Plot** (`m01_linearity.png`): split students into tenths of the predictor; in each tenth $k$ with $s_k$ winners out of $n_k$, plot the empirical log-odds

$$
\hat\eta_k = \ln\frac{s_k + 0.5}{n_k - s_k + 0.5}
$$

against the tenth's median, with the fitted one-predictor line. (The 0.5 keeps an empty cell finite.) Points bending away from the line = nonlinearity. The matches panel leaves out zero-match students, who have an award rate of 0 by construction.

![Linearity check](figures/m01_linearity.png)

**Test**: replace the straight term with a natural cubic regression spline (`cr(x, df=4)` in patsy: 3 basis functions once centred against the intercept, so 2 more degrees of freedom than the line), other predictors unchanged, and LR-test the spline against the line ($\chi^2_2$). A spline is smooth and continuous; it is not bucketing.

| term | LR $\chi^2_2$ | $p$ | AIC line | AIC spline |
|---|---|---|---|---|
| AGI | 9.99 | 0.007 | 1491.7 | 1485.7 |
| matches | 6.03 | 0.049 | 1491.7 | 1489.7 |

AGI is **not** linear in the log-odds: flat to roughly $100–125K, then falling (the same shape as the 09-29 and 10-06 findings). The next rung should use the spline for AGI. Matches is close to linear; the gain is marginal.

---

## 7. Residual plots: QQ, histogram, residuals vs predicted

![Residual checks](figures/m01_residuals.png)

**Top row: the usual MLR plots, on deviance residuals**

$$
d_i = \operatorname{sign}(y_i - \hat\pi_i)\sqrt{-2\big[y_i\ln\hat\pi_i + (1-y_i)\ln(1-\hat\pi_i)\big]} .
$$

At a given $\hat\pi$, $d_i$ is either $+\sqrt{-2\ln\hat\pi}$ (winner) or $-\sqrt{-2\ln(1-\hat\pi)}$ (non-winner). So residuals vs predicted is two curves, the histogram is two lumps, and the QQ plot has a jump. **That is true of a perfect model too**, so these plots cannot test normality or equal variance. They are shown to make that visible.

**Bottom left and middle: randomized quantile residuals** (Dunn & Smyth, 1996). Let $F_i$ be the model's CDF for $y_i$, so $F_i(0)=1-\hat\pi_i$ and $F_i(1)=1$. Draw

$$
u_i \sim \text{Uniform}\big(F_i(y_i-1),\,F_i(y_i)\big)
=\begin{cases}\text{Uniform}(0,\,1-\hat\pi_i) & y_i=0\\ \text{Uniform}(1-\hat\pi_i,\,1) & y_i=1\end{cases},
\qquad r_i = \Phi^{-1}(u_i).
$$

Why it works: if the model is right, $P(u_i \le t) = t$ for every $t$ (the randomization fills in the gap a discrete CDF leaves), so $u_i \sim U(0,1)$ and $r_i \sim N(0,1)$ exactly. Their QQ plot and histogram mean what they mean in an MLR. (Draws use a fixed seed, so reruns give the same figure.)

| check | expected if the model is right | observed |
|---|---|---|
| mean / sd | 0 / 1 | 0.002 / 1.019 |
| skew / excess kurtosis | 0 / 0 | 0.04 / 0.12 |
| Shapiro–Wilk $p$ / Kolmogorov–Smirnov $p$ | large | 0.33 / 0.53 |
| sd in low / middle / top third of $\hat\pi$ (**equal variance**) | 1 / 1 / 1 | 1.01 / 1.03 / 1.02 |

**Bottom right: binned residuals vs predicted** (Gelman & Hill, 2007). Sort by $\hat\pi$, cut into $K = \lfloor\sqrt{n}\rfloor = 40$ bins of about 40, and plot each bin's average residual against $\pm 2$ standard errors:

$$
\bar r_k = \frac{1}{n_k}\sum_{i\in k}(y_i - \hat\pi_i),
\qquad
\pm\,2\sqrt{\frac{\bar\pi_k(1-\bar\pi_k)}{n_k}} .
$$

The bands widen toward $\hat\pi = 0.5$ because Bernoulli variance peaks there; that is the equal-variance structure the model is supposed to have. About 95% of bins should sit inside. Observed: **0 of 40 outside** (about 2 expected; $P(0 \text{ of } 40) = 0.95^{40} \approx 0.13$, and in-sample bands run slightly wide because the model was fit to these points).

Verdict: normality and equal variance, in the sense that applies to a 0/1 response, are satisfied. These checks bin by $\hat\pi$, not by AGI, so they do **not** catch the AGI bend in section 6.

---

## 8. Full model

Pooled 2025–26, year dummy, SEs clustered by person. $n = 1{,}602$, Tjur $R^2 = 0.102$, McFadden $R^2 = 0.096$.

| term | $\hat\beta$ | odds ratio | 95% CI | $z$ | $p$ |
|---|---|---|---|---|---|
| intercept | 0.767 | — | — | 0.96 | 0.34 |
| AGI (per doubling) | −0.216 | 0.81 | 0.73–0.88 | −4.59 | <0.001 |
| matches (per match) | 0.190 | 1.21 | 1.16–1.26 | 9.64 | <0.001 |
| Worcester | −0.390 | 0.68 | 0.46–0.99 | −1.99 | 0.047 |
| woman | −0.097 | 0.91 | 0.69–1.20 | −0.69 | 0.49 |
| 2026 | 0.122 | 1.13 | 0.88–1.46 | 0.94 | 0.35 |

**Worcester flips sign** (2.19 alone → 0.68 here). Worcester and matches correlate 0.49: Worcester students win more because they are matched more, and slightly less at an equal number of matches. Classic omitted-variable sign reversal.

**Effects as probabilities** (average adjusted predictions): set predictor $j$ to $v$ for every student, keep everything else at its real value, and average:

$$
\bar P(x_j = v) = \frac{1}{n}\sum_{i=1}^{n}\hat\pi\big(\mathbf{x}_i \text{ with } x_{ij} = v\big).
$$

| set every student's… | to | average predicted award chance |
|---|---|---|
| AGI | $60K / $140K / $250K | 23.7% / 19.7% / 17.2% |
| matches | 3 / 7 / 12 | 8.6% / 16.7% / 33.7% |
| Worcester | no / yes | 22.6% / 17.2% |
| gender | Man / Woman | 21.7% / 20.3% |

Across a realistic range, matches moves the award chance by 25 points and AGI by about 6.

---

## 9. Does each predictor matter?

Three separate questions, three tools.

**(a) Collinearity: VIF.** Regress predictor $j$ on the other predictors (OLS, with intercept) and take its $R_j^2$:

$$
\text{VIF}_j = \frac{1}{1-R_j^2}, \qquad \operatorname{SE}(\hat\beta_j) \propto \sqrt{\text{VIF}_j}.
$$

It says how much the overlap with other predictors inflates $\hat\beta_j$'s standard error. **It says nothing about whether $x_j$ matters**: a useless predictor can have VIF 1. Computed on the design matrix (the standard approximation; the exact logistic version weights by $\hat\pi(1-\hat\pi)$).

| | AGI | matches | Worcester | woman | 2026 |
|---|---|---|---|---|---|
| VIF | 1.11 | 1.36 | 1.46 | 1.02 | 1.01 |

All far below the usual worry line of 5. Largest correlation: Worcester–matches 0.49; AGI–Worcester −0.31.

**(b) Adds information given the others: drop-one LR test** (section 4), in-sample.

| dropped | $G^2$ ($\chi^2_1$) | $p$ | $\Delta$AIC |
|---|---|---|---|
| AGI | 18.4 | <0.001 | +16.4 |
| matches | 113.4 | <0.001 | +111.4 |
| Worcester | 4.6 | 0.031 | +2.6 |
| woman | 0.5 | 0.48 | −1.5 |

**(c) Improves prediction on new data**: section 10.

---

## 10. Out of sample: train on 2025, test on 2026

Each model is fit on the 775 students of 2025 (no year dummy, since one year) and predicts the 827 students of 2026. An out-of-time test: the model has to survive the 2026 changes (Halvey matching almost everyone, Becker).

**Brier score** (mean squared error of the probabilities; lower is better):

$$
\text{BS} = \frac{1}{n}\sum_{i=1}^{n}(\hat p_i - y_i)^2 .
$$

It is a proper scoring rule: its expected value is minimized by reporting the true probability, so it rewards calibration as well as ranking. Murphy's decomposition: $\text{BS} = \text{reliability} - \text{resolution} + \text{uncertainty}$, where uncertainty $= \bar y(1-\bar y)$ is fixed by the test set.

**Reference**: predict the 2025 award rate, $\bar y_{\text{train}} = 0.212$, for everyone. Its Brier is 0.1626 (close to $\bar y_{\text{test}}(1-\bar y_{\text{test}}) = 0.204 \times 0.796 = 0.162$, plus a small penalty for the base rate being slightly off).

**Brier skill score**: $\text{BSS} = 1 - \text{BS}_{\text{model}}/\text{BS}_{\text{ref}}$, the share of the reference's error removed. 0 = no better than the base rate; negative = worse.

**AUC**: the probability that a random winner gets a higher predicted probability than a random non-winner,

$$
\text{AUC} = P(\hat p_i > \hat p_j \mid y_i = 1, y_j = 0),
$$

the Mann–Whitney statistic. 0.5 = coin flip. It only measures ranking, not calibration.

| model (trained on 2025) | Brier | BSS | AUC | mean predicted |
|---|---|---|---|---|
| base rate | 0.1626 | 0 | 0.50 | 0.212 |
| only AGI | 0.1614 | 0.008 | 0.60 | 0.211 |
| only matches | 0.1466 | 0.099 | 0.72 | 0.191 |
| only Worcester | 0.1585 | 0.026 | 0.58 | 0.210 |
| only woman | 0.1628 | −0.001 | 0.51 | 0.211 |
| **all four** | **0.1450** | **0.108** | **0.72** | 0.189 |
| all four minus AGI | 0.1466 | 0.098 | 0.72 | 0.190 |
| all four minus matches | 0.1583 | 0.027 | 0.62 | 0.209 |
| all four minus Worcester | 0.1452 | 0.107 | 0.72 | 0.191 |
| all four minus woman | 0.1450 | 0.109 | 0.72 | 0.189 |

Actual 2026 award rate: 0.204.

**Paired bootstrap for "does dropping $x_j$ hurt?"** For each test student, the loss difference

$$
\Delta_i = (\hat p_{i}^{(-j)} - y_i)^2 - (\hat p_i - y_i)^2 ,
\qquad \bar\Delta = \text{BS}^{(-j)} - \text{BS}.
$$

Resample the 827 test students with replacement $B = 2{,}000$ times, recompute $\bar\Delta^{*}$ each time, and take the 2.5th and 97.5th percentiles. "Paired" means both models are scored on the same resampled students, which cancels the shared noise. Positive = the predictor helps.

| dropped | $\bar\Delta$ (Brier) | 95% CI | share of resamples where it helps |
|---|---|---|---|
| matches | +0.0133 | +0.0081 to +0.0185 | 100% |
| AGI | +0.0016 | −0.0012 to +0.0045 | 88% |
| Worcester | +0.0002 | −0.0015 to +0.0019 | 57% |
| woman | −0.00001 | −0.00004 to +0.00001 | 18% |

Caveat: this bootstrap holds the fitted models fixed and resamples only the test set, so it ignores uncertainty in the 2025 fit. The intervals are, if anything, too narrow. **Superseded by `model_02_bootstrap.md`**, which resamples people and refits every model in every replicate: intervals come out 1.1–1.4 times wider, and no conclusion changes.

**Calibration on 2026** (fifths of predicted probability):

| fifth | n | mean predicted | actual |
|---|---|---|---|
| Q1 | 166 | 0.070 | 0.072 |
| Q2 | 165 | 0.117 | 0.103 |
| Q3 | 165 | 0.161 | 0.176 |
| Q4 | 165 | 0.220 | 0.255 |
| Q5 | 166 | 0.377 | 0.416 |

Good ranking and close calibration; the model runs slightly low overall (18.9% vs 20.4%) and in the top two fifths, consistent with 2026 having slightly higher odds than 2025 at the same predictors (the pooled year odds ratio 1.13, not significant).

---

## 11. What it adds up to

- **Matches** does nearly all of the predicting: alone it gets 91% of the full model's Brier skill.
- **AGI** is clearly real in-sample ($p < 0.001$) but adds little to prediction (Brier gain not distinguishable from zero). Significant and predictive are different questions: AGI moves the award chance by a few points, matches by 25.
- **Worcester** matters only through matches; at an equal number of matches it slightly lowers the odds.
- **Gender** adds nothing by any test.
- **Collinearity** is not a problem (every VIF < 1.5).
- Residual checks pass; the one specification problem is the AGI bend, so the next rung uses a spline for AGI.

For the random forest: the relationships are close to linear in the log-odds and one predictor dominates, so the forest has to beat Brier 0.1450 / AUC 0.72 on the same 2026 test set. Expect roughly a tie.

**Not shown:** causation. Matches may partly reflect student effort (client question 8). AGI is self-reported (client question 5).

---

## 12. Assumptions, and how each was checked

Every assumption made writing the code or judging the model, with its status. Section 8 of the script (`_assumption_checks()`) reruns the model with each testable one relaxed; tables `tables/m01_assump_*.csv`.

### 12.1 The five that matter most

1. **Students are independent apart from repeat applicants.** Not true: each fund has a fixed number of awards, so students matched to the same fund compete, and their outcomes are negatively correlated within fund and year. Only person-level clustering is done. **Not tested;** it needs a match-level model with fund fixed effects (open item 1 in the findings log). This is the one assumption that could change an inference.
2. **Reported AGI is true AGI.** Self-reported, unverified, 47% round thousands. Random error in a predictor biases its coefficient toward 1 (no effect), so the true income effect may be stronger than 0.81. **Untestable** without the client (question 5).
3. **AGI is linear in the log-odds.** Rejected by the spline test ($p = 0.007$), and the reported model still uses the line. After the Bonferroni correction (12.6) the spline test is not significant ($p_{\text{adj}} = 0.11$ against α = 0.003), but the same bend has shown up in every earlier analysis of this data (09-29, 10-06, 10-08), so it is not a new, isolated result.
4. **`n_matched` measures eligibility, not effort.** If students pick their matches, it partly measures effort (client question 8). It also has a mechanical part: 75 students have no matches and no awards, and the model gets them right for free (12.4).
5. **Four predictors are enough for the claims made.** GPA and HS-senior vs college status are left out; every coefficient means "holding these four fixed". Descriptive, not causal.

### 12.2 Repeat applicants: same person or different?

The model has **one row per student-year**. A person is identified by `fake_first|fake_last` (there is no applicant ID; the data supports the names being stable across years, see `data-notes.md`).

| | n |
|---|---|
| people / student-years in the sample | 1,575 / 1,602 |
| people with a row in both 2025 and 2026 | 27 |
| their award rate in 2025 / 2026 | 51.9% / 25.9% |
| same outcome in both years | 18 of 27 |
| 2025 name collision (two different "Xai Amdur", one row kept) | 1 |
| rows resubmitted with different answers (most complete kept) | 6 |

How they were treated:

- **For the coefficients**, a repeat is two observations (one per year). Their applications differ (a year older, different matches, often HS senior → college), so each year's row is a real application.
- **For the standard errors**, they are one person: SEs are clustered on the name, so the two rows are not counted as independent evidence.
- **In the 2025 → 2026 test**, a repeat's 2025 row helps train the model that scores their 2026 row. That could flatter the test.
- **Within a year**, a person is never two rows: duplicates were resolved in `load.py`. The one name collision means two real 2025 applicants are one row, and one of them is missing.

What happens when each is relaxed:

| variant | n | AGI OR | matches OR | Worcester OR | woman OR |
|---|---|---|---|---|---|
| as reported | 1,602 | 0.806 | 1.209 | 0.677 | 0.907 |
| each person once (first year only) | 1,575 | 0.798 | 1.219 | 0.643 | 0.915 |
| drop collision and inconsistent resubmissions | 1,596 | 0.806 | 1.210 | 0.673 | 0.904 |

| 2026 test set | n | Brier | Brier skill | AUC |
|---|---|---|---|---|
| all 2026 students (as reported) | 827 | 0.1450 | 0.108 | 0.722 |
| repeats removed from the test set | 800 | 0.1425 | 0.118 | 0.736 |

Nothing moves. The test **improves** without the repeats, so they did not flatter it: they are harder to predict, because half won in 2025 and only a quarter won again in 2026 (most are now college students, who are matched to fewer funds).

### 12.3 Dropping the 35 other gender answers

| variant | n | AGI OR | matches OR | Worcester OR |
|---|---|---|---|---|
| Woman/Man only, gender in the model (as reported) | 1,602 | 0.806 | 1.209 | 0.677 |
| Woman/Man only, gender left out | 1,602 | 0.807 | 1.207 | 0.682 |
| every gender answer, gender left out | 1,637 | 0.809 | 1.205 | 0.673 |

No effect on the other coefficients.

### 12.4 Zero-match students

75 students, 0 awards.

| variant | n | AGI OR | matches OR | Worcester OR ($p$) | 2026 Brier skill | 2026 AUC |
|---|---|---|---|---|---|---|
| all students (as reported) | 1,602 | 0.806 | 1.209 | 0.677 (0.047) | 0.108 | 0.722 |
| 1+ match only | 1,527 | 0.805 | 1.194 | 0.706 (0.072) | 0.094 | 0.700 |

Coefficients barely move. The scores fall, because the zero-match students are free points. **The random forest should be compared on both versions**, and the 1+ match one is the fairer bar.

### 12.5 Year interactions, and an AGI × matches interaction

LR tests adding each predictor × 2026 interaction to the full model:

| interaction | $\chi^2$ | df | $p$ | OR 2025 | OR 2026 |
|---|---|---|---|---|---|
| AGI × 2026 | 0.23 | 1 | 0.63 | 0.79 | 0.82 |
| matches × 2026 | 1.38 | 1 | 0.24 | 1.19 | 1.23 |
| Worcester × 2026 | 0.83 | 1 | 0.36 | 0.59 | 0.77 |
| woman × 2026 | 0.36 | 1 | 0.55 | 0.99 | 0.84 |
| all four (joint) | 2.46 | 4 | 0.65 | | |

No evidence the coefficients change between years, so pooling is reasonable.

AGI × matches: $\chi^2_1 = 4.39$, $p = 0.036$. The AGI odds ratio per doubling is 0.93 at 3 matches, 0.84 at 7 and 0.74 at 12. That is the same pattern as the 10-06 and 10-08 findings: the income gradient is clearest among well-matched students. It does not survive the Bonferroni correction ($p_{\text{adj}} = 0.58$), so it stays "suggestive", as before.

### 12.6 Multiple testing (Bonferroni, α = 0.003)

**Significance throughout the folder: α = 0.003, two-sided, family-wise, Bonferroni within each family of tests** (`testing_rules.py`). Here the family is the 16 model tests. (The EDA in `eda_01_regression.md` uses the same rule, with each grouping table as its own family.)

- **Why correct at all.** With $m$ tests of true nulls at level α, the chance of at least one false positive is up to $1-(1-\alpha)^m$: 56% for 16 tests at 0.05.
- **Bonferroni.** Test each at $\alpha/m$; equivalently the adjusted $p$ is $\min(1, m\,p)$, significant when below α. By the union bound, $P(\text{any false positive}) \le \sum_i P(p_i < \alpha/m) \le m\cdot\alpha/m = \alpha$, whatever the dependence between tests. Holm's step-down version gives the same guarantee and never rejects fewer; Bonferroni is used because it is the simplest to state and check by hand.
- **Why 0.003.** It is about $|t| > 3$ (two-sided $p$ = 0.0027), the hurdle Harvey, Liu & Zhu (2016) argue a new finding should clear when many things have been tested. For this family the per-test cutoff is 0.003/16 = 0.00019.

| test | raw $p$ | adjusted $p$ (m = 16) | significant |
|---|---|---|---|
| one predictor: matches | 6 × 10⁻³² | < 10⁻²⁹ | yes |
| one predictor: Worcester | 1 × 10⁻⁸ | 2 × 10⁻⁷ | yes |
| one predictor: AGI | 1 × 10⁻⁶ | 0.00002 | yes |
| drop one: matches | 2 × 10⁻²⁶ | < 10⁻²⁴ | yes |
| drop one: AGI | 0.00002 | 0.0003 | yes |
| spline vs line: AGI | 0.0068 | 0.11 | no |
| drop one: Worcester | 0.031 | 0.50 | no |
| AGI × matches | 0.036 | 0.58 | no |
| spline vs line: matches | 0.049 | 0.79 | no |
| gender (2 tests), year interactions (5 tests) | 0.24–0.65 | 1 | no |

The five that were significant at 0.05 with Holm are the same five that are significant now, so tightening the rule changes no call for this model. (It does for the EDA: see `eda_01_regression.md`.)

Caveat: treating the 16 as one family is conservative, since several are checks rather than claims. Even so, "Worcester lowers the odds at equal matches" is not established by this model alone.

Reference: Harvey, C. R., Liu, Y., & Zhu, H. (2016). …and the cross-section of expected returns. *Review of Financial Studies*, 29(1), 5–68.

### 12.7 Randomized quantile residuals: does the pass depend on the seed?

Each draw of $u_i$ is random, so section 7 rests on one draw. Over 500 seeds: sd 0.95–1.05, skew −0.18 to 0.20; Shapiro–Wilk rejects at 0.05 in **5.8%** of seeds (5% expected if the model is right). The KS test rejects in 0.8%; it runs low because $\hat\beta$ was fit to these data, which pulls residuals toward the model. The pass is not a lucky seed.

### 12.8 Everything else

| assumption | status |
|---|---|
| `any_award` marks winners; 2026 cycle complete | checked (120 of 124 funds awarded) |
| dropping the 55 AGI < $1,000 doesn't bias the result | partly checked: they win at about 25%, like kept students under $50K; not a random group (24 report a benefit) |
| `n_matched` counted right; every match counts the same | dedupe and drafts handled; equal weighting is questionable (a Halvey match is 1 award for 667 students) |
| Worcester = town of residence is Worcester | assumed |
| logit link | assumed; a probit gives near-identical probabilities |
| enough events per parameter | about 333 winners for 5 slopes: fine |
| large-sample Wald and LR approximations | fine at n = 1,602 |
| LR tests ignore person clustering | negligible (27 repeats), but see 12.1 #1 |
| binned residual bands honest | slightly optimistic (in-sample) |
| VIF without logistic weights | standard; VIFs near 1, cannot matter |
| 2026 is a fair test of new data | one year, n = 827; says nothing about 2027 if matching changes again |
| bootstrap intervals honest | too narrow: ignores the 2025 fit's uncertainty and the fund competition |
| no year adjustment when predicting 2026 | the model under-predicts 2026 slightly (18.9% vs 20.4%) |
| predictors chosen without looking at this data | not quite: chosen with knowledge of earlier findings on the same data, so in-sample $p$-values are optimistic; the 2026 test is the honest check |

## Code map

| section | function in `model_01_award.py` |
|---|---|
| 1 | `load_sample()` |
| 3 | `fit()` (cluster-robust logit), `main()` §4 |
| 4 | `lr_test()` |
| 5 | `main()` §2, `tjur_r2()` |
| 6 | `main()` §3, `_linearity_figure()` |
| 7 | `_residual_checks()` |
| 8 | `main()` §4 |
| 9 | `main()` §5–6 |
| 10 | `main()` §7, `brier()` |
| 12 | `_assumption_checks()`, `_oos()` |

## References

- Dunn, P. K. & Smyth, G. K. (1996). Randomized quantile residuals. *Journal of Computational and Graphical Statistics* 5(3), 236–244.
- Gelman, A. & Hill, J. (2007). *Data Analysis Using Regression and Multilevel/Hierarchical Models*, §5.6 (binned residual plots).
- Tjur, T. (2009). Coefficients of determination in logistic regression models. *The American Statistician* 63(4), 366–372.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review* 78(1), 1–3.
