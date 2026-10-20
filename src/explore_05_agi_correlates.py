"""
explore_05_agi_correlates.py — what else moves with reported income (AGI)?

Built 2026-10-20 for the progress-report talking points (docs/talking-points.md). Every
number quoted there that is not from explore_01..04 comes from a table written here.

  1. the applicant pool's income
  2. income vs GPA: do richer applicants have better or worse grades?
  3. award SIZE by income (winners only), with and without Becker; dollars per applicant
  4. 2026 only: where does the income gap open — shortlist ("Evaluations Assigned") or final pick?
  5. household size: does income per person predict awards better than raw income?
  6. public benefits vs reported income: is self-reported AGI believable?
  7. college students: why do they win less?
  8. Hispanic applicants: award odds at the same income, matches and GPA (preliminary; see notes)

Reads data/processed only. Tables -> output/tables/e05_*.csv. No figures.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

import config as C

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
T = lambda name, df: df.to_csv(C.TABLE_DIR / f"e05_{name}.csv")
L = C.AGI_LABELS


def or_row(label, fit, term, n_group=None):
    lo, hi = np.exp(fit.conf_int().loc[term])
    row = {"variant": label, "n": int(fit.nobs), "odds_ratio": np.exp(fit.params[term]),
           "ci_low": lo, "ci_high": hi, "p": fit.pvalues[term]}
    if n_group is not None:
        row["n_in_group"] = int(n_group)
    return row


def main():
    C.TABLE_DIR.mkdir(parents=True, exist_ok=True)
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str}, low_memory=False)
    m = pd.read_csv(C.PROCESSED_DIR / "matches_clean.csv")
    a = s[s.year.isin(C.DEMOGRAPHIC_YEARS) & s.agi.notna()].copy()
    a["y"] = a.any_award.astype(int); a["yr"] = a.year.astype(str); a["l2"] = np.log2(a.agi)
    a["agi_bin"] = pd.Categorical(a.agi_bin, L, ordered=True)
    a["worc"] = a.worcester.astype(bool).astype(int)
    hs = a[a.hs_senior & a.gpa_c.notna()].copy()        # the headline-model sample (n = 1,485)

    # ---- 1. the pool ------------------------------------------------------------------
    print("=== 1. applicant pool income (2025–26, AGI kept) ===")
    t = pd.Series({"n": len(a), "median_agi": a.agi.median(), "share_under_50k": (a.agi < 50e3).mean(),
                   "share_150k_plus": (a.agi >= 150e3).mean(), "share_250k_plus": (a.agi >= 250e3).mean()}).round(3)
    print(t.to_string()); T("pool", t.to_frame("value"))

    # ---- 2. income vs GPA ----------------------------------------------------------------
    print("\n=== 2. income vs GPA (HS seniors) ===")
    r_raw = stats.spearmanr(hs.agi, hs.gpa_c)
    p = hs.dropna(subset=["gpa_pct_school"]); r_pct = stats.spearmanr(p.agi, p.gpa_pct_school)
    print(f"Spearman AGI vs raw GPA {r_raw.statistic:.2f} (p={r_raw.pvalue:.1e}, n={len(hs)}); "
          f"vs within-school percentile {r_pct.statistic:.2f} (p={r_pct.pvalue:.1e}, n={len(p)})")
    t = hs.groupby("agi_bin", observed=True).agg(n=("gpa_c", "size"), median_gpa=("gpa_c", "median"),
                                                 median_school_pct=("gpa_pct_school", "median")).round(3)
    t.loc["spearman_raw_gpa", "n"] = round(r_raw.statistic, 3); t.loc["spearman_school_pct", "n"] = round(r_pct.statistic, 3)
    print(t); T("gpa_by_agi", t)

    # ---- 3. award size by income -----------------------------------------------------------
    print("\n=== 3. award dollars by income (winners only), with and without Becker ===")
    becker = (m[m.awarded & m.fund.str.contains("Becker", na=False)].groupby(C.KEY).amount_awarded.sum()
              .rename("becker").reset_index())
    w = a[a.any_award].merge(becker, on=C.KEY, how="left").fillna({"becker": 0})
    w["no_becker"] = w.total_awarded - w.becker
    t = w.groupby("agi_bin", observed=True).agg(winners=("y", "size"), median_award=("total_awarded", "median"),
                                                mean_award=("total_awarded", "mean"),
                                                median_excl_becker=("no_becker", "median"),
                                                mean_excl_becker=("no_becker", "mean"))
    g = a.groupby("agi_bin", observed=True)
    t["applicants"] = g.size(); t["dollars"] = g.total_awarded.sum()
    t["dollars_per_applicant"] = t.dollars / t.applicants
    t["share_applicants"] = t.applicants / t.applicants.sum(); t["share_dollars"] = t.dollars / t.dollars.sum()
    rho = stats.spearmanr(w.agi, w.total_awarded)
    print(t.round(3)); print(f"Spearman AGI vs dollars among winners: {rho.statistic:.2f} (p={rho.pvalue:.1e}, n={len(w)})")
    T("award_size_by_agi", t.round(3))

    # ---- 4. 2026 stages ---------------------------------------------------------------------
    print("\n=== 4. 2026: matched -> shortlisted ('Evaluations Assigned' or awarded) -> awarded ===")
    m6 = m[m.year == 2026].copy(); m6["reached"] = m6.eval_stage | m6.awarded
    st = (m6.groupby(C.KEY).agg(matched=("fund", "size"), reached=("reached", "any"), awarded=("awarded", "any"))
          .reset_index().merge(a[C.KEY + ["agi", "agi_bin", "l2"]], on=C.KEY, how="inner"))
    t = st.groupby("agi_bin", observed=True).agg(students=("matched", "size"), mean_matched=("matched", "mean"),
                                                 shortlist_rate=("reached", "mean"), award_rate=("awarded", "mean"))
    t["award_rate_if_shortlisted"] = st[st.reached].groupby("agi_bin", observed=True).awarded.mean()
    print(t.round(3))
    st["y1"] = st.reached.astype(int); st["y2"] = st.awarded.astype(int)
    rows = [or_row("reach shortlist | matches (per doubling of AGI)", smf.logit("y1 ~ l2 + matched", st).fit(disp=0), "l2"),
            or_row("award | shortlisted, matches (per doubling of AGI)",
                   smf.logit("y2 ~ l2 + matched", st[st.reached]).fit(disp=0), "l2")]
    tm = pd.DataFrame(rows).set_index("variant").round(3); print(tm)
    T("stages_2026_by_agi", t.round(3)); T("stages_2026_models", tm)

    # ---- 5. household size -------------------------------------------------------------------
    print("\n=== 5. raw income vs income per household member (HS seniors) ===")
    x = hs[hs.family_household_size_clean.notna()].copy()
    x["l2_pc"] = np.log2(x.agi / x.family_household_size_clean); x["l2_hh"] = np.log2(x.family_household_size_clean)
    f_raw = smf.logit("y ~ l2 + gpa_c + n_matched + yr", x).fit(disp=0)
    f_pc = smf.logit("y ~ l2_pc + gpa_c + n_matched + yr", x).fit(disp=0)
    f_both = smf.logit("y ~ l2 + l2_hh + gpa_c + n_matched + yr", x).fit(disp=0)
    t = pd.DataFrame([dict(or_row("raw AGI, per doubling", f_raw, "l2"), aic=f_raw.aic),
                      dict(or_row("AGI per person, per doubling", f_pc, "l2_pc"), aic=f_pc.aic),
                      dict(or_row("household size, per doubling, given raw AGI", f_both, "l2_hh"), aic=f_both.aic)]
                     ).set_index("variant").round(3)
    print(t); T("household_size", t)

    # ---- 6. benefits vs income ----------------------------------------------------------------
    print("\n=== 6. reported income by public-benefit status ===")
    t = a.groupby("benefits_any").agi.describe(percentiles=[.25, .5, .75])[["count", "25%", "50%", "75%"]].round(0)
    t["benefits_income_conflict"] = a.groupby("benefits_any").benefits_income_conflict.sum()
    print(t); T("benefits_vs_agi", t)

    # ---- 7. college students ----------------------------------------------------------------
    print("\n=== 7. college students vs HS seniors ===")
    c = a[a.student_status.isin(["Current college student", "Current high school senior"])].copy()
    c["college"] = (c.student_status == "Current college student").astype(int)
    t = c.groupby("student_status").agg(n=("y", "size"), award_rate=("y", "mean"), mean_matched=("n_matched", "mean"),
                                        zero_match=("n_matched", lambda v: (v == 0).mean()), median_agi=("agi", "median"))
    f = smf.logit("y ~ college + l2 + n_matched + yr", c).fit(disp=0)
    t.loc["odds_ratio_college_given_income_and_matches", "n"] = round(np.exp(f.params.college), 3)
    t.loc["p", "n"] = round(f.pvalues.college, 3)
    print(t.round(3)); T("college_students", t.round(3))

    # ---- 8. Hispanic applicants (preliminary) --------------------------------------------------
    # Found while scanning several groups (race groups, Hispanic, gender), so treat p-values as
    # suggestive: with ~8 groups examined, a strict Bonferroni threshold is about 0.006.
    print("\n=== 8. Hispanic applicants: award odds at the same income (PRELIMINARY) ===")
    for df in (a, hs):
        df["hisp"] = (df.hispanic_latino == "Yes").astype(int)
    d = a.groupby("hisp").agg(n=("y", "size"), award_rate=("y", "mean"), median_agi=("agi", "median"),
                              mean_matched=("n_matched", "mean"), worcester=("worc", "mean"))
    d["predicted_rate_from_income_only"] = smf.logit("y ~ l2 + yr", a).fit(disp=0).predict(a).groupby(a.hisp).mean()
    print(d.round(3)); T("hispanic_descriptive", d.round(3))
    base = "y ~ hisp + l2 + n_matched + gpa_c + yr"
    person = pd.factorize(hs.fake_first + "|" + hs.fake_last)[0]
    hs["ab"] = hs.agi_bin.astype(str)
    variants = [("income only", "y ~ hisp + l2 + yr", hs),
                ("income + matches", "y ~ hisp + l2 + n_matched + yr", hs),
                ("income + matches + GPA (baseline)", base, hs),
                ("baseline + Worcester", base + " + worc", hs),
                ("income as bins", "y ~ hisp + ab + n_matched + gpa_c + yr", hs),
                ("within-school GPA percentile", "y ~ hisp + l2 + n_matched + gpa_pct_school + yr",
                 hs.dropna(subset=["gpa_pct_school"])),
                ("AGI flags dropped", base, hs[hs.agi_flag == "ok"]),
                ("2025 only", "y ~ hisp + l2 + n_matched + gpa_c", hs[hs.year == 2025]),
                ("2026 only", "y ~ hisp + l2 + n_matched + gpa_c", hs[hs.year == 2026]),
                ("Worcester only", base, hs[hs.worc == 1]),
                ("outside Worcester", base, hs[hs.worc == 0])]
    rows = [or_row(lbl, smf.logit(f, df).fit(disp=0), "hisp", df.hisp.sum()) for lbl, f, df in variants]
    fc = smf.logit(base, hs).fit(disp=0, cov_type="cluster", cov_kwds={"groups": person})
    rows.append(or_row("baseline, SEs clustered by person", fc, "hisp", hs.hisp.sum()))
    t = pd.DataFrame(rows).set_index("variant").round(3); print(t); T("hispanic_robustness", t)
    x = hs.groupby(["agi_bin", "hisp"], observed=True).y.agg(n="size", awarded="sum", rate="mean").unstack("hisp")
    small = (x["n"] < C.SMALL_CELL * 4) | (x["awarded"] < C.SMALL_CELL)
    x["rate"] = x["rate"].where(~small)                                     # small-cell guard
    print(x.round(3)); T("hispanic_by_agi_bin", x.round(3))

    # every group looked at in the same scan, same model, so the multiple-comparison context is on record
    print("\n=== 8b. all groups scanned (baseline model, each group vs everyone else) ===")
    groups = {"Hispanic/Latino": hs.hispanic_latino == "Yes", "Woman": hs.gender == "Woman"}
    for g in ["Black or African American", "Asian", "White", "Two or more", "I prefer not to respond"]:
        groups[f"race: {g}"] = hs.race_grouped == g
    rows = []
    for g, mask in groups.items():
        hs["grp"] = mask.astype(int)
        rows.append(dict(or_row(g, smf.logit("y ~ grp + l2 + n_matched + gpa_c + yr", hs).fit(disp=0), "grp", mask.sum())))
    t = pd.DataFrame(rows).set_index("variant").round(3)
    t["bonferroni_p"] = (t.p * len(t)).clip(upper=1).round(3)
    print(t); T("group_scan", t)

    print("\n=== 9. award rate above $200K (for the talking points) ===")
    print(f"AGI >= $200K: n = {(a.agi >= 200e3).sum()}, award rate {a[a.agi >= 200e3].y.mean():.3f}; "
          f"AGI < $125K: n = {(a.agi < 125e3).sum()}, award rate {a[a.agi < 125e3].y.mean():.3f}")
    print("\nexplore_05 done")


if __name__ == "__main__":
    main()
