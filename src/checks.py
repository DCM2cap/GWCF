"""
checks.py — invariants and diagnostics. READS ONLY, never mutates, never writes data.

Two kinds of output:
  * invariants  — things that must be true; a failure is a bug in load/clean or a
                  real data problem. Collected and returned; run_all fails if any fail.
  * diagnostics — tables a person should look at (missingness, vocab drift, ranges).
                  Written to output/tables/checks_*.csv and printed.

Run on the interim tables (after load) and again on processed (after clean).
"""
import sys

import numpy as np
import pandas as pd

import config as C

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 60); pd.set_option("display.max_rows", 200)


def _h(t): print(f"\n{'=' * 8} {t} {'=' * max(1, 70 - len(t))}")
def _flag(ok, msg): print(("  OK   " if ok else "  WARN ") + msg)


# ---------------------------------------------------------------- invariants
def invariants(raw, students, matches) -> list[str]:
    fails = []
    def must(cond, msg):
        if not cond: fails.append(msg)

    must(not students.duplicated(C.KEY).any(), "students not unique on (year, first, last)")
    must((students.n_awarded <= students.n_matched).all(), "n_awarded > n_matched for some student")
    # dollars reconcile between the two tables
    a = matches.groupby("year").amount_awarded.sum().round(0)
    b = students.groupby("year").total_awarded.sum().round(0)
    # awards to students with no general-application row (2022-24) are in matches but not students;
    # the gap must equal exactly those dollars
    if "has_general_app" in matches:
        o = matches[~matches.has_general_app].groupby("year").amount_awarded.sum().round(0)
        gap = (a - b - o.reindex(a.index, fill_value=0)).abs()
        must((gap == 0).all(), f"dollars in matches != students + no-general-app awards: {gap.to_dict()}")
    else:
        orphans = (a - b).abs()
        must((orphans[orphans.index >= 2025] == 0).all(), f"dollars in matches != students for 2025+: {orphans.to_dict()}")
    # a fund considers a student once per cycle
    must(not matches.duplicated(C.KEY + ["process_name"]).any(), "matches not unique on (student, process_name)")
    # nothing exported into the wrong year's file survives load
    gy = raw.loc[raw.is_general, "process_name"].str.extract(C.GENERAL_YEAR_RE)[0].astype(float)
    must((gy == raw.loc[raw.is_general, "year"]).all(), "general-application row filed under a different year")
    ny = matches.process_name.str.extract(C.NAMED_YEAR_RE)[0].astype(float)
    multi = matches.process_name.str.contains(C.MULTI_YEAR_RE, case=False, na=False)
    must(((ny == matches.year) | ny.isna() | multi).all(), "fund row filed under a different year than its name")
    # every student with applicant fields is in a year that collects them
    if "student_status" in students:
        must(students.loc[students.year < min(C.DEMOGRAPHIC_YEARS), "student_status"].isna().all(),
             f"applicant fields present before {min(C.DEMOGRAPHIC_YEARS)} — check for misfiled rows")
    if "gpa_pct_school" in students:
        must(students.loc[~students.hs_senior, "gpa_pct_school"].isna().all(),
             "non-HS-senior has a within-high-school GPA percentile")
        must(students.loc[students.high_school.isin(C.NOT_A_SCHOOL), "gpa_pct_school"].isna().all(),
             "student with no school named has a within-school GPA percentile")
        # a GPA within GPA_SCALE_TOL above a scale step is treated as being on that scale, so allow that much
        must(students.gpa_100.dropna().le(100 * (1 + C.GPA_SCALE_TOL / min(C.GPA_SCALE_STEPS)) + 0.05).all(),
             "gpa_100 above 100 by more than the scale tolerance")
    if "agi" in students:
        must(students.agi.dropna().ge(C.AGI_MIN).all(), "agi below AGI_MIN survived cleaning")
    # awarded rows always carry an amount and vice versa
    must((matches.awarded == matches.amount_awarded.notna()).all(), "awarded flag != amount present")
    # 2025-26 winners have the follow-up fields filled
    w = students[(students.year >= 2025) & students.any_award]
    must(w.college_university_attending.notna().mean() > 0.95, "2025-26 winners missing college_university_attending")
    if "zip5" in students:
        z = students.loc[students.year >= 2025, "zip5"].dropna()
        must(z.str.fullmatch(r"\d{5}").all(), "zip5 not 5 digits")
    if "household_members_currently_in_college_clean" in students:
        s = students
        bad = (s.household_members_currently_in_college_clean > s.family_household_size_clean)
        must(bad.fillna(False).sum() == 0, "members_in_college > household_size after cleaning")
    return fails


