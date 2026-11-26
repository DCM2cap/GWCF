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

# Create table to see the characteristics for each cluster
cluster_profiles <- clustered_students %>%
  group_by(cluster) %>%
  summarise(
    students = n(),
    mean_agi = mean(agi),
    median_agi = median(agi),
    mean_household_size = mean(household_size),
    median_household_size = median(household_size),
    mean_college_members = mean(household_members_in_college),
    median_college_members = median(household_members_in_college),
    .groups = "drop"
  )

# Add awarded and amount awarded to clustered dataframe 
clustered_students_full <- individual_data %>%
  select(
    fake_first,
    fake_last,
    agi,
    household_size,
    household_members_in_college,
    awarded,
    amount_awarded
  ) %>%
  filter(
    complete.cases(
      agi,
      household_size,
      household_members_in_college
    )
  ) %>%
  mutate(
    cluster = factor(final_pam$clustering)
  )

# Add variable to see if student was ever awarded
clustered_students_full <- clustered_students_full %>%
  mutate(
    ever_awarded = case_when(
      is.na(awarded) ~ NA,
      grepl("TRUE", awarded) ~ TRUE,
      grepl("FALSE", awarded) ~ FALSE
    )
  )


# Create total awarded per student variable
library(dplyr)
library(stringr)

clustered_students_full <- clustered_students_full %>%
  mutate(
    total_awarded_per_student = sapply(
      str_split(amount_awarded, ";"),
      function(x) {
        x <- trimws(x)
        x <- as.numeric(x)
        sum(x, na.rm = TRUE)
      }
    )
  )


## Convert semi-colon seperateed amounts into student-level total
clustered_students_full <- clustered_students_full %>%
  mutate(
    total_awarded_per_student = sapply(
      str_split(amount_awarded, ";"),
      function(x) {
        x <- trimws(x)
        x <- as.numeric(x)
        sum(x, na.rm = TRUE)
      }
    )
  )

# Calculate outcomes by cluster
cluster_award_summary <- clustered_students_full %>%
  group_by(cluster) %>%
  summarise(
    students = n(),
    
    award_rate = mean(ever_awarded, na.rm = TRUE) * 100,
    
    mean_scholarship_per_student =
      mean(total_awarded_per_student, na.rm = TRUE),
    
    mean_scholarship_recipients =
      mean(total_awarded_per_student[ever_awarded == TRUE], na.rm = TRUE),
    
    total_scholarship =
      sum(total_awarded_per_student, na.rm = TRUE),
    
    .groups = "drop"
  )

## Create plots to visualize award rate
library(ggplot2)

ggplot(cluster_award_summary, aes(x = cluster, y = award_rate)) +
  geom_col() +
  labs(
    title = "Scholarship Award Rate by Financial Cluster",
    x = "Financial Cluster",
    y = "Award Rate (%)"
  ) +
  theme_minimal()

# Visualize dollars per student
ggplot(cluster_award_summary,
       aes(x = cluster, y = mean_scholarship_per_student)) +
  geom_col() +
  labs(
    title = "Average Scholarship Dollars per Student by Cluster",
    x = "Financial Cluster",
    y = "Average Scholarship per Student ($)"
  ) +
  scale_y_continuous(labels = scales::dollar) +
  theme_minimal()

# Cluster summary table 
cluster_characteristics <- clustered_students %>%
  group_by(cluster) %>%
  summarise(
    students = n(),
    mean_agi = mean(agi, na.rm = TRUE),
    median_agi = median(agi, na.rm = TRUE),
    mean_household_size = mean(household_size, na.rm = TRUE),
    median_household_size = median(household_size, na.rm = TRUE),
    mean_college_members = mean(household_members_in_college, na.rm = TRUE),
    median_college_members = median(household_members_in_college, na.rm = TRUE),
    .groups = "drop"
  )

cluster_characteristics