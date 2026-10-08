# Figure rationale — why each chart exists, why it looks the way it does, and what it can't carry

Written 2026-10-06 against the figures in `output/figures/` as of commit `49dec10` (post cleaning audit). Every number below was recomputed from `data/processed/` on that date. Companion to `data-notes.md` (why the data is the way it is) and `exploration-findings.md` (what we found). This file answers "why this picture, and should we trust it."

**Status (2026-10-06, later the same day): all fixes below are implemented.** The sections further down describe the figures as they were, which is the reasoning for each change. What changed, and three findings that moved once the fixes were in:

| figure (file) | what changed |
|---|---|
| 1 `e01_agi_distribution` | bins start at `AGI_MIN` ($1K) so all kept students are drawn; medians labeled with values ($142K vs $110K in 2025, $139K vs $108K in 2026); title states the finding |
| 2 `e01_award_rate_by_agi` | replaced: pooled 2025–26, 25K bins centred on round numbers (edges at $37.5K, $62.5K … so the $150K/$200K heaps sit mid-bin), Wilson 95% band, n per bin; second panel shows mean matches by the same bins (flat, 6.8–8.6), so the matching-vs-selection argument starts on one slide |
| 3 `e03_rate_by_agi_within_matches` | two match bands (1–7, 8+; zero-match excluded), 50K centred bins, 95% bands, no $150K line |
| 4 `e01_fund_need_vs_chance` (was `e01_fund_need_vs_dollars`) | forest plot: each fund's ratio against its own permutation band (2,000 random draws from its pool, fixed seed); filled = outside the band |
| 5 `e01_award_rate_by_match_rank` (was `e01_award_rate_by_matches`) | year on x; one line per fifth of students ranked by matches *within their own year*; zero-match students excluded (0% by construction) and counted separately in `e01_zero_match_by_year.csv` |
| 6 `e02_town_matches_vs_rate` | fitted line drawn; outliers chosen by a two-sided binomial test against the line with Bonferroni over 20 towns, not by rank; near-misses labeled in grey |
| all | orange now only means "awarded"; ordered groups use a blue ramp; every rate carries a 95% interval; Wilson intervals (`plotstyle.wilson`) because cells are small and some rates are near 0 |

**Four corrections to what this file said earlier the same day:**
1. *Within-match figure (3):* with the cleaner bins the picture is sharper than "the gap survives holding matches fixed." Among students with **8+ matches** the rate falls from ~40–44% (under $125K) to 16–19% (over $175K). Among students with **1–7 matches** it is 5–16% at every income, with no clear slope. So the selection-stage income effect is concentrated among well-matched students. Two readings, not yet separable: committees only weigh need once a student is competitive for several funds; or 1–7-match students rarely win anything, so there is no room for a gradient to show. Worth stating that way to the client rather than as "income acts at selection" in general.
   **Revised 10-08:** "concentrated" and "no clear slope" overstate it. Sweeping the 8-match cutoff from 4 to 12, the upper band's effect is stable (odds ratio 0.75–0.77 per doubling, always significant). The lower band's is weaker and depends on the cutoff (0.92, not significant, at 8; 0.85–0.88, significant, at 10–12). A test of whether the two slopes differ gives p = 0.08. Say "clearest among well-matched students". The figure itself is unchanged; its title ("With fewer matches it is low at every income") describes levels, not slopes, and stays true. Bin widths 20K–60K with round or centred edges all give the same shape (`e03_bin_sweep_high_band.csv`). Reasoning for each bin choice: `decision-log.md` D32, D39.
2. *Fund figure (4):* 31 funds qualify once funds whose pool is no larger than their winner count are excluded (not 32). 25 of 31 are left of 1, sign test p = 0.001. Still 3 outside their bands.
3. *Town figure (6):* with a **two-sided** test (the correct one, since we would have flagged a town far *below* the line too), only **Dudley** (12/27) survives Bonferroni. Douglas (10/23, p ≈ 0.0026 vs a cutoff of 0.0025) misses by a hair; Spencer is not close. My earlier "Dudley and Douglas both stand" used one-sided tails. Douglas is "suggestive," not "established."
4. *Match-rank figure (5):* with zero-match students excluded, the middle fifth also slips (24–28% in 2022–23, 19–21% in 2024–26). The top fifth is still the large change (52–56% → 37–40%). Title says "lower fifths change far less," not "barely move."

