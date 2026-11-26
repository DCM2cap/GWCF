# Load packages used in the clustering analysis
library(dplyr)
library(cluster)


# Make public benefits binary. Either yes or no. Assign no if the response
# is "None of the Above"
individual_data <- individual_data %>%
  mutate(
    public_benefits = case_when(
      is.na(public_benefits) ~ NA_character_,
      public_benefits == "None of the Above" ~ "No",
      TRUE ~ "Yes"
    )
  )

# Select variables to use as clustering features
# I am using these ones to test financial need and socioeconomic 
# characteristics.
cluster_vars <- individual_data %>%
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

# This calculates dissimilaroty between students using all four variables. 
gower_dist <- daisy(cluster_distance_data, metric = "gower")



# Test 2-6 clusters to see average solhouette widths for each
silhouette_results <- sapply(2:6, function(k) {
  pam_fit <- pam(gower_dist, k = k, diss = TRUE)
  pam_fit$silinfo$avg.width
})

# Run with 2 clusters since its silhouette is .8 compared to .5 and lower 
# for 3+ clusters. 
final_pam <- pam(gower_dist, k = 2, diss = TRUE)

# Creates clustered students dataframe which has 4 variables and which 
# cluster each student is in. 
clustered_students <- cluster_complete %>%
  mutate(cluster = factor(final_pam$clustering))

## Public Benefits completely describe the cluster variation