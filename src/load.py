"""
load.py — MECHANICAL loading only. Nothing here is a judgment call.

Reads the five raw CSVs, fixes what has exactly one right answer (blank handling,
column names, exact duplicates, rows exported into the wrong year's file, repeated
student x fund rows, numeric parsing, structural flags), and builds the two tables
the rest of the project works from:

    students  one row per student-year (the general-application row), drafts dropped
    matches   one row per (student, named scholarship)

Writes data/interim/raw.csv, data/interim/students.csv, data/interim/matches.csv.
Anything that needs a threshold lives in clean.py, not here.
"""
import re
from pathlib import Path

import pandas as pd

import config as C


def clean_col(c: str) -> str:
    return re.sub(r"[^0-9a-zA-Z]+", "_", c.strip().lower()).strip("_")


def to_number(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype("string").str.replace(r"[$,\s]", "", regex=True), errors="coerce")


def load_raw(raw_dir: Path = C.RAW_DIR) -> pd.DataFrame:
    frames, schemas = [], {}
    for y in C.YEARS:
        p = Path(raw_dir) / C.RAW_FILE.format(y=y)
        if not p.exists():
            raise FileNotFoundError(f"missing {p} — put the five CSVs in data/raw/")
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
        schemas[y] = list(df.columns)
        df = df.apply(lambda s: s.str.strip())
        df = df.mask(df.isin(C.NA_STRINGS))
        df["year"] = 2000 + y
        frames.append(df)

    ref = schemas[C.YEARS[0]]
    for y, cols in schemas.items():
        if cols != ref:
            raise ValueError(f"column mismatch in {y}: {set(cols) ^ set(ref)}")

    raw = pd.concat(frames, ignore_index=True)
    raw.columns = [clean_col(c) for c in raw.columns]
    raw = raw.rename(columns=C.RENAMES)

    n_before = len(raw)
    raw = raw.drop_duplicates().reset_index(drop=True)
    raw.attrs["exact_dups_dropped"] = n_before - len(raw)

    junk = raw.process_name.isna() | raw.process_name.isin(C.EXCLUDE_PROCESSES)
    raw.attrs["junk_rows_dropped"] = int(junk.sum())
    raw = raw[~junk].reset_index(drop=True)

    raw["is_general"] = raw["process_name"].str.contains(C.GENERAL_PATTERN, na=False)
    raw["is_draft"] = (
        raw["request_status"].eq("Application Draft").fillna(False)
        | raw["submission_status"].str.startswith("Draft").fillna(False)
    )
    raw["awarded"] = raw["amount_awarded"].notna()
    for c in C.NUMERIC_COLS:
        raw[c] = to_number(raw[c])
    return drop_misfiled(raw)


def drop_misfiled(raw: pd.DataFrame) -> pd.DataFrame:
    """
    A file can contain rows that belong to another cycle: the 2024 export holds 129 general rows named
    "2025 GWCF Scholarship Application", 123 rows of three funds labelled 2025, and one 2023 award.
    `cycle_year` is the year the process name carries. A row whose cycle_year is not its file's year AND
    whose (student, process_name) also exists in that cycle's own file is a second copy of the same record:
    drop it. A misfiled row with no copy in its own cycle's file is kept, moved to its cycle year, and counted.
    """
    gen_y = raw.process_name.str.extract(C.GENERAL_YEAR_RE)[0]
    named_y = raw.process_name.str.extract(C.NAMED_YEAR_RE)[0]
    multi = raw.process_name.str.contains(C.MULTI_YEAR_RE, case=False, na=False)
    cy = gen_y.where(raw.is_general, named_y.where(~multi)).astype(float)
    raw["cycle_year"] = cy.fillna(raw.year).astype(int)

    names = ["fake_first", "fake_last", "process_name"]
    misfiled = raw.cycle_year != raw.year
    home = raw.loc[~misfiled, ["year"] + names].drop_duplicates().rename(columns={"year": "cycle_year"})
    has_copy = raw[["cycle_year"] + names].merge(home.assign(_copy=True), on=["cycle_year"] + names,
                                                 how="left")["_copy"].eq(True).values
    drop = misfiled & has_copy
    move = misfiled & ~has_copy
    raw.attrs.update(
        misfiled_general_dropped=int((drop & raw.is_general).sum()),
        misfiled_named_dropped=int((drop & ~raw.is_general).sum()),
        misfiled_awards_dropped=int((drop & raw.awarded).sum()),
        misfiled_dollars_dropped=float(raw.loc[drop, "amount_awarded"].sum()),
        misfiled_moved=int(move.sum()),
    )
    raw.loc[move, "year"] = raw.loc[move, "cycle_year"]
    return raw[~drop].reset_index(drop=True)


