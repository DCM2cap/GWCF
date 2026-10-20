# Decision log — the story of the project, and why every choice was made

Last updated 2026-10-08. This is the file to read before presenting or defending anything. It doesn't repeat the detail in the other docs. It ties them together and points to where the evidence lives.

| for… | read |
|---|---|
| what the data is, why each cleaning rule exists | `docs/data-notes.md` |
| every cleaning rule with its threshold and row count (generated) | `CLEANING.md` |
| what we found, dated, including the corrections | `docs/exploration-findings.md` |
| why each figure looks the way it does | `docs/figure-rationale.md` |
| what we still need from GWCF | `docs/client-questions.md` |
| **why we made each choice, what we changed our minds about, how to answer questions** | this file |

Contents: 1. the story in 90 seconds · 2. timeline · 3. decisions (D1–D41) · 4. what we said and later corrected · 5. open judgment calls · 6. questions you will be asked

---

## 1. The story in 90 seconds

Say this out loud. Every sentence is backed by a decision or finding below.

> GWCF gave us five years of scholarship exports. The first thing we learned is that a row isn't a student. It's a student × scholarship. One student matched to 13 funds appears 13 times. So we rebuilt the data into two tables, one row per student and one row per student-fund match. While doing that we found the 2024 file contained 253 rows copied from other years, and removed them.
>
> Income, GPA and demographics only exist for 2025 and 2026. So anything we say about income covers two near-identical years, not a trend.
>
> In those years higher-income applicants win less often. The award rate is roughly flat at about 25% up to around $125K of reported household income, then falls to under 10% above $300K. Controlling for GPA and the number of funds a student is matched to, doubling income cuts the odds of an award by about a quarter (odds ratio 0.77). That holds under every cleaning choice we tested (0.70–0.82).
>
> It isn't because richer students are matched to fewer funds. Matches are flat across income, about 7 to 8.5 at every level. The gap opens when funds choose winners. It's clearest among students matched to 8 or more funds; among less-matched students everyone wins rarely and the gap is smaller, though we can't show it's actually different. It also isn't a handful of funds with income rules. 25 of 31 funds pick winners poorer than their pool, but no single large fund is distinguishable from chance. That pattern looks like how committees judge, not written fund rules. Only GWCF can confirm which.
>
> Geography works the other way round. Worcester students win more often because they're matched to nearly twice as many funds. Among students with the same number of matches, they do slightly worse.
>
> Over five years the award rate fell from about 25% to about 21%. The most-matched students lost the most ground, as a few broad funds started matching almost everyone.
>
> Caveats: income is self-reported and unverified, GPA isn't comparable across schools, and all of this is description, not causation.

---

## 2. Timeline

| date | what happened | where |
|---|---|---|
| 09-22 | Data first explored. Grain problem found (row = student × process). Python pipeline built: load → checks → clean → explore. First findings on income, non-recipients, geography. | findings 09-22; README |
| 09-24 | GitHub repo set up. Raw and processed data committed temporarily so teammates can run it (to be purged before going public). | commits `af7f914`…`bb914a6` |
| 09-29 | Income: matching or selection? Answer: selection. The "$150K step" retired; it's a gradient. AGI heaping found. GPA: group's ×25/×20 rule replaced by per-school scale and within-school percentile. School-name crosswalk. | `5a856e2`, `c5e19f9`; findings 09-29 (two entries) |
| 10-01 | Han adds `Han_Analysis.Rmd` (field of study vs award, Q3), reading `students_clean.csv`. | `48d66a3`, `44a1600` |
| 10-01 | Cleaning audit. Removed 253 misfiled 2024 rows, 54 duplicate matches. Fixed GPA ranking (college students, "Other"). Fixed the college field and a fund-name merge. Sensitivity table: income result unchanged. Processed data regenerated and committed. | `1d872ec`, `49dec10`; findings 10-01 |
| 10-06 | Figure audit. Every figure re-derived and titles checked against the data. Four claims sharpened or withdrawn. Figures rebuilt with intervals and tests. | `e3414f0`; findings 10-06; `figure-rationale.md` |
| 10-08 | Process change: Claude no longer pushes. Changes come as files plus a patch; Conor reviews and pushes. This log written. | this file |
| 10-08 | Figure bins and the 8-match cutoff stress-tested. The income gradient survives every choice; "flat below 8 matches" does not hold up as a claim. | `explore_03` §8; findings 10-08 |
| 10-20 | Desktop setup reproduces every number; tie-break fix in `checks.py`. Income correlates for the progress report (`explore_05`): GPA, award size, 2026 shortlist, household size, college students, group scan. Talking points written. Fixed `CLEANING.md` and `run.log` being written in Windows encoding (cp1252, garbled on GitHub): both now always UTF-8 with `\n` line endings. LaTeX progress report written (`report/`); race/ethnicity section off by default (one-line switch, D40). | `80142da`, `993b69e`; findings 10-20; `talking-points.md` |

