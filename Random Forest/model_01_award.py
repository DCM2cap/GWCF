"""
model_01_award.py — first step toward the prediction model: award yes/no from four predictors.

Built 2026-11-05. The prediction project compares a random forest against simpler models, all
predicting `any_award` (did the student win at least one award). This script builds the simple
end of that ladder and checks whether each predictor earns its place.

Predictors (chosen by Conor): AGI, number of matches, Worcester vs elsewhere, gender.

  1. sample: 2025–26 general applicants, AGI kept, gender Woman or Man
  2. one-predictor logistic regressions (the yes/no version of running SLRs)
  3. linearity in the log-odds: straight line vs a smooth spline, for AGI and matches
  3b. residual plots: the usual QQ / histogram / residuals-vs-predicted, and the versions that
      are valid for a 0/1 response (randomized quantile residuals, binned residuals)
  4. the full multiple logistic regression, effects reported as probabilities
  5. VIF (collinearity check; it does NOT measure whether a predictor matters)
  6. does each predictor matter? drop-one likelihood-ratio tests
  7. out of sample: train on 2025, test on 2026; Brier, Brier skill score, AUC,
     and the change in Brier when each predictor is dropped (paired bootstrap CI)
  8. assumption checks (added 2026-11-05): repeat applicants, the gender exclusion, zero-match
     students, year interactions, an AGI x matches interaction, randomized-residual seeds,
     and a Bonferroni correction at alpha = 0.003 for the number of tests run (testing_rules.py)

Why logistic and not SLR/MLR: the response is 0/1. Normality and equal variance of residuals
cannot hold for a 0/1 response (residuals take two values; variance is p(1-p)), so the LINE
checks become: Linearity in the log-odds (section 3) and Independence (repeat applicants,
handled by clustering standard errors on the person). R² becomes Tjur's R² (mean predicted
probability for winners minus for non-winners) and McFadden's pseudo-R². The F-test becomes a
likelihood-ratio test.

Lives in "Random Forest/". Reads data/processed only (paths from src/config.py).
Tables -> "Random Forest/tables/m01_*.csv"; figures -> "Random Forest/figures/m01_*.png".
Run from the repo root: python "Random Forest/model_01_award.py"
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                 # the "Random Forest" folder
sys.path.insert(0, str(HERE.parent / "src"))           # so `import config` finds src/config.py

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.metrics import roc_auc_score
from statsmodels.stats.outliers_influence import variance_inflation_factor

import config as C

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
TABLE_DIR, FIG_DIR = HERE / "tables", HERE / "figures"   # outputs stay inside this folder
T = lambda name, df: df.to_csv(TABLE_DIR / f"m01_{name}.csv")
SEED = 20261105
N_BOOT = 2000

# the four predictors, as model terms
TERMS = {
    "AGI (log2)": "l2agi",       # one unit = a doubling of AGI
    "matches": "n_matched",
    "Worcester": "worc",
    "woman": "woman",
}


def load_sample():
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str}, low_memory=False)
    a = s[s.year.isin(C.DEMOGRAPHIC_YEARS)].copy()
    n0 = len(a)
    no_agi = a.agi.isna().sum()
    a = a[a.agi.notna()]
    # gender: Woman vs Man. The other answers (Non-binary 17, prefer not 10, Transgender 9,
    # Intersex 1) are too few to estimate separately, and some are below the small-cell rule.
    other_gender = (~a.gender.isin(["Woman", "Man"])).sum()
    a = a[a.gender.isin(["Woman", "Man"])].copy()
    a["y"] = a.any_award.astype(int)
    a["l2agi"] = np.log2(a.agi)
    a["worc"] = a.worcester.astype(bool).astype(int)
    a["woman"] = (a.gender == "Woman").astype(int)
    a["yr26"] = (a.year == 2026).astype(int)
    a["person"] = a.fake_first.str.strip() + "|" + a.fake_last.str.strip()
    flow = pd.Series({"2025–26 general applicants": n0, "dropped: AGI missing (below $1,000)": no_agi,
                      "dropped: gender not Woman/Man": other_gender, "model sample": len(a),
                      "  of whom 2025": (a.year == 2025).sum(), "  of whom 2026": (a.year == 2026).sum(),
                      "award rate": round(a.y.mean(), 3)})
    return a, flow


def fit(formula, d, cluster=True):
    kw = dict(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.person)[0]}) if cluster else {}
    return smf.logit(formula, d).fit(disp=0, **kw)


def tjur_r2(f, d):
    p = f.predict(d)
    return p[d.y == 1].mean() - p[d.y == 0].mean()


def lr_test(big, small):
    """Likelihood-ratio test. Assumes independent rows; clustering barely matters here
    (79 repeat student-years; see findings 10-01), so the plain LR test is reported."""
    stat = 2 * (big.llf - small.llf)
    df = big.df_model - small.df_model
    return stat, int(df), stats.chi2.sf(stat, df)


def brier(y, p):
    return np.mean((p - y) ** 2)


def main():
    TABLE_DIR.mkdir(parents=True, exist_ok=True); FIG_DIR.mkdir(parents=True, exist_ok=True)
    a, flow = load_sample()
    print("=== 1. sample ===\n" + flow.to_string()); T("sample", flow.to_frame("n"))

    null = fit("y ~ yr26", a)

    # ---- 2. one-predictor logistic regressions ---------------------------------------
    print("\n=== 2. one-predictor logistic regressions (2025–26 pooled, year dummy, SEs clustered by person) ===")
    rows = []
    for label, term in TERMS.items():
        f = fit(f"y ~ {term} + yr26", a)
        lr, df, p_lr = lr_test(f, null)
        lo, hi = np.exp(f.conf_int().loc[term])
        rows.append({"predictor": label, "coef": f.params[term], "odds_ratio": np.exp(f.params[term]),
                     "or_ci_low": lo, "or_ci_high": hi, "wald_z": f.tvalues[term], "p_wald": f.pvalues[term],
                     "lr_chi2": lr, "p_lr": p_lr, "tjur_r2": tjur_r2(f, a),
                     "mcfadden_r2": 1 - f.llf / null.llf})
    one = pd.DataFrame(rows).set_index("predictor")
    print(one.round(4).to_string()); T("one_predictor", one)

    # ---- 3. linearity in the log-odds ------------------------------------------------
    # Straight line vs a natural cubic regression spline: smooth and continuous, not bins.
    # cr(df=4) is 3 terms once centred, so 2 more degrees of freedom than the line.
    # A significant LR test says the straight line misses a real bend.
    print("\n=== 3. linearity in the log-odds: straight line vs natural cubic spline ===")
    rows = []
    for label, term, rest in [("AGI (log2)", "l2agi", "n_matched + worc + woman + yr26"),
                              ("matches", "n_matched", "l2agi + worc + woman + yr26")]:
        lin = fit(f"y ~ {term} + {rest}", a, cluster=False)
        spl = fit(f"y ~ cr({term}, df=4) + {rest}", a, cluster=False)
        stat, df, p = lr_test(spl, lin)
        rows.append({"predictor": label, "lr_chi2": stat, "df": df, "p": p,
                     "aic_line": lin.aic, "aic_spline": spl.aic})
    lin_t = pd.DataFrame(rows).set_index("predictor")
    print(lin_t.round(4).to_string()); T("linearity", lin_t)
    _linearity_figure(a)

    # ---- 4. the full model -----------------------------------------------------------
    full_f = "y ~ l2agi + n_matched + worc + woman + yr26"
    full = fit(full_f, a)
    print("\n=== 4. full model (2025–26 pooled, SEs clustered by person) ===")
    ci = np.exp(full.conf_int())
    coef = pd.DataFrame({"coef": full.params, "odds_ratio": np.exp(full.params), "or_ci_low": ci[0],
                         "or_ci_high": ci[1], "z": full.tvalues, "p": full.pvalues})
    print(coef.round(4).to_string())
    print(f"n = {int(full.nobs)}, Tjur R² = {tjur_r2(full, a):.3f}, McFadden R² = {1 - full.llf / null.llf:.3f}")
    T("full_model", coef)
    _residual_checks(full, a)

    # effects as probabilities: average predicted award probability if every student had the
    # given value (other predictors left at their real values)
    print("\n--- effects as probabilities (average predicted award chance) ---")
    rows = []
    for label, col, vals in [("AGI", "agi", [60e3, 140e3, 250e3]),
                             ("matches", "n_matched", [3, 7, 12]),
                             ("Worcester", "worc", [0, 1]),
                             ("woman", "woman", [0, 1])]:
        for v in vals:
            d = a.copy(); d[col] = v
            if col == "agi":
                d["l2agi"] = np.log2(v)
            rows.append({"predictor": label, "set_to": v, "avg_pred_prob": full.predict(d).mean()})
    eff = pd.DataFrame(rows)
    print(eff.round(3).to_string(index=False)); T("effects_prob", eff)

    # ---- 5. VIF ----------------------------------------------------------------------
    print("\n=== 5. VIF (collinearity among predictors; >5 is the usual worry line) ===")
    X = a[["l2agi", "n_matched", "worc", "woman", "yr26"]].assign(const=1.0)
    vif = pd.Series({c: variance_inflation_factor(X.values, i) for i, c in enumerate(X.columns) if c != "const"},
                    name="vif")
    corr = a[["l2agi", "n_matched", "worc", "woman"]].corr().round(3)
    print(vif.round(3).to_string()); print("correlations:\n" + corr.to_string())
    T("vif", vif.to_frame()); T("corr", corr)

    # ---- 6. drop-one likelihood-ratio tests ------------------------------------------
    print("\n=== 6. does each predictor matter given the others? (drop-one LR tests, in-sample) ===")
    full_nc = fit(full_f, a, cluster=False)
    rows = []
    for label, term in TERMS.items():
        rest = " + ".join(t for t in TERMS.values() if t != term)
        red = fit(f"y ~ {rest} + yr26", a, cluster=False)
        stat, df, p = lr_test(full_nc, red)
        rows.append({"dropped": label, "lr_chi2": stat, "df": df, "p": p, "delta_aic": red.aic - full_nc.aic})
    drop = pd.DataFrame(rows).set_index("dropped")
    print("(delta_aic > 0: the model is worse without it)")
    print(drop.round(4).to_string()); T("drop_one", drop)

    # ---- 7. out of sample: train 2025, test 2026 --------------------------------------
    print("\n=== 7. out of sample: train on 2025, test on 2026 ===")
    tr, te = a[a.year == 2025], a[a.year == 2026]
    y = te.y.values
    base_rate = tr.y.mean()
    preds = {"base rate (2025 award rate)": np.full(len(te), base_rate)}
    for label, term in TERMS.items():
        preds[f"only {label}"] = fit(f"y ~ {term}", tr, cluster=False).predict(te).values
    full_tt = " + ".join(TERMS.values())
    preds["all four"] = fit(f"y ~ {full_tt}", tr, cluster=False).predict(te).values
    for label, term in TERMS.items():
        rest = " + ".join(t for t in TERMS.values() if t != term)
        preds[f"all four minus {label}"] = fit(f"y ~ {rest}", tr, cluster=False).predict(te).values

    bs_ref = brier(y, preds["base rate (2025 award rate)"])
    rows = []
    for k, p in preds.items():
        bs = brier(y, p)
        rows.append({"model": k, "brier": bs, "brier_skill": 1 - bs / bs_ref,
                     "auc": roc_auc_score(y, p) if p.std() > 0 else 0.5, "mean_pred": p.mean()})
    oos = pd.DataFrame(rows).set_index("model")
    print(f"train n = {len(tr)} (award rate {base_rate:.3f}), test n = {len(te)} (award rate {y.mean():.3f})")
    print(oos.round(4).to_string()); T("out_of_sample", oos)

    # paired bootstrap over test students: Brier(full minus X) - Brier(full). Positive = X helps.
    print("\n--- change in 2026 Brier when each predictor is dropped (paired bootstrap, 95% CI) ---")
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(y), size=(N_BOOT, len(y)))
    se_full = (preds["all four"] - y) ** 2
    rows = []
    for label in TERMS:
        se_red = (preds[f"all four minus {label}"] - y) ** 2
        diff = se_red - se_full
        boot = diff[idx].mean(axis=1)
        rows.append({"dropped": label, "delta_brier": diff.mean(), "ci_low": np.percentile(boot, 2.5),
                     "ci_high": np.percentile(boot, 97.5), "share_boot_helps": (boot > 0).mean()})
    dboot = pd.DataFrame(rows).set_index("dropped")
    print("(delta_brier > 0: test predictions get worse without it)")
    print(dboot.to_string(float_format=lambda v: f"{v:.5f}")); T("drop_one_brier", dboot)

    # calibration of the full model on 2026, by fifths of predicted probability
    te = te.assign(p=preds["all four"])
    te["fifth"] = pd.qcut(te.p, 5, labels=[f"Q{i}" for i in range(1, 6)])
    cal = te.groupby("fifth", observed=True).agg(n=("y", "size"), mean_pred=("p", "mean"), actual=("y", "mean"))
    print("\n--- calibration on 2026 (fifths of predicted probability) ---\n" + cal.round(3).to_string())
    T("calibration", cal)

    _assumption_checks(a)
    return a


def _oos(d, formula="y ~ l2agi + n_matched + worc + woman", test_mask=None):
    """Train on 2025, test on 2026 (optionally a subset of 2026). Returns n, Brier, BSS, AUC."""
    tr, te = d[d.year == 2025], d[d.year == 2026]
    if test_mask is not None:
        te = te[test_mask(te, tr)]
    p = fit(formula, tr, cluster=False).predict(te).values
    y = te.y.values
    bs, ref = brier(y, p), brier(y, np.full(len(y), tr.y.mean()))
    return {"test_n": len(te), "brier": bs, "brier_skill": 1 - bs / ref, "auc": roc_auc_score(y, p)}


def _coefs(f, terms=("l2agi", "n_matched", "worc", "woman")):
    return {f"OR_{t}": np.exp(f.params[t]) for t in terms if t in f.params} | \
           {f"p_{t}": f.pvalues[t] for t in terms if t in f.params}


def _assumption_checks(a):
    """Section 8. Each check reruns the model with one assumption relaxed and reports what moves."""
    print("\n=== 8. assumption checks ===")
    full_f = "y ~ l2agi + n_matched + worc + woman + yr26"
    base = fit(full_f, a)

    # ---- 8a. repeat applicants -------------------------------------------------------
    # The model has one row per student-YEAR. A person who applied in both years is two rows.
    # Standard errors are clustered on the person (fake_first|fake_last), so the two rows are
    # treated as one person for uncertainty, but as two observations for the coefficients and in
    # the 2025 -> 2026 split, where a repeat's 2025 row trains the model that scores their 2026 row.
    both = a.groupby("person").year.nunique()
    repeat_people = set(both[both > 1].index)
    a = a.assign(repeat=a.person.isin(repeat_people))
    rp = a[a.repeat]
    rep = pd.Series({
        "people in the sample": a.person.nunique(),
        "student-years in the sample": len(a),
        "people with a row in both 2025 and 2026": len(repeat_people),
        "  their 2025 award rate": round(rp[rp.year == 2025].y.mean(), 3),
        "  their 2026 award rate": round(rp[rp.year == 2026].y.mean(), 3),
        "  same award outcome in both years": int((rp.pivot_table(index="person", columns="year", values="y")
                                                  .pipe(lambda t: (t[2025] == t[2026]).sum()))),
        "2025 rows flagged id_collision (two people, one name, one row kept)": int(a.id_collision.fillna(False).astype(bool).sum()),
        "rows flagged general_rows_differ (resubmitted with different answers)": int(a.general_rows_differ.fillna(False).astype(bool).sum()),
    })
    print("--- 8a. repeat applicants ---\n" + rep.to_string()); T("assump_repeats", rep.to_frame("value"))

    rows = []
    rows.append({"variant": "as reported (all rows, clustered by person)", "n": int(base.nobs)} | _coefs(base))
    first = a.sort_values("year").drop_duplicates("person")             # each person once: first year seen
    f1 = fit(full_f, first)
    rows.append({"variant": "each person once (first year only)", "n": int(f1.nobs)} | _coefs(f1))
    clean = a[~a.id_collision.fillna(False).astype(bool) & ~a.general_rows_differ.fillna(False).astype(bool)]
    f2 = fit(full_f, clean)
    rows.append({"variant": "drop name collision and inconsistent resubmissions", "n": int(f2.nobs)} | _coefs(f2))
    rc = pd.DataFrame(rows).set_index("variant")
    print(rc.round(4).to_string()); T("assump_repeats_coefs", rc)

    oo = pd.DataFrame([
        {"test set": "all 2026 students"} | _oos(a),
        {"test set": "2026 students NOT in 2025 (repeats removed from test)"} |
        _oos(a, test_mask=lambda te, tr: ~te.person.isin(set(tr.person))),
    ]).set_index("test set")
    print(oo.round(4).to_string()); T("assump_repeats_oos", oo)

    # ---- 8b. gender exclusion --------------------------------------------------------
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str}, low_memory=False)
    g = s[s.year.isin(C.DEMOGRAPHIC_YEARS) & s.agi.notna()].copy()
    g["y"] = g.any_award.astype(int); g["l2agi"] = np.log2(g.agi)
    g["worc"] = g.worcester.astype(bool).astype(int); g["yr26"] = (g.year == 2026).astype(int)
    g["person"] = g.fake_first.str.strip() + "|" + g.fake_last.str.strip()
    no_g = "y ~ l2agi + n_matched + worc + yr26"
    ge = pd.DataFrame([
        {"variant": "Woman/Man only, gender in model (as reported)", "n": int(base.nobs)} | _coefs(base),
        {"variant": "Woman/Man only, gender left out", "n": len(a)} | _coefs(fit(no_g, a)),
        {"variant": "every gender answer, gender left out", "n": len(g)} | _coefs(fit(no_g, g)),
    ]).set_index("variant")
    print("\n--- 8b. does dropping the 35 other gender answers move anything? ---\n" + ge.round(4).to_string())
    T("assump_gender", ge)

    # ---- 8c. zero-match students -------------------------------------------------------
    z = a[a.n_matched > 0]
    zf = fit(full_f, z)
    zc = pd.DataFrame([
        {"variant": "all students (as reported)", "n": int(base.nobs)} | _coefs(base) | _oos(a),
        {"variant": "1+ match only", "n": int(zf.nobs)} | _coefs(zf) | _oos(z),
    ]).set_index("variant")
    print(f"\n--- 8c. zero-match students ({(a.n_matched == 0).sum()} students, "
          f"{int(a[a.n_matched == 0].y.sum())} awards): coefficients and 2026 scores without them ---")
    print(zc.round(4).to_string()); T("assump_zero_match", zc)

    # ---- 8d. same coefficients in both years? ------------------------------------------
    base_nc = fit(full_f, a, cluster=False)
    rows = []
    for t in TERMS.values():
        f = fit(f"{full_f} + {t}:yr26", a, cluster=False)
        stat, df, p = lr_test(f, base_nc)
        rows.append({"test": f"{t} x 2026", "lr_chi2": stat, "df": df, "p": p,
                     "OR_2025": np.exp(f.params[t]), "OR_2026": np.exp(f.params[t] + f.params[f"{t}:yr26"])})
    fj = fit(f"{full_f} + (l2agi + n_matched + worc + woman):yr26", a, cluster=False)
    stat, df, p = lr_test(fj, base_nc)
    rows.append({"test": "all four x 2026 (joint)", "lr_chi2": stat, "df": df, "p": p})
    yi = pd.DataFrame(rows).set_index("test")
    print("\n--- 8d. do the coefficients differ between 2025 and 2026? ---\n" + yi.round(4).to_string())
    T("assump_year_interactions", yi)

    # ---- 8e. AGI x matches -------------------------------------------------------------
    fi = fit(f"{full_f} + l2agi:n_matched", a, cluster=False)
    stat, df, p = lr_test(fi, base_nc)
    b1, b3 = fi.params["l2agi"], fi.params["l2agi:n_matched"]
    ix = pd.Series({"lr_chi2": stat, "df": df, "p": p, "OR_interaction": np.exp(b3),
                    "AGI OR per doubling at 3 matches": np.exp(b1 + 3 * b3),
                    "AGI OR per doubling at 7 matches": np.exp(b1 + 7 * b3),
                    "AGI OR per doubling at 12 matches": np.exp(b1 + 12 * b3)})
    print("\n--- 8e. does the AGI effect depend on matches? ---\n" + ix.round(4).to_string())
    T("assump_agi_x_matches", ix.to_frame("value"))

    # ---- 8f. randomized quantile residuals: does the pass depend on the seed? ------------
    p_hat = base.predict(a).values; y = a.y.values
    lo = np.where(y == 1, 1 - p_hat, 0.0); hi = np.where(y == 1, 1.0, 1 - p_hat)
    rows = []
    for seed in range(500):
        rq = stats.norm.ppf(np.random.default_rng(seed).uniform(lo, hi))
        rows.append({"sd": rq.std(ddof=1), "skew": stats.skew(rq), "shapiro_p": stats.shapiro(rq).pvalue,
                     "ks_p": stats.kstest(rq, "norm").pvalue})
    sd = pd.DataFrame(rows)
    sq = pd.Series({"seeds": len(sd), "sd min": sd["sd"].min(), "sd max": sd["sd"].max(),
                    "skew min": sd["skew"].min(), "skew max": sd["skew"].max(),
                    "share Shapiro p < 0.05": (sd.shapiro_p < 0.05).mean(),
                    "share KS p < 0.05": (sd.ks_p < 0.05).mean(),
                    "(if the model is right, both shares are about 0.05)": np.nan})
    print("\n--- 8f. randomized quantile residuals over 500 seeds ---\n" + sq.round(4).to_string())
    T("assump_rqr_seeds", sq.to_frame("value"))

    # ---- 8g. multiple testing ------------------------------------------------------------
    # Bonferroni at ALPHA = 0.003 (testing_rules.py): adjusted p = min(1, m * p) over the m tests here.
    one = pd.read_csv(TABLE_DIR / "m01_one_predictor.csv", index_col=0)
    lin = pd.read_csv(TABLE_DIR / "m01_linearity.csv", index_col=0)
    drop = pd.read_csv(TABLE_DIR / "m01_drop_one.csv", index_col=0)
    fam = pd.concat([
        one.p_lr.rename(lambda k: f"one predictor: {k}"),
        lin.p.rename(lambda k: f"spline vs line: {k}"),
        drop.p.rename(lambda k: f"drop one: {k}"),
        yi.p.rename(lambda k: f"year interaction: {k}"),
        pd.Series({"AGI x matches": p}),
    ]).rename("p").to_frame()
    from testing_rules import ALPHA, adjust
    fam["m"] = len(fam)
    fam["p_adj"] = adjust(fam.p)
    fam["significant"] = fam.p_adj < ALPHA
    print(f"\n--- 8g. Bonferroni over the {len(fam)} tests run, alpha = {ALPHA} ---\n" + fam.round(5).to_string())
    T("assump_multiple_testing", fam)


def _residual_checks(f, a):
    """Section 3b. Top row: the usual MLR plots on deviance residuals. With a 0/1 response they
    cannot look normal or evenly spread, whatever the model: at each predicted p the residual
    takes only two values, so residuals vs predicted is two curved bands and the histogram is
    two lumps. Bottom row: the valid versions.
      - randomized quantile residuals (Dunn & Smyth 1996): u drawn uniformly over the part of the
        model's CDF the observed y occupies, then r = Phi^-1(u). If the model is right, r is
        exactly N(0,1), so the QQ plot and histogram mean what they mean in an MLR.
      - binned residual plot (Gelman & Hill 2007): observed minus predicted, averaged within
        bins of predicted probability, against +/- 2 SE bands. This is the equal-variance /
        fit check for a logistic model: about 95% of bins should sit inside the bands."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    p = f.predict(a).values; y = a.y.values
    dev = np.sign(y - p) * np.sqrt(-2 * (y * np.log(p) + (1 - y) * np.log(1 - p)))
    rng = np.random.default_rng(SEED)
    lo = np.where(y == 1, 1 - p, 0.0); hi = np.where(y == 1, 1.0, 1 - p)
    rq = stats.norm.ppf(rng.uniform(lo, hi))

    nb = int(np.sqrt(len(p)))                                  # about 40 bins of about 40 students
    order = np.argsort(p); bins = np.array_split(order, nb)
    bt = pd.DataFrame({"mean_pred": [p[b].mean() for b in bins], "mean_resid": [(y[b] - p[b]).mean() for b in bins],
                       "n": [len(b) for b in bins]})
    bt["se2"] = 2 * np.sqrt(bt.mean_pred * (1 - bt.mean_pred) / bt.n)
    bt["outside"] = bt.mean_resid.abs() > bt.se2

    ks = stats.kstest(rq, "norm")
    sw = stats.shapiro(rq)
    chk = pd.Series({"rq_mean": rq.mean(), "rq_sd": rq.std(ddof=1), "rq_skew": stats.skew(rq),
                     "rq_excess_kurtosis": stats.kurtosis(rq), "ks_p": ks.pvalue, "shapiro_p": sw.pvalue,
                     "binned_n_bins": nb, "binned_share_outside_2se": bt.outside.mean(),
                     "rq_sd_low_third_pred": rq[p <= np.quantile(p, 1 / 3)].std(ddof=1),
                     "rq_sd_mid_third_pred": rq[(p > np.quantile(p, 1 / 3)) & (p <= np.quantile(p, 2 / 3))].std(ddof=1),
                     "rq_sd_top_third_pred": rq[p > np.quantile(p, 2 / 3)].std(ddof=1)})
    print("\n=== 3b. residual checks (full model) ===")
    print("randomized quantile residuals should be N(0,1): mean 0, sd 1, skew 0, excess kurtosis 0;")
    print("equal variance: their sd should be about 1 in every third of predicted probability;")
    print("binned residuals: about 5% of bins outside +/- 2 SE.")
    print(chk.round(3).to_string()); T("residual_checks", chk.to_frame("value")); T("binned_residuals", bt)

    fig, ax = plt.subplots(2, 3, figsize=(13, 8))
    c0, c1 = "#1f77b4", "#ff7f0e"
    # top row: the usual plots, deviance residuals
    stats.probplot(dev, dist="norm", plot=ax[0, 0]); ax[0, 0].set_title("QQ plot, deviance residuals", fontsize=9)
    ax[0, 1].hist(dev, bins=40, color="0.6"); ax[0, 1].set_title("histogram, deviance residuals", fontsize=9)
    ax[0, 2].scatter(p[y == 0], dev[y == 0], s=4, color=c0, label="no award")
    ax[0, 2].scatter(p[y == 1], dev[y == 1], s=4, color=c1, label="award")
    ax[0, 2].axhline(0, color="0.4", lw=0.8); ax[0, 2].legend(fontsize=8, frameon=False)
    ax[0, 2].set_xlabel("predicted probability"); ax[0, 2].set_ylabel("deviance residual")
    ax[0, 2].set_title("residuals vs predicted: two bands by construction", fontsize=9)
    # bottom row: valid versions
    stats.probplot(rq, dist="norm", plot=ax[1, 0]); ax[1, 0].set_title("QQ plot, randomized quantile residuals", fontsize=9)
    xs = np.linspace(-4, 4, 200)
    ax[1, 1].hist(rq, bins=40, density=True, color=c0, alpha=0.7)
    ax[1, 1].plot(xs, stats.norm.pdf(xs), color="0.2", lw=1, label="N(0,1)")
    ax[1, 1].legend(fontsize=8, frameon=False); ax[1, 1].set_title("histogram, randomized quantile residuals", fontsize=9)
    ax[1, 2].plot(bt.mean_pred, bt.se2, color="0.5", lw=0.8); ax[1, 2].plot(bt.mean_pred, -bt.se2, color="0.5", lw=0.8)
    ax[1, 2].scatter(bt.mean_pred, bt.mean_resid, s=14, color=np.where(bt.outside, "#d62728", c0))
    ax[1, 2].axhline(0, color="0.4", lw=0.8)
    ax[1, 2].set_xlabel("predicted probability (bin average)"); ax[1, 2].set_ylabel("observed − predicted (bin average)")
    ax[1, 2].set_title(f"binned residuals vs predicted, ±2 SE ({bt.outside.sum()} of {nb} bins outside)", fontsize=9)
    for a_ in ax[:, 0]:
        a_.get_lines()[0].set_markersize(2)
    fig.suptitle("Residual checks, full model (award ~ AGI + matches + Worcester + woman + year). "
                 "Top: usual MLR plots (uninformative for 0/1). Bottom: valid versions.", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "m01_residuals.png", dpi=150)
    plt.close(fig)


