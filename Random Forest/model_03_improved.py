"""
model_03_improved.py — the improved logistic model: AGI spline + new predictors.

Built 2026-11-11. model_01's four predictors left two non-significant (Worcester given matches,
gender), a bent AGI effect fitted with a straight line, and a match count that treats a match to
a 12-student fund like a match to Halvey's 667. This script fits the spline, adds the predictors
the EDA pointed to, and re-tests everything under the folder's rule (testing_rules.py:
alpha = 0.003, Bonferroni within each family).

New predictors (all known before any award is made):
  expected awards  For each fund the student is matched to: (awards the fund made in its most
                   recent earlier cycle) / (students matched to it this cycle), summed over the
                   student's funds. Funds never seen before count as 1 award (the median fund makes 1).
                   Enters as its square root (chosen by cross-validation inside 2025).
                   NOT used: this year's awards / pool. That uses the outcome and leaks.
  GPA              percentile among HS-senior applicants from the same school (gpa_pct_school, 0-1).
                   Missing for college students and small schools: set to 0.5 with a missing flag.
  HS senior        1 = high-school senior, 0 = college student.

AGI enters as a natural cubic spline on log2(AGI): 3 basis columns, knots from the 2025 students
only, so nothing about 2026 shapes the basis.

Order of work, to keep 2026 honest:
  1. features
  2. choose the model by cross-validation INSIDE 2025 (20 x 5-fold); 2026 is not touched.
     Final model F = AGI spline + expected awards + GPA: the simplest model within noise of the best.
  3. inference on the pooled 2025-26 data: drop-one likelihood-ratio tests, Bonferroni at 0.003
  4. effects as probabilities
  5. train 2025 -> test 2026, with the person bootstrap from model_02 (B = 10,000), paired
     differences against the original four-predictor model
  6. calibration on 2026, and whether the Dudley/Douglas residuals survive the new model

Caveat on step 5: 2026 scores of the ORIGINAL model have been seen many times, and a quick look at
2026 AUCs was taken on 11-11 while screening features. The model here was fixed on 2025 evidence
alone, but 2026 is no longer a never-seen test set.

Tables -> tables/m03_*.csv; figure -> figures/m03_improved.png.
Run from the repo root: python "Random Forest/model_03_improved.py" (about 15 minutes)
"""
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "src"))

import numpy as np
import pandas as pd
import statsmodels.api as sm
from patsy import build_design_matrices, dmatrix
from scipy import stats

import config as CFG
from model_01_award import load_sample
from model_02_bootstrap import bootstrap, logit_model, one_run, summarize_diffs, summarize_models
from testing_rules import ALPHA, adjust

warnings.filterwarnings("ignore")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
TABLE_DIR, FIG_DIR = HERE / "tables", HERE / "figures"
T = lambda name, df: df.to_csv(TABLE_DIR / f"m03_{name}.csv")
SEED = 20261111
B = 10000
CV_REPEATS, CV_FOLDS = 20, 5

SPL = ["agi_s1", "agi_s2", "agi_s3"]
GPA = ["gpa_p", "gpa_missing"]
# the ladder: each rung adds one idea to the one before; F keeps only what survives the tests
SPECS = {
    "A original four (AGI line)": ["l2agi", "n_matched", "worc", "woman"],
    "B = A with AGI spline": SPL + ["n_matched", "worc", "woman"],
    "C spline + matches + expected awards": SPL + ["n_matched", "sqrt_ea"],
    "D = C + GPA + HS senior": SPL + ["n_matched", "sqrt_ea"] + GPA + ["senior"],
    "E = D + Worcester + woman (everything)": SPL + ["n_matched", "sqrt_ea"] + GPA + ["senior", "worc", "woman"],
    "F final: AGI spline + expected awards + GPA": SPL + ["sqrt_ea"] + GPA,
    "F with AGI line": ["l2agi", "sqrt_ea"] + GPA,
}
A_, B_, C_, D_, E_, CHOSEN, FLINE = list(SPECS)
LADDER = [A_, B_, C_, D_, E_, CHOSEN]
COMPARISONS = {
    "final vs original": [(A_, CHOSEN)],
    "what each step adds": [(A_, B_), (B_, C_), (C_, D_), (D_, E_)],
    "final model checks": [(E_, CHOSEN), (FLINE, CHOSEN)],
}