---

## 3. Decisions

Each decision has the same parts. **Why** is the reason. **Rejected** is the alternative considered. **Cost** is what the choice gives up, which is what a skeptic will poke at. **Where** is the code or doc.

### A. Project setup and process

**D1. Python pipeline; teammates in R.**
Why: Conor works faster in Python, and the instructor confirmed Python is acceptable. The team stays compatible because everyone reads the same two processed CSVs.
Rejected: one language for all.
Cost: two codebases. Han's R numbers must come from `students_clean.csv`, never from raw files. That's what keeps the numbers the same across languages.
Where: README "Toolchain note".

**D2. Layered pipeline: `load` (mechanical) → `checks` (read-only) → `clean` (judgment) → `explore` (analysis).**
Why: it separates "operations with one right answer" from "choices someone could disagree with". A reader can audit the judgment calls without wading through parsing code.
Rejected: one cleaning script.
Cost: more files.
Where: `src/`, README "Pipeline".

**D3. Every threshold lives in `config.py`; `CLEANING.md` is regenerated each run with row counts.**
Why: anyone can change a threshold, rerun, and see exactly what moved. No number is hidden in a script.
Where: `src/config.py`, `CLEANING.md`.

**D4. Never overwrite a reported column. Add a cleaned value plus a `_flag` saying why.**
Why: every change is reversible and auditable, so you can always show the original answer next to what we did with it.

**D5. Invariants stop the run.**
Why: some mistakes must never reach analysis silently: students not unique, dollars not reconciling between tables, a misfiled row surviving. `checks.py` fails the run instead.
Where: `src/checks.py`.

**D6. Raw data temporarily committed to the private repo.**
Why: teammates needed to clone and run immediately.
Rejected: data kept out of git (the original plan, reversed on 09-24).
Cost: it must be purged from history before the repo is made public. Conor handles that.
Where: README "Data status".

**D7. Findings log is append-only. Corrections go in a new dated entry, never by editing old ones.**
Why: the record of what we believed and when is part of the story, and it shows the work was checked. Section 4 below collects every correction.

**D8. (10-08) Claude doesn't push. Changes are delivered as files plus a patch; Conor reviews and pushes.**
Why: Conor owns what goes on main. The 10-06 push went out before he'd agreed.

### B. Structure of the data (load)

**D9. Two tables: `students_clean` (one row per student-year) and `matches_clean` (one row per student × fund).**
Why: the raw export copies demographics onto every match row. Counting from raw rows turns one woman matched to 13 funds into "13 women applied". Splitting the grains makes that mistake impossible.
Where: `load.py`; README "The two tables".

**D10. Student key = (year, fake_first, fake_last).**
Why: there's no applicant ID.
Cost: one known collision (two different "Xai Amdur" in 2025, flagged `id_collision`).
Evidence it's otherwise fine: 116 cross-year name matches against about 9 expected by chance, and 28 of 30 repeat students keep the same school and are exactly a year older.
Still: client question 18–19.

**D11. Drop the 253 rows in the 2024 file that belong to other years.**
Why: each is an exact copy of a row in its own year's file.
Effect: 2024 had 976 students instead of 849; $26K was counted in two years; 2024 looked like it had applicant fields when it has none.
Where: `load.py`; data-notes "Rows in the wrong year's file".

**D12. Drop 1,084 abandoned 2026 general-application drafts.**
Why: they were never submitted.

**D13. One row per student × fund × cycle (drop 54 repeats). Keep the row furthest along.**
Why: resubmissions spawn a second set of matches, which inflated `n_matched` (one student showed 28 matches; the real number is 16). No pair had two awards, so no dollars change.

