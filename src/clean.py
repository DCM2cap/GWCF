"""
clean.py — JUDGMENT CALLS. Every rule here has a threshold in config.py and is
logged with its row count in CLEANING.md.

Conventions:
  * never overwrite a reported column — add `<col>_clean` and `<col>_flag`
  * a flag of "ok" means the clean value equals the reported value
  * reads data/interim/, writes data/processed/students_clean.csv, matches_clean.csv
"""
import json
import re

import numpy as np
import pandas as pd

import config as C

LOG = []   # (rule, threshold, rows affected, note)


def log(rule, threshold, n, note=""):
    LOG.append({"rule": rule, "threshold": threshold, "rows_affected": int(n), "note": note})


def range_rule(s: pd.DataFrame, col, lo=None, hi=None, lo_inclusive=True, note=""):
    v = s[col]
    flag = pd.Series("ok", index=s.index, dtype=object)
    flag[v.isna()] = "missing"
    if lo is not None:
        below = (v < lo) if lo_inclusive else (v <= lo)
        flag[below] = "below_range"
    if hi is not None:
        flag[v > hi] = "above_range"
    s[f"{col}_clean"] = v.where(flag == "ok")
    s[f"{col}_flag"] = flag
    n = (flag.isin(["below_range", "above_range"])).sum()
    log(f"{col}: set to NA outside range", f"[{lo}, {hi}]", n, note)


def coalesce_other(s, main, other, new, other_tokens=("Other", "Not Listed", "Not Listed Here")):
    """Where the dropdown says Other/Not Listed and the free-text twin is filled, use the twin."""
    is_other = s[main].isin(other_tokens)
    s[new] = s[main].where(~is_other, s[other])
    s.loc[is_other & s[other].isna(), new] = s.loc[is_other & s[other].isna(), main]
    s[new] = s[new].astype("string").str.strip()
    log(f"{new}: coalesce '{main}' with '{other}'", "dropdown says Other", (is_other & s[other].notna()).sum(),
        f"{(is_other & s[other].isna()).sum()} rows say Other with no name given")


def apply_school_crosswalk(s):
    """Merge free-text spelling variants of a school into one name (hand-edited crosswalks/school_names.csv)."""
    xw = pd.read_csv(C.CROSSWALK_DIR / "school_names.csv")
    mapping = dict(zip(xw.high_school_raw.str.strip(), xw.high_school))
    hit = s.high_school.isin(mapping)
    s["high_school"] = s.high_school.replace(mapping)
    log("high_school: apply crosswalks/school_names.csv", "", hit.sum(),
        f"{len(mapping)} spelling variants; {s.high_school.nunique()} distinct schools after")


