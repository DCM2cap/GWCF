# Progress report — talking points on income (AGI)

For the group to build the foundation progress report from. Written 2026-10-20. Every number traces to a table the pipeline writes (`python3 run_all.py`); the source is in brackets after each point. Background and reasoning for each choice: `docs/decision-log.md`.

**Scope to say up front:** income (AGI) is only collected in the 2025 and 2026 exports, so everything about income covers two cycles, about 1,640 applicants with a usable income. It is self-reported and unverified. These are patterns in who applies and who wins, not proof of why.

---

## The 30-second version

> Your applicants are a well-off pool: half report more than $140,000. Within that pool, need clearly shapes outcomes. Lower-income applicants win more often and get larger awards, even though higher-income applicants have slightly better grades. Under-$50K applicants are 16% of the pool but receive 26% of the dollars. That tilt doesn't come from which scholarships students are matched to; it happens when funds pick. In 2026 it shows up at the shortlist, and it's spread across most funds rather than a few. Separately, geography and student status work through matching: Worcester students and high-school seniors are matched to far more funds, and that's why they win more.

---

## Headline findings

### 1. The applicant pool skews well-off
- Median reported household income: **$140,000**.
- **47%** report $150,000 or more; **17%** report $250,000 or more; **15%** report under $50,000.
- *So what:* the question "who gets money" starts with "who applies." If GWCF wants to reach lower-income students, outreach may matter as much as selection.
- [`e05_pool.csv`]

### 2. Lower-income applicants win more often, despite slightly lower grades
- The award rate is roughly flat at **23–29%** up to about **$125,000** (26% overall below $125K), then declines to about **12%** above $200,000. It's a gradual decline, not a cutoff at any income.
- Holding GPA and number of matches equal, **each doubling of income lowers the odds of an award by about a quarter** (odds ratio 0.77, 95% CI 0.70–0.85, n = 1,485 high-school seniors).
- Higher-income applicants actually have *higher* GPAs (correlation 0.20; median GPA 3.82 under $50K vs 4.00 above $100K). So the income tilt isn't a grades effect in disguise. It runs against grades.
- The result holds under all 13 alternative cleaning choices we tested (0.70–0.82).
- [`e01_rate_by_agi_25k_centred.csv`, `e01_logit_any_award.csv`, `e05_gpa_by_agi.csv`, `e04_agi_or_by_cleaning_choice.csv`]

### 3. Lower-income winners also get larger awards
- Median award per winner: **$4,000–5,200** under $150,000, vs **$1,950** at $150–250K and **$1,275** above $250K. The same pattern holds with Becker removed.
- Dollars awarded per applicant: **$2,065** under $50K vs **$377** above $250K, about 5.5×.
- Under-$50K applicants: **16%** of the pool, **26%** of the dollars. Over-$250K: 15% of the pool, 4% of the dollars.
- [`e05_award_size_by_agi.csv`]

### 4. The tilt happens when funds choose, not in which funds students are matched to
- Every income level is matched to about the same number of scholarships (**7.0–8.4** on average).
- Of the 15-point gap in award rates between the lowest and highest income groups, matching explains about **3 points**; about **12** arise at selection.
- **New: in 2026, the gap opens at the shortlist.** Half of applicants under $150,000 reached the "Evaluations Assigned" stage at one or more funds, vs **39%** at $150–250K and **26%** above $250K. Once shortlisted, income no longer predicts who wins (odds ratio 0.91, p = 0.28).
- *Caveat to say aloud:* this depends on "Evaluations Assigned" meaning a shortlist, which we need GWCF to confirm. It's one year of data.
- [`e03_matches_by_agi.csv`, `e03_decomposition.csv`, `e05_stages_2026_by_agi.csv`, `e05_stages_2026_models.csv`]

### 5. It's spread across most funds, not driven by a few
- In **25 of 31** funds, winners have lower median income than the students the fund considered (sign test p = 0.001).
- But no single large fund stands out from chance. The pattern looks like a shared tendency across committees, not a few funds with income rules.
- *Don't* name individual funds as "need-based" on this evidence.
- [`e01_fund_need_vs_chance.csv`]

### 6. Household size doesn't seem to factor in
- Raw income predicts awards. Income per household member does no better, and household size adds nothing once income is known (p = 0.74).
- *So what:* a family of six at $120,000 appears to be treated like a family of two at $120,000. Worth asking whether reviewers see household size and whether they should.
- [`e05_household_size.csv`]

