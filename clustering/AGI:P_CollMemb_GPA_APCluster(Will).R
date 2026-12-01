# =============================================================================
# Clustering scholarship applicants and comparing award outcomes by cluster
# =============================================================================
#
# What this script does:
#   1. Builds clustering variables that describe each student's financial
#      need and academic strength
#   2. Groups students into clusters using PAM (partitioning around medoids)
#   3. Checks that the clusters are reasonable
#   4. Describes what each cluster looks like
#   5. Compares award rates and scholarship dollars across clusters
#
# Before running:
#   - `individual_data` must already exist. It comes from the restructuring
#     script (one row per student), INCLUDING the fix that keeps repeated
#     award amounts in `amount_awarded`.
#   - Run this script from top to bottom. Re-running only part of it can
#     leave cluster labels attached to the wrong students.
# =============================================================================


# -----------------------------------------------------------------------------
# 0. Load packages
# -----------------------------------------------------------------------------
library(dplyr)    # data manipulation: mutate, filter, group_by, summarise
library(cluster)  # pam() for clustering
library(ggplot2)  # plots


# -----------------------------------------------------------------------------
# 1. Build the variables
# -----------------------------------------------------------------------------
# Clustering variables (used to FORM the clusters):
#   log_agi_pp      - financial need: income per household member. Dividing by
#                     household size makes families of different sizes
#                     comparable; the log stops a few very high incomes from
#                     dominating.
#   college_members - household members in college, capped at 3 so the few
#                     households with 5-7 don't act as extreme outliers.
#   gpa             - academic strength.
#   ap_courses      - academic rigor (number of AP courses).
#
# Outcome and description variables (NOT used to form the clusters; used
# afterward to describe and compare them):
#   ever_awarded              - did the student win at least one award?
#   total_awarded_per_student - total scholarship dollars across all awards
#   public_benefits_any       - does the household receive any public benefits?
#
# Awards are deliberately kept out of the clustering. Comparing award rates
# across clusters only means something if awards didn't help form the clusters.

analysis_data <- individual_data %>%
  mutate(
    # Clustering variables
    gpa             = na_if(as.numeric(gpa_raw), 0),  # GPA of 0 = missing
    ap_courses      = as.numeric(ap),
    agi_per_person  = pmax(agi, 0) / household_size,  # negative AGI set to 0
    log_agi_pp      = log1p(agi_per_person),           # log(1 + x) handles 0 safely
    college_members = pmin(household_members_in_college, 3),
    
    # Outcome: TRUE if any of the student's applications was awarded
    ever_awarded = grepl("TRUE", awarded),
    
    # Outcome: total dollars. amount_awarded holds amounts like "1000; 500",
    # so split on ";", convert to numbers, and add them up. Students with no
    # awards get 0.
    total_awarded_per_student = sapply(
      strsplit(amount_awarded, ";"),
      function(x) sum(as.numeric(trimws(x)), na.rm = TRUE)
    ),
    
    # Description: works whether public_benefits holds the original answers
    # ("None of the Above", ...) or was already recoded to "Yes"/"No"
    public_benefits_any = case_when(
      is.na(public_benefits) ~ NA,
      public_benefits %in% c("None of the Above", "No") ~ FALSE,
      TRUE ~ TRUE
    )
  )


# -----------------------------------------------------------------------------
# 2. Keep students with complete clustering data
# -----------------------------------------------------------------------------
# PAM can't handle missing values, so keep only students who have all four
# clustering variables. Also drop GPAs above 5, which are on a different
# scale (e.g. 0-100) and would distort the clusters.

profile_data <- analysis_data %>%
  filter(
    complete.cases(log_agi_pp, college_members, gpa, ap_courses),
    gpa <= 5
  )

# How many students were kept vs. dropped
cat("Students in individual_data:", nrow(analysis_data), "\n")
cat("Students used for clustering:", nrow(profile_data), "\n")
cat("Students dropped:", nrow(analysis_data) - nrow(profile_data), "\n")

# Check whether dropped students differ in award rate. If the rates are very
# different, the clusters may not represent all applicants.
analysis_data %>%
  mutate(included = paste(fake_first, fake_last) %in%
           paste(profile_data$fake_first, profile_data$fake_last)) %>%
  group_by(included) %>%
  summarise(students = n(), award_rate = mean(ever_awarded) * 100)