Each figure gets the same five parts: **the question**, **why this form**, **design choices**, **what it shows**, **what it does not show / what's wrong**, and a **verdict** (keep / fix / rethink).

---

## The story the six figures tell, in order

1. **Who applies, and who wins, by income** (`e01_agi_distribution`). Winners are shifted left of applicants. The pool itself is well-off (median ~$140K).
2. **How big is the income gap** (`e01_award_rate_by_agi`). Flat ~25% up to ~$125K, falling to ~11% above $250K. Same in both years.
3. **Is that because rich kids get matched to fewer funds?** (`e03_rate_by_agi_within_matches`). No: matches are flat across income and the gap persists among students with similar match counts. Income acts at selection, not matching.
4. **Is it a few funds or all of them?** (`e01_fund_need_vs_dollars`). Most funds' winners are poorer than their pools, but almost no single fund is distinguishable from chance. The pattern is diffuse.
5. **What does drive awards?** (`e01_award_rate_by_matches`). Match count is the strongest single predictor. Across years, the most-matched students win less often than they used to.
6. **And geography?** (`e02_town_matches_vs_rate`). Town differences run through matching: Worcester students are matched to more funds. A couple of small towns are genuine outliers.

The thesis these build: **two stages with different drivers. Geography and student status act at matching; income acts at selection.** Figures 3 and 4 carry the income half; figure 6 carries the geography half.

Two figures currently overstate their claim (3 and 5) and one makes a claim its data can't support at the fund level (4). Details below. The fixes change the titles and framing, not the thesis.

---

## Shared design choices (`src/plotstyle.py`, `config.py`)

| choice | reason |
|---|---|
| Title is a sentence stating the finding, left-aligned, bold | A client reads the title and maybe nothing else. The title should be the claim, so the chart is evidence for it. Cost: the title must be true. Two currently aren't (see 3 and 5). |
| Y-axis as percent, "share receiving any award" | The outcome is binary (any award vs none). Percent is what a non-technical client reads directly. |
| "Any award," not dollars, as the outcome | Dollars are dominated by Becker in 2026 (31% of the year, possibly multi-year). A rate is not moved by one fund's size. Dollar analysis is separate (open item 3 in the findings log). |
| Top/right spines off, light grid, muted axis text | Less ink on chrome, more on data. Grid kept because readers estimate percentages off it. |
| Only 2025–26 for anything with income | Income exists in those two years only. Nothing about income "over time" can be shown; we don't pretend otherwise. |
| Small-cell guard: towns and funds need ≥20 applicants or ≥3 awards; cells < 5 suppressed | Privacy (de-identified data, small schools) and noise. A rate on 8 students is a coin flip. |
| Blue (`#2a78d6`) and orange (`#eb6834`) | Colour-blind-safe pair. **Problem:** orange means "awarded" in figure 1 but "2026" in figures 2 and 5. Same colour, two meanings across one deck. Fix: reserve orange for "awarded" or for one year, not both. |

**General gap:** no figure shows uncertainty. With cells of 13–150 students, a binomial 95% interval runs ±7 to ±20 points. Every rate figure should carry error bars or at least printed n per point before it goes to the client.

---

## 1. `e01_agi_distribution.png` — income: all applicants vs winners

**Question.** Do winners report lower income than the pool they came from? (Client Q2.)

**Why this form.** Two overlaid distributions on the same axis is the most direct way to compare a subgroup to its parent. Histogram filled for applicants, step outline for winners, so the winner shape sits on top without hiding the bars beneath. One panel per year to show the two years are alike (they are), rather than pooling and asking the reader to trust it.

