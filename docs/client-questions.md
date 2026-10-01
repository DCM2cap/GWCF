# Questions for GWCF (client)

Grouped by what they unlock. Italic line under each = why we're asking (internal, not for the client). Revised 2026-10-01 after the cleaning audit: questions the data answered are at the bottom, with what we found.

## For the GPA callback (voicemail left 2026-10-01)

1. Is GPA typed in by the student, or supplied by the school? Does the form say whether to enter weighted or unweighted, and on what scale?
   *36 of 37 large schools have applicants on both sides of 4.0, so the choice is being made student by student.*
2. At several schools most applicants report exactly 4.00: Nipmuc 76%, Narragansett 75%, David Prouty 69%, Blackstone Valley 67%, Sutton 55%. Do these schools grade on a 100-point scale, with students converting to "4.0"? Is there a cap on the field?
   *208 of 1,528 seniors report exactly 4.00. At those schools GPA cannot rank applicants at all, whatever we do with scales.*
3. Do evaluators see the GPA the student typed, or a transcript? If a transcript, the typed GPA is not what decisions are based on.
   *Decides whether GPA in our data is the merit signal the committee used or a noisy copy of it.*
4. For college-student applicants, is the GPA field their college GPA?
   *155 college students have a mean of 3.61 and almost none above 4.0, so we have assumed yes.*
5. While you have them: is household income verified (FAFSA, tax return) or self-reported, and do evaluators see it?
   *The income finding rests on this field. 40 zeros, 14 values under $1,000, 27 between $1,000 and $10,000, and one student who submitted twice with $510,000 and $300,000.*

## Priority for the income question

6. Who decides awards and how? One committee per fund or central? Is there a rubric weighing need against merit?
   *Income acts after matching (09-29 finding). Is that written policy or accumulated judgment?*
7. What does the 2026 status "Evaluations Assigned" mean? 351 fund applications across 103 funds have it and no award, three or four per fund. Is that a shortlist sent to reviewers?
   *If yes, 2026 has an observable middle stage and we can ask where income enters: shortlist or final pick.*
8. How does a student get matched to a scholarship? Automatic from application answers, staff review, or both? Can students add or remove matches themselves?
   *Decides whether `n_matched` measures eligibility or student choice.*
9. Some funds are matched to nearly everyone in one year and almost no one in another (Halvey: 667 students in 2026, none in 2025; Robert Thomson: 1 a year, then 345; Harold R. Jensen: 485 in 2025, 139 in 2026). Did eligibility rules change, or how matching is run?
   *These funds dominate the match count.*
10. Can you share each fund's eligibility criteria (geographic restriction, income cap, required school or field, HS senior vs college student)?
    *Explains the Worcester matching advantage; tests whether any fund has an income rule.*

## Data mechanics

11. Becker Scholarship 2026 awards ($104K, $80K, $68K): single-year or multi-year commitments recorded up front? Same for any award over $20K.
    *31% of 2026 dollars.*
12. "Household members currently in college": does the form say whether to include the applicant?
    *231 seniors answer 0 and 897 answer 1. Unusable for a need adjustment until we know.*
13. The 2025 export has no zip codes and no typed high-school name for students who chose "Other" (37 students). Both are present in 2026. Not collected in 2025, or not exported?
    *Zip-level comparison to census income is 2026 only without it.*
14. 2022, 2023 and 2024 files have no applicant fields at all. Not collected, or not exported?
    *Would more than double the demographic sample.*
15. In 2022–24, about 45 students a year have a single awarded scholarship and no general application (mostly Middlesex Savings Charitable Foundation). Were those awarded through a separate process? Did that stop in 2025, or are those awards missing from the 2025–26 exports?
    *If missing, 2025–26 dollar totals are understated relative to earlier years.*
16. In 2026, 158 fund-specific applications are in "Application Draft" for students who submitted the general application. Do some funds require a supplemental application the student must finish?
    *We exclude these from matches. If the student was still considered, they should count.*
17. Four awards in 2022–24 have an amount of $0. Declined, forfeited, or paid outside the system?
18. Could a future export include an anonymous applicant ID?
    *One confirmed name collision; six resubmissions; matches for the collided pair cannot be separated.*
19. Are fake names consistent for the same real person across years?
    *The data says yes (116 cross-year matches vs 9 expected by chance; fields agree). Confirming lets us say so.*
20. What does `Submission Status` record (the "Submitted; Assigned; Complete" list)?
21. Funds named "NEXT AWARD 2029" / "AWARD AGAIN in 2027": are students still matched in off years, and do those count as applications?
    *149 rows.*

## What they'd act on

22. For students who apply and get nothing, what would you want to be able to do — change fund criteria, advise donors, change outreach, change the rubric?
23. Is there a target for who the money should reach (income band, geography, first-gen)?
24. Is the current applicant pool the pool you want? Median reported household income is $140,000.
    *Reframes client question 1 as "who never applies."*
25. Any policy changes since 2022 — matching rules, award sizes, number of funds? Matches per student jump in 2024; awards become fewer and larger in 2025.
26. Anything you already believe about the data that you'd like confirmed or challenged?

## Answered from the data (worth telling them)

- **The 2024 export contains 253 rows from other years**: 129 general applications from the 2025 cycle, 123 rows of three funds labeled 2025 (Carrick, Burgholzer, Hugo), and one 2023 award. All are exact copies of rows in the right year's file. We removed them. They may want to check how that export was filtered.
- **The 2026 cycle is complete in the export**: 120 of 124 funds have made an award.
- **Renewals are rare**: about six awards a year go to the same person at the same fund as the year before.