# -----------------------------------------------------------------------------
# 3. Scale the clustering variables
# -----------------------------------------------------------------------------
# The variables use very different units (log dollars, counts, GPA points).
# scale() converts each one to standard deviations from its mean, so every
# variable counts equally when measuring how different two students are.

scaled <- profile_data %>%
  select(log_agi_pp, college_members, gpa, ap_courses) %>%
  scale()


# -----------------------------------------------------------------------------
# 4. Choose the number of clusters
# -----------------------------------------------------------------------------
# Silhouette width measures how well each student fits their own cluster
# compared with the next-closest one (from -1 to 1; higher is better).
# Rule of thumb: 0.26-0.50 = weak but real structure, 0.51-0.70 = reasonable,
# above 0.70 = strong.

silhouette_results <- data.frame(
  k = 2:6,
  avg_silhouette = sapply(2:6, function(k) pam(scaled, k = k)$silinfo$avg.width)
)
silhouette_results

# Results were similar across k = 2-6 (about 0.31-0.36), so k = 3 is chosen
# for interpretability: it gives three distinct, explainable profiles.


# -----------------------------------------------------------------------------
# 5. Run the final clustering
# -----------------------------------------------------------------------------
# PAM picks k actual students as cluster "centers" (medoids) and assigns
# everyone else to the closest one. It's less sensitive to outliers than
# k-means. With a numeric matrix, pam() uses Euclidean distance.

final_k <- 3
final_pam <- pam(scaled, k = final_k)

# Attach each student's cluster. profile_data and scaled have the same rows
# in the same order, so labels line up correctly.
profile_data$cluster <- factor(final_pam$clustering)

# Safety check: stops with an error if the counts don't match
stopifnot(nrow(profile_data) == length(final_pam$clustering))


# -----------------------------------------------------------------------------
# 6. Check that no single variable decides the clusters
# -----------------------------------------------------------------------------
# Earlier versions split perfectly on one variable (public benefits, then
# household members in college). Cross-tab clusters against each input; if
# one table shows a perfect split, that variable is dominating.

table(cluster = profile_data$cluster, college_members = profile_data$college_members)

# For continuous variables, compare ranges across clusters. Heavy overlap is
# fine; completely separate ranges on one variable is a warning sign.
profile_data %>%
  group_by(cluster) %>%
  summarise(
    gpa_min = min(gpa), gpa_max = max(gpa),
    agi_pp_min = min(agi_per_person), agi_pp_max = max(agi_per_person),
    .groups = "drop"
  )


# -----------------------------------------------------------------------------
# 7. Describe each cluster
# -----------------------------------------------------------------------------
# Profile table: medians or means of the clustering variables, plus public
# benefits as a check on financial need. Use this to give each cluster a
# plain-language name (e.g. "Lower income, lower GPA").

cluster_profiles <- profile_data %>%
  group_by(cluster) %>%
  summarise(
    students             = n(),
    median_agi_pp        = median(agi_per_person),
    mean_college_members = mean(college_members),
    median_gpa           = median(gpa),
    mean_ap              = mean(ap_courses),
    pct_public_benefits  = mean(public_benefits_any, na.rm = TRUE) * 100,
    .groups = "drop"
  )
cluster_profiles


# -----------------------------------------------------------------------------
# 8. Award outcomes by cluster
# -----------------------------------------------------------------------------
# award_rate          - % of students in the cluster who won at least one award
# recipients          - number of students who won
# mean_per_student    - average dollars across ALL students (non-winners = $0);
#                       combines how often and how much students win
# mean_per_recipient  - average dollars among winners only; how much winners get
# total_dollars       - total scholarship dollars going to the cluster
# pct_of_all_dollars  - the cluster's share of all scholarship dollars

cluster_awards <- profile_data %>%
  group_by(cluster) %>%
  summarise(
    students           = n(),
    recipients         = sum(ever_awarded),
    award_rate         = mean(ever_awarded) * 100,
    mean_per_student   = mean(total_awarded_per_student),
    mean_per_recipient = mean(total_awarded_per_student[ever_awarded]),
    total_dollars      = sum(total_awarded_per_student),
    .groups = "drop"
  ) %>%
  mutate(
    pct_of_students    = students / sum(students) * 100,
    pct_of_all_dollars = total_dollars / sum(total_dollars) * 100
  )
