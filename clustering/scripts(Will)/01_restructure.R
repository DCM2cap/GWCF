# =============================================================================
# 01_restructure.R
# Convert the application-level dataset (one row per application) into an
# individual-level dataset (one row per student).
#
# Input:  clustering_ready_data  (loaded in report.qmd before this runs)
# Output: individual_data
# =============================================================================

# Load dplyr, which provides functions for manipulating data
library(dplyr)

# Define a function that returns the first non-missing value from a variable
# for a given student
first_nonmissing <- function(x) {
  
  # Remove values that are NA or empty
  x <- x[!is.na(x) & x != ""]
  
  # If no valid values remain, return NA; otherwise return first value
  if (length(x) == 0) NA else x[1]
}

# Creates a function that consolidates all unique non-missing values into
# a string for each student to keep info from multiple application records
# by combining it into a single cell for each student
collapse_values <- function(x) {
  x <- unique(x[!is.na(x) & x != ""])
  if (length(x) == 0) NA_character_ else paste(x, collapse = "; ")
}

# Application-level variables
app_cols <- c(
  "Process Name",
  "sub_status",
  "Request Status",
  "amount_awarded",
  "year",
  "row_num",
  "applicant_id",
  "awarded"
)

# This defines which variables contain information specific to an application
# rather than general info of an individual
app_cols <- intersect(app_cols, names(clustering_ready_data))

# This automatically identifies all the remaining variables that describe the
# student rather than an individual application.
student_cols <- setdiff(
  names(clustering_ready_data),
  c(app_cols, "fake_first", "fake_last")
)

# This is the main transformation that converts the application-level
# dataset into an individual-level dataset.
individual_data <- clustering_ready_data %>%
  group_by(fake_first, fake_last) %>%
  summarise(
    # Keep all other student-level variables
    across(all_of(student_cols), first_nonmissing),
    
    # Consolidate application-level variables
    across(all_of(app_cols), collapse_values),
    
    # Create application summaries
    total_applications = n(),
    
    years_applied = collapse_values(year),
    
    .groups = "drop"
  )

# This creates a separate dataset specifically summarizing each student's
# application history across years.
repeat_summary <- clustering_ready_data %>%
  group_by(fake_first, fake_last) %>%
  summarise(
    total_applications = n(),
    
    years_applied = paste(
      sort(unique(year[!is.na(year)])),
      collapse = ", "
    ),
    
    first_application_year = min(year, na.rm = TRUE),
    
    last_application_year = max(year, na.rm = TRUE),
    
    repeat_applicant = n_distinct(year[!is.na(year)]) > 1,
    
    .groups = "drop"
  )

# This adds the repeat-applicant summary variables from repeat_summary
# into the already-restructured individual-level dataset.
individual_data <- individual_data %>%
  select(-any_of(c(
    "total_applications",
    "years_applied",
    "first_application_year",
    "last_application_year",
    "repeat_applicant"
  ))) %>%
  left_join(
    repeat_summary,
    by = c("fake_first", "fake_last")
  )

# Fix amount_awarded so repeated award amounts aren't dropped
# (collapse_values() removes duplicates, so two $1,000 awards became one)
amount_fix <- clustering_ready_data %>%
  group_by(fake_first, fake_last) %>%
  summarise(
    amount_awarded = {
      x <- amount_awarded[!is.na(amount_awarded) & amount_awarded != ""]
      if (length(x) == 0) NA_character_ else paste(x, collapse = "; ")
    },
    .groups = "drop"
  )

individual_data <- individual_data %>%
  select(-amount_awarded) %>%
  left_join(amount_fix, by = c("fake_first", "fake_last"))