### 7. Reported income is broadly believable, but unverified and rough
- Students reporting public benefits (SNAP, Medicaid and so on) report a median income of **$45,000**, vs **$151,000** for others. The answers hang together.
- But **47%** of incomes are round thousands (45 people report exactly $150,000), 15 students report benefits alongside incomes over $150,000, and 55 incomes were unusable (zero, negative or under $1,000).
- *So what:* if income matters to decisions, verifying it or asking for a range may be worth considering.
- [`e05_benefits_vs_agi.csv`, `e03_agi_heaping_top_values.csv`, `CLEANING.md`]

---

## Beyond income: matching drives geography and student status

### 8. Worcester students win more because they're matched to more funds
- Worcester high-school seniors: matched to **12.9** funds on average vs **6.8** elsewhere; win **34%** vs **18%**.
- At the same number of matches, Worcester students do slightly *worse* (odds ratio 0.60, p = 0.01).
- [`e02_worcester_summary.csv`, `e02_logit_town_controls.csv`]

### 9. College students win half as often, entirely because of matching
- College students: matched to **2.7** funds vs **8.1** for high-school seniors; win **11%** vs **22%**, despite lower median income ($95K vs $145K).
- At the same income and number of matches, there's no difference (odds ratio 1.15, p = 0.63).
- *So what:* if GWCF wants to support students already in college, the lever is fund eligibility, not review.
- [`e05_college_students.csv`]

### 10. Over five years, awards became harder to win, mostly for the best-matched students
- Award rate: **24% / 27% / 21% / 21% / 20%** (2022–26).
- The most-matched fifth of applicants went from winning **52–56%** of the time (2022–23) to **37–40%** (2024–26); most others changed far less.
- A few broad funds began matching nearly everyone (e.g. one fund matched 667 of 870 students in 2026 for one award), which inflates match counts without adding awards.
- [`checks_processed_awards_by_year.csv`, `e01_rate_by_match_rank_year.csv`]

---

## Handle with care: race and ethnicity (preliminary, group decision)

The group hasn't decided whether to include this. If it goes in, present it as a question to investigate, not a finding, and present the whole pattern, not one group.

- We ran the same model for each group (same income, matches and GPA), comparing each to everyone else:

  | group | n | odds of an award vs others | p | after correcting for 7 groups |
  |---|---|---|---|---|
  | White | 973 | **1.40×** | 0.03 | 0.18 |
  | Hispanic/Latino | 200 | **0.60×** | 0.02 | 0.12 |
  | Asian | 130 | 0.70× | 0.16 | 1.00 |
  | Black | 182 | 0.78× | 0.25 | 1.00 |
  | Two or more | 91 | 1.25× | 0.41 | 1.00 |
  | Prefer not to respond | 83 | 0.49× | 0.03 | 0.24 |
  | Women (vs men and others) | 914 | 0.92× | 0.53 | 1.00 |

- **What it suggests:** at the same income, matches and GPA, White applicants win somewhat more often than others, and Hispanic applicants somewhat less. Hispanic applicants report much lower incomes (median **$69,000** vs **$150,000**), so given the income pattern they'd be expected to win more (predicted 24%), yet they win **19%**.
- **Why it's preliminary:**
  - No group passes a strict correction for having looked at seven groups.
  - The Hispanic gap isn't statistically clear in 2026 alone or outside Worcester.
  - GPA isn't fully comparable across schools, and we can't see essays or recommendations.
  - Hispanic is asked separately from race, so these groups overlap.
- **Possible explanations to rule out before saying anything stronger:**
  - funds with citizenship or residency requirements
  - differences in which specific funds students are matched to
  - essay or recommendation components we can't see
- *Suggested wording:* "We saw a pattern by race and ethnicity that we'd like to understand better with your help," followed by the question about fund eligibility requirements.
- [`e05_group_scan.csv`, `e05_hispanic_descriptive.csv`, `e05_hispanic_robustness.csv`, `e05_hispanic_by_agi_bin.csv`]

---

## What not to say

- **Not "income causes" anything.** These are associations; committees may be weighing need, or income may stand in for something unobserved.
- **No "$150,000 cutoff."** There's no threshold; the decline is gradual from about $125,000.
- **No trend in income over time.** Only two years have income data, and they're nearly identical.
- **No naming specific funds as need-selective.** Individual funds can't be told apart from chance.
- **No GPA comparisons across schools.** Schools report GPA on different scales.
- **No single-group race or ethnicity claims.** If the group raises it, show the whole table above with its caveats.

## Questions to put to GWCF

1. Does "Evaluations Assigned" (2026) mean a shortlist? Who decides it, and do they see income? *(This decides how strongly we can state finding 4.)*
2. Who decides awards, and is there a rubric weighing need against merit?
3. Is reported income verified, and do reviewers see household size?
4. Can we have each fund's eligibility criteria: geography, income caps, school, citizenship or residency, college vs high school?
5. Is the current applicant pool the pool you want? Median reported income is $140,000.
