"""
eda_01_regression.py — EDA around the award ~ AGI + matches + Worcester + gender model.

Built 2026-11-10. Five parts:

  1. raw bivariate EDA (should have come before the model): award rate by AGI band, by matches,
     by Worcester, by gender, with counts and Wilson intervals; two-way tables
  2. what the model says: predicted probability curves against AGI and matches, with binned
     observed rates on top so the misses are visible
  3. where the model is wrong: residuals grouped by town, school, student status, year, fund
  4. influence: Cook's distance / dfbetas; refit without the most influential students
  5. the AGI shape in detail: spline with a confidence band, inside/outside Worcester, by match band

Significance: alpha = 0.05, two-sided, family-wise. Holm's method is applied within each family of
tests (each grouping table in part 3, the chi-square tests in part 1, the shape tests in part 5);
tables carry both the raw p and the Holm-adjusted p.

Reads data/processed only, reuses load_sample() and fit() from model_01_award.py.
Tables -> tables/e01_*.csv; figures -> figures/e01_*.png.
Run from the repo root: python "Random Forest/eda_01_regression.py"
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "src"))

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf
import warnings
from scipy import stats
from statsmodels.stats.multitest import multipletests

import config as CFG
from model_01_award import load_sample, fit, lr_test

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
TABLE_DIR, FIG_DIR = HERE / "tables", HERE / "figures"
T = lambda name, df: df.to_csv(TABLE_DIR / f"e01_{name}.csv")
FULL = "y ~ l2agi + n_matched + worc + woman + yr26"
ALPHA = 0.05                                    # two-sided, family-wise, Holm within each family


def holm(p):
    """Holm-adjusted p-values: sort the m p-values; the k-th smallest is multiplied by (m - k + 1),
    then made non-decreasing. Reject where the adjusted p < ALPHA. Valid under any dependence."""
    return multipletests(np.asarray(p, float), alpha=ALPHA, method="holm")[1]
BLUE, ORANGE, GREY = "#1f77b4", "#ff7f0e", "0.45"
# AGI bin edges between round numbers, so the heaps at $150K / $200K sit mid-bin (decision D32)
AGI_EDGES = [0, 37.5e3, 62.5e3, 87.5e3, 112.5e3, 137.5e3, 162.5e3, 187.5e3, 237.5e3, 312.5e3, np.inf]
AGI_LABELS = ["<37.5K", "37.5–62.5K", "62.5–87.5K", "87.5–112.5K", "112.5–137.5K", "137.5–162.5K",
              "162.5–187.5K", "187.5–237.5K", "237.5–312.5K", "312.5K+"]
MATCH_EDGES = [-1, 0, 2, 4, 6, 8, 10, 13, 100]
MATCH_LABELS = ["0", "1–2", "3–4", "5–6", "7–8", "9–10", "11–13", "14+"]


def wilson(k, n, z=1.96):
    """Wilson 95% interval for a proportion; works for small n and rates near 0."""
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        d = 1 + z**2 / n
        c = (p + z**2 / (2 * n)) / d
        h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return c - h, c + h


def rate_table(d, by):
    g = d.groupby(by, observed=True).agg(n=("y", "size"), awarded=("y", "sum"))
    g["rate"] = g.awarded / g.n
    g["ci_low"], g["ci_high"] = wilson(g.awarded, g.n)
    return g


def main():
    warnings.filterwarnings("ignore")
    TABLE_DIR.mkdir(exist_ok=True); FIG_DIR.mkdir(exist_ok=True)
    a, _ = load_sample()
    a["agi_bin"] = pd.cut(a.agi, AGI_EDGES, labels=AGI_LABELS)
    a["match_bin"] = pd.cut(a.n_matched, MATCH_EDGES, labels=MATCH_LABELS)
    a["status"] = np.where(a.hs_senior, "HS senior", "college")
    a["worc_lab"] = np.where(a.worc == 1, "Worcester", "elsewhere")

    part1_bivariate(a)
    full = fit(FULL, a)
    a["p"] = full.predict(a)
    part2_model_curves(a, full)
    part3_where_wrong(a)
    part4_influence(a, full)
    part5_agi_shape(a)


# ---- 1. raw bivariate EDA --------------------------------------------------------------
def part1_bivariate(a):
    print("=== 1. award rate by each predictor (2025–26, model sample n = %d) ===" % len(a))
    tabs = {}
    for name, by in [("agi", "agi_bin"), ("matches", "match_bin"), ("worcester", "worc_lab"),
                     ("gender", "gender"), ("year", "year"), ("status", "status")]:
        t = rate_table(a, by); tabs[name] = t
        print(f"\n--- by {name} ---\n" + t.round(3).to_string()); T(f"rate_by_{name}", t)

    # chi-square on each one-way table (is the rate the same across levels?)
    rows = []
    for name, t in tabs.items():
        ct = np.array([t.awarded, t.n - t.awarded]).T
        chi2, p, dof, _ = stats.chi2_contingency(ct)
        rows.append({"table": name, "levels": len(t), "chi2": chi2, "df": dof, "p": p,
                     "cramers_v": np.sqrt(chi2 / (t.n.sum() * (min(ct.shape) - 1)))})
    cs = pd.DataFrame(rows).set_index("table")
    cs["p_holm"] = holm(cs.p); cs["significant"] = cs.p_holm < ALPHA
    print("\n--- chi-square, award vs each variable ---\n" + cs.round(4).to_string()); T("chisq", cs)

    # two-way: AGI band x match band, and Worcester x match band (counts, then rates)
    for name, r, c in [("agi_x_matches", "agi_bin", "match_bin"), ("worc_x_matches", "worc_lab", "match_bin"),
                       ("worc_x_agi", "worc_lab", "agi_bin")]:
        n = pd.crosstab(a[r], a[c]); k = pd.crosstab(a[r], a[c], values=a.y, aggfunc="sum").fillna(0)
        rate = (k / n).where(n >= CFG.SMALL_CELL)       # suppress cells under 5 (D27)
        print(f"\n--- {name}: counts ---\n" + n.to_string())
        print(f"--- {name}: award rate (blank = fewer than {CFG.SMALL_CELL} students) ---\n" + rate.round(2).to_string())
        T(f"twoway_{name}_n", n); T(f"twoway_{name}_rate", rate)

    # predictor distributions: AGI by Worcester and by matches, matches by Worcester
    dist = pd.DataFrame({
        "AGI median, Worcester": [a[a.worc == 1].agi.median()], "AGI median, elsewhere": [a[a.worc == 0].agi.median()],
        "matches mean, Worcester": [a[a.worc == 1].n_matched.mean()], "matches mean, elsewhere": [a[a.worc == 0].n_matched.mean()],
        "matches mean, woman": [a[a.woman == 1].n_matched.mean()], "matches mean, man": [a[a.woman == 0].n_matched.mean()],
        "Spearman AGI vs matches": [stats.spearmanr(a.agi, a.n_matched).statistic],
    }).T.rename(columns={0: "value"})
    print("\n--- how the predictors relate to each other ---\n" + dist.round(3).to_string()); T("predictor_relations", dist)

    fig, ax = plt.subplots(1, 4, figsize=(15, 3.8), gridspec_kw={"width_ratios": [3, 2.5, 1, 1]})
    for axi, (name, xlabel) in zip(ax, [("agi", "AGI band"), ("matches", "matches"), ("worcester", ""), ("gender", "")]):
        t = tabs[name]; x = np.arange(len(t))
        axi.bar(x, t.rate, color=BLUE, alpha=0.8)
        axi.errorbar(x, t.rate, yerr=[t.rate - t.ci_low, t.ci_high - t.rate], fmt="none", ecolor="0.2", capsize=2, lw=0.8)
        for xi, n in zip(x, t.n):
            axi.text(xi, 0.005, f"n={n}", ha="center", va="bottom", fontsize=6, color="white")
        axi.set_xticks(x); axi.set_xticklabels(t.index, rotation=45 if len(t) > 3 else 0, ha="right" if len(t) > 3 else "center", fontsize=7)
        axi.set_xlabel(xlabel); axi.set_ylim(0, 0.6); axi.axhline(a.y.mean(), color=GREY, lw=0.8, ls="--")
    ax[0].set_ylabel("award rate (95% Wilson CI)")
    fig.suptitle("Award rate by each predictor, 2025–26 (dashed = overall rate %.1f%%)" % (100 * a.y.mean()), fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "e01_bivariate.png", dpi=150); plt.close(fig)


# ---- 2. what the model says ------------------------------------------------------------
def part2_model_curves(a, full):
    print("\n=== 2. predicted probability curves (full model, 2025–26, year at its mix) ===")
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    agi_grid = np.exp(np.linspace(np.log(10e3), np.log(1.5e6), 120))
    yr = a.yr26.mean(); wm = a.woman.mean()

    def curve(agi=None, m=None, w=0):
        d = pd.DataFrame({"l2agi": np.log2(agi if agi is not None else a.agi.median()),
                          "n_matched": m if m is not None else a.n_matched.median(),
                          "worc": w, "woman": wm, "yr26": yr})
        return full.predict(d)

    # left: vs AGI at 3 / 7 / 12 matches, outside Worcester; observed rates by AGI bin in each match band
    for m, c in [(3, "#9ecae1"), (7, BLUE), (12, "#08306b")]:
        ax[0].plot(agi_grid, curve(agi=agi_grid, m=m), color=c, label=f"{m} matches")
    a["mband"] = pd.cut(a.n_matched, [-1, 4, 9, 100], labels=["1–4 matches", "5–9", "10+"])
    for band, mk in zip(a.mband.cat.categories, ["v", "o", "^"]):
        d = a[(a.mband == band) & (a.n_matched > 0)]
        t = d.groupby("agi_bin", observed=True).agg(x=("agi", "median"), k=("y", "sum"), n=("y", "size"))
        t = t[t.n >= 20]
        ax[0].scatter(t.x, t.k / t.n, marker=mk, s=t.n / 4, color=GREY, label=f"observed, {band}")
    ax[0].set_xscale("log"); ax[0].set_xticks([20e3, 50e3, 100e3, 200e3, 500e3, 1e6])
    ax[0].set_xticklabels(["$20K", "$50K", "$100K", "$200K", "$500K", "$1M"])
    ax[0].set_xlabel("AGI"); ax[0].set_ylabel("predicted / observed award probability"); ax[0].set_ylim(0, 0.7)
    ax[0].legend(fontsize=7, frameon=False, ncol=2); ax[0].set_title("vs AGI (lines: model, outside Worcester)", fontsize=9)

    # right: vs matches at $50K / $140K / $300K; observed by match count
    mg = np.arange(0, 21)
    for agi, c in [(50e3, "#08306b"), (140e3, BLUE), (300e3, "#9ecae1")]:
        ax[1].plot(mg, curve(agi=agi, m=mg), color=c, label=f"AGI ${agi/1e3:.0f}K")
    t = a.groupby("n_matched").agg(k=("y", "sum"), n=("y", "size")); t = t[t.n >= 10]
    lo, hi = wilson(t.k, t.n)
    ax[1].errorbar(t.index, t.k / t.n, yerr=[t.k / t.n - lo, hi - t.k / t.n], fmt="o", color=GREY, ms=4, capsize=2, lw=0.8, label="observed (n ≥ 10)")
    ax[1].set_xlabel("number of matches"); ax[1].set_ylim(0, 0.8); ax[1].legend(fontsize=7, frameon=False)
    ax[1].set_title("vs matches (lines: model, outside Worcester)", fontsize=9)
    fig.suptitle("What the model says, against what happened", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "e01_model_curves.png", dpi=150); plt.close(fig)

    # the numbers behind the left panel: observed vs predicted by AGI bin within match band
    t = (a[a.n_matched > 0].groupby(["mband", "agi_bin"], observed=True)
         .agg(n=("y", "size"), observed=("y", "mean"), predicted=("p", "mean")))
    t["gap"] = t.observed - t.predicted
    t = t[t.n >= 20]
    print(t.round(3).to_string()); T("obs_vs_pred_agi_matches", t)


# ---- 3. where the model is wrong -------------------------------------------------------
def part3_where_wrong(a):
    print("\n=== 3. where the model is wrong: mean residual (observed − predicted) by group ===")
    a = a.copy(); a["resid"] = a.y - a.p
    out = {}
    for name, by, min_n in [("status", "status", 20), ("year", "year", 20), ("town", "town", 20),
                            ("school", "high_school", 20), ("worcester", "worc_lab", 20),
                            ("gender", "gender", 20), ("agi_flag", "agi_flag", 10), ("match_bin", "match_bin", 20)]:
        g = a.groupby(by, observed=True).agg(n=("y", "size"), observed=("y", "mean"), predicted=("p", "mean"),
                                             mean_resid=("resid", "mean"))
        # z for the mean residual: if the model is right, sum(y - p) ~ N(0, sum p(1-p))
        v = a.groupby(by, observed=True).p.apply(lambda s: (s * (1 - s)).sum())
        g["z"] = (g.mean_resid * g.n) / np.sqrt(v)
        g = g[g.n >= min_n].sort_values("z")
        g["p"] = 2 * stats.norm.sf(g.z.abs())
        g["p_holm"] = holm(g.p)                       # family = the groups in this table
        g["significant"] = g.p_holm < ALPHA
        out[name] = g
        if name in ("town", "school"):
            show = pd.concat([g.head(5), g.tail(5)])
            print(f"\n--- by {name} (n ≥ {min_n}; 5 most under- and over-predicted) ---\n" + show.round(3).to_string())
        else:
            print(f"\n--- by {name} ---\n" + g.round(3).to_string())
        T(f"resid_by_{name}", g)

    # Holm within each table: which groups survive?
    for name, g in out.items():
        hits = g[g.significant]
        print(f"{name}: {len(g)} groups; significant after Holm (alpha {ALPHA}): "
              + (", ".join(f"{i} (z={r.z:+.2f}, p_holm={r.p_holm:.4f})" for i, r in hits.iterrows()) if len(hits) else "none"))

    # by fund: for each fund, award rate of its matched pool vs the model's predicted rate for them
    m = pd.read_csv(CFG.PROCESSED_DIR / "matches_clean.csv", low_memory=False)
    m = m[m.year.isin(CFG.DEMOGRAPHIC_YEARS)]
    key = ["year", "fake_first", "fake_last"]
    mm = m.merge(a[key + ["p", "y"]], on=key, how="inner")
    fund_col = "fund" if "fund" in mm.columns else "process_name"
    f = mm.groupby(fund_col).agg(n_matched=("p", "size"), awards_here=("amount_awarded", lambda s: s.notna().sum()),
                                 student_any_award=("y", "mean"), predicted_any=("p", "mean"))
    f["gap"] = f.student_any_award - f.predicted_any
    f = f[f.n_matched >= 20].sort_values("gap")
    print("\n--- by fund (pools of 20+): share of matched students who won ANY award, observed vs predicted ---")
    print(pd.concat([f.head(6), f.tail(6)]).round(3).to_string()); T("resid_by_fund", f)

    # the 20 worst-predicted students
    a["abs_resid"] = a.resid.abs()
    w = a.sort_values("abs_resid", ascending=False).head(20)[
        ["year", "agi", "n_matched", "worc_lab", "gender", "status", "high_school", "y", "p"]]
    print("\n--- 20 worst-predicted students ---\n" + w.round(3).to_string()); T("worst_20", w)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for axi, name in zip(ax, ("town", "school")):
        g = out[name]
        from matplotlib.colors import to_rgba
        col = [to_rgba(BLUE if z > 0 else ORANGE, 1.0 if sig else 0.35) for z, sig in zip(g.z, g.significant)]
        axi.barh(range(len(g)), g.z, color=col)
        axi.set_yticks(range(len(g))); axi.set_yticklabels(
            [f"{i}  *" if sig else i for i, sig in zip(g.index, g.significant)], fontsize=5.5)
        axi.axvline(0, color="0.2", lw=0.8); axi.set_xlabel("z of mean residual (blue = model under-predicts)")
        axi.set_title(f"by {name} (n ≥ 20); solid with * = significant after Holm, α = {ALPHA}", fontsize=9)
    fig.tight_layout(); fig.savefig(FIG_DIR / "e01_resid_by_group.png", dpi=150); plt.close(fig)


# ---- 4. influence ----------------------------------------------------------------------
def part4_influence(a, full):
    print("\n=== 4. influence ===")
    f = fit(FULL, a, cluster=False)
    infl = f.get_influence()
    cd = infl.cooks_distance[0]
    dfb = pd.DataFrame(infl.dfbetas, columns=f.params.index, index=a.index)
    a = a.assign(cooks=cd, hat=infl.hat_matrix_diag)
    k = len(f.params); n = len(a)
    summ = pd.Series({"n": n, "mean leverage (k/n)": k / n, "max leverage": a.hat.max(),
                      "students with leverage > 3k/n": int((a.hat > 3 * k / n).sum()),
                      "max Cook's D": cd.max(), "students with Cook's D > 4/n": int((cd > 4 / n).sum()),
                      "largest |dfbeta| for l2agi": dfb.l2agi.abs().max(),
                      "largest |dfbeta| for n_matched": dfb.n_matched.abs().max()})
    print(summ.round(4).to_string()); T("influence_summary", summ.to_frame("value"))

    top = a.assign(dfb_agi=dfb.l2agi, dfb_matches=dfb.n_matched).sort_values("cooks", ascending=False).head(15)[
        ["year", "agi", "n_matched", "worc_lab", "gender", "y", "p", "hat", "cooks", "dfb_agi", "dfb_matches"]]
    print("\n--- 15 most influential students (Cook's D) ---\n" + top.round(4).to_string()); T("influence_top15", top)

    # refit without various sets; report the AGI and matches odds ratios
    # NB: "drop Cook's D > 4/n" is NOT a valid robustness check for a logistic model. The most
    # influential students are the ones whose outcome surprised the model (winners it gave 5%).
    # Deleting them removes the evidence against the model and steepens every slope. It is
    # reported to show that, not as an alternative estimate.
    rows = [{"variant": "all students", "n": n, "OR_agi": np.exp(f.params.l2agi), "OR_matches": np.exp(f.params.n_matched),
             "OR_worc": np.exp(f.params.worc)}]
    for label, mask in [("drop Cook's D > 4/n (not valid, see comment)", cd <= 4 / n),
                        ("drop top 1%% AGI (> $%.0fK)" % (a.agi.quantile(0.99) / 1e3), a.agi <= a.agi.quantile(0.99)),
                        ("drop AGI > $500K (high_kept flag)", a.agi_flag != "high_kept"),
                        ("drop AGI < $10K (low_kept flag)", a.agi_flag != "low_kept"),
                        ("drop matches > 15", a.n_matched <= 15)]:
        g = fit(FULL, a[mask], cluster=False)
        rows.append({"variant": label, "n": int(mask.sum()), "OR_agi": np.exp(g.params.l2agi),
                     "OR_matches": np.exp(g.params.n_matched), "OR_worc": np.exp(g.params.worc)})
    rf = pd.DataFrame(rows).set_index("variant")
    print("\n--- refits ---\n" + rf.round(4).to_string()); T("influence_refits", rf)

    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].scatter(a.hat, cd, s=6, color=np.where(a.y == 1, ORANGE, BLUE), alpha=0.6)
    ax[0].axhline(4 / n, color=GREY, lw=0.8, ls="--"); ax[0].axvline(3 * k / n, color=GREY, lw=0.8, ls="--")
    ax[0].set_xlabel("leverage"); ax[0].set_ylabel("Cook's distance"); ax[0].set_title("orange = awarded; dashed = 4/n and 3k/n", fontsize=9)
    ax[1].scatter(a.agi, dfb.l2agi, s=6, color=np.where(a.y == 1, ORANGE, BLUE), alpha=0.6)
    ax[1].set_xscale("log"); ax[1].axhline(0, color="0.2", lw=0.8)
    for s in (-2 / np.sqrt(n), 2 / np.sqrt(n)): ax[1].axhline(s, color=GREY, lw=0.8, ls="--")
    ax[1].set_xlabel("AGI"); ax[1].set_ylabel("dfbeta for the AGI coefficient"); ax[1].set_title("dashed = ±2/√n", fontsize=9)
    fig.suptitle("Influence diagnostics, full model", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "e01_influence.png", dpi=150); plt.close(fig)


# ---- 5. the AGI shape ------------------------------------------------------------------
def part5_agi_shape(a):
    print("\n=== 5. the AGI shape: natural cubic spline on log2(AGI), other predictors at typical values ===")
    spl_f = "y ~ cr(l2agi, df=4) + n_matched + worc + woman + yr26"
    agi_grid = np.exp(np.linspace(np.log(15e3), np.log(1e6), 150))   # where there are students

    def shape_row(label, n, p):
        """Predicted probability at a few incomes, and where the curve is steepest (log scale)."""
        at = lambda v: float(np.interp(v, agi_grid, p))
        slope = np.gradient(p, np.log2(agi_grid))                      # change per doubling
        return {"subset": label, "n": n, "prob_at_40K": at(40e3), "prob_at_80K": at(80e3), "prob_at_140K": at(140e3),
                "prob_at_200K": at(200e3), "prob_at_300K": at(300e3), "prob_at_500K": at(500e3),
                "steepest_decline_at": float(agi_grid[np.argmin(slope)]), "steepest_slope_per_doubling": float(slope.min())}

    def band(d, formula=spl_f, m=None):
        f = smf.logit(formula, d).fit(disp=0)
        g = pd.DataFrame({"l2agi": np.log2(agi_grid), "n_matched": m if m is not None else d.n_matched.median(),
                          "worc": 0, "woman": d.woman.mean(), "yr26": d.yr26.mean()})
        pr = f.get_prediction(g)
        s = pr.summary_frame(alpha=0.05)
        return f, s["predicted"].values, s["ci_lower"].values, s["ci_upper"].values

    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    # (a) all students, spline with band, line for comparison
    f_s, p, lo, hi = band(a)
    f_l = smf.logit(FULL, a).fit(disp=0)
    g = pd.DataFrame({"l2agi": np.log2(agi_grid), "n_matched": a.n_matched.median(), "worc": 0, "woman": a.woman.mean(), "yr26": a.yr26.mean()})
    ax[0].fill_between(agi_grid, lo, hi, color=BLUE, alpha=0.2); ax[0].plot(agi_grid, p, color=BLUE, label="spline")
    ax[0].plot(agi_grid, f_l.predict(g), color=GREY, ls="--", label="straight line in log2(AGI)")
    ax[0].set_title("all students (at median matches, outside Worcester)", fontsize=9); ax[0].legend(fontsize=7, frameon=False)
    # where does the spline turn down? steepest point and where it first drops 2 points below its plateau
    rows = [shape_row("all", len(a), p)]

    # (b) Worcester vs elsewhere
    for w, c, lab in [(0, BLUE, "elsewhere"), (1, ORANGE, "Worcester")]:
        d = a[a.worc == w]
        f_w, p, lo, hi = band(d, "y ~ cr(l2agi, df=4) + n_matched + woman + yr26")
        ax[1].fill_between(agi_grid, lo, hi, color=c, alpha=0.15); ax[1].plot(agi_grid, p, color=c, label=f"{lab} (n={len(d)})")
        rows.append(shape_row(lab, len(d), p))
    ax[1].set_title("by Worcester (each at its own median matches)", fontsize=9); ax[1].legend(fontsize=7, frameon=False)

    # (c) by match band
    a = a.assign(mband=pd.cut(a.n_matched, [0, 4, 9, 100], labels=["1–4 matches", "5–9", "10+"]))
    for band_lab, c in zip(["1–4 matches", "5–9", "10+"], ["#9ecae1", BLUE, "#08306b"]):
        d = a[a.mband == band_lab]
        f_b, p, lo, hi = band(d, "y ~ cr(l2agi, df=4) + n_matched + worc + woman + yr26")
        ax[2].fill_between(agi_grid, lo, hi, color=c, alpha=0.12); ax[2].plot(agi_grid, p, color=c, label=f"{band_lab} (n={len(d)})")
        rows.append(shape_row(band_lab, len(d), p))
    ax[2].set_title("by match band (outside Worcester)", fontsize=9); ax[2].legend(fontsize=7, frameon=False)
    for axi in ax:
        axi.set_xscale("log"); axi.set_xticks([20e3, 50e3, 100e3, 200e3, 500e3, 1e6])
        axi.set_xticklabels(["$20K", "$50K", "$100K", "$200K", "$500K", "$1M"]); axi.set_xlabel("AGI"); axi.set_ylim(0, 0.6)
    ax[0].set_ylabel("predicted award probability (95% band)")
    fig.suptitle("The AGI shape: spline fits. Bands widen where there are few students.", fontsize=10)
    fig.tight_layout(); fig.savefig(FIG_DIR / "e01_agi_shape.png", dpi=150); plt.close(fig)

    sh = pd.DataFrame(rows).set_index("subset")
    print(sh.round(3).to_string()); T("agi_shape", sh)

    # does the AGI shape differ by Worcester / by match band? LR tests of spline x group
    f0 = smf.logit(spl_f, a).fit(disp=0)
    rows = []
    for lab, term in [("spline x Worcester", "cr(l2agi, df=4):worc"), ("spline x match band", "cr(l2agi, df=4):C(mband)")]:
        d = a if "worc" in term else a[a.n_matched > 0]
        base = smf.logit(spl_f if "worc" in term else spl_f + " + C(mband)", d).fit(disp=0)
        f1 = smf.logit((spl_f if "worc" in term else spl_f + " + C(mband)") + " + " + term, d).fit(disp=0, maxiter=200)
        stat, df, p = lr_test(f1, base)
        rows.append({"test": lab, "n": len(d), "lr_chi2": stat, "df": df, "p": p})
    tt = pd.DataFrame(rows).set_index("test")
    tt["p_holm"] = holm(tt.p); tt["significant"] = tt.p_holm < ALPHA
    print("\n--- does the AGI shape differ by group? ---\n" + tt.round(4).to_string()); T("agi_shape_tests", tt)


if __name__ == "__main__":
    main()
