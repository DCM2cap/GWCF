"""
explore_03_agi_channel.py — does household income work through matching
(stage 1: fewer funds to apply to) or selection (stage 2: lower success rate
per match)?  Same test explore_02 ran for geography, applied to AGI.

Three pieces:
  1. matches by AGI bin — if income caps drive the result, high-AGI students
     should be matched to fewer funds.
  2. award rate by AGI bin *within* match-count strata — if income still
     matters holding matches fixed, the effect is at selection.
  3. a decomposition: predicted award rate if each AGI bin faced the pooled
     per-stratum rates (matching only) vs the actual rate.
Plus a finer-bin look at where the step sits and a heaping check on AGI.

Reads data/processed only. Writes output/tables/e03_*.csv and one figure.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import config as C
from plotstyle import apply_style, pct_axis

pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
apply_style()
T = lambda name, df: df.to_csv(C.TABLE_DIR / f"e03_{name}.csv")


def main():
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str})
    s = s[s.year.isin(C.DEMOGRAPHIC_YEARS) & s.agi.notna()].copy()
    s["y"] = s.any_award.astype(int)
    s["agi_bin"] = pd.Categorical(s.agi_bin, C.AGI_LABELS, ordered=True)
    s["match_bin"] = pd.Categorical(s.match_bin, C.MATCH_LABELS, ordered=True)
    print(f"2025–26 students with usable AGI: n = {len(s)}")

    # ---- 1. do matches vary with income? ---------------------------------------
    print("\n=== 1. matches by AGI bin ===")
    t = s.groupby("agi_bin", observed=True).n_matched.agg(
        n="size", mean="mean", p25=lambda x: x.quantile(.25), median="median",
        p75=lambda x: x.quantile(.75), zero_match_rate=lambda x: (x == 0).mean()).round(2)
    print(t); T("matches_by_agi", t)

    # ---- 2. award rate by AGI within match strata -------------------------------
    print("\n=== 2. award rate: AGI bin x match stratum (cells < SMALL_CELL blanked) ===")
    rate = pd.crosstab(s.agi_bin, s.match_bin, values=s.y, aggfunc="mean")
    cnt = pd.crosstab(s.agi_bin, s.match_bin)
    print(rate.where(cnt >= C.SMALL_CELL).round(2)); print("\ncell counts"); print(cnt)
    T("rate_by_agi_x_matches", rate.where(cnt >= C.SMALL_CELL).round(3)); T("n_by_agi_x_matches", cnt)

    # ---- 3. decomposition: matching-only prediction vs actual -------------------
    print("\n=== 3. decomposition ===")
    pooled = s.groupby("match_bin", observed=True).y.mean()
    mix = s.groupby("agi_bin", observed=True).match_bin.value_counts(normalize=True).unstack()
    t = pd.DataFrame({"actual": s.groupby("agi_bin", observed=True).y.mean(),
                      "predicted_from_matches_only": mix.mul(pooled).sum(axis=1)})
    t["gap_at_selection"] = t.actual - t.predicted_from_matches_only
    t = t.round(3); print(t); T("decomposition", t)
    lo, hi = t.loc[C.AGI_LABELS[0]], t.loc[C.AGI_LABELS[-1]]
    print(f"\n<50K vs 250K+: actual gap {lo.actual - hi.actual:+.3f}; "
          f"matching explains {lo.predicted_from_matches_only - hi.predicted_from_matches_only:+.3f}")

    # ---- 4. where is the step?  finer bins --------------------------------------
    print("\n=== 4. finer bins (25K) — is it a step at 150K or a smear? ===")
    edges = list(range(0, 300_001, 25_000)) + [float("inf")]
    labels = [f"{a // 1000}–{b // 1000}K" for a, b in zip(edges[:-2], edges[1:-1])] + ["300K+"]
    s["agi_fine"] = pd.cut(s.agi, edges, labels=labels)
    t = s.groupby("agi_fine", observed=True).agg(n=("y", "size"), award_rate=("y", "mean"),
                                                 mean_matched=("n_matched", "mean")).round(3)
    print(t); T("rate_by_agi_25k", t)

    # ---- 5. heaping: are reported AGIs bunched at round numbers? -----------------
    print("\n=== 5. heaping in reported AGI ===")
    for k in (1_000, 5_000, 10_000, 25_000, 50_000):
        print(f"  share divisible by {k:>6,}: {(s.agi % k == 0).mean():.2f}")
    top = s.agi.value_counts().sort_index().sort_values(ascending=False, kind="stable").head(10)
    print("  most common exact values:\n" + top.to_string())
    T("agi_heaping_top_values", top.rename("n").to_frame())

    # ---- 6. robustness: Worcester split, HS seniors only --------------------------
    print("\n=== 6. within-stratum pattern, Worcester vs elsewhere (top two strata) ===")
    top2 = s[s.match_bin.isin(C.MATCH_LABELS[-2:])]
    r = pd.crosstab([top2.worcester, top2.agi_bin], top2.match_bin, values=top2.y, aggfunc="mean")
    n = pd.crosstab([top2.worcester, top2.agi_bin], top2.match_bin)
    print(r.where(n >= C.SMALL_CELL).round(2)); print(n)
    T("rate_by_agi_x_matches_x_worcester", r.where(n >= C.SMALL_CELL).round(3))
    print("\n=== 6b. HS seniors only, top two strata ===")
    hs = s[s.hs_senior & s.match_bin.isin(C.MATCH_LABELS[-2:])]
    r = pd.crosstab(hs.agi_bin, hs.match_bin, values=hs.y, aggfunc="mean"); n = pd.crosstab(hs.agi_bin, hs.match_bin)
    print(r.where(n >= C.SMALL_CELL).round(2)); T("rate_by_agi_x_matches_hs", r.where(n >= C.SMALL_CELL).round(3))

    # ---- 7. does the choice of GPA measure change the income result? ----------------
    print("\n=== 7. GPA measure sensitivity (HS seniors, same n for all three) ===")
    import statsmodels.formula.api as smf
    d = s[s.hs_senior].copy()
    d["log_agi"] = np.log(d.agi); d["yr"] = d.year.astype(str)
    for col in ("gpa_c", "gpa_100", "gpa_pct_school"):
        d[col + "_z"] = (d[col] - d[col].mean()) / d[col].std()
    common = d.dropna(subset=["gpa_c_z", "gpa_100_z", "gpa_pct_school_z"])
    rows = []
    for col in ("gpa_c", "gpa_100", "gpa_pct_school"):
        fit = smf.logit(f"y ~ log_agi + {col}_z + n_matched + yr", common).fit(disp=0)
        rows.append({"merit_measure": col, "n": len(common),
                     "agi_or_per_doubling": np.exp(fit.params.log_agi * np.log(2)), "agi_p": fit.pvalues.log_agi,
                     "gpa_or_per_sd": np.exp(fit.params[f"{col}_z"]), "gpa_p": fit.pvalues[f"{col}_z"],
                     "pseudo_r2": fit.prsquared})
    t = pd.DataFrame(rows).set_index("merit_measure").round(3); print(t); T("gpa_measure_sensitivity", t)
    g = d.groupby("high_school").agg(n=("gpa_c", "size"), median_gpa=("gpa_c", "median"),
                                     median_gpa_100=("gpa_100", "median")).query("n >= @C.SMALL_CELL * 4")
    rho = g[["median_gpa", "median_gpa_100"]].corr("spearman").iloc[0, 1]
    print(f"\nschool ranking by median raw GPA vs median gpa_100: Spearman = {rho:.2f}  (n = {len(g)} schools)")
    T("school_gpa_medians", g.sort_index().sort_values("median_gpa", ascending=False, kind="stable").round(2))

    # ---- figure: award rate by AGI, one line per match stratum -----------------------
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    x = np.arange(len(C.AGI_LABELS))
    show = [b for b in C.MATCH_LABELS if (cnt[b] >= C.SMALL_CELL).all() and pooled[b] > 0]
    colors = plt.cm.Blues(np.linspace(.45, .95, len(show)))
    for b, col in zip(show, colors):
        ax.plot(x, rate[b].values, marker="o", color=col, label=f"{b} matches")
    ax.axvline(x=2.5, color=C.C2, linestyle=":", linewidth=1)
    ax.text(2.55, ax.get_ylim()[1] * .97, "$150K", color=C.C2, fontsize=8, va="top")
    ax.set_xticks(x, C.AGI_LABELS); pct_axis(ax)
    ax.set_xlabel("reported adjusted household gross income"); ax.set_ylabel("share receiving any award")
    ax.set_title("Holding the number of matches fixed, award rate still drops above $150K\n"
                 "(2025–26; income affects selection, not matching)")
    ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e03_rate_by_agi_within_matches.png", dpi=160); plt.close(fig)
    print("\nexplore_03 done")


if __name__ == "__main__":
    main()
