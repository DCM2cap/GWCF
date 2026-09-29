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
from plotstyle import apply_style, pct_axis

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

    # fig 1
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    edges = np.logspace(np.log10(5e3), np.log10(2e6), 30)
    for ax, y in zip(axes, C.DEMOGRAPHIC_YEARS):
        d = s[(s.year == y) & s.agi.notna()]; aw = d[d.any_award]
        ax.hist(d.agi, bins=edges, weights=np.full(len(d), 1 / len(d)), color=C.C1, alpha=.85,
                label="all applicants", edgecolor=C.SURFACE, linewidth=.8)
        ax.hist(aw.agi, bins=edges, weights=np.full(len(aw), 1 / len(aw)), histtype="step",
                color=C.C2, linewidth=2, label="awarded")
        ax.set_xscale("log"); ax.set_title(f"{y}  (n={len(d)}, awarded={len(aw)})")
        ax.set_xlabel("adjusted household gross income (log scale)")
        ax.axvline(d.agi.median(), color=C.C1, linestyle=":", linewidth=1.2)
        ax.axvline(aw.agi.median(), color=C.C2, linestyle=":", linewidth=1.2)
        ax.set_xticks([1e4, 3e4, 1e5, 3e5, 1e6]); ax.set_xticklabels(["10K", "30K", "100K", "300K", "1M"])
        pct_axis(ax)
    axes[0].set_ylabel("share of students in bin"); axes[0].legend(loc="upper left")
    fig.suptitle("Reported AGI: all applicants vs awarded students", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_agi_distribution.png", dpi=160); plt.close(fig)

    # fig 2
    fig, ax = plt.subplots(figsize=(7, 3.6))
    r = rate.rate.unstack("year"); x = np.arange(len(C.AGI_LABELS)); w = .38
    for i, (y, c) in enumerate(zip(C.DEMOGRAPHIC_YEARS, [C.C1, C.C2])):
        v = r[y].reindex(C.AGI_LABELS).values
        ax.bar(x + (i - .5) * w, v, w, color=c, label=str(y), edgecolor=C.SURFACE, linewidth=1)
        for xi, vi in zip(x + (i - .5) * w, v):
            ax.text(xi, vi + .005, f"{vi:.0%}", ha="center", va="bottom", fontsize=8, color=C.MUTED)
    ax.set_xticks(x); ax.set_xticklabels(C.AGI_LABELS); ax.set_ylim(0, np.nanmax(r.values) * 1.25); pct_axis(ax)
    ax.set_title("Share of applicants receiving any award, by reported AGI"); ax.legend()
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

    # fig 3
    fig, ax = plt.subplots(figsize=(8, 4.4))
    f = fund[fund.awards >= 3].dropna(subset=["agi_ratio"])
    ax.axvline(1, color=C.AXIS, linewidth=1)
    ax.scatter(f.agi_ratio, f.dollars, s=18 + f.awards * 4, color=C.C1, alpha=.75, edgecolor=C.SURFACE, linewidth=.8)
    offsets = [(8, 0), (8, 6), (8, -10), (8, 4), (8, -6)]
    for (name, row), off in zip(f.nlargest(5, "dollars").iterrows(), offsets):
        ax.annotate(name.replace(" Scholarship", "").replace(" Memorial", "")[:22], (row.agi_ratio, row.dollars),
                    xytext=off, textcoords="offset points", fontsize=8, color=C.INK, va="center")
    ax.set_yscale("log"); ax.set_xlim(0.2, 1.6)
    ax.set_yticks([3e3, 1e4, 3e4, 1e5, 3e5]); ax.set_yticklabels(["$3K", "$10K", "$30K", "$100K", "$300K"])
    ax.set_xlabel("median winner AGI ÷ median AGI of the fund's matched pool   (left of 1 = winners poorer than pool)")
    ax.set_ylabel(f"dollars awarded {C.DEMOGRAPHIC_YEARS[0]}–{C.DEMOGRAPHIC_YEARS[-1] % 100}")
    ax.set_title("Which funds select on need?\n(funds with ≥3 awards; marker size = number of awards)")
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_fund_need_vs_dollars.png", dpi=160); plt.close(fig)

    # ---------------------------------------------------------------- Q1: who gets nothing
    t = students.groupby(["year", "match_bin"], observed=True).any_award.agg(n="size", rate="mean").round(3).unstack("year")
    print("\n=== award rate by n_matched (all years) ===\n", t); T("rate_by_matches", t)

    fig, ax = plt.subplots(figsize=(7, 3.4))
    r = t["rate"]
    for y, c in zip([2022, 2024, 2026], [C.C3, C.C1, C.C2]):
        ax.plot(r.index.astype(str), r[y], marker="o", markersize=5, linewidth=2, color=c, label=str(y))
    pct_axis(ax); ax.set_xlabel("number of named scholarships the student was matched to")
    ax.set_ylabel("share receiving any award")
    ax.set_title("More matches, more awards — but the same match count wins less often than in 2022"); ax.legend()
    fig.tight_layout(); fig.savefig(C.FIG_DIR / "e01_award_rate_by_matches.png", dpi=160); plt.close(fig)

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