def normalize_gpa(s):
    """
    The export does not record which GPA scale a student reported on. Three columns, none overwrites gpa_c:
      gpa_scale       inferred scale for the student's school = smallest of GPA_SCALE_STEPS >= the school's max
                      observed GPA (schools with >= GPA_SCHOOL_MIN_N applicants). Smaller schools: 4.0 unless the
                      student's own GPA exceeds it. gpa_scale_flag says which.
      gpa_100         gpa_c / gpa_scale * 100 — the "out of 100" number. Comparable across schools ONLY IF every
                      student at a school reported on the same scale and the top applicant is at the top of it.
      gpa_pct_school  percentile of gpa_c among applicants from the same school (>= GPA_SCHOOL_MIN_N), NA otherwise.
                      Makes no scale assumption; only says "top X% of applicants from this school".
    """
    has = s.gpa_c.notna()
    by_school = s[has].groupby("high_school").gpa_c.agg(school_gpa_n="size", school_gpa_max="max")
    big = by_school[by_school.school_gpa_n >= C.GPA_SCHOOL_MIN_N].copy()
    steps = np.array(C.GPA_SCALE_STEPS)
    infer = lambda mx: float(steps[np.argmax(steps + C.GPA_SCALE_TOL >= mx)]) if mx <= steps[-1] + C.GPA_SCALE_TOL else np.nan
    big["school_scale"] = big.school_gpa_max.map(infer)

    s["gpa_scale"] = s.high_school.map(big.school_scale)
    s["gpa_scale_flag"] = np.where(s.gpa_scale.notna(), "inferred_from_school_max", "assumed_4")
    small = s.gpa_scale.isna() & has
    own = s.loc[small, "gpa_c"].map(infer)
    s.loc[small, "gpa_scale"] = 4.0
    bump = small & (own > 4.0)
    s.loc[bump, "gpa_scale"] = own[bump]
    s.loc[bump, "gpa_scale_flag"] = "inferred_from_own_gpa"
    s.loc[~has, ["gpa_scale", "gpa_scale_flag"]] = [np.nan, "missing"]

    s["gpa_100"] = (s.gpa_c / s.gpa_scale * 100).round(1)
    s["gpa_pct_school"] = np.nan
    in_big = has & s.high_school.isin(big.index)
    s.loc[in_big, "gpa_pct_school"] = s[in_big].groupby("high_school").gpa_c.rank(pct=True).round(3)

    scales = big.school_scale.value_counts().sort_index().to_dict()
    log("gpa_scale: infer per-school scale from max observed GPA", f"n>={C.GPA_SCHOOL_MIN_N}; steps {C.GPA_SCALE_STEPS}",
        (s.gpa_scale_flag == "inferred_from_school_max").sum(), f"schools by inferred scale: {scales}")
    log("gpa_scale: small school, assume 4.0 unless own GPA exceeds it", f"n<{C.GPA_SCHOOL_MIN_N}",
        (s.gpa_scale_flag == "assumed_4").sum(), f"{bump.sum()} bumped by own GPA")
    log("gpa_100: gpa_c / gpa_scale * 100", "", s.gpa_100.notna().sum(),
        "cross-school comparability assumes one scale per school; prefer gpa_pct_school for models")
    log("gpa_pct_school: within-school percentile of gpa_c", f"n>={C.GPA_SCHOOL_MIN_N}", in_big.sum(),
        f"{(has & ~in_big).sum()} students at small schools get NA")


def clean_students(students: pd.DataFrame) -> pd.DataFrame:
    s = students.copy()

    # zip: leading zero stripped in the export (MA zips start with 0)
    z = s.residence_zip_code.astype("string").str.replace(r"\.0$", "", regex=True)
    s["zip5"] = z.str.zfill(5).where(z.notna())
    log("zip5: zero-pad residence_zip_code to 5 digits", "len<5", (z.str.len() < 5).sum(),
        "export dropped leading zeros")

    # numeric ranges
    range_rule(s, "gpa", C.GPA_MIN, C.GPA_MAX, lo_inclusive=False,
               note="GPA > 5 is a school-specific weighted scale; GPA of 0 is a non-answer")
    range_rule(s, "adjusted_household_gross_income", C.AGI_MIN, None,
               note="<= 0 and sub-$1K entries are non-answers or entered in thousands")
    s.loc[s.adjusted_household_gross_income_clean > C.AGI_FLAG_HIGH, "adjusted_household_gross_income_flag"] = "high_kept"
    log("AGI: flag (keep) values above", C.AGI_FLAG_HIGH,
        (s.adjusted_household_gross_income_flag == "high_kept").sum(), "plausible for the region; flagged for sensitivity checks")
    range_rule(s, "family_household_size", C.HH_SIZE_MIN, C.HH_SIZE_MAX)
    range_rule(s, "household_members_currently_in_college", 0, C.HH_SIZE_MAX)
    bad = s.household_members_currently_in_college_clean > s.family_household_size_clean
    s.loc[bad.fillna(False), ["household_members_currently_in_college_clean"]] = np.nan
    s.loc[bad.fillna(False), "household_members_currently_in_college_flag"] = "exceeds_household"
    log("members_in_college: NA where > household size", "", bad.fillna(False).sum())
    range_rule(s, "your_sat_score", C.SAT_MIN, C.SAT_MAX)
    range_rule(s, "your_act_score", C.ACT_MIN, C.ACT_MAX)
    range_rule(s, "ap_courses", 0, C.AP_MAX)
    s["current_age_flag"] = np.where(s.current_age.isna(), "missing",
                             np.where((s.current_age < C.AGE_MIN) | (s.current_age > C.AGE_MAX), "outside_range", "ok"))
    log("current_age: flag only (non-traditional students exist)", f"[{C.AGE_MIN}, {C.AGE_MAX}]",
        (s.current_age_flag == "outside_range").sum())

    # short aliases used by analysis scripts
    s["agi"] = s.adjusted_household_gross_income_clean
    s["agi_flag"] = s.adjusted_household_gross_income_flag
    s["gpa_c"] = s.gpa_clean

    # dropdown + free-text twins
    coalesce_other(s, "high_school_name", "high_school_name_other", "high_school")
    apply_school_crosswalk(s)
    coalesce_other(s, "city_town_of_residence", "other_city_town", "town")
    coalesce_other(s, "state_of_residence", "state_of_residence_other", "state")
    coalesce_other(s, "intended_major", "other_major", "major_intended")
    coalesce_other(s, "college_university_attending", "other_college_university", "college_attending")

    normalize_gpa(s)

    # derived categoricals
    s["hs_senior"] = s.student_status == "Current high school senior"
    s["benefits_any"] = s.public_benefits.notna() & (s.public_benefits != "None of the Above")
    log("benefits_any: any public benefit reported", "", s.benefits_any.sum())
    multi = s.race_ethnicity.astype("string").str.contains(";", na=False)
    s["race_grouped"] = s.race_ethnicity.where(~multi, "Two or more")
    log("race_grouped: multi-select -> 'Two or more'", "", multi.sum())
    s["worcester"] = s.town == "Worcester"

    # binned versions used everywhere
    s["agi_bin"] = pd.cut(s.agi, C.AGI_BINS, labels=C.AGI_LABELS)
    s["match_bin"] = pd.cut(s.n_matched, C.MATCH_BINS, labels=C.MATCH_LABELS)
    return s