def build_tables(raw: pd.DataFrame):
    gen = raw[raw.is_general & ~raw.is_draft].copy()
    # A few students have two general rows: resubmissions (same person, sometimes with different answers)
    # and name collisions (two people, one pseudonym). Keep the most-complete row (first in file order on
    # ties) and record what was collapsed so clean.py can log it and analysis can exclude it.
    report = [c for c in gen.columns if c not in C.KEY + ["process_name", "submission_status", "request_status",
                                                         "amount_awarded", "is_general", "is_draft", "awarded",
                                                         "cycle_year"]]
    grp = gen.groupby(C.KEY, sort=False)
    gen["n_general_rows"] = grp.process_name.transform("size")
    differs = grp[report].nunique(dropna=False).gt(1)
    school = "high_school_name"
    info = pd.DataFrame({"general_rows_differ": differs.any(axis=1),
                         "id_collision": differs[school] if school in differs else False}).reset_index()
    gen["_filled"] = gen.notna().sum(axis=1)
    n_before = len(gen)
    gen = (gen.sort_values(C.KEY + ["_filled"], ascending=[True, True, True, False], kind="stable")
              .drop_duplicates(C.KEY, keep="first")
              .drop(columns=["_filled", "process_name", "amount_awarded",
                             "is_general", "is_draft", "awarded", "cycle_year"])
              .merge(info, on=C.KEY, how="left"))
    gen.attrs.update(duplicate_general_rows_dropped=n_before - len(gen),
                     students_with_multiple_general_rows=int((gen.n_general_rows > 1).sum()),
                     resubmissions_with_different_answers=int((gen.general_rows_differ & ~gen.id_collision).sum()),
                     id_collisions=int(gen.id_collision.sum()))

    matches = raw.loc[~raw.is_general & ~raw.is_draft,
                      C.KEY + ["process_name", "submission_status", "request_status",
                               "awarded", "amount_awarded"]].copy()
    # One student can have two rows for the same fund in the same cycle (each resubmitted general application
    # spawns its own set of matches; one fund, John N. Engelsted 2026, has two rows per applicant). A fund
    # considers a student once: keep the row furthest along (awarded first, then C.STATUS_RANK).
    rank = {s: i for i, s in enumerate(C.STATUS_RANK)}
    matches["_rank"] = matches.request_status.map(rank).fillna(len(rank))
    matches["_ord"] = range(len(matches))
    n_before = len(matches)
    dup = matches.duplicated(C.KEY + ["process_name"], keep=False)
    both_awarded = int((matches[dup].groupby(C.KEY + ["process_name"]).awarded.sum() > 1).sum())
    matches = (matches.sort_values(["awarded", "_rank", "_ord"], ascending=[False, True, True], kind="stable")
                      .drop_duplicates(C.KEY + ["process_name"], keep="first")
                      .sort_values("_ord").drop(columns=["_rank", "_ord"]).reset_index(drop=True))
    # Students with match rows but no general-application row (2022-24 only): awards made outside the
    # general application. Kept in matches so dollars are complete; they are never in `students`.
    has_gen = matches[C.KEY].merge(gen[C.KEY].assign(_g=True), on=C.KEY, how="left")["_g"].eq(True).values
    matches["has_general_app"] = has_gen

    outcomes = (matches.groupby(C.KEY)
                       .agg(n_matched=("awarded", "size"),
                            n_awarded=("awarded", "sum"),
                            total_awarded=("amount_awarded", lambda s: s.fillna(0).sum()))
                       .reset_index())
    students = gen.merge(outcomes, on=C.KEY, how="left")
    students[["n_matched", "n_awarded"]] = students[["n_matched", "n_awarded"]].fillna(0).astype(int)
    students["total_awarded"] = students["total_awarded"].fillna(0.0)
    students["any_award"] = students.n_awarded > 0
    students.attrs.update(gen.attrs)
    students.attrs.update(duplicate_match_rows_dropped=n_before - len(matches),
                          duplicate_match_pairs_both_awarded=both_awarded,
                          match_rows_without_general_app=int((~matches.has_general_app).sum()),
                          draft_general_rows=int((raw.is_general & raw.is_draft).sum()),
                          draft_named_rows=int((~raw.is_general & raw.is_draft).sum()))
    return students.reset_index(drop=True), matches


def main():
    raw = load_raw()
    students, matches = build_tables(raw)
    C.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    raw.to_csv(C.INTERIM_DIR / "raw.csv", index=False)
    students.to_csv(C.INTERIM_DIR / "students.csv", index=False)
    matches.to_csv(C.INTERIM_DIR / "matches.csv", index=False)
    # side-channel for counts that clean.py logs
    pd.Series({**raw.attrs, **students.attrs}).to_json(C.INTERIM_DIR / "load_counts.json")
    print(f"load: raw {raw.shape}, students {students.shape}, matches {matches.shape}")
    return raw, students, matches


if __name__ == "__main__":
    main()
