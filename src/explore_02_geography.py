"""
explore_02_geography.py — does geography work through matching (stage 1) or
selection (stage 2)?  Tests the two-stage reading of the award process.
Reads data/processed only. Writes output/tables/e02_*.csv and one figure.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf

import config as C
from plotstyle import apply_style, pct_axis

pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
apply_style()
T = lambda name, df: df.to_csv(C.TABLE_DIR / f"e02_{name}.csv")


def main():
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str})
    s = s[s.year.isin(C.DEMOGRAPHIC_YEARS)].copy()
    d = s[s.hs_senior & s.agi.notna() & s.gpa_c.notna()].copy()
    d["log_agi"] = np.log(d.agi); d["yr"] = d.year.astype(str)
    d["y"] = d.any_award.astype(int); d["worc"] = d.worcester.astype(int)

    print("=== Worcester vs elsewhere (HS seniors with usable AGI and GPA) ===")
    t = d.groupby("worc").agg(n=("y", "size"), award_rate=("y", "mean"), median_agi=("agi", "median"),
                              mean_matched=("n_matched", "mean"), median_gpa=("gpa_c", "median")).round(3)
    t.index = ["elsewhere", "Worcester"]; print(t); T("worcester_summary", t)

    print("\n=== does the income effect survive a Worcester control? ===")
    base = smf.logit("y ~ log_agi + gpa_c + n_matched + yr", d).fit(disp=0)
    fe = smf.logit("y ~ log_agi + gpa_c + n_matched + yr + worc", d).fit(disp=0)
    rows = {"no town control": base.params, "with Worcester dummy": fe.params}
    for name, sub in [("Worcester only", d[d.worc == 1]), ("elsewhere only", d[d.worc == 0])]:
        rows[name] = smf.logit("y ~ log_agi + gpa_c + n_matched + yr", sub).fit(disp=0).params
    t = pd.DataFrame(rows).round(3); print(t); T("logit_town_controls", t)
    print(f"\nWorcester dummy, conditional on matches: OR = {np.exp(fe.params.worc):.2f}  (p = {fe.pvalues.worc:.3f})")

    print("\n=== where does income enter — matching or selection? ===")
    t = d.groupby("agi_bin", observed=True).agg(n=("y", "size"), mean_matched=("n_matched", "mean"),
                                                award_rate=("y", "mean")).round(2)
    t = t.reindex(C.AGI_LABELS); print(t); T("matches_by_agi", t)

    print("\n=== award rate by match count x Worcester ===")
    d["match_bin"] = pd.Categorical(d.match_bin, C.MATCH_LABELS, ordered=True)
    t = d.groupby(["match_bin", "worc"], observed=True).y.agg(n="size", rate="mean").round(3).unstack("worc")
    t.columns = pd.MultiIndex.from_tuples([(a, {0: "elsewhere", 1: "Worcester"}[b]) for a, b in t.columns])
    print(t); T("rate_by_matches_x_worcester", t)

    # town-level table with small-cell guard
    print("\n=== town: matches and award rate (towns with enough applicants) ===")
    t = s.groupby("town").agg(applicants=("any_award", "size"), award_rate=("any_award", "mean"),
                              mean_matched=("n_matched", "mean"), median_agi=("agi", "median")).round(2)
    t = t[t.applicants >= C.SMALL_CELL * 4].sort_index().sort_values("applicants", ascending=False, kind="stable")
    print(t.head(20)); T("town_table", t)

    # figure: award rate vs mean matches, one dot per town.
    # Outliers are chosen by a test, not by rank: picking the top 3 award rates selects on the
    # outcome, and the smallest towns are the ones that land at the extremes by chance. Each town
    # is tested against the applicant-weighted line (binomial tail, two-sided), Bonferroni across towns.
    from scipy.stats import binom
    t = t.copy(); t["k"] = s.groupby("town").any_award.sum().reindex(t.index)  # exact counts, not rounded rates
    slope, icpt = np.polyfit(t.mean_matched, t.k / t.applicants, 1, w=t.applicants)
    t["expected"] = (icpt + slope * t.mean_matched).clip(.01, .99)
    hi_p = binom.sf(t.k - 1, t.applicants, t.expected); lo_p = binom.cdf(t.k, t.applicants, t.expected)
    t["p_two_sided"] = np.minimum(1, 2 * np.minimum(hi_p, lo_p)); alpha = .05 / len(t)
    t["outlier"] = t.p_two_sided < alpha
    r = np.corrcoef(t.mean_matched, t.k / t.applicants)[0, 1]
    print(f"\ntown fit: +{slope:.3f} award rate per mean match; r = {r:.2f}; "
          f"outliers at Bonferroni {alpha:.4f}: {t.index[t.outlier].tolist()}")
    T("town_outlier_test", t[["applicants", "k", "mean_matched", "expected", "p_two_sided", "outlier"]].round(4))

    fig, ax = plt.subplots(figsize=(7.5, 4.3))
    xs = np.linspace(t.mean_matched.min(), t.mean_matched.max(), 50)
    ax.plot(xs, icpt + slope * xs, color=C.AXIS, linestyle="--", linewidth=1.2, label="applicant-weighted fit")
    ax.scatter(t.mean_matched[~t.outlier], t.award_rate[~t.outlier], s=12 + t.applicants[~t.outlier] / 4,
               color=C.C1, alpha=.75, edgecolor=C.SURFACE, linewidth=.8)
    ax.scatter(t.mean_matched[t.outlier], t.award_rate[t.outlier], s=12 + t.applicants[t.outlier] / 4,
               facecolor=C.SURFACE, edgecolor=C.C1, linewidth=1.6, label="off the line beyond chance")
    # Towns off the line at p < .05 but not after correction are labeled in grey with their counts:
    # visible dots left unlabeled invite the question, and the honest answer is "probably chance".
    t["near"] = (t.p_two_sided < .05) & ~t.outlier
    label = pd.concat([t.nlargest(8, "applicants"), t[t.outlier | t.near]])
    label = label[~label.index.duplicated()]
    for name, row in label.iterrows():
        flagged = row.outlier or row.near
        txt = f"{name} ({int(row.k)}/{row.applicants})" if flagged else name
        if row.near: txt += ": not beyond chance"
        ax.annotate(txt, (row.mean_matched, row.award_rate), xytext=(-7, -1) if row.near else (6, 2), ha="right" if row.near else "left",
                    textcoords="offset points", fontsize=8 if not row.near else 7, color=C.MUTED if row.near else C.INK)
    pct_axis(ax); ax.set_xlabel("mean number of funds a student from this town is matched to")
    ax.set_ylabel("share receiving any award"); ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Town award rate rises with how many funds its students are matched to\n"
                 f"(2025–26; towns with ≥{C.SMALL_CELL * 4} applicants; size = applicants; r = {r:.2f};\n"
                 f"outlier = two-sided binomial vs the line, Bonferroni over {len(t)} towns)", fontsize=9.5)
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e02_town_matches_vs_rate.png", dpi=160); plt.close(fig)
    print("\nexplore_02 done")


if __name__ == "__main__":
    main()