**D14. When a student has two general rows, keep the most complete one.**
Why: 5 resubmissions had different answers (one reported income of $510K and $300K). There's no way to know which is true; the most complete row is the least arbitrary choice. Flagged `general_rows_differ`.

**D15. Awards with no general application (2022–24, about 45 a year) stay in `matches` for dollar totals but are never in `students`.**
Why: they're awards made by another route, mostly Middlesex Savings. Mixing them into award rates inflated the old rates (30% → 20% "decline" was partly this).

**D16. Exclude 158 unfinished fund-specific drafts (2026) from matches.** *Open, see section 5.*
Why: the student left that fund's own application unfinished.
Cost: if the fund considered them anyway, `n_matched` is slightly understated.
Client question 16.

**D17. Count four $0 awards as awards.** *Open.*
Why: they carry award statuses.
Cost: if they were declined, four awards are overcounted. Immaterial to any result.
Client question 17.

**D18. Fund names are stable across years: strip years and "NEXT AWARD 2029" suffixes; merge renames by crosswalk.** *The Hugo merge is open.*
Why: without it, the same fund is a different fund every year (158 → 156 funds).
Cost: "Charles Hugo" (2022) and "Charles & Louise Hugo" (2023+) are assumed to be the same fund.
Where: `crosswalks/fund_names.csv`.

### C. Cleaning judgment calls

**D19. Income below $1,000 → missing, with the reason kept (55 students).**
Why: $0, $4 or $600 isn't credible annual household income. It could be thousands, monthly income, or a non-answer.
Rejected: multiplying by 1,000. Several of these students report SNAP, and ×1,000 would give them $262K–$535K.
Checked that dropping them doesn't create the result: the zeros win at about 25%, the same as kept students under $50K (27%).
Where: data-notes "Income".

**D20. Income $1K–$10K and over $500K kept, but flagged.**
Why: implausible for most families, but not provably wrong. They're kept so we can test their influence (D33).
Known effect: the 27 low values flatten the slope; dropping them moves the odds ratio from 0.77 to 0.71.

**D21. `agi_low_income` = reports a means-tested benefit OR income under $50K.**
Why: a need measure that keeps the students whose income was set to missing.
Result: same answer (26% vs 19%) with or without them.

**D22. GPA: no ×25 / ×20 rescaling. Per-school inferred scale plus a within-school percentile instead.**
Why: the export doesn't record the scale, and school maxima run continuously from 4.0 to 7.0, so there's no clean 4-vs-5 split to apply. Rescaling invents school differences instead of removing them.
Rejected: the group's ×25/×20 rule.
Cost: the inferred scale rests on each school's top few students. `gpa_100` is unreliable for comparing schools; use `gpa_pct_school`.
Checked: the income result is identical under raw GPA, `gpa_100` and the percentile.
Where: findings 09-29 GPA; data-notes "GPA".

**D23. GPA percentiles from HS seniors at named schools with 15+ applicants only.**
Why: college students report a college GPA (123 were being ranked inside their old high school), and "Other" isn't a school.

**D24. GPA valid range (0, 7].**
Why: some schools use 6–7 point weighted scales; capping at 5 would have dropped 23 real GPAs.

**D25. "Household members in college" not used to adjust need.**
Why: 231 seniors answer 0 and 897 answer 1 for the same situation, so students disagree on whether to count themselves. Client question 12.

**D26. Free-text answers merged by hand-edited crosswalks (schools, towns, states, colleges). The college field is split on ";" and de-duplicated.**
Why: "Boston College; Boston College" was counted as a different college from "Boston College" (201 → 148 colleges).

**D27. Small cells: suppress anything under 5 in shared output. Towns and funds need 20 applicants or 3 awards to appear.**
Why: privacy (small schools can be re-identified) and noise (a rate on 8 students is a coin flip).

### D. Analysis method

**D28. Income analysis uses 2025–26 only.**
Why: 2022–24 have no applicant fields at all. Consequence: the client's "has income changed over time?" can't be answered from this data, and we say so.

**D29. The outcome is "any award" (yes/no), not dollars.**
Why: one new 2026 fund (Becker) is 31% of that year's dollars and may be a multi-year commitment. A rate isn't moved by one fund's size. Dollars are open item 3 in the findings log.