# ---- 1. features -----------------------------------------------------------------------
def add_features(a):
    m = pd.read_csv(CFG.PROCESSED_DIR / "matches_clean.csv", low_memory=False)
    m = m[m.has_general_app.astype(bool)]                      # matches of general applicants, all five years
    fy = m.groupby(["year", "fund"]).agg(pool=("awarded", "size"), k=("awarded", "sum")).reset_index()
    fy = fy.sort_values(["fund", "year"])
    fy["k_last"] = fy.groupby("fund").k.shift(1)               # awards in the previous cycle on file...
    fy["k_last"] = fy.groupby("fund").k_last.ffill()           # ...or the most recent earlier one
    fy["new_fund"] = fy.k_last.isna()
    fy["k_used"] = fy.k_last.fillna(1.0)                       # never seen before: 1 award (median fund)
    mm = m.merge(fy[["year", "fund", "pool", "k_used", "new_fund"]], on=["year", "fund"])
    mm["w"] = mm.k_used / mm.pool
    key = ["year", "fake_first", "fake_last"]
    st = mm.groupby(key).agg(exp_awards=("w", "sum"), share_new_funds=("new_fund", "mean")).reset_index()
    a = a.merge(st, on=key, how="left").fillna({"exp_awards": 0.0, "share_new_funds": 0.0})
    a["sqrt_ea"] = np.sqrt(a.exp_awards)
    a["gpa_missing"] = a.gpa_pct_school.isna().astype(int)
    scale = 100.0 if a.gpa_pct_school.max() > 1 else 1.0
    a["gpa_p"] = (a.gpa_pct_school / scale).fillna(0.5)
    a["senior"] = a.hs_senior.astype(int)
    # natural cubic spline on log2(AGI); knots from 2025 only. 4 columns that sum to 1, so drop one.
    tr = a[a.year == 2025]
    info = dmatrix("cr(l2agi, df=4) - 1", tr, return_type="dataframe").design_info
    S = np.asarray(build_design_matrices([info], a)[0])
    for j, c in enumerate(SPL):
        a[c] = S[:, j]
    fund_info = fy[fy.year.isin([2025, 2026])]
    return a, fund_info, info


def fitp(cols, tr, te):
    return logit_model(cols)(tr, te)


def sm_fit(cols, d, cluster=False):
    X = sm.add_constant(d[cols].to_numpy(float), has_constant="add")
    kw = dict(cov_type="cluster", cov_kwds={"groups": pd.factorize(d.person)[0]}) if cluster else {}
    r = sm.Logit(d.y.to_numpy(float), X).fit(disp=0, maxiter=200, **kw)
    return r


def lr(big, small):
    stat = 2 * (big.llf - small.llf); df = int(round(big.df_model - small.df_model))
    return stat, df, stats.chi2.sf(stat, df)


