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
    orphans = (a - b).abs()
    # orphan matches (no general row) legitimately break this in 2022-24; tolerate, report
    must((orphans[orphans.index >= 2025] == 0).all(), f"dollars in matches != students for 2025+: {orphans.to_dict()}")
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
    t["matches_per_student"] = ((t.rows - t.general_rows) / t.students).round(2)
    print(t); out("grain", t)
    gen_nd = raw[raw.is_general & ~raw.is_draft]
    names_all = set(map(tuple, raw.loc[~raw.is_draft, C.KEY].values))
    names_gen = set(map(tuple, gen_nd[C.KEY].values))
    orphans = names_all - names_gen
    _flag(len(orphans) == 0, f"{len(orphans)} student-years have match rows but no general-application row")
    if orphans:
        print(pd.Series([o[0] for o in orphans]).value_counts().sort_index().rename("orphans_by_year").to_string())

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
    _flag(mm.empty, f"{len(mm)} match rows whose process name carries a different year than the file")
    if not mm.empty:
        t = mm.groupby(["year", "process_name"]).size().rename("rows"); print(t.to_string()); out("year_mismatch", t.to_frame())

    _h("Awards by year")
    aw = matches[matches.awarded]
    t = aw.groupby("year").agg(awards=("awarded", "size"), dollars=("amount_awarded", "sum"),
                               median=("amount_awarded", "median"), max=("amount_awarded", "max"))
    t["students_awarded"] = students[students.any_award].groupby("year").size()
    t["students_applied"] = students.groupby("year").size()
    t["award_rate"] = (t.students_awarded / t.students_applied).round(3)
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

    _h("Names across years")
    yrs = students.groupby(["fake_first", "fake_last"]).year.nunique()
    print(yrs.value_counts().sort_index().rename("students_by_n_years").to_string())
    _flag(False, "pseudonym stability across years is unknown — ask the client")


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
    students = pd.read_csv(d / ("students_clean.csv" if tag == "processed" else "students.csv"), dtype={"zip5": str})
    matches = pd.read_csv(d / ("matches_clean.csv" if tag == "processed" else "matches.csv"))
    fails = run(raw, students, matches, tag=tag + "_")
    sys.exit(1 if fails else 0)
