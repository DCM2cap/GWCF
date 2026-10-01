"""
explore_04_cleaning_sensitivity.py — does any cleaning choice move the income result?

Every rule in clean.py drops, keeps or flags someone. This script reruns the headline model
(HS seniors, P(any award) ~ log AGI + GPA + n_matched + year) once per choice and reports the
AGI odds ratio per doubling of income, so a reader can see which choices matter and which do not.

Tables -> output/tables/e04_*.csv. No figures.
"""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

import config as C

NAME = ["fake_first", "fake_last"]


def T(name, df):
    C.TABLE_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.TABLE_DIR / f"e04_{name}.csv")


def fit_row(label, d, formula="y ~ log_agi + gpa_c + n_matched + yr", cluster=False):
    kw = dict(cov_type="cluster", cov_kwds={"groups": d.person}) if cluster else {}
    f = smf.logit(formula, d).fit(disp=0, **kw)
    b, se = f.params.log_agi, f.bse.log_agi
    k = np.log(2)
    return {"variant": label, "n": len(d), "awarded": int(d.y.sum()),
            "agi_or_per_doubling": np.exp(b * k), "ci_low": np.exp((b - 1.96 * se) * k),
            "ci_high": np.exp((b + 1.96 * se) * k), "p": f.pvalues.log_agi}


def main():
    s = pd.read_csv(C.PROCESSED_DIR / "students_clean.csv", dtype={"zip5": str}, low_memory=False)
    s = s[s.year.isin(C.DEMOGRAPHIC_YEARS)].copy()
    s["y"] = s.any_award.astype(int); s["yr"] = s.year.astype(str)
    s["person"] = pd.factorize(s.fake_first + "|" + s.fake_last)[0]
    s["log_agi"] = np.log(s.agi)
    base = s[s.hs_senior & s.agi.notna() & s.gpa_c.notna()].copy()

    # ---- 1. the headline model under each cleaning choice ---------------------------
    round10k = (base.agi % 10_000 == 0)
    rows = [
        fit_row("baseline (HS seniors, AGI and GPA present)", base),
        fit_row("standard errors clustered by person", base, cluster=True),
        fit_row("drop name collision and resubmissions with different answers",
                base[~base.id_collision & ~base.general_rows_differ]),
        fit_row("drop repeat applicants (name seen in an earlier cycle)", base[~base.prior_applicant]),
        fit_row(f"drop AGI flagged low_kept (< ${C.AGI_FLAG_LOW:,})", base[base.agi_flag != "low_kept"]),
        fit_row(f"drop AGI flagged high_kept (> ${C.AGI_FLAG_HIGH:,})", base[base.agi_flag != "high_kept"]),
        fit_row("drop both AGI flags", base[base.agi_flag == "ok"]),
        fit_row("drop benefits/income conflicts", base[~base.benefits_income_conflict]),
        fit_row("drop AGI reported as a round $10,000", base[~round10k]),
        fit_row("keep only AGI reported as a round $10,000", base[round10k]),
        fit_row("only schools with a within-school GPA percentile", base[base.gpa_pct_school.notna()]),
        fit_row("only schools WITHOUT one (small schools, 'Other')", base[base.gpa_pct_school.isna()]),
        fit_row("GPA capped at 4.0 (treats every weighted GPA above 4 as 'top')",
                base.assign(gpa_c=base.gpa_c.clip(upper=4.0))),
        fit_row("no GPA control at all", base, formula="y ~ log_agi + n_matched + yr"),
    ]
    t = pd.DataFrame(rows).set_index("variant").round(3)
    print("\n=== 1. AGI odds ratio per doubling of income, by cleaning choice ===")
    print(t.to_string()); T("agi_or_by_cleaning_choice", t)

    # ---- 2. the students whose AGI was set to NA: would keeping them change the picture? ----
    print("\n=== 2. need measured without AGI: benefits-or-low-AGI indicator, all statuses ===")
    s["agi_status"] = np.where(s.agi.notna(), "AGI kept", "AGI set to NA")
    t = s.groupby(["agi_status", "agi_low_income"]).agg(n=("y", "size"), award_rate=("y", "mean"),
                                                         mean_matched=("n_matched", "mean")).round(3)
    print(t); T("low_income_indicator_by_agi_status", t)
    allr = s.groupby("agi_low_income").y.agg(n="size", award_rate="mean").round(3)
    keptr = s[s.agi.notna()].groupby("agi_low_income").y.agg(n="size", award_rate="mean").round(3)
    t = pd.concat({"all students": allr, "AGI kept only": keptr}, axis=1)
    print(t); T("low_income_rate_with_and_without_dropped", t)

    # ---- 3. who the school-size restriction leaves out -----------------------------
    print("\n=== 3. HS seniors with vs without a within-school GPA percentile ===")
    base["has_pct"] = base.gpa_pct_school.notna()
    t = base.groupby("has_pct").agg(n=("y", "size"), award_rate=("y", "mean"), median_agi=("agi", "median"),
                                    mean_matched=("n_matched", "mean"), worcester=("worcester", "mean"),
                                    in_state=("state", lambda x: (x == "Massachusetts").mean()),
                                    school_is_other=("high_school", lambda x: (x == "Other").mean()))
    t = t.astype(float).round(3)
    print(t); T("sample_with_vs_without_school_percentile", t)

    # ---- 4. repeat applicants -------------------------------------------------------
    print("\n=== 4. repeat applicants (same pseudonym in an earlier cycle) ===")
    t = s.groupby(["year", "prior_applicant"]).agg(n=("y", "size"), award_rate=("y", "mean"),
                                                   had_prior_award=("prior_award", "mean"),
                                                   hs_senior=("hs_senior", "mean")).round(3)
    t = t.where(t.n >= C.SMALL_CELL)
    print(t); T("repeat_applicants", t)
    print("\nexplore_04 done")


if __name__ == "__main__":
    main()
