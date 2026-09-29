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

    # figure: award rate vs mean matches, one dot per town
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    ax.scatter(t.mean_matched, t.award_rate, s=12 + t.applicants / 4, color=C.C1, alpha=.75,
               edgecolor=C.SURFACE, linewidth=.8)
    label = pd.concat([t.nlargest(8, "applicants"), t.nlargest(3, "award_rate")]).drop_duplicates()
    for name, row in label.iterrows():
        ax.annotate(name, (row.mean_matched, row.award_rate), xytext=(6, 2), textcoords="offset points",
                    fontsize=8, color=C.INK)
    pct_axis(ax); ax.set_xlabel("mean number of funds a student from this town is matched to")
    ax.set_ylabel("share receiving any award")
    ax.set_title("Town award rate mostly tracks how many funds its students are matched to\n"
                 f"(towns with ≥{C.SMALL_CELL * 4} applicants; marker size = applicants)")
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e02_town_matches_vs_rate.png", dpi=160); plt.close(fig)
    print("\nexplore_02 done")


if __name__ == "__main__":
    main()
