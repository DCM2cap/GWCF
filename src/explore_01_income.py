"""
explore_01_income.py — Q2 (AGI: applicants vs recipients) and Q1 (who gets nothing).
Reads data/processed only. Writes output/figures/*.png and output/tables/e01_*.csv.
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import statsmodels.formula.api as smf

import config as C
from plotstyle import apply_style, pct_axis, wilson, ci_yerr, income_bins

pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 40)
apply_style()
T = lambda name, df: df.to_csv(C.TABLE_DIR / f"e01_{name}.csv")


def main():
    students = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str})
    matches = pd.read_csv(C.PROCESSED_DIR / "matches_clean.csv")
    C.FIG_DIR.mkdir(parents=True, exist_ok=True); C.TABLE_DIR.mkdir(parents=True, exist_ok=True)
    s = students[students.year.isin(C.DEMOGRAPHIC_YEARS)].copy()
    s["agi_bin"] = pd.Categorical(s.agi_bin, C.AGI_LABELS, ordered=True)
    students["match_bin"] = pd.Categorical(students.match_bin, C.MATCH_LABELS, ordered=True)
    print("AGI flags:", s.agi_flag.value_counts().to_dict())

    # ---------------------------------------------------------------- Q2: AGI
    print("\n=== AGI: applicants vs winners ===")
    q = (s.groupby(["year", "any_award"]).agi.describe(percentiles=[.1, .25, .5, .75, .9])
          [["count", "10%", "25%", "50%", "75%", "90%"]].round(0))
    print(q); T("agi_quantiles", q)

    rate = (s.dropna(subset=["agi_bin"]).groupby(["year", "agi_bin"], observed=True)
             .agg(n=("any_award", "size"), awarded=("any_award", "sum"), dollars=("total_awarded", "sum")))
    rate["rate"] = (rate.awarded / rate.n).round(3)
    rate["share_applicants"] = (rate.n / rate.groupby("year").n.transform("sum")).round(3)
    rate["share_dollars"] = (rate.dollars / rate.groupby("year").dollars.transform("sum")).round(3)
    print("\n=== award rate and dollar share by AGI bin ===\n", rate); T("rate_by_agi_bin", rate)

    # fig 1 — distributions. Bins start at config.AGI_MIN so every kept student is drawn
    # (the old $5K start silently dropped 15). Orange is reserved for "awarded" in every figure.
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.9), sharey=True)
    edges = np.logspace(np.log10(C.AGI_MIN), np.log10(2e6), 34)
    for ax, y in zip(axes, C.DEMOGRAPHIC_YEARS):
        d = s[(s.year == y) & s.agi.notna()]; aw = d[d.any_award]
        ax.hist(d.agi, bins=edges, weights=np.full(len(d), 1 / len(d)), color=C.C1, alpha=.85,
                label="all applicants", edgecolor=C.SURFACE, linewidth=.8)
        ax.hist(aw.agi, bins=edges, weights=np.full(len(aw), 1 / len(aw)), histtype="step",
                color=C.C2, linewidth=2, label="awarded")
        ax.axvline(d.agi.median(), color=C.C1, linestyle=":", linewidth=1.4,
                   label=f"median, all: ${d.agi.median() / 1e3:.0f}K")
        ax.axvline(aw.agi.median(), color=C.C2, linestyle=":", linewidth=1.4,
                   label=f"median, awarded: ${aw.agi.median() / 1e3:.0f}K")
        ax.set_xscale("log"); ax.set_title(f"{y}  (n={len(d)}, awarded={len(aw)})")
        ax.set_xlabel("adjusted household gross income (log scale)")
        ax.set_xticks([3e3, 1e4, 3e4, 1e5, 3e5, 1e6]); ax.set_xticklabels(["3K", "10K", "30K", "100K", "300K", "1M"])
        ax.legend(loc="upper left", fontsize=8)
        pct_axis(ax)
    axes[0].set_ylabel("share of group in bin")
    fig.suptitle("Awarded students report lower income than the applicant pool, in both years",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_agi_distribution.png", dpi=160); plt.close(fig)

    # fig 2 — award rate AND mean matches by income, pooled 2025–26 (the years are within noise
    # of each other; two bars per bin invited a year comparison the data can't support).
    # 25K bins centred on round numbers, so heaps sit mid-bin; x = each bin's median income.
    d = s[s.agi.notna()].copy()
    d["b"], xmed = income_bins(d.agi, C.AGI_EDGES_25K)
    g = d.groupby("b", observed=True).agg(n=("any_award", "size"), k=("any_award", "sum"),
                                         mm=("n_matched", "mean"), mm_sd=("n_matched", "std"))
    g["rate"] = g.k / g.n; g["x"] = xmed; g["lo"], g["hi"] = wilson(g.k, g.n)
    T("rate_by_agi_25k_centred", g.round(3))
    xk = g.x / 1e3
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.9), gridspec_kw={"width_ratios": [1.6, 1]})
    a1.fill_between(xk, g.lo, g.hi, color=C.C1, alpha=.18, linewidth=0, label="95% interval")
    a1.plot(xk, g.rate, marker="o", color=C.C1, linewidth=2, label="award rate")
    for xi, r, n in zip(xk, g.rate, g.n):
        a1.annotate(f"{n}", (xi, 0.005), ha="center", fontsize=7, color=C.MUTED)
    a1.set_ylim(0, .42); pct_axis(a1); a1.set_ylabel("share receiving any award")
    a1.set_xlabel("reported AGI, $K (bin median; numbers = students per bin)")
    a1.set_title("Award rate: flat to about $125K, then falls"); a1.legend(loc="upper right", fontsize=8)
    se = g.mm_sd / np.sqrt(g.n)
    a2.errorbar(xk, g.mm, yerr=1.96 * se, marker="o", color=C.MUTED, capsize=2, linewidth=1.5)
    a2.set_ylim(0, 12); a2.set_ylabel("mean funds matched per student")
    a2.set_xlabel("reported AGI, $K")
    a2.set_title("Matches: roughly flat")
    fig.suptitle("Higher-income applicants win less often, but are matched to about as many funds (2025–26 pooled)",
                 x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_award_rate_by_agi.png", dpi=160); plt.close(fig)

    # fund level: winners' AGI vs the fund's matched pool
    m = matches[matches.year.isin(C.DEMOGRAPHIC_YEARS)].merge(
        s[C.KEY + ["agi", "gpa_c"]], on=C.KEY, how="left")
    fund = (m[m.awarded].groupby("fund").agg(awards=("awarded", "size"), dollars=("amount_awarded", "sum"),
                                             winner_agi_med=("agi", "median"), winner_gpa_med=("gpa_c", "median")))
    pool = m.groupby("fund").agg(matched=("awarded", "size"), pool_agi_med=("agi", "median"))
    fund = fund.join(pool); fund["agi_ratio"] = (fund.winner_agi_med / fund.pool_agi_med).round(2)
    fund = fund.sort_index().sort_values("dollars", ascending=False, kind="stable")  # ties -> by name, reproducible
    print("\n=== funds: winner AGI vs pool AGI (top 20 by dollars) ===\n", fund.head(20).round(2)); T("fund_need", fund)

    # fig 3 — fund need ratio against chance. For each fund, draw the same number of "winners"
    # at random from its own matched pool (students with AGI) and take the 95% range of the
    # resulting ratio. A fund outside its band picks winners unlike its pool; inside, its
    # position is indistinguishable from luck. With 3–5 winners the band is ~0.5–1.5 wide.
    rng = np.random.default_rng(0)  # fixed seed: bands reproduce run to run
    rows = []
    for name, g in m.groupby("fund"):
        pool_agi = g.agi.dropna().values; w = g[g.awarded].agi.dropna().values
        if len(w) < 3 or len(pool_agi) <= len(w):
            continue
        base = np.median(pool_agi)
        sims = np.array([np.median(rng.choice(pool_agi, len(w), replace=False)) for _ in range(2000)]) / base
        lo, hi = np.percentile(sims, [2.5, 97.5])
        rows.append({"fund": name, "winners": len(w), "pool": len(pool_agi), "ratio": np.median(w) / base,
                     "lo": lo, "hi": hi, "dollars": fund.dollars.get(name, np.nan)})
    fc = pd.DataFrame(rows).set_index("fund").sort_values("ratio")
    fc["outside"] = (fc.ratio < fc.lo) | (fc.ratio > fc.hi)
    n_left, n_all = int((fc.ratio < 1).sum()), len(fc)
    from scipy.stats import binomtest
    p_sign = binomtest(n_left, n_all, .5).pvalue
    T("fund_need_vs_chance", fc.round(3))
    print(f"\nfund ratios: {n_left} of {n_all} below 1 (sign test p = {p_sign:.3f}); "
          f"{int(fc.outside.sum())} outside their chance band")

    fig, ax = plt.subplots(figsize=(8, 0.26 * n_all + 1.6))
    yy = np.arange(n_all)
    ax.hlines(yy, fc.lo, fc.hi, color=C.GRID, linewidth=5, label="95% range if winners were picked at random")
    ax.axvline(1, color=C.AXIS, linewidth=1)
    ax.scatter(fc.ratio[~fc.outside], yy[~fc.outside], s=26, facecolor=C.SURFACE, edgecolor=C.C1, linewidth=1.4,
               zorder=3, label="fund: inside its chance range")
    ax.scatter(fc.ratio[fc.outside], yy[fc.outside], s=26, color=C.C1, zorder=3, label="fund: outside its chance range")
    ax.set_yticks(yy, [f"{n.replace(' Scholarship', '').replace(' Memorial', '')[:30]}  ({r.winners})"
                       for n, r in fc.iterrows()], fontsize=7)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("winners' median AGI ÷ matched pool's median AGI   (< 1 = winners poorer)")
    ax.set_title(f"{n_left} of {n_all} funds pick winners poorer than their pool,\n"
                 f"but only {int(fc.outside.sum())} fall outside the range chance alone would produce\n"
                 f"(2025–26; funds with ≥3 winners; winners in brackets; sign test p = {p_sign:.3f})", fontsize=9.5)
    ax.legend(loc="lower right", fontsize=7.5)
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_fund_need_vs_chance.png", dpi=160); plt.close(fig)

    # ---------------------------------------------------------------- Q1: who gets nothing
    t = students.groupby(["year", "match_bin"], observed=True).any_award.agg(n="size", rate="mean").round(3).unstack("year")
    print("\n=== award rate by n_matched (all years) ===\n", t); T("rate_by_matches", t)

    # fig 5 — year on x (the claim is about change over time), one line per fifth of students
    # ranked by matches WITHIN their own year. Raw match counts aren't comparable across years:
    # median matches went 4 → 7–8 while winners stayed ~175–190, so a fixed count bin loses
    # rate mechanically. Zero-match students are left out: 0% by construction (no match, nothing
    # to win), so they'd only drag the bottom fifth down. Their count is reported separately.
    zero = students.groupby("year").agg(zero_match=("n_matched", lambda x: int((x == 0).sum())),
                                        students=("n_matched", "size"), median_matches=("n_matched", "median"),
                                        awardees=("any_award", "sum"))
    print("\n=== zero-match students and match inflation ===\n", zero); T("zero_match_by_year", zero)
    pos = students[students.n_matched > 0].copy()
    pos["pct"] = pos.groupby("year").n_matched.rank(pct=True, method="average")
    q_lab = ["bottom fifth", "2nd", "middle", "4th", "top fifth"]
    pos["q"] = pd.cut(pos.pct, [0, .2, .4, .6, .8, 1], labels=q_lab)
    qt = pos.groupby(["q", "year"], observed=True).any_award.agg(n="size", k="sum")
    qt["rate"] = qt.k / qt.n; T("rate_by_match_rank_year", qt.round(3))
    print("\n=== award rate by within-year match rank ===\n", qt.rate.unstack().round(3))

    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    cols = plt.cm.Blues(np.linspace(.35, .95, len(q_lab)))
    years = sorted(pos.year.unique())
    for i, (q, col) in enumerate(zip(q_lab, cols)):
        sub = qt.loc[q].reindex(years); off = (i - 2) * .06
        ax.errorbar(np.array(years) + off, sub.rate, yerr=ci_yerr(sub.k, sub.n), marker="o", markersize=4,
                    color=col, linewidth=2, capsize=0, elinewidth=1, label=q)
    ax.set_xticks(years); pct_axis(ax); ax.set_ylim(0, .7)
    ax.set_ylabel("share receiving any award"); ax.set_xlabel("application cycle")
    med = zero.median_matches.astype(int).astype(str).tolist()
    ax.set_title("Since 2024 the most-matched fifth wins about 38% of the time, down from about 54%.\n"
                 "Lower fifths change far less.\n"
                 f"(ranked by matches within year, ≥1 match; median matches {'→'.join(med)}; bars = 95%)",
                 fontsize=9.5)
    ax.legend(title="match rank within year", fontsize=8, title_fontsize=8, loc="upper right", ncol=2)
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_award_rate_by_match_rank.png", dpi=160); plt.close(fig)

    print("\n=== award rate by applicant characteristics (pooled demographic years) ===")
    s["gpa_q"] = s.groupby("year").gpa_c.transform(lambda x: pd.qcut(x, 4, labels=["Q1 low", "Q2", "Q3", "Q4 high"]))
    rows = []
    for c in ["student_status", "gpa_q", "benefits_any", "hispanic_latino", "gender", "race_grouped", "intended_field_of_study"]:
        t = s.groupby(c, observed=True).any_award.agg(n="size", rate="mean").round(3)
        t = t[t.n >= C.SMALL_CELL * 4]          # small-cell guard on anything written out
        t.insert(0, "variable", c); rows.append(t.rename_axis("level").reset_index())
        print(f"\n{c}\n", t.sort_values("rate", ascending=False))
    T("rate_by_characteristic", pd.concat(rows).set_index(["variable", "level"]))

    d = s[s.hs_senior & s.agi.notna() & s.gpa_c.notna()].copy()
    d["log_agi"] = np.log(d.agi); d["yr"] = d.year.astype(str)
    d["y"] = d.any_award.astype(int); d["ben"] = d.benefits_any.astype(int)
    mod = smf.logit("y ~ log_agi + gpa_c + n_matched + ben + yr", data=d).fit(disp=0)
    tab = mod.summary2().tables[1].round(3); tab["odds_ratio"] = np.exp(mod.params).round(2)
    print(f"\n=== exploratory logit: P(any award), HS seniors, n={len(d)} ===\n", tab); T("logit_any_award", tab)

    # ---------------------------------------------------------------- Q3 quick look
    for col, name in [("intended_field_of_study", "field"), ("town", "town")]:
        a = s[col].value_counts().rename("applicants"); w = s[s.any_award][col].value_counts().rename("winners")
        t = pd.concat([a, w], axis=1).fillna(0); t = t[t.applicants >= C.SMALL_CELL * 4]
        t["rate"] = (t.winners / t.applicants).round(3)
        t["share_applicants"] = (t.applicants / a.sum()).round(3); t["share_winners"] = (t.winners / w.sum()).round(3)
        t = t.sort_index().sort_values("applicants", ascending=False, kind="stable")  # ties -> by name, reproducible
        print(f"\n=== Q3: {name} — applicants vs winners ===\n", t.head(15))
        T(f"q3_{name}", t)
    print("\nexplore_01 done")


if __name__ == "__main__":
    main()