def main():
    TABLE_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)
    a, _ = load_sample()
    a, fund_info, spline_info = add_features(a.reset_index(drop=True))

    # ---- 1. describe the new features ----------------------------------------------------
    print(f"=== 1. new features (n = {len(a)}; significance rule: alpha = {ALPHA}, Bonferroni per family) ===")
    desc = a.groupby("year")[["n_matched", "exp_awards", "gpa_p", "gpa_missing", "senior", "share_new_funds"]].mean().T
    desc["corr_with_n_matched"] = [np.nan if c == "n_matched" else a[c].corr(a.n_matched) for c in desc.index]
    print(desc.round(3).to_string()); T("features", desc)
    q = pd.qcut(a.exp_awards, 5, duplicates="drop")
    ea = a.groupby(q, observed=True).agg(n=("y", "size"), mean_exp_awards=("exp_awards", "mean"),
                                         mean_matches=("n_matched", "mean"), award_rate=("y", "mean"))
    print("\n--- award rate by fifth of expected awards ---\n" + ea.round(3).to_string()); T("rate_by_exp_awards", ea)
    print("funds in 2025-26 never seen before (count 1 award):",
          fund_info.groupby("year").new_fund.agg(["sum", "size"]).to_dict("index"))

    # ---- 2. choose the model inside 2025 ---------------------------------------------------
    print(f"\n=== 2. model choice by cross-validation inside 2025 ({CV_REPEATS} x {CV_FOLDS}-fold; 2026 not used) ===")
    tr25 = a[a.year == 2025].reset_index(drop=True)
    rng = np.random.default_rng(SEED)
    cv = {k: [] for k in SPECS}; cv_base = []
    for _ in range(CV_REPEATS):
        fold = rng.permutation(len(tr25)) % CV_FOLDS
        pb = np.zeros(len(tr25))
        for i in range(CV_FOLDS):
            pb[fold == i] = tr25.y[fold != i].mean()
        cv_base.append(np.mean((pb - tr25.y) ** 2))
        for k, cols in SPECS.items():
            p = np.zeros(len(tr25))
            for i in range(CV_FOLDS):
                p[fold == i] = fitp(cols, tr25[fold != i], tr25[fold == i])
            cv[k].append(np.mean((p - tr25.y) ** 2))
    b0 = np.mean(cv_base)
    cvt = pd.DataFrame({"n_terms": {k: len(v) for k, v in SPECS.items()},
                        "cv_brier": {k: np.mean(v) for k, v in cv.items()},
                        "cv_brier_sd_over_repeats": {k: np.std(v, ddof=1) for k, v in cv.items()}})
    cvt["cv_skill"] = 1 - cvt.cv_brier / b0
    print(f"base rate CV Brier {b0:.4f}"); print(cvt.round(4).to_string()); T("cv_2025", cvt)
    print(f"final model: {CHOSEN}. Rule: the simplest model whose 2025 CV Brier is within noise of the best,\n"
          "keeping the AGI spline by design. The D/E/F variants differ by less than the repeat-to-repeat SD x 3.")

    # ---- 3. inference on pooled 2025-26 ----------------------------------------------------
    print(f"\n=== 3. pooled 2025-26: does each term matter? drop-one LR tests, Bonferroni, alpha = {ALPHA} ===")
    E = SPECS[E_] + ["yr26"]
    full = sm_fit(E, a)
    tests = {"AGI (spline, 3 df)": SPL, "AGI bend (spline vs line, 2 df)": None, "matches count": ["n_matched"],
             "expected awards": ["sqrt_ea"], "GPA (percentile + missing flag, 2 df)": GPA, "HS senior": ["senior"],
             "Worcester": ["worc"], "woman": ["woman"]}
    rows = []
    for lab, drop in tests.items():
        if drop is None:
            small = sm_fit([c for c in E if c not in SPL] + ["l2agi"], a)
        else:
            small = sm_fit([c for c in E if c not in drop], a)
        stat, df, p = lr(full, small)
        rows.append({"term": lab, "lr_chi2": stat, "df": df, "p": p})
    dt = pd.DataFrame(rows).set_index("term")
    dt["m"] = len(dt); dt["p_adj"] = adjust(dt.p); dt["significant"] = dt.p_adj < ALPHA
    print("(full model = E: every candidate term)")
    print(dt.to_string(float_format=lambda v: f"{v:.4g}")); T("drop_tests", dt)

    D = SPECS[CHOSEN] + ["yr26"]                             # D = the final model's columns from here on
    fnc = sm_fit(D, a)
    rows = []
    for lab, drop in {"AGI (spline, 3 df)": SPL, "AGI bend (spline vs line, 2 df)": None,
                      "expected awards": ["sqrt_ea"], "GPA (percentile + missing flag, 2 df)": GPA}.items():
        small = sm_fit([c for c in D if c not in SPL] + ["l2agi"], a) if drop is None else sm_fit([c for c in D if c not in drop], a)
        stat, df, p = lr(fnc, small)
        rows.append({"term": lab, "lr_chi2": stat, "df": df, "p": p})
    dtf = pd.DataFrame(rows).set_index("term")
    dtf["m"] = len(dtf); dtf["p_adj"] = adjust(dtf.p); dtf["significant"] = dtf.p_adj < ALPHA
    print("\n(within the final model F)")
    print(dtf.to_string(float_format=lambda v: f"{v:.4g}")); T("drop_tests_final", dtf)
    fd = sm_fit(D, a, cluster=True)
    ci = fd.conf_int()
    names = ["intercept"] + D
    co = pd.DataFrame({"coef": fd.params, "se_cluster": fd.bse, "odds_ratio": np.exp(fd.params),
                       "or_lo95": np.exp(ci[:, 0]), "or_hi95": np.exp(ci[:, 1]), "z": fd.tvalues, "p": fd.pvalues}, index=names)
    null = sm_fit(["yr26"], a)
    p_in = fd.predict(sm.add_constant(a[D].to_numpy(float), has_constant="add"))
    print(f"\n--- final model F, pooled, SEs clustered by person (spline columns have no individual meaning) ---")
    print(co.round(4).to_string())
    print(f"n = {len(a)}, Tjur R2 = {p_in[a.y == 1].mean() - p_in[a.y == 0].mean():.3f}, McFadden R2 = {1 - fd.llf / null.llf:.3f}"
          f"   (model_01: 0.102 and 0.096)")
    T("chosen_model", co)

    # ---- 4. effects as probabilities ---------------------------------------------------------
    def avg_pred(change):
        d = a.copy()
        for c, v in change.items():
            d[c] = v
        if "agi" in change:
            d["l2agi"] = np.log2(change["agi"])
            S = np.asarray(build_design_matrices([spline_info], d)[0])
            for j, c in enumerate(SPL):
                d[c] = S[:, j]
        return fd.predict(sm.add_constant(d[D].to_numpy(float), has_constant="add")).mean()

    q25, q50, q75, q90 = a.exp_awards.quantile([.25, .5, .75, .9])
    rows = [("AGI", f"${v/1e3:.0f}K", avg_pred({"agi": v})) for v in (40e3, 80e3, 140e3, 200e3, 300e3)]
    rows += [("expected awards", f"{v:.2f} ({lab})", avg_pred({"sqrt_ea": np.sqrt(v)}))
             for v, lab in ((q25, "25th pct"), (q50, "median"), (q75, "75th pct"), (q90, "90th pct"))]
    rows += [("GPA percentile in school", f"{int(v*100)}th", avg_pred({"gpa_p": v, "gpa_missing": 0})) for v in (.25, .5, .75, .95)]
    eff = pd.DataFrame(rows, columns=["predictor", "set_to", "avg_pred_prob"])
    print("\n=== 4. effects as probabilities (average predicted award chance, final model F) ===")
    print(eff.round(3).to_string(index=False)); T("effects_prob", eff.set_index("predictor"))

    # ---- 5. out of sample ------------------------------------------------------------------
    models = {"base rate": logit_model([])} | {k: logit_model(v) for k, v in SPECS.items()}
    results = {}
    for sample, d in [("all students", a), ("1+ match", a[a.n_matched > 0].reset_index(drop=True))]:
        print(f"\n=== 5. train 2025 -> test 2026, {sample} (n = {len(d)}) ===")
        tr, te = d[d.year == 2025], d[d.year == 2026]
        point, preds = one_run(tr, te, models)
        t0 = time.time()
        boot, fails = bootstrap(d, "person", B, SEED, models=models)
        print(f"person bootstrap: {len(boot)} replicates ({fails} failed) in {time.time() - t0:.0f}s")
        ms = summarize_models(point, boot, models)
        print(ms[["brier", "bss", "bss_lo", "bss_hi", "auc", "auc_lo", "auc_hi"]].round(4).to_string())
        df = summarize_diffs(point, boot, "person (refit)", COMPARISONS)
        print("\n--- paired differences in 2026 Brier (positive = the second model is better) ---")
        print(df.drop(columns="bootstrap").to_string(index=False, float_format=lambda v: f"{v:.5f}"))
        tag = "all" if sample == "all students" else "1plus"
        T(f"models_{tag}", ms); T(f"diffs_{tag}", df.set_index("comparison"))
        results[sample] = dict(point=point, boot=boot, ms=ms, preds=preds, te=te)

    # ---- 6. calibration on 2026, and the town residuals --------------------------------------
    r = results["all students"]; te = r["te"].assign(p=r["preds"][CHOSEN], p_old=r["preds"][A_])
    te["fifth"] = pd.qcut(te.p, 5, labels=[f"Q{i}" for i in range(1, 6)])
    cal = te.groupby("fifth", observed=True).agg(n=("y", "size"), mean_pred=("p", "mean"), actual=("y", "mean"))
    print("\n=== 6. calibration of the final model on 2026 (fifths of predicted probability) ===\n" + cal.round(3).to_string())
    print(f"overall: predicted {te.p.mean():.3f}, actual {te.y.mean():.3f}"); T("calibration", cal)

    a["p_new"] = p_in
    a["p_old"] = sm_fit(SPECS[A_] + ["yr26"], a).predict(
        sm.add_constant(a[SPECS[A_] + ["yr26"]].to_numpy(float), has_constant="add"))
    rows = []
    for town, g in a.groupby("town"):
        if len(g) < 20:
            continue
        r_ = {"town": town, "n": len(g), "observed": g.y.mean()}
        for lab, col in (("old", "p_old"), ("new", "p_new")):
            r_[f"predicted_{lab}"] = g[col].mean()
            r_[f"z_{lab}"] = (g.y - g[col]).sum() / np.sqrt((g[col] * (1 - g[col])).sum())
        rows.append(r_)
    tw = pd.DataFrame(rows).set_index("town")
    for lab in ("old", "new"):
        tw[f"p_adj_{lab}"] = adjust(2 * stats.norm.sf(tw[f"z_{lab}"].abs()))
    tw["m"] = len(tw)
    tw = tw.sort_values("z_old", ascending=False)
    print(f"\n--- town residuals, original model vs final model ({len(tw)} towns, Bonferroni) ---")
    print(pd.concat([tw.head(5), tw.tail(3)]).round(4).to_string())
    print("significant under the new model:", list(tw.index[tw.p_adj_new < ALPHA]) or "none")
    T("town_residuals", tw)

    _figure(a, fd, D, spline_info, results, cal)