**Design choices.**
- *Log x-axis.* Income is right-skewed: $5K to $2M. On a linear axis everything below $300K would be crammed into the left fifth. On a log scale equal distances mean equal ratios, which is how income differences matter.
- *Each group normalised to its own total (bars sum to its share).* Winners are ~20% of applicants. Raw counts would make the winner outline a small bump under the applicant bars and the shapes uncomparable. The trade: the reader loses the sense of how many winners there are. The panel titles give the n.
- *Dotted lines at each group's median.* The one number a reader should take away. Blue = applicant median (~$150K), orange = winner median (~$110K).
- *Ticks at 10K/30K/100K/300K/1M.* Roughly half-decade steps, readable round labels.

**What it shows.** Winners' mass sits roughly one bin left of applicants in both years; medians ~$110K vs ~$150K. The pool itself is centred well above the regional median household income, which matters for client question 24 ("is this the pool you want?").

**What's wrong / what it doesn't show.**
- *15 students fall off the left edge.* Bins start at $5K, but cleaning keeps incomes from $1K. The 15 kept students between $1K and $5K (3 of them winners) are counted in the panel n but never drawn, so the bars do not sum to 100%. Either start the bins at $1K or say "students with AGI ≥ $5K shown."
- *The median lines are unlabeled.* A reader has to guess which dotted line is which.
- *A histogram on heaped data.* 47% of incomes are round thousands; $150K and $200K alone are 89 students. Bin edges from `logspace` don't land on round numbers, so heaps fall wherever they fall. A spike in one bin may be heaping, not a real mode (the 2026 applicant bar near $150K is the obvious candidate). An empirical CDF (cumulative share below each income) would be immune to binning and heaping and shows the gap as a horizontal distance at every percentile.
- *It shows that winners are poorer, not why.* That is figure 3's job.

**Verdict: keep, fix the edge and label the medians. Consider an ECDF version for the client deck.**

---

## 2. `e01_award_rate_by_agi.png` — award rate by income bin

**Question.** How large is the income gap, in terms a client acts on ("what share of applicants in each band win")?

**Why this form.** Grouped bars: few categories, two years, the comparison is height within a category. Labels on each bar because the client will quote the numbers.

**Design choices.**
- *Five bins: <50K, 50–100K, 100–150K, 150–250K, 250K+.* Chosen early (09-22) as round, client-legible bands with enough students in each (117–239).
- *Y-axis headroom (×1.25) for the printed labels.*

**What it shows.** ~23–29% in the three lowest bins, 16–17% at 150–250K, 11% at 250K+. 2025 and 2026 within a few points of each other everywhere.

**What's wrong / what it doesn't show.**
- *The bins manufacture a step at $150K.* At $25K resolution the rate is flat to $125K and then falls steadily (22%, 21%, 16%, 13%, 11%, ~8% above $300K). The five-bin chart shows a cliff because the bin boundary sits exactly where the decline starts and the 150–250K bin averages over most of the slope. Findings log 09-29 already says "do not report a $150K threshold"; this figure invites the reader to.
- *Round bin edges sit on the biggest heaps.* `pd.cut` is right-closed, so the 45 students reporting exactly $150,000 land in 100–150K and the 44 at exactly $200,000 sit mid-bin. Move an edge by $1 and 45 students switch sides. Edges at non-round values ($149,500) or a smooth curve avoid this.
- *The 2025-vs-2026 differences are noise.* <50K is 29% vs 23% on n=131 and 137; the 95% interval on each is about ±8 points. Showing two bars per bin invites a "2026 got worse for poor students" reading the data can't support. Pool the years, or show them with intervals.
- *No uncertainty shown.*

**Verdict: rethink.** Replace with the 25K-bin (or smoothed) curve with pooled years and a confidence band. Keep the five-bin table for the dollar-share point (<$50K = 16% of applicants, 25–28% of dollars), which is robust.

---

## 3. `e03_rate_by_agi_within_matches.png` — the matching-vs-selection test

**Question.** The income gap could come from two places. Stage 1: richer students are matched to fewer funds (income caps in eligibility). Stage 2: at equal matches, richer students lose more often. The client acts on these with different levers (fund terms vs rubrics), so this is the key figure for Q2.

**Why this form.** Stratification: one line per match-count band, income on x. If the gap were entirely matching, lines would be flat (within a band, matches are held roughly fixed). If lines slope down, the gap survives holding matches fixed. It's the visual version of controlling for a variable.