**D30. Logistic regression: award ~ log income + GPA + matches + year, HS seniors (n = 1,485).**
Why: HS seniors have comparable GPAs (D23). Log income, because a $10K difference means more at $30K than at $300K.
Known weakness: the true shape is flat to about $125K and then falls, which a log line doesn't fit (D20). A spline or bins is the next step.
It's descriptive: it says who wins, not why.

**D31. Matching vs selection: stratify by match count, and decompose the gap.**
Why: the two explanations point to different levers for the client (fund eligibility terms vs judging). If matching explained the income gap, high-income students would have fewer matches. They don't (7.0–8.4 on average). Of the 15-point gap between under-$50K and over-$250K, about 3 points come from matching and about 12 from selection.
Where: findings 09-29; `explore_03`.

**D32. Income bins for figures have edges between round numbers ($37.5K, $62.5K…).**
Why: 47% of reported incomes are round thousands; 45 students say exactly $150,000. An edge at $150K puts 45 people on one side arbitrarily. Putting edges halfway between multiples of $25K makes every heap a bin centre.
How the rest was chosen (judgment, 10-06, not optimized):
- *Width 25K* (award-rate chart): carried over from the 09-29 finer-bin check. Round and readable, about 150 students per bin, which gives intervals of roughly ±7 points.
- *Width 50K* (within-match chart): splitting students into two match bands halves every cell, so 25K bins would leave 31–97 per cell (±10–17 points). 50K keeps cells at 32–167.
- *End bins merged by hand* after looking at counts, not rates: $0–12.5K had 35–36 students and $262.5–287.5K had 37–39, so they were merged into neighbours. The informal rule was "under about 50, merge". It was never written down until now.
- *Points sit at each bin's median income*, not its midpoint, so wide end bins sit where their students actually are.
Stress test (10-08, `e03_bin_sweep_high_band.csv`): widths 20K–60K, round or centred edges. Every version shows the 8+ match band falling from 40–49% in the lowest bin to 16–17% in the highest. The shape doesn't depend on the bins.

**D33. Robustness: rerun the income model under every cleaning choice (13 variants).**
Why: to show the headline isn't an artifact of our decisions. Every cleaning variant gives 0.70–0.82, all significant. Two subsamples are weaker and not significant: students who reported a round $10K only (0.76, n = 359) and small schools or no school named (0.92, n = 273).
Where: findings 10-01 table; `explore_04`.

**D34. Cross-year comparisons rank students by matches within their own year.**
Why: median matches went 4 → 8 while the number of winners stayed flat, so a fixed "8–10 matches" group meant the top 17% in 2022 and the top half in 2024. Raw counts make every year look worse mechanically.

**D35. Fund-level test: each fund against random winners drawn from its own pool (permutation, 2,000 draws).**
Why: with 3–5 winners, a fund's ratio can land anywhere from 0.5 to 1.5 by luck. Without the test, any fund looks "need-selective".

**D36. Town outliers: two-sided binomial test against the fitted line, Bonferroni-corrected for 20 towns.**
Why: picking the 3 highest rates out of 20 selects on noise. Two-sided, because a town far *below* the line would have counted too.

### E. Figures

**D37. Every figure title states the finding, and every rate carries a 95% interval.**
Why: a client reads the title and maybe nothing else, so the title has to be true. That rule is what caught four over-claims on 10-06. Wilson intervals because cells are small and some rates are near zero.

**D38. Specific figure choices** (log axis, normalized histograms, year on x, dropping the zero-match point, chance bands, blue-only ramps, orange = "awarded" only): one section per figure in `figure-rationale.md`.

**D39. "Many matches" = 8+ (`HIGH_MATCH`), in the within-match chart.**
Why: it splits students with at least one match almost exactly in half (779 vs 780). Honest caveat: it was chosen after the old chart showed the slope in the 8–10 and 11+ lines, so it's a data-informed choice.
Stress test (10-08, `e03_cutoff_sweep.csv`): moving the cutoff anywhere from 4 to 12 leaves the upper band's odds ratio per doubling of income at 0.75–0.77, all significant. The lower band is what moves: 0.92 at cutoff 8 (95% CI 0.78–1.08, not significant), but 0.85–0.88 and significant at cutoffs 10–12. A direct test of whether the two bands' slopes differ gives p = 0.08.
So: the gradient among well-matched students is solid; "flat below 8" is not a finding, just a weaker, noisier estimate.