def _linearity_figure(a):
    """Empirical log-odds by tenth of each predictor, with the fitted straight line.
    Points off the line = the straight line is missing a bend."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, col, xlabel in [(axes[0], "l2agi", "AGI (log2 scale)"), (axes[1], "n_matched", "number of matches")]:
        d = a[a.n_matched > 0] if col == "n_matched" else a
        q = pd.qcut(d[col], 10, duplicates="drop")
        g = d.groupby(q, observed=True).agg(x=(col, "median"), k=("y", "sum"), n=("y", "size"))
        g["logit"] = np.log((g.k + 0.5) / (g.n - g.k + 0.5))   # +0.5 keeps empty cells finite
        f = smf.logit(f"y ~ {col}", d).fit(disp=0)
        xs = np.linspace(d[col].min(), d[col].max(), 100)
        ax.plot(xs, f.params.iloc[0] + f.params.iloc[1] * xs, color="0.4", lw=1, label="straight line")
        ax.scatter(g.x, g.logit, s=g.n / 3, color="#1f77b4", label="tenth of students")
        ax.set_xlabel(xlabel); ax.set_ylabel("log-odds of an award")
        if col == "l2agi":
            ticks = [10_000, 30_000, 100_000, 300_000, 1_000_000]
            ax.set_xticks(np.log2(ticks)); ax.set_xticklabels(["$10K", "$30K", "$100K", "$300K", "$1M"])
    axes[1].set_title("students with 1+ match", fontsize=9)
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Linearity check: empirical log-odds by tenth of each predictor (2025–26)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "m01_linearity.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