**Design choices.**
- *Sequential blues, light → dark with more matches.* Match bands are ordered, so an ordered colour ramp lets the reader see "darker = more matches = higher rate" without the legend.
- *The 0-match band is dropped.* It is 0% everywhere (no matches, no award possible), adds nothing.
- *Bands kept only if every cell has ≥5 students.*
- *Dotted line labeled $150K.*

**What it shows.** The two highest-match bands (8–10 and 11+, 48% of students with income) fall with income: 8–10 goes 35% → 15%, 11+ goes 45–47% → 19–27%. Paired with the separate fact that mean matches are flat across income (7.1–8.6), that is the selection-not-matching result. The decomposition table backs it: matching explains ~3 of the 15-point gap.

**What's wrong / what it doesn't show.** This is the figure I'd least want a client to see as is.
- *The title asserts a $150K cliff and draws a line at it.* That is the claim the 09-29 entry retired. The line should go.
- *Three of five lines don't show the effect.* 1–2 matches: 5%, 4%, 12%, 8%, 15% (rises). 3–4: 14%, 2%, 5%, 9%, 6% (no pattern). 5–7: 6%, 30%, 18%, 15%, 4% (a 24-point jump between adjacent bins, which no mechanism explains). The reader is asked to see a pattern in five lines and it appears in two.
- *The noisy lines are noisy because they're small.* 1–2 match cells have 13–26 students; the 95% interval on the 250K+ point (2 of 13) is about ±20 points. The 5–7 / <50K cell (3 of 48) is ±7. These lines are mostly sampling error drawn with the same weight as the 120-student cells.
- *The 11+ uptick at 250K+ (27%, n=33) is ±15 points.* Already flagged in the findings log; the figure still draws it as a rebound.
- *"Match count" treats all matches as equal.* A match to Halvey (667 students, one $900 award) counts the same as a match to a fund with 6 applicants. If richer students' matches are disproportionately to broad funds, holding count fixed doesn't hold *chances* fixed and some of the "selection" effect could still be matching. The match-level model with fund fixed effects (findings log open item 1) is the real test; this figure is the descriptive preview.
- *Categorical x with equal spacing.* <50K and 250K+ are open-ended; the axis implies equal steps that aren't.

**Verdict: fix before showing anyone.** Retitle to what the figure actually supports ("Among students with 8+ matches, award rate falls with income"). Remove the $150K line. Either show only the 8–10 and 11+ bands with confidence intervals, or collapse to two bands (≤7 vs 8+) so cells are large. Put the matches-flat-across-income fact in a small companion panel so the two-part argument is on one slide.

---

## 4. `e01_fund_need_vs_dollars.png` — which funds select on need?

**Question.** Is the income effect carried by a few funds with explicit need rules, or spread across all committees? (Findings log 09-29, next step 3: few funds → fund rules; diffuse → committee norms.)

**Why this form.** Scatter, one dot per fund. X = how much poorer a fund's winners are than its matched pool (ratio of medians; 1 = no difference, <1 = winners poorer). Y = dollars, so the reader sees whether the need-selective funds are the ones that matter financially. Size = number of awards.

**Design choices.**
- *Ratio of medians, not difference.* Funds' pools differ a lot in income level; a ratio compares "how selective" on a common scale. Median, not mean, because income is skewed and a single $1.8M report would swing a mean.
- *Log y.* Fund dollars range $2K to $420K.
- *Only funds with ≥3 awards.* Below that a "median winner" is one or two people.
- *Top 5 by dollars labeled.* The funds the client would ask about first.
- *Reference line at 1.*

**What it shows.** 25 of 32 funds (78%) sit left of 1. Becker is the visible exception at 1.4 (its pool is unusually poor, median $56K; its winners are less poor). Mary T. Cocaine, the largest need-selective fund by eye, sits at 0.56.