cluster_awards

# Comparing pct_of_students with pct_of_all_dollars shows whether a cluster
# gets more or less than its "fair share" of scholarship money.


# -----------------------------------------------------------------------------
# 9. Statistical tests
# -----------------------------------------------------------------------------

# 9a. Do award RATES differ across clusters?
# Chi-squared test: p < 0.05 means the rates are not all the same.
chisq.test(table(profile_data$cluster, profile_data$ever_awarded))

# Which pairs of clusters differ? (p-values adjusted for multiple comparisons)
# Note: the table must have FALSE/TRUE columns; prop.test compares the first
# column's proportion, which is the same comparison either way.
pairwise.prop.test(table(profile_data$cluster, profile_data$ever_awarded))

# 9b. Do scholarship DOLLARS differ across clusters?
# Dollar amounts are very skewed (most students get $0), so use rank-based
# tests instead of comparing means directly.
# Kruskal-Wallis: p < 0.05 means at least one cluster differs.
kruskal.test(total_awarded_per_student ~ cluster, data = profile_data)

# Which pairs differ?
pairwise.wilcox.test(profile_data$total_awarded_per_student,
                     profile_data$cluster,
                     p.adjust.method = "holm")


# -----------------------------------------------------------------------------
# 10. Plots
# -----------------------------------------------------------------------------
# Tip: once you've named the clusters from the profile table, relabel them so
# the plots are readable, e.g.:
#   cluster_awards$cluster <- factor(cluster_awards$cluster, labels = c(
#     "Higher income, strong academics",
#     "Lower income, lower academics",
#     "Multiple in college, strong academics"))
# Check the order against cluster_profiles first; cluster numbers can change
# if the data changes.

# Award rate by cluster
ggplot(cluster_awards, aes(x = cluster, y = award_rate)) +
  geom_col() +
  geom_text(aes(label = paste0(round(award_rate, 1), "%")), vjust = -0.5) +
  labs(
    title = "Scholarship Award Rate by Applicant Profile",
    x = "Cluster",
    y = "Award Rate (%)"
  ) +
  theme_minimal()

# Average scholarship dollars per student by cluster
ggplot(cluster_awards, aes(x = cluster, y = mean_per_student)) +
  geom_col() +
  geom_text(aes(label = scales::dollar(round(mean_per_student))), vjust = -0.5) +
  labs(
    title = "Average Scholarship Dollars per Student by Applicant Profile",
    x = "Cluster",
    y = "Average Scholarship per Student ($)"
  ) +
  scale_y_continuous(labels = scales::dollar) +
  theme_minimal()


# -----------------------------------------------------------------------------
# 11. Robustness check: cluster without AP courses
# -----------------------------------------------------------------------------
# About 9% of students are missing AP data and were excluded above. Blanks
# can't be treated as 0, since many students entered 0 explicitly. To check
# that excluding them didn't drive the results, re-cluster on the other three
# variables (which brings most of them back) and compare award patterns.
# If the same profiles and award ranking appear, the main findings hold.

check_data <- analysis_data %>%
  filter(complete.cases(log_agi_pp, college_members, gpa), gpa <= 5)

check_pam <- pam(
  scale(check_data %>% select(log_agi_pp, college_members, gpa)),
  k = 3
)

check_data %>%
  mutate(cluster = factor(check_pam$clustering)) %>%
  group_by(cluster) %>%
  summarise(
    students             = n(),
    median_agi_pp        = median(agi_per_person),
    mean_college_members = mean(college_members),
    median_gpa           = median(gpa),
    award_rate           = mean(ever_awarded) * 100,
    mean_per_student     = mean(total_awarded_per_student),
    .groups = "drop"
  )

## Possible write-up structure
## Question: do awards reach students with the most financial need?
##  Data and methods, including the checks you ran.
## The three profiles, using the profile table.
## Award outcomes, with the two plots and the tests.
## Robustness check.
## Limitations.
## What it means: financial need alone doesn't predict awards; 
## academic strength plays a large role, and lower-income students with 
## weaker academics may be falling through the gaps.