def clean_matches(matches: pd.DataFrame) -> pd.DataFrame:
    m = matches.copy()
    m["cycle_year_in_name"] = m.process_name.str.extract(r"((?:19|20)\d{2})\s*$")[0].astype(float)
    m["multi_year_fund"] = m.process_name.str.contains(r"NEXT AWARD|AWARD AGAIN", case=False, na=False)
    m["fund"] = m.process_name.str.replace(C.FUND_SUFFIX_RE, "", regex=True, flags=re.IGNORECASE).str.strip()
    log("multi_year_fund: name says NEXT AWARD / AWARD AGAIN", "", m.multi_year_fund.sum(),
        "fund does not award every cycle")
    xw = pd.read_csv(C.CROSSWALK_DIR / "fund_names.csv")
    mapping = dict(zip(xw.process_name_stripped, xw.fund))
    n = m.fund.isin(mapping).sum()
    m["fund"] = m.fund.replace(mapping)
    log("fund: strip year from process_name, apply crosswalks/fund_names.csv", "", n,
        f"{m.fund.nunique()} distinct funds after mapping")
    return m


def write_log(load_counts: dict):
    rows = [{"rule": "load: drop exact-duplicate rows", "threshold": "", "rows_affected": load_counts.get("exact_dups_dropped", 0), "note": "mechanical"},
            {"rule": "load: drop rows with no process name or a platform test process", "threshold": str(C.EXCLUDE_PROCESSES), "rows_affected": load_counts.get("junk_rows_dropped", 0), "note": "mechanical"},
            {"rule": "load: drop abandoned drafts", "threshold": "request_status == Application Draft", "rows_affected": "", "note": "see checks_grain"},
            {"rule": "load: keep most-complete general row per student-year", "threshold": "", "rows_affected": load_counts.get("duplicate_general_rows_dropped", 0), "note": "resubmissions; one known name collision"}]
    df = pd.DataFrame(rows + LOG)
    md = ["# Cleaning log", "", "Generated by `src/clean.py`. Thresholds live in `src/config.py`. "
          "Reported columns are never overwritten; each rule adds `<col>_clean` and `<col>_flag`.", "",
          df.to_markdown(index=False)]
    C.CLEANING_LOG.write_text("\n".join(md))


def main():
    students = pd.read_csv(C.INTERIM_DIR / "students.csv", dtype={"residence_zip_code": str})
    matches = pd.read_csv(C.INTERIM_DIR / "matches.csv")
    load_counts = json.loads((C.INTERIM_DIR / "load_counts.json").read_text())
    s = clean_students(students)
    m = clean_matches(matches)
    C.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    s.to_csv(C.PROCESSED_DIR / "students_clean.csv", index=False)
    m.to_csv(C.PROCESSED_DIR / "matches_clean.csv", index=False)
    write_log(load_counts)
    print(f"clean: students {s.shape}, matches {m.shape}; {len(LOG)} rules logged to {C.CLEANING_LOG.name}")
    return s, m


if __name__ == "__main__":
    main()