**What's wrong / what it doesn't show.**
- *No single fund's position is meaningful on its own.* I ran a permutation test: for each fund, draw random "winners" from its own matched pool (same number of winners) 2,000 times and take the 95% range of the ratio. The median width of that chance band is about 1.0, i.e. a fund with 3–5 winners can land anywhere from ~0.5 to ~1.5 by luck. **Only 3 of 32 funds fall outside their chance band**, all small. Mary T. Cocaine at 0.56 is inside its band. The 09-22 note calling it "most need-selective" isn't supported.
- *What is meaningful is the count.* If funds picked at random, about half would sit left of 1. 25 of 32 is unlikely by chance (sign test p ≈ 0.001 one-sided, 0.002 two-sided, though funds share students so they aren't fully independent). That's the real finding: **the income tilt is diffuse, small in each fund, consistent across most.** That points toward committee norms or shared rubric over a few funds with income rules, which is the opposite of what the figure's title invites the reader to look for.
- *The title asks "which funds" and the honest answer is "we can't tell individual funds apart."*
- *Winners are inside the pool.* The pool median includes the winners, which pulls the ratio toward 1. Minor with large pools, not with small ones.
- *The 78%-left result is partly the overall gradient.* If committees everywhere lean the same way, every fund shows it. That's consistent with the diffuse reading, not separate evidence for it.

**Verdict: rethink.** Retitle around the diffuse finding. Draw each fund's chance band as a horizontal bar (or sort funds and show ratio with bands, a forest plot) so the reader sees that individual positions are noise. Lead with the count (25 of 32 left of 1). Drop "which funds" from the language until there is a fund-fixed-effects model.

---

## 5. `e01_award_rate_by_matches.png` — matches drive awards; has that changed?

**Question.** For non-recipients (client Q1): what predicts getting nothing? And did the system get harder over 2022–26?

**Why this form.** Lines across ordered match bands, one per year. Lines (not bars) because x is ordered and the slope is the point.

**Design choices.**
- *Three of five years: 2022, 2024, 2026.* Chosen to keep the chart readable (five lines crossing is spaghetti) and span the period. The cost is that it's a selection: 2023 has the highest 11+ rate (75%, n=48) and would make the gap look larger; 2025 sits between 2024 and 2026.
- *All five years usable* because this uses only names, matches and awards, which exist every year.
- *Green/blue/orange.* Arbitrary; orange-as-2026 collides with orange-as-awarded in figure 1.

**What it shows.** Award rate climbs steeply with match count in every year (0% at zero matches, 40–60% at 11+). The 2022 line sits above 2024/2026 at every band from 3 matches up.

**What's wrong / what it doesn't show.**
- *The title is cut off at the right edge.* It reads "...wins less ofte".
- *The cross-year comparison is mostly mechanical.* Median matches per student went 4 → 5 → 7 → 8 → 7 while the number of winners stayed flat (172–193). If the same number of awards is spread over a population whose match counts doubled, the award rate within any fixed match band has to fall: "8–10 matches" was the top 17% of students in 2022 and the top half in 2024. It's grade inflation on the x-axis.
- *Test.* Rank students within their own year by match count and compare by fifth. Bottom 60%: no consistent decline (e.g. 20–40th percentile is 12% in 2022, 15% in 2024, 15% in 2026). 60–80th: flat at 26–29% every year. **Top 20%: 52–56% in 2022–23, 37–40% in 2024–26.** The real change is concentrated at the top: the most-matched students win less often than the most-matched students used to.
- *Why the top?* Candidate explanations to test: the newly broad funds (Halvey, Thomson, Jensen) add many low-odds matches, mostly to students who were already well matched; or awards became fewer and larger in 2025 so even well-matched students compete for fewer slots. Both are about what a "match" is worth, not about the students.
- *Counts all matches equally* (same Halvey caveat as figure 3).

- *It reads as a time series and isn't one.* x is match-count bins; year is only a colour. The points are joined by lines, which implies values between bins (a rate at "4.5 matches") and, with unequal bin widths (0 is one value, 5–7 three, 11+ open-ended) spaced equally, distorts every slope. Meanwhile the title's claim is about change over time, so time belongs on x.
- *It starts at 0 matches, which is 0% by construction.* An award is a row attached to a match; no match, nothing to win. That point is a tautology drawn like data, it pins every year's line to the same origin (the left-hand convergence is manufactured), and in 2024 it rests on one student (n = 37, 9, 1, 29, 53). The within-match income chart already dropped the 0 band for this reason; this one didn't. The zero-match students matter for Q1 (53 in 2026, 22 of them out of state) but as a count, not a rate on a curve.
- *The y-axis starting at 0 is correct* for a rate and stays.

**Verdict: fix.** Change x to within-year percentile of matches (or show both), and retitle to the top-fifth finding. Shorten the title so it fits. If raw counts stay, say in the subtitle that median matches roughly doubled over the period.

---

## 6. `e02_town_matches_vs_rate.png` — geography

**Question.** Worcester students win at 31% vs 5–25% in suburbs. Is that because they're preferred at selection, or because they're matched to more funds?

**Why this form.** Scatter, one dot per town: x = mean matches, y = award rate. If geography works through matching, towns line up along a rising trend. Size = applicants, so the reader sees that Worcester is one large town, not a cluster.

**Design choices.**
- *Towns with ≥20 applicants (20 towns).* Small-cell rule ×4; a town rate on fewer students is mostly noise.
- *Labels: 8 largest towns + 3 highest award rates.* Largest because the client knows them; highest because they're the visible outliers.
- *Marker area scales with applicants* (12 + n/4), so Worcester (408) dominates visually, matching its share of the data.

**What it shows.** A rising trend: about +3 points of award rate per additional mean match. Worcester sits far right on matches (11.5 vs 5–9.6 elsewhere) with a rate roughly on the trend. The companion logit (`e02_logit_town_controls.csv`) shows that conditional on matches, the Worcester dummy is negative (OR 0.59): if anything Worcester students do slightly worse per match.

**What's wrong / what it doesn't show.**
- *"Mostly tracks" overstates the fit.* The correlation across towns is 0.49 (about a quarter of the variance), and it's the same without Worcester (0.48), so Worcester isn't driving it, but there's a lot of scatter. "Tracks" or "rises with" is honest; "mostly" isn't.
- *The outliers were labeled because they were outliers.* Picking the top 3 of 20 by award rate selects on the outcome. Smallest towns have the widest noise, so the extremes are where small towns end up by chance. I tested it: against the fitted line, Dudley (12 of 27, expected ~16%) and Douglas (10 of 23, expected ~16%) have tail probabilities of 0.0005 and 0.001; even after correcting for having looked at 20 towns, both stand. Spencer (9 of 22, p = 0.03) does not survive the correction. So: two real outliers, one probable noise. The findings-log hypothesis (town-restricted funds with small pools) still needs the fund eligibility list from the client.
- *Town is self-reported residence, not school.* A student can live in one town and attend school in another; any fund restricted by school would show up blurred here. School-level repeat is findings-log next step 3.
- *Pooling 2025–26 hides any change.* Fine given two near-identical years.
- *Doesn't show income.* Worcester's median AGI is $74K vs $150–200K for most suburbs, so town and income are tangled. The 09-22 check that the income effect is the same inside and outside Worcester is what separates them; it isn't on this chart.

**Verdict: keep, soften the title, label Dudley and Douglas as outliers and drop Spencer's label (or label all towns).**

---

## What's not a figure yet but should be

- ~~Matches flat across income~~ and ~~award rate on the 25K grid~~: now the two panels of figure 2.
- **Cleaning sensitivity** (`e04_agi_or_by_cleaning_choice.csv`). A forest plot of the odds ratio under each cleaning choice would show the client in one picture that the result isn't an artifact of our choices.

## Summary of actions

| figure | verdict | main change |
|---|---|---|
| 1 AGI distribution | keep | bins from $1K; label medians; consider ECDF |
| 2 rate by AGI bin | rethink | 25K grid or smooth curve, pooled years, intervals |
| 3 within-match | fix first | drop $150K line and title; only well-populated bands; intervals |
| 4 fund need | rethink | chance bands; lead with 25 of 32; retitle to "diffuse" |
| 5 rate by matches | fix | within-year percentile; retitle to top-fifth decline; title fits |
| 6 town | keep | "rises with," not "mostly tracks"; label only real outliers |
| all | — | one meaning per colour; error bars or n on every rate |
