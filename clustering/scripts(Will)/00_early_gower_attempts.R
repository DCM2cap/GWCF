# =============================================================================
# 00_early_gower_attempts.R
# Early clustering attempts, kept for Appendix C. NOT run by the report.
#
# Both attempts used Gower distance + PAM on financial variables only.
# Attempt 1 split exactly on household members in college (0-1 vs 2+).
# Attempt 2 (adding public benefits) split entirely on public benefits.
# These results led to the scaled, need + academics approach in
# 02_pam_profiles.R and the financial-only k-means in 03_kmeans_financial.R.
# =============================================================================

library(dplyr)
library(cluster)


# -----------------------------------------------------------------------------
# Attempt 1: AGI, household size, household members in college
# -----------------------------------------------------------------------------

cluster_vars <- individual_data %>%
  select(
    agi,
    household_size,
    household_members_in_college
  )

## Remove rows with missing values
cluster_complete <- cluster_vars %>%
  filter(complete.cases(.))

## Calculate gower distances to see how different students are from each other
# across the selected variables
gower_dist <- daisy(
  cluster_complete,
  metric = "gower"
)

# Test different numbers of clusters
silhouette_results <- sapply(2:6, function(k) {
  pam_fit <- pam(gower_dist, k = k, diss = TRUE)
  pam_fit$silinfo$avg.width
})

# Use 2 clusters as it has the highest silhouette scores
final_pam <- pam(
  gower_dist,
  k = 2,
  diss = TRUE
)

# Attach cluster assignments to dataframe
clustered_students <- cluster_complete %>%
  mutate(
    cluster = factor(final_pam$clustering)
  )

# Result: clusters split exactly on household members in college
# (cluster 1 = 0-1 members, cluster 2 = 2+), and log-transforming AGI
# did not move a single student.


# -----------------------------------------------------------------------------
# Attempt 2: adding public benefits
# -----------------------------------------------------------------------------

# Make public benefits binary. Either yes or no. Assign no if the response
# is "None of the Above"
attempt2_data <- individual_data %>%
  mutate(
    public_benefits = case_when(
      is.na(public_benefits) ~ NA_character_,
      public_benefits == "None of the Above" ~ "No",
      TRUE ~ "Yes"
    )
  )

# Select variables to use as clustering features
cluster_vars <- attempt2_data %>%
  select(
    agi,
    household_size,
    household_members_in_college,
    public_benefits
  )

# Remove rows with missing values for initial analysis
cluster_complete <- cluster_vars %>%
  filter(complete.cases(.))

# Lets R know that public benefits is categorical with two possible
# categories.
cluster_distance_data <- cluster_complete %>%
  mutate(
    public_benefits = factor(public_benefits, levels = c("No", "Yes"))
  )

# This calculates dissimilarity between students using all four variables.
gower_dist <- daisy(cluster_distance_data, metric = "gower")

# Test 2-6 clusters to see average silhouette widths for each
silhouette_results <- sapply(2:6, function(k) {
  pam_fit <- pam(gower_dist, k = k, diss = TRUE)
  pam_fit$silinfo$avg.width
})

# Run with 2 clusters since its silhouette is .8 compared to .5 and lower
# for 3+ clusters.
final_pam <- pam(gower_dist, k = 2, diss = TRUE)

clustered_students <- cluster_complete %>%
  mutate(cluster = factor(final_pam$clustering))

# Result: public benefits completely describes the cluster variation.