**D40. Race/ethnicity results are reported as a full scan of every group, never one group alone.** (10-20)
Why: the Hispanic result (odds ratio 0.60) was found while looking across seven groups. Reporting it alone would hide both the search and the mirror result (White applicants 1.40). The full table, with Bonferroni-adjusted p-values, is in `e05_group_scan.csv` and is the only form in which this goes to the client, if it goes at all.
Rejected: leaving it out silently (the group should decide), or headlining the Hispanic result.
Cost: a more complicated slide. That's appropriate, because the pattern isn't established.

**D41. The 2026 "shortlist" = status "Evaluations Assigned" or an award.** (10-20)
Why: 351 match rows across 103 funds sit at that status with no award, three or four per fund, which looks like a shortlist. Awarded rows count as having reached it.
Cost: if the status means something else (for example administrative assignment), finding 4 in the talking points weakens to "income acts after matching." Client question 7 settles it.

---

## 4. What we said and later corrected

Each was caught by our own checks, not by someone else. The fact that the story changed as we checked it is part of the story.

| we said | when | now | corrected | why it changed |
|---|---|---|---|---|
| Award rate fell from ~30% to ~20% | 09-22 | ~25% (2022–23) → ~21% (2024–26): 24.0 / 26.7 / 21.1 / 21.2 / 20.1% | 10-01 | old rate counted non-applicant awards (D15) and the duplicated 2024 students (D11) |
| 2024: 976 students, partial applicant data | 09-22 | 849, no applicant data | 10-01 | 253 misfiled rows (D11) |
| Income effect is a **step at $150K**, possibly fund income caps | 09-22 | gradient starting ~$125K; matches flat, so not caps | 09-29 | finer bins; the step was a bin edge (D32) |
| Worcester's advantage is **entirely** matching | 09-22 | rises with matching (r = 0.49); at equal matches Worcester does slightly worse (odds ratio 0.60, p = 0.01) | 10-06 | "entirely" overstated the fit |
| Dudley, Douglas, Spencer are outliers | 09-22 | **Dudley only**; Douglas just misses; Spencer is noise | 10-06 | formal test (D36) |
| Mary T. Cocaine is the most need-selective fund | 09-22 | not distinguishable from chance; the pattern is diffuse across funds | 10-06 | permutation test (D35) |
| At every match count, recent years win less than 2022 | 09-22 | mostly mechanical; the real drop is the top fifth (52–56% → 37–40%) and a smaller one in the middle | 10-06 | within-year ranking (D34) |
| Holding matches fixed, the gradient persists | 09-29 | true on average, and clearest among students with 8+ matches | 10-06 | cleaner bins with intervals |
| The income effect is **concentrated** in 8+ matches; **flat** for 1–7 | 10-06 | upper band solid at any cutoff (0.75–0.77); lower band weaker and noisy, and the bands' slopes are not shown to differ (p = 0.08) | 10-08 | cutoff sweep and interaction test (D39) |
| +1 GPA point ≈ 2× odds | 09-22 | 1.83× on the raw scale; quote per standard deviation instead | 09-29 | GPA range widened (D24); a "point" means different things at different schools |
| AGI odds ratio 0.75 | 09-29 | 0.77 (all HS seniors); 0.75 is a subsample | 10-01 | sample definition |
| School ranking raw vs `gpa_100`: Spearman 0.58 | 09-29 | 0.42 | 10-01 | college students removed (D23) |
| (figure doc) Dudley **and** Douglas pass the test | 10-06 a.m. | Dudley only | 10-06 p.m. | first pass used a one-sided test |

**Unchanged through every correction:** the direction and rough size of the income effect (odds ratio 0.70–0.82 under every cleaning variant), and the fact that matches don't vary with income.

---

## 5. Judgment calls still open

These are ours or the group's to confirm, not facts.

