"""
load.py — MECHANICAL loading only. Nothing here is a judgment call.

Reads the five raw CSVs, fixes what has exactly one right answer (blank handling,
column names, exact duplicates, numeric parsing, structural flags), and builds
the two tables the rest of the project works from:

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
    return raw


def build_tables(raw: pd.DataFrame):
    gen = raw[raw.is_general & ~raw.is_draft].copy()
    # A few students have two general rows (resubmissions). Keep the one with the
    # most filled fields. Count is recorded so clean.py can log it.
    gen["_filled"] = gen.notna().sum(axis=1)
    n_before = len(gen)
    gen = (gen.sort_values(C.KEY + ["_filled"], ascending=[True, True, True, False])
              .drop_duplicates(C.KEY, keep="first")
              .drop(columns=["_filled", "process_name", "amount_awarded",
                             "is_general", "is_draft", "awarded"]))
    gen.attrs["duplicate_general_rows_dropped"] = n_before - len(gen)

    matches = raw.loc[~raw.is_general & ~raw.is_draft,
                      C.KEY + ["process_name", "submission_status", "request_status",
                               "awarded", "amount_awarded"]].reset_index(drop=True)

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
    return students.reset_index(drop=True), matches


def main():
    raw = load_raw()
    students, matches = build_tables(raw)
    C.INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    raw.to_csv(C.INTERIM_DIR / "raw.csv", index=False)
    students.to_csv(C.INTERIM_DIR / "students.csv", index=False)
    matches.to_csv(C.INTERIM_DIR / "matches.csv", index=False)
    # side-channel for counts that clean.py logs
    pd.Series({"exact_dups_dropped": raw.attrs["exact_dups_dropped"],
               "junk_rows_dropped": raw.attrs["junk_rows_dropped"],
               "duplicate_general_rows_dropped": students.attrs["duplicate_general_rows_dropped"]}
              ).to_json(C.INTERIM_DIR / "load_counts.json")
    print(f"load: raw {raw.shape}, students {students.shape}, matches {matches.shape}")
    return raw, students, matches


if __name__ == "__main__":
    main()