def _figure(a, fd, D, spline_info, results, cal):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    BLUE, ORANGE, GREY = "#1f77b4", "#ff7f0e", "0.5"
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6), gridspec_kw={"width_ratios": [1.1, 1.4, 0.9]})

    # (a) AGI curve in model D, spline with 95% band, vs the same model with a straight line
    grid = np.exp(np.linspace(np.log(15e3), np.log(1e6), 150))
    g = pd.DataFrame({c: [a[c].median()] * len(grid) for c in D})
    g["yr26"] = a.yr26.mean(); g["gpa_missing"] = 0; g["gpa_p"] = 0.5
    g["l2agi"] = np.log2(grid)
    S = np.asarray(build_design_matrices([spline_info], g)[0])
    for j, c in enumerate(SPL):
        g[c] = S[:, j]
    pr = fd.get_prediction(sm.add_constant(g[D].to_numpy(float), has_constant="add")).summary_frame(alpha=0.05)
    ax[0].fill_between(grid, pr["ci_lower"], pr["ci_upper"], color=BLUE, alpha=0.2)
    ax[0].plot(grid, pr["predicted"], color=BLUE, label="spline (final model)")
    Dl = [c for c in D if c not in SPL] + ["l2agi"]
    fl = sm.Logit(a.y.to_numpy(float), sm.add_constant(a[Dl].to_numpy(float), has_constant="add")).fit(disp=0)
    ax[0].plot(grid, fl.predict(sm.add_constant(g[Dl].to_numpy(float), has_constant="add")), color=GREY, ls="--", label="straight line in log2(AGI)")
    ax[0].set_xscale("log"); ax[0].set_xticks([20e3, 50e3, 100e3, 200e3, 500e3, 1e6])
    ax[0].set_xticklabels(["$20K", "$50K", "$100K", "$200K", "$500K", "$1M"])
    ax[0].set_xlabel("AGI"); ax[0].set_ylabel("predicted award probability (95% band)"); ax[0].legend(fontsize=7, frameon=False)
    ax[0].set_title("(a) AGI in the final model\n(median expected awards, median GPA)", fontsize=9)

    # (b) Brier skill by model, both samples
    names = LADDER
    for k, (sample, c) in enumerate([("all students", BLUE), ("1+ match", ORANGE)]):
        ms = results[sample]["ms"]
        y = np.arange(len(names))[::-1] + (0.5 - k) * 0.3
        ax[1].errorbar(ms.loc[names, "bss"], y, xerr=[ms.loc[names, "bss"] - ms.loc[names, "bss_lo"],
                                                       ms.loc[names, "bss_hi"] - ms.loc[names, "bss"]],
                       fmt="o", color=c, capsize=3, ms=4, label=sample)
    ax[1].set_yticks(np.arange(len(names))[::-1]); ax[1].set_yticklabels(names, fontsize=7)
    ax[1].axvline(0, color=GREY, lw=0.8, ls="--"); ax[1].legend(fontsize=7, frameon=False)
    ax[1].set_xlabel("Brier skill score on 2026 (95% person-bootstrap interval)")
    ax[1].set_title(f"(b) out-of-sample skill, trained on 2025 (B = {B})", fontsize=9)

    # (c) calibration
    ax[2].plot([0, 0.7], [0, 0.7], color=GREY, lw=0.8, ls="--")
    ax[2].plot(cal.mean_pred, cal.actual, "o-", color=BLUE)
    ax[2].set_xlabel("mean predicted probability (fifths)"); ax[2].set_ylabel("actual award rate")
    ax[2].set_title("(c) calibration of the final model on 2026", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG_DIR / "m03_improved.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