| call | current choice | if wrong | how to settle |
|---|---|---|---|
| 158 unfinished fund drafts (2026) | excluded from matches (D16) | `n_matched` slightly low for some students | client question 16 |
| four $0 awards | counted as awards (D17) | 4 awards overcounted; no result moves | client question 17 |
| Charles Hugo = Charles & Louise Hugo | merged (D18) | one fund split in two; minor | group decision or client |
| pseudonyms stable across years | assumed (D10) | repeat-applicant flags wrong | client question 19 |
| race/ethnicity pattern in the report | group to decide; full scan only (D40) | a preliminary pattern read as a finding | group decision; client question on fund eligibility |
| "Evaluations Assigned" = shortlist | assumed for 2026 stage analysis (D41) | finding 4 overstated | client question 7 |
| log income in the model | kept for now (D30) | slope understated at the bottom | switch to spline or bins (open item 4) |
| "match count" treats all matches equally | used throughout | a Halvey match (1 award, 667 students) counts the same as a 6-applicant fund's | match-level model with fund fixed effects (open item 1) |

---

## 6. Questions you will be asked, and the answers

**"Is income causing lower award odds?"**
No claim of causation. It's who wins, controlling for GPA and matches. Committees might be weighing need, or income might stand in for something we don't see (essays, recommendations, first-generation status). The client's answer on rubrics (question 6) decides which.

**"The regression table says 0.68, you say 0.77. Which is it?"**
Same coefficient in two units. 0.68 is per one-unit change in log income, i.e. income × 2.72. Per doubling it's exp(−0.38 × ln 2) = 0.77. Quote per doubling; it's easier to say.

**"Why drop incomes under $1,000? Doesn't that remove poor students?"**
It removes 55 students. 24 of them report a benefit, so yes, they skew low-income. But they win at the same rate as kept students under $50K. And the need indicator that keeps them gives the same answer: 26% vs 19% either way.

**"Why only two years for income?"**
The other three files have no applicant fields at all. Client question 14 asks whether they were collected but not exported.

**"Why not just rescale GPA to 100?"**
The scale isn't recorded. School maxima run continuously from 4.0 to 7.0, and 14% of seniors report exactly 4.00 (up to 76% at some schools). Any rescaling invents differences between schools. The income result is identical under raw GPA, rescaled GPA and the within-school percentile, so the choice doesn't matter for the headline.

**"Isn't `n_matched` partly the outcome? Students who apply to more win more."**
Possibly. If students choose their matches, it measures effort as well as eligibility (client question 8). That's why we treat matching as its own stage rather than only a control, and why the match-level model with fund fixed effects is next.

**"How do you know the town and fund patterns aren't just noise?"**
We tested them. Towns: a binomial test against the fitted line, corrected for 20 towns; only Dudley passes. Funds: a permutation test; only 3 of 31 funds fall outside the chance range. The fund-level claim we do make is the count, 25 of 31 below 1 (p = 0.001). That's somewhat optimistic because funds share students.

**"Did you try lots of models until one worked?"**
We ran one model and then deliberately tried to break it 13 ways (D33). Every cleaning choice gives 0.70–0.82. It weakens in two small subsamples: round-$10K reporters only (0.76) and small schools (0.92, not significant). We report those rather than hide them. The small-school one is the honest limit: the result is carried by the 37 large schools. We also published every claim we withdrew (section 4).

**"How did you pick the income bins and the 8-match cutoff? Couldn't you have picked them to get the answer?"**
They were judgment calls, and the cutoff was chosen after seeing earlier charts. So we tested them. Bins: six widths, two offsets, same shape every time (D32). Cutoff: anywhere from 4 to 12 gives the same effect among well-matched students (D39). The one thing that did depend on the cutoff, "flat below 8 matches", we withdrew.

**"Why is the zero-match point missing from the matches chart?"
Zero matches means 0% by construction: no match, nothing to win. Plotting it pinned every year's line to the same origin. Zero-match students are reported as a count instead (53 in 2026, 22 of them from out of state).

**"Why should the client care about matching vs selection?"**
They're different levers. A matching problem is fixed by changing fund eligibility terms. A selection problem is fixed by rubrics or committee guidance. Income is a selection issue; geography is a matching issue.

**"What would change your conclusions?"**
Three things:
- Income verified differently from what students typed (question 5).
- Matching driven by student choice rather than eligibility (question 8).
- Becker's 2026 money being a multi-year commitment, which only affects dollar claims (question 11).
