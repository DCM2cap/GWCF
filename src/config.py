"""
config.py — every path and every judgment-call threshold in one place.

Change a threshold here, rerun `python run_all.py`, and CLEANING.md and every
figure/table regenerate. Nothing else in src/ hard-codes a number.
"""
from pathlib import Path

# ---- paths (relative to the project root, wherever it is checked out) ---------
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "output" / "figures"
TABLE_DIR = ROOT / "output" / "tables"
CROSSWALK_DIR = ROOT / "crosswalks"
CLEANING_LOG = ROOT / "CLEANING.md"

YEARS = range(22, 27)                       # deidScholarship22.csv .. 26
RAW_FILE = "deidScholarship{y}.csv"

# ---- load-time constants (mechanical, not judgment) ---------------------------
NA_STRINGS = ["", "NA", "N/A", "n/a", "null", "None"]   # blanks in the files are " "
GENERAL_PATTERN = "GWCF Scholarship Application"        # the one-per-student general app row
KEY = ["year", "fake_first", "fake_last"]
EXCLUDE_PROCESSES = ["Show the Debugger Trace Report"]   # platform test artifact, not a scholarship
# fund-name suffixes to strip: a trailing year, or "- NEXT AWARD (IN) 2029" / "- AWARD AGAIN in 2027"
FUND_SUFFIX_RE = r"\s*-?\s*((NEXT AWARD( IN)?|AWARD AGAIN IN)\s*)?(19|20)\d{2}\s*$"
# cycle year carried by a process name. General rows lead with it ("2025 GWCF Scholarship Application");
# named funds end with it ("Carrick Foundation Scholarship 2025"). A trailing year after NEXT AWARD /
# AWARD AGAIN is the fund's NEXT cycle, not this row's cycle, so those rows keep the file year.
GENERAL_YEAR_RE = r"^\s*((?:19|20)\d{2})\s+GWCF Scholarship Application"
NAMED_YEAR_RE = r"((?:19|20)\d{2})\s*$"
MULTI_YEAR_RE = r"NEXT AWARD|AWARD AGAIN"
# when one student has two rows for the same fund in the same cycle, keep the row furthest along
STATUS_RANK = ["Follow Up(s) Assigned", "Approved", "Closed", "Evaluations Closed", "Evaluations Assigned",
               "Application Complete", "Application Submitted", "Denied", "Approval Draft"]
EVAL_STATUSES = ["Evaluations Assigned", "Evaluations Closed"]   # 2026 only: sent to evaluators
NUMERIC_COLS = [
    "amount_awarded", "gpa", "current_age", "your_sat_score", "your_act_score",
    "adjusted_household_gross_income", "family_household_size",
    "household_members_currently_in_college", "class_rank", "ap_courses",
    "out_of_pocket_costs",
]
RENAMES = {  # CamelCase headers the generic cleaner can't split
    "raceethnicity": "race_ethnicity",
    "hispaniclatino": "hispanic_latino",
    "citytown_of_residence": "city_town_of_residence",
    "other_citytown": "other_city_town",
    "collegeuniversity_attending": "college_university_attending",
    "other_collegeuniversity": "other_college_university",
    "top_choice_collegeuniversity_you_plan_to_attend": "top_choice_college",
}

# ---- cleaning thresholds (judgment calls — each one is logged in CLEANING.md) -
GPA_MIN, GPA_MAX = 0.0, 7.0            # exclusive lower bound; a few schools report on 6–7 point weighted scales
# GPA scale is not recorded. Infer it per school from the max observed GPA among applicants:
# winner follow-up field: one entry per award follow-up, joined with ";" ("Boston College; Boston College").
# Office suffixes are payment addresses, not different colleges.
COLLEGE_SUFFIX_RE = r"\s*[:,]\s*(Business Office|Office of .*)$"
NOT_A_SCHOOL = ["Other", "Not Listed", "Not Listed Here"]   # dropdown placeholders: no school name was given
GPA_SCHOOL_MIN_N = 15                  # schools with fewer applicants: no inferred scale, no within-school percentile
GPA_SCALE_STEPS = [4.0, 5.0, 6.0, 7.0] # inferred scale = smallest step >= school max (within GPA_SCALE_TOL)
GPA_SCALE_TOL = 0.05                   # a 4.03 is still "a 4.0 scale" (rounding, A+ bumps)
AGI_MIN = 1_000                        # below this is "entered in thousands" or junk
AGI_FLAG_LOW = 10_000                  # [AGI_MIN, this): kept, but flagged — could be real, monthly, or a typo
AGI_FLAG_HIGH = 500_000                # kept, but flagged
AGI_BENEFITS_CONFLICT = 150_000        # reports a means-tested benefit AND income above this: flagged only
HH_SIZE_MIN, HH_SIZE_MAX = 1, 12
SAT_MIN, SAT_MAX = 400, 1600
ACT_MIN, ACT_MAX = 1, 36
AP_MAX = 20
AGE_MIN, AGE_MAX = 15, 30              # outside is flagged only; non-traditional students exist
SMALL_CELL = 5                         # suppress any published cell below this

# ---- analysis conventions ----------------------------------------------------
DEMOGRAPHIC_YEARS = [2025, 2026]       # only years with applicant fields populated
AGI_BINS = [0, 50e3, 100e3, 150e3, 250e3, float("inf")]
AGI_LABELS = ["<50K", "50–100K", "100–150K", "150–250K", "250K+"]
MATCH_BINS = [-1, 0, 2, 4, 7, 10, 100]
# Figure bins: edges halfway between round numbers so heaped AGIs land mid-bin (see plotstyle.income_bins).
AGI_EDGES_25K = [0, 37_500] + [62_500 + 25_000 * i for i in range(9)] + [312_500, float("inf")]
AGI_EDGES_50K = [0] + [25_000 + 50_000 * i for i in range(6)] + [float("inf")]
HIGH_MATCH = 8                         # "many matches" band in the within-match figure (8+ vs 1–7)
MATCH_LABELS = ["0", "1–2", "3–4", "5–7", "8–10", "11+"]

# ---- chart palette (validated default; swap for a brand palette if needed) ----
C1, C2, C3 = "#2a78d6", "#eb6834", "#1baf7a"
SURFACE, INK, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7"