# ---------------------------------------------------------------- diagnostics
def diagnostics(raw, students, matches, tag=""):
    C.TABLE_DIR.mkdir(parents=True, exist_ok=True)
    out = lambda name, df: df.to_csv(C.TABLE_DIR / f"checks_{tag}{name}.csv")

    _h("Grain: rows vs students")
    by = raw.groupby("year")
    t = pd.DataFrame({
        "rows": by.size(),
        "general_rows": raw[raw.is_general].groupby("year").size(),
        "drafts": raw[raw.is_draft].groupby("year").size().reindex(by.size().index, fill_value=0),
        "students": students.groupby("year").size(),
        "named_processes": raw[~raw.is_general].groupby("year").process_name.nunique(),
    })
    t["match_rows"] = matches.groupby("year").size()          # after drafts and repeated rows are removed
    t["matches_per_student"] = students.groupby("year").n_matched.mean().round(2)
    print(t); out("grain", t)
    gen_nd = raw[raw.is_general & ~raw.is_draft]
    names_all = set(map(tuple, raw.loc[~raw.is_draft, C.KEY].values))
    names_gen = set(map(tuple, gen_nd[C.KEY].values))
    orphans = names_all - names_gen
    _flag(len(orphans) == 0, f"{len(orphans)} student-years have match rows but no general-application row")
    if orphans:
        ok = matches.merge(pd.DataFrame(list(orphans), columns=C.KEY), on=C.KEY)
        t2 = ok.groupby("year").agg(students=("fake_last", "size"), match_rows=("awarded", "size"),
                                    awarded=("awarded", "sum"), dollars=("amount_awarded", "sum"))
        t2["students"] = ok.drop_duplicates(C.KEY).groupby("year").size()
        print(t2.to_string()); out("no_general_app", t2)
        print("  every one is a single awarded row: these are awards made outside the general application")

    _h("Missingness on students (share NA), by year")
    cols = [c for c in students.columns if c not in C.KEY]
    na = students.groupby("year")[cols].apply(lambda x: x.isna().mean()).T.round(2)
    print(na); out("missingness", na)

    _h("request_status vocabulary, by year")
    ct = pd.crosstab([raw.year, raw.is_general.map({True: "general", False: "named"})], raw.request_status.fillna("<NA>"))
    print(ct); out("status_vocab", ct)
    ct2 = pd.crosstab(raw.request_status.fillna("<NA>"), raw.awarded)
    mixed = ct2[(ct2.get(True, 0) > 0) & (ct2.get(False, 0) > 0)]
    _flag(mixed.empty, "amount_awarded and request_status are consistent")

    _h("Process-name year vs file year")
    py = matches.process_name.str.extract(r"((?:19|20)\d{2})\s*$")[0].astype(float)
    mm = matches[py.notna() & (py != matches.year)]
    nxt = mm.process_name.str.contains(C.MULTI_YEAR_RE, case=False, na=False)
    _flag(mm[~nxt].empty, f"{len(mm[~nxt])} match rows whose process name carries a different cycle year than the "
                          f"file ({len(mm[nxt])} more name the fund's NEXT award year, which is expected)")
    if not mm.empty:
        t = mm.groupby(["year", "process_name"]).size().rename("rows"); print(t.to_string()); out("year_mismatch", t.to_frame())

    _h("Awards by year")
    aw = matches[matches.awarded]
    t = aw.groupby("year").agg(awards=("awarded", "size"), dollars=("amount_awarded", "sum"),
                               median=("amount_awarded", "median"), max=("amount_awarded", "max"))
    # two different populations — never divide one by the other:
    #   students_applied / students_awarded : filed a general application (the `students` table)
    #   awardees_no_general_app            : 2022-24 only, won a fund without a general application
    t["students_applied"] = students.groupby("year").size()
    t["students_awarded"] = students[students.any_award].groupby("year").size()
    t["award_rate"] = (t.students_awarded / t.students_applied).round(3)
    ids = matches[matches.awarded].drop_duplicates(C.KEY)
    t["all_awardees"] = ids.groupby("year").size()
    t["awardees_no_general_app"] = (t.all_awardees - t.students_awarded)
    if "award_zero" in matches:
        t["zero_dollar_awards"] = matches[matches.award_zero].groupby("year").size().reindex(t.index, fill_value=0)
    print(t); out("awards_by_year", t)
    top = (aw.groupby(["year", "process_name"]).amount_awarded.sum().groupby("year").apply(lambda s: s.nlargest(1)))
    tot = aw.groupby("year").amount_awarded.sum()
    print("\nlargest fund share of year:")
    for (y, _, proc), v in top.items():
        print(f"  {y}  {v / tot[y]:.0%}  {proc}  (${v:,.0f})")

    _h("Numeric ranges on students, raw columns (2025-26)")
    s = students[students.year >= 2025]
    rows = []
    for c in [x for x in C.NUMERIC_COLS if x in s and x != "amount_awarded"]:
        v = s[c]
        rows.append({"col": c, "n": int(v.notna().sum()), "min": v.min(), "p50": v.median(), "max": v.max()})
    t = pd.DataFrame(rows).set_index("col"); print(t); out("numeric_ranges", t)

    _h("Categorical vocab, by year (students)")
    for c in ["student_status", "gender", "hispanic_latino", "state_of_residence"]:
        ct = pd.crosstab(students[c].fillna("<NA>"), students.year); print(f"\n{c}"); print(ct); out(f"vocab_{c}", ct)

    _h("Names across years: observed overlap vs chance")
    name = ["fake_first", "fake_last"]
    yrs = students.groupby(name).year.nunique()
    print(yrs.value_counts().sort_index().rename("names_by_n_years").to_string())
    # chance that two different people draw the same pseudonym, from the name frequencies in the data
    p_same = (students.fake_first.value_counts(normalize=True) ** 2).sum() * \
             (students.fake_last.value_counts(normalize=True) ** 2).sum()
    sets = {y: set(map(tuple, g[name].values)) for y, g in students.groupby("year")}
    ys = sorted(sets)
    rows = [{"year_a": a, "year_b": b, "shared_names": len(sets[a] & sets[b]),
             "expected_by_chance": round(len(sets[a]) * len(sets[b]) * p_same, 2)}
            for i, a in enumerate(ys) for b in ys[i + 1:]]
    t = pd.DataFrame(rows).set_index(["year_a", "year_b"]); print(t); out("name_overlap", t)
    tot, exp = t.shared_names.sum(), t.expected_by_chance.sum()
    _flag(False, f"{tot} cross-year name matches vs {exp:.0f} expected by chance: pseudonyms look stable "
                 f"(~{exp / max(tot, 1):.0%} of matches may be coincidences) — still unconfirmed by client")
    dy = [y for y in C.DEMOGRAPHIC_YEARS if y in sets]
    if len(dy) == 2 and "high_school" in students:
        j = students[students.year == dy[0]].merge(students[students.year == dy[1]], on=name, suffixes=("_a", "_b"))
        agree = {c: f"{int((j[c + '_a'] == j[c + '_b']).sum())}/{len(j)}" for c in ("high_school", "town", "gender")}
        age = f"{int(((j.current_age_b - j.current_age_a) == 1).sum())}/{len(j)}"
        print(f"  {dy[0]}->{dy[1]} repeats agree on: {agree}; exactly one year older: {age}")

    if "fund" in matches:
        _h("Repeat awards: same name wins the same fund in consecutive cycles")
        aw = matches.loc[matches.awarded, ["year"] + name + ["fund", "amount_awarded"]]
        prev = aw.assign(year=aw.year + 1)[["year"] + name + ["fund"]].assign(repeat=True)
        r = aw.merge(prev, on=["year"] + name + ["fund"], how="left")
        r["repeat"] = r.repeat.eq(True)
        t = r.groupby("year").agg(awards=("fund", "size"), repeat_awards=("repeat", "sum"),
                                  dollars=("amount_awarded", "sum"))
        t["repeat_dollars"] = r[r.repeat].groupby("year").amount_awarded.sum().reindex(t.index, fill_value=0)
        print(t); out("repeat_awards", t)

    if "eval_stage" in matches:
        _h("Is the latest cycle finished? funds with matches but no award, and rows still in evaluation")
        g = matches.groupby(["year", "fund"]).agg(n=("awarded", "size"), aw=("awarded", "sum"),
                                                  ev=("eval_stage", "sum"))
        t = g.groupby("year").apply(lambda x: pd.Series({
            "funds": len(x), "funds_no_award": int((x.aw == 0).sum()),
            "rows_in_funds_no_award": int(x.loc[x.aw == 0, "n"].sum()),
            "funds_with_eval_rows": int((x.ev > 0).sum()), "eval_rows": int(x.ev.sum()),
            "eval_rows_in_funds_no_award": int(x.loc[x.aw == 0, "ev"].sum())}))
        print(t); out("cycle_completeness", t)

    if "agi_flag" in students:
        s = students[students.year.isin(C.DEMOGRAPHIC_YEARS)]
        _h("AGI flags: who was set to NA, and do they look like the students who were kept?")
        t = s.groupby("agi_flag").agg(n=("any_award", "size"), award_rate=("any_award", "mean"),
                                      benefits_any=("benefits_any", "mean"), worcester=("worcester", "mean"),
                                      hs_senior=("hs_senior", "mean"), mean_matched=("n_matched", "mean"),
                                      agi_kept=("agi", "count")).round(3)
        print(t); out("agi_flag_profile", t)
        low = s[s.agi < C.AGI_BINS[1]]
        print(f"  reference — AGI kept and below ${C.AGI_BINS[1]:,.0f}: n={len(low)}, "
              f"award rate {low.any_award.mean():.3f}, benefits {low.benefits_any.mean():.3f}")

        _h("GPA by high school (HS seniors, schools with enough applicants): one scale per school?")
        h = s[s.hs_senior & s.gpa_c.notna() & ~s.high_school.isin(C.NOT_A_SCHOOL)]
        g = h.groupby("high_school")
        t = pd.DataFrame({
            "n": g.size(), "p10": g.gpa_c.quantile(.1), "median": g.gpa_c.median(), "p90": g.gpa_c.quantile(.9),
            "max": g.gpa_c.max(), "share_above_4": g.gpa_c.apply(lambda x: (x > 4.0).mean()),
            "share_exactly_4": g.gpa_c.apply(lambda x: (x == 4.0).mean()),
            "inferred_scale": g.gpa_scale.first(),
            # many AP courses but a GPA at or under 4.0: would be above 4.0 if reported weighted
            "ap5plus_gpa_3.7_to_4": g.apply(lambda x: int(((x.gpa_c >= 3.7) & (x.gpa_c <= 4.0) & (x.ap_courses_clean >= 5)).sum())),
        })
        # ties (e.g. 8/15 and 32/60) -> by school name, so the order is the same on every machine
        t = (t[t.n >= C.GPA_SCHOOL_MIN_N].sort_index()
             .sort_values("share_above_4", ascending=False, kind="stable").round(2))
        t["ap5plus_gpa_3.7_to_4"] = t["ap5plus_gpa_3.7_to_4"].where(t["ap5plus_gpa_3.7_to_4"] >= C.SMALL_CELL)  # small-cell guard
        print(t); out("gpa_by_school", t)
        mixed = t[(t.share_above_4 > 0.05) & (t.share_above_4 < 0.95)]
        frag = t[(t.inferred_scale > 4) & (t.share_above_4 < 0.20)]
        heap = t[t.share_exactly_4 >= 0.25]
        _flag(False, f"{len(heap)} schools have a quarter or more of applicants at exactly 4.00 "
                     f"({int((heap.n * heap.share_exactly_4).round().sum())} students) — GPA cannot rank students there")
        _flag(False, f"{len(mixed)} of {len(t)} schools have students on both sides of 4.0; in {len(frag)} schools the "
                     f"inferred scale rests on under 20% of applicants ({int(frag.n.sum())} students) — gpa_100 is "
                     "unreliable there; use gpa_pct_school")

        _h("Household: does 'members in college' include the applicant?")
        t = pd.crosstab(s.student_status, s.household_members_currently_in_college.clip(upper=4))
        print(t); out("members_in_college_by_status", t)
        _flag(False, "HS seniors answer both 0 and 1 for the same situation — do not use this field to adjust need "
                     "until the client says how the question is worded")


def run(raw, students, matches, tag=""):
    diagnostics(raw, students, matches, tag)
    fails = invariants(raw, students, matches)
    _h("Invariants")
    if fails:
        for f in fails: print("  FAIL ", f)
    else:
        print("  all invariants hold")
    return fails


if __name__ == "__main__":
    tag = sys.argv[1] if len(sys.argv) > 1 else "interim"
    d = C.PROCESSED_DIR if tag == "processed" else C.INTERIM_DIR
    raw = pd.read_csv(C.INTERIM_DIR / "raw.csv", low_memory=False)
    students = pd.read_csv(d / ("students_clean.csv" if tag == "processed" else "students.csv"), dtype={"zip5": str},
                           low_memory=False)
    matches = pd.read_csv(d / ("matches_clean.csv" if tag == "processed" else "matches.csv"))
    fails = run(raw, students, matches, tag=tag + "_")
    sys.exit(1 if fails else 0)