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
    coalesce_other(s, "city_town_of_residence", "other_city_town", "town")
    coalesce_other(s, "state_of_residence", "state_of_residence_other", "state")
    coalesce_other(s, "intended_major", "other_major", "major_intended")
    coalesce_other(s, "college_university_attending", "other_college_university", "college_attending")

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
