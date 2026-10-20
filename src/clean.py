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


def apply_crosswalk(s, col, file, raw_col):
    """Merge free-text spelling variants into one name (hand-edited crosswalks/<file>)."""
    xw = pd.read_csv(C.CROSSWALK_DIR / file)
    mapping = dict(zip(xw[raw_col].str.strip(), xw[col]))
    hit = s[col].isin(mapping)
    s[col] = s[col].replace(mapping)
    log(f"{col}: apply crosswalks/{file}", "", hit.sum(),
        f"{len(mapping)} spelling variants; {s[col].nunique()} distinct values after")


def clean_college(s, main="college_university_attending", other="other_college_university", new="college_attending"):
    """
    Winners only. The export joins one entry per award follow-up with ";", so a student with two awards reads
    "Boston College; Boston College" and counts as a different college from "Boston College". Split, drop the
    "Other" placeholder (the free-text twin holds the name), strip payment-office suffixes, de-duplicate.
      college_attending       the first distinct college named
      college_attending_n     how many distinct colleges were named (after de-duplication)
      college_attending_flag  ok | repeated_entry (same college listed more than once) | multiple_named | missing
    """
    def parse(a, b):
        toks = []
        for cell in (a, b):
            if isinstance(cell, str):
                toks += [re.sub(C.COLLEGE_SUFFIX_RE, "", x.strip()) for x in cell.split(";")]
        toks = [x for x in toks if x and x not in ("Other", "Not Listed", "Not Listed Here")]
        return list(dict.fromkeys(toks)), len(toks)
    parsed = [parse(a, b) for a, b in zip(s[main], s[other])]
    s[new] = pd.array([p[0][0] if p[0] else pd.NA for p in parsed], dtype="string")
    s[f"{new}_n"] = [len(p[0]) for p in parsed]
    s[f"{new}_flag"] = ["missing" if not p[0] else "multiple_named" if len(p[0]) > 1
                        else "repeated_entry" if p[1] > 1 else "ok" for p in parsed]
    only_other = s[main].notna() & s[new].isna()
    s.loc[only_other, new] = "Other"
    log(f"{new}: split ';'-joined entries, drop 'Other', strip office suffixes, de-duplicate",
        "", (s[f"{new}_flag"] == "repeated_entry").sum(),
        f"{(s[f'{new}_flag'] == 'multiple_named').sum()} students name more than one college (first kept); "
        f"{only_other.sum()} say Other with no name")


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

    School statistics are computed from CURRENT HIGH-SCHOOL SENIORS ONLY. College students (and "not currently
    a student") report a college GPA but still carry the name of the high school they attended, so pooling them
    put college GPAs into high-school distributions and divided a college 3.7 by a high-school weighted scale.
    They now get gpa_scale 4.0 unless their own GPA exceeds it, and no within-school percentile.
    Students whose school is a dropdown placeholder ("Other" with no name typed) are not one school either:
    they are treated like students at small schools.
    """
    has = s.gpa_c.notna()
    hs = has & s.hs_senior
    named = ~s.high_school.isin(C.NOT_A_SCHOOL)        # "Other" with no name typed is not one school
    by_school = s[hs & named].groupby("high_school").gpa_c.agg(school_gpa_n="size", school_gpa_max="max")
    big = by_school[by_school.school_gpa_n >= C.GPA_SCHOOL_MIN_N].copy()
    steps = np.array(C.GPA_SCALE_STEPS)
    infer = lambda mx: float(steps[np.argmax(steps + C.GPA_SCALE_TOL >= mx)]) if mx <= steps[-1] + C.GPA_SCALE_TOL else np.nan
    big["school_scale"] = big.school_gpa_max.map(infer)

    s["gpa_scale"] = s.high_school.map(big.school_scale).where(hs)
    s["gpa_scale_flag"] = np.where(s.gpa_scale.notna(), "inferred_from_school_max",
                                   np.where(s.hs_senior, "assumed_4", "not_hs_assumed_4"))
    small = s.gpa_scale.isna() & has
    own = s.loc[small, "gpa_c"].map(infer)
    s.loc[small, "gpa_scale"] = 4.0
    bump = small & (own > 4.0)
    s.loc[bump, "gpa_scale"] = own[bump]
    s.loc[bump, "gpa_scale_flag"] = "inferred_from_own_gpa"
    s.loc[~has, ["gpa_scale", "gpa_scale_flag"]] = [np.nan, "missing"]

    s["gpa_100"] = (s.gpa_c / s.gpa_scale * 100).round(1)
    s["gpa_pct_school"] = np.nan
    in_big = hs & s.high_school.isin(big.index)
    s.loc[in_big, "gpa_pct_school"] = s[in_big].groupby("high_school").gpa_c.rank(pct=True).round(3)

    scales = big.school_scale.value_counts().sort_index().to_dict()
    log("gpa_scale: infer per-school scale from max observed GPA (HS seniors only)",
        f"n>={C.GPA_SCHOOL_MIN_N}; steps {C.GPA_SCALE_STEPS}",
        (s.gpa_scale_flag == "inferred_from_school_max").sum(), f"schools by inferred scale: {scales}")
    log("gpa_scale: small school, assume 4.0 unless own GPA exceeds it", f"n<{C.GPA_SCHOOL_MIN_N}",
        (s.gpa_scale_flag == "assumed_4").sum(),
        f"{(bump & s.hs_senior).sum()} more HS seniors bumped by own GPA")
    log("gpa_scale: not a HS senior, assume college 4.0 scale unless own GPA exceeds it", "student_status",
        (s.gpa_scale_flag == "not_hs_assumed_4").sum(),
        f"{(bump & ~s.hs_senior).sum()} more bumped by own GPA; college GPA is not comparable to a HS GPA")
    log("gpa_100: gpa_c / gpa_scale * 100", "", s.gpa_100.notna().sum(),
        "cross-school comparability assumes one scale per school; prefer gpa_pct_school for models")
    log("gpa_pct_school: within-school percentile of gpa_c (HS seniors only)", f"n>={C.GPA_SCHOOL_MIN_N}", in_big.sum(),
        f"NA for {(hs & named & ~in_big).sum()} HS seniors at small schools, {(hs & ~named).sum()} with no school "
        f"named, {(has & ~s.hs_senior).sum()} non-seniors")


def flag_agi(s):
    """
    AGI is self-reported. `agi` is NA below AGI_MIN; `agi_flag` says why, so nobody has to guess what was dropped:
      zero_benefits     AGI == 0 and reports a means-tested benefit   -> NA (can't take a log), but known low-income
      zero_no_benefits  AGI == 0 and reports no benefit               -> NA, ambiguous (non-filer or non-answer)
      negative          AGI < 0 (business loss is possible)           -> NA
      sub_1k            0 < AGI < AGI_MIN                             -> NA (thousands? monthly? typo?)
      low_kept          AGI_MIN <= AGI < AGI_FLAG_LOW                 -> kept
      high_kept         AGI > AGI_FLAG_HIGH                           -> kept
    `agi_low_income` is a need indicator that does not depend on the dropped values: reports a benefit, or AGI
    in the bottom bin. Use it to check that an income result is not an artefact of who was dropped.
    """
    a, ben = s.adjusted_household_gross_income, s.benefits_any
    f = pd.Series("ok", index=s.index, dtype=object)
    f[a.isna()] = "missing"
    f[a < 0] = "negative"
    f[(a == 0) & ben] = "zero_benefits"
    f[(a == 0) & ~ben] = "zero_no_benefits"
    f[(a > 0) & (a < C.AGI_MIN)] = "sub_1k"
    f[(a >= C.AGI_MIN) & (a < C.AGI_FLAG_LOW)] = "low_kept"
    f[a > C.AGI_FLAG_HIGH] = "high_kept"
    s["adjusted_household_gross_income_flag"] = f
    s["adjusted_household_gross_income_clean"] = a.where(a >= C.AGI_MIN)
    for name, note in [("zero_benefits", "set to NA; reports SNAP/Medicaid/SSI/WIC/TANF, so low-income is known"),
                       ("zero_no_benefits", "set to NA; cannot tell a non-filer from a non-answer"),
                       ("negative", "set to NA"),
                       ("sub_1k", "set to NA; could be thousands, monthly income, or a typo")]:
        log(f"AGI: {name}", f"< {C.AGI_MIN}", (f == name).sum(), note)
    log("AGI: flag (keep) low values", f"[{C.AGI_MIN}, {C.AGI_FLAG_LOW})", (f == "low_kept").sum(),
        "implausible as annual household income for most, but not provably wrong")
    log("AGI: flag (keep) values above", C.AGI_FLAG_HIGH, (f == "high_kept").sum(),
        "plausible for the region; flagged for sensitivity checks")
    s["benefits_income_conflict"] = ben & (a > C.AGI_BENEFITS_CONFLICT)
    log("benefits_income_conflict: flag only", f"benefit reported and AGI > {C.AGI_BENEFITS_CONFLICT}",
        s.benefits_income_conflict.sum(), "one of the two answers is probably wrong; nothing is changed")
    has_fields = s.student_status.notna()
    s["agi_low_income"] = (ben | (a.where(a >= C.AGI_MIN) < C.AGI_BINS[1]) | (f == "zero_benefits")).where(has_fields)
    log("agi_low_income: benefit reported OR AGI below first bin edge", f"< {C.AGI_BINS[1]:,.0f}",
        s.agi_low_income.eq(True).sum(), "need indicator that keeps the students whose AGI was set to NA")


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
    s["hs_senior"] = s.student_status == "Current high school senior"
    s["benefits_any"] = s.public_benefits.notna() & (s.public_benefits != "None of the Above")
    log("benefits_any: any public benefit reported", "", s.benefits_any.sum())
    flag_agi(s)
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
    apply_crosswalk(s, "high_school", "school_names.csv", "high_school_raw")
    coalesce_other(s, "city_town_of_residence", "other_city_town", "town")
    apply_crosswalk(s, "town", "town_names.csv", "town_raw")
    coalesce_other(s, "state_of_residence", "state_of_residence_other", "state")
    apply_crosswalk(s, "state", "state_names.csv", "state_raw")
    coalesce_other(s, "intended_major", "other_major", "major_intended")
    clean_college(s)
    apply_crosswalk(s, "college_attending", "college_names.csv", "college_raw")

    normalize_gpa(s)

    # derived categoricals
    multi = s.race_ethnicity.astype("string").str.contains(";", na=False)
    s["race_grouped"] = s.race_ethnicity.where(~multi, "Two or more")
    log("race_grouped: multi-select -> 'Two or more'", "", multi.sum())
    s["worcester"] = s.town == "Worcester"

    # identity flags carried from load.py (logged here so CLEANING.md has them)
    for c in ("n_general_rows", "general_rows_differ", "id_collision"):
        if c not in s:
            s[c] = 1 if c == "n_general_rows" else False
    s["general_rows_differ"] = s.general_rows_differ.fillna(False).astype(bool)
    s["id_collision"] = s.id_collision.fillna(False).astype(bool)
    log("id_collision: flag only", "two general rows, different high schools", s.id_collision.sum(),
        "two people share one pseudonym; their matches cannot be separated — exclude from person-level models")
    log("general_rows_differ: flag only", "two general rows, any reported field differs",
        (s.general_rows_differ & ~s.id_collision).sum(),
        "same person resubmitted with different answers; the most-complete row is kept")
    add_person_history(s)

    # binned versions used everywhere
    s["agi_bin"] = pd.cut(s.agi, C.AGI_BINS, labels=C.AGI_LABELS)
    s["match_bin"] = pd.cut(s.n_matched, C.MATCH_BINS, labels=C.MATCH_LABELS)
    return s


def add_person_history(s):
    """
    The export has no applicant ID. A name that appears in more than one cycle is treated as the same person
    (see checks: 96% of 2025->2026 repeats also agree on high school). `person_years` = number of cycles the name
    appears in; `prior_applicant` / `prior_award` look only at earlier cycles. Rows that share a name across
    years are NOT independent observations — cluster on (fake_first, fake_last) in any pooled model.
    """
    name = ["fake_first", "fake_last"]
    s["person_years"] = s.groupby(name).year.transform("nunique")
    srt = s.sort_values(name + ["year"])
    s["prior_applicant"] = srt.groupby(name).cumcount().reindex(s.index) > 0
    prior_aw = srt.groupby(name).any_award.transform(lambda x: x.astype(int).cumsum().shift(fill_value=0))
    s["prior_award"] = prior_aw.reindex(s.index) > 0
    log("person_years / prior_applicant / prior_award: link cycles by pseudonym", "same (fake_first, fake_last)",
        s.prior_applicant.sum(), f"{s.prior_award.sum()} student-years had an award in an earlier cycle; "
        "assumes pseudonyms are stable — unconfirmed by client")


def clean_matches(matches: pd.DataFrame) -> pd.DataFrame:
    m = matches.copy()
    m["award_zero"] = m.amount_awarded.eq(0)
    log("award_zero: flag only", "amount_awarded == 0", m.award_zero.sum(),
        "counted as an award (status is an award status) with $0; ask client whether declined or forfeited")
    m["eval_stage"] = m.request_status.isin(C.EVAL_STATUSES)
    log("eval_stage: flag only", str(C.EVAL_STATUSES), m.eval_stage.sum(),
        "2026 only: sent to evaluators but not awarded — looks like a shortlist; meaning unconfirmed")
    if "has_general_app" in m:
        log("has_general_app: flag only", "student has no general-application row", (~m.has_general_app).sum(),
            "2022-24 awards made outside the general application; in matches (dollars) but never in students")
    m["cycle_year_in_name"] = m.process_name.str.extract(r"((?:19|20)\d{2})\s*$")[0].astype(float)
    m["multi_year_fund"] = m.process_name.str.contains(r"NEXT AWARD|AWARD AGAIN", case=False, na=False)
    strip = lambda x: x.str.replace(C.FUND_SUFFIX_RE, "", regex=True, flags=re.IGNORECASE).str.strip()
    m["fund"] = strip(strip(m.process_name))   # twice: "… 2025- NEXT AWARD in 2029" carries a suffix AND a cycle year
    log("multi_year_fund: name says NEXT AWARD / AWARD AGAIN", "", m.multi_year_fund.sum(),
        "fund does not award every cycle")
    xw = pd.read_csv(C.CROSSWALK_DIR / "fund_names.csv")
    mapping = dict(zip(xw.process_name_stripped, xw.fund))
    n = m.fund.isin(mapping).sum()
    m["fund"] = m.fund.replace(mapping)
    log("fund: strip year from process_name, apply crosswalks/fund_names.csv", "", n,
        f"{m.fund.nunique()} distinct funds after mapping")
    return m


def write_log(lc: dict):
    g = lambda k: int(lc.get(k, 0) or 0)
    rows = [
        {"rule": "load: drop exact-duplicate rows", "threshold": "", "rows_affected": g("exact_dups_dropped"), "note": "mechanical"},
        {"rule": "load: drop rows with no process name or a platform test process", "threshold": str(C.EXCLUDE_PROCESSES),
         "rows_affected": g("junk_rows_dropped"), "note": "mechanical"},
        {"rule": "load: drop general rows exported into another year's file", "threshold": "process-name year != file year, same record exists in its own year's file",
         "rows_affected": g("misfiled_general_dropped"),
         "note": "2025 applications duplicated in the 2024 file; they were the only 2024 rows with applicant fields"},
        {"rule": "load: drop fund rows exported into another year's file", "threshold": "same",
         "rows_affected": g("misfiled_named_dropped"),
         "note": f"{g('misfiled_awards_dropped')} awards, ${lc.get('misfiled_dollars_dropped', 0):,.0f} that were counted in two years"},
        {"rule": "load: misfiled rows with no copy in their own year's file", "threshold": "moved to the year in the process name",
         "rows_affected": g("misfiled_moved"), "note": "none expected"},
        {"rule": "load: drop abandoned general-application drafts", "threshold": "request_status == Application Draft",
         "rows_affected": g("draft_general_rows"), "note": "2026 only; never submitted"},
        {"rule": "load: drop draft fund-specific applications", "threshold": "request_status == Application Draft",
         "rows_affected": g("draft_named_rows"),
         "note": "2026 only; student submitted the general application but left this fund's application unfinished — not counted as a match"},
        {"rule": "load: keep most-complete general row per student-year", "threshold": "", "rows_affected": g("duplicate_general_rows_dropped"),
         "note": f"{g('students_with_multiple_general_rows')} students: {g('id_collisions')} name collision, "
                 f"{g('resubmissions_with_different_answers')} resubmissions with different answers, rest identical"},
        {"rule": "load: keep one row per student x fund x cycle", "threshold": "awarded first, then furthest status",
         "rows_affected": g("duplicate_match_rows_dropped"),
         "note": f"resubmissions spawn a second set of matches; {g('duplicate_match_pairs_both_awarded')} pairs had two awards"},
    ]
    df = pd.DataFrame(rows + LOG)
    md = ["# Cleaning log", "", "Generated by `src/clean.py` on every run — do not edit by hand. Thresholds live in "
          "`src/config.py`. Reported columns are never overwritten; each rule adds `<col>_clean` and `<col>_flag`. "
          "Why each rule exists, and what was checked before adopting it: `docs/data-notes.md`.", "",
          "`rows_affected` counts rows in the table the rule applies to (raw rows for `load:` rules, "
          "`students_clean` or `matches_clean` otherwise), all years.", "",
          df.to_markdown(index=False), ""]
    # explicit encoding and line endings: Windows otherwise writes cp1252 and \r\n, and the file differs by machine
    with open(C.CLEANING_LOG, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md))


def main():
    students = pd.read_csv(C.INTERIM_DIR / "students.csv", dtype={"residence_zip_code": str}, low_memory=False)
    matches = pd.read_csv(C.INTERIM_DIR / "matches.csv")
    load_counts = json.loads((C.INTERIM_DIR / "load_counts.json").read_text(encoding="utf-8"))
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
