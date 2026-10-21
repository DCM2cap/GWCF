# ============================================================
# SCHOLARSHIP DISTANCE ANALYSIS
# MAIN RESULTS TABLE + BUBBLE CHART ONLY
# ============================================================


# ============================================================
# 1. INSTALL AND LOAD PACKAGES
# ============================================================

# packages <- c(
#   "dplyr",
#   "stringr",
#   "geosphere",
#   "fixest",
#   "ggplot2",
#   "tibble"
# )
# 
# missing_packages <- setdiff(
#   packages,
#   rownames(installed.packages())
# )
# 
# if (length(missing_packages) > 0) {
#   install.packages(missing_packages)
# }

library(dplyr)
library(stringr)
library(geosphere)
library(fixest)
library(ggplot2)
library(tibble)


# ============================================================
# 2. LOAD CLEANED STUDENT DATA
# ============================================================

cat("Select your cleaned student CSV or RDS file.\n")

student_file <- file.choose()

if (grepl("\\.rds$", student_file, ignore.case = TRUE)) {
  
  NewestStudentClean <- readRDS(student_file)
  
} else if (grepl("\\.csv$", student_file, ignore.case = TRUE)) {
  
  NewestStudentClean <- read.csv(
    student_file,
    check.names = FALSE,
    stringsAsFactors = FALSE
  )
  
} else {
  
  stop("Please select a CSV or RDS file.")
  
}

required_columns <- c(
  "high_school_name",
  "state_of_residence",
  "any_award",
  "total_awarded"
)

missing_columns <- setdiff(
  required_columns,
  names(NewestStudentClean)
)

if (length(missing_columns) > 0) {
  stop(
    "Missing columns: ",
    paste(missing_columns, collapse = ", ")
  )
}

cat("Original applicants:", nrow(NewestStudentClean), "\n")


# ============================================================
# 3. LOAD SCHOOL COORDINATES
# ============================================================

cat("Select schools_geo_complete.rds.\n")

school_file <- file.choose()

schools_geo <- readRDS(school_file)

required_school_columns <- c(
  "high_school_clean",
  "state_of_residence",
  "school_lat",
  "school_lon"
)

if (!all(required_school_columns %in% names(schools_geo))) {
  stop("School coordinate file is missing required columns.")
}

schools_geo <- schools_geo %>%
  mutate(
    high_school_clean = str_squish(
      as.character(high_school_clean)
    ),
    state_of_residence = str_squish(
      as.character(state_of_residence)
    ),
    school_lat = as.numeric(school_lat),
    school_lon = as.numeric(school_lon)
  )

if (anyDuplicated(
  schools_geo[c("high_school_clean", "state_of_residence")]
) > 0) {
  stop("Duplicate school/state combinations found.")
}


# ============================================================
# 4. APPLY KNOWN COORDINATE CORRECTIONS
# ============================================================

coordinate_fixes <- tibble(
  high_school_clean = c(
    "Worcester Academy",
    "Clinton Senior High School"
  ),
  state_of_residence = c(
    "Not Listed Here",
    "New York"
  ),
  corrected_lat = c(
    42.2508169,
    43.050774
  ),
  corrected_lon = c(
    -71.7909834,
    -75.381455
  )
)

schools_geo <- schools_geo %>%
  left_join(
    coordinate_fixes,
    by = c("high_school_clean", "state_of_residence")
  ) %>%
  mutate(
    school_lat = coalesce(corrected_lat, school_lat),
    school_lon = coalesce(corrected_lon, school_lon)
  ) %>%
  select(-corrected_lat, -corrected_lon)


# ============================================================
# 5. CALCULATE DISTANCE FROM WORCESTER
# ============================================================

city_lat <- 42.2618
city_lon <- -71.7981

schools_success <- schools_geo %>%
  filter(
    !is.na(school_lat),
    !is.na(school_lon),
    !is.na(high_school_clean),
    !str_to_lower(high_school_clean) %in%
      c("", "other", "homeschooled")
  ) %>%
  mutate(
    distance_miles = geosphere::distHaversine(
      cbind(school_lon, school_lat),
      c(city_lon, city_lat)
    ) / 1609.344
  )


# ============================================================
# 6. CONVERT AWARD VARIABLE
# ============================================================

# Handles TRUE/FALSE, 1/0, and Yes/No.
# Also handles factors converted to text.

convert_award <- function(x) {
  
  values <- str_to_lower(
    str_trim(as.character(x))
  )
  
  case_when(
    values %in% c("true", "t", "1", "yes", "y") ~ 1.0,
    values %in% c("false", "f", "0", "no", "n") ~ 0.0,
    TRUE ~ NA_real_
  )
  
}

cat("\nOriginal award values:\n")

print(
  table(
    NewestStudentClean$any_award,
    useNA = "ifany"
  )
)

cat("\nConverted award values:\n")

print(
  table(
    convert_award(NewestStudentClean$any_award),
    useNA = "ifany"
  )
)

if (all(is.na(convert_award(NewestStudentClean$any_award)))) {
  stop(
    "Award conversion failed. Check the original any_award values."
  )
}


# ============================================================
# 7. CREATE FINAL ANALYSIS DATASET
# ============================================================

NewestStudentTest <- NewestStudentClean %>%
  mutate(
    high_school_clean = str_squish(
      as.character(high_school_name)
    ),
    state_of_residence = str_squish(
      as.character(state_of_residence)
    )
  ) %>%
  filter(
    !is.na(high_school_clean),
    !str_to_lower(high_school_clean) %in%
      c("", "other", "homeschooled")
  ) %>%
  inner_join(
    schools_success %>%
      select(
        high_school_clean,
        state_of_residence,
        distance_miles
      ),
    by = c(
      "high_school_clean",
      "state_of_residence"
    )
  ) %>%
  mutate(
    distance_10mi = as.numeric(distance_miles / 10),
    
    school_id = paste(
      high_school_clean,
      state_of_residence,
      sep = " | "
    ),
    
    award_binary = convert_award(any_award),
    
    total_awarded = as.numeric(
      gsub(
        "[,$]",
        "",
        as.character(total_awarded)
      )
    )
  )

cat("\nAnalysis sample:\n")

cat("Applicants:", nrow(NewestStudentTest), "\n")

cat(
  "Schools:",
  n_distinct(NewestStudentTest$school_id),
  "\n"
)

print(
  table(
    NewestStudentTest$award_binary,
    useNA = "ifany"
  )
)

# Ensure the award variable contains valid 0/1 values
if (all(is.na(NewestStudentTest$award_binary))) {
  stop("All award values are missing.")
}

if (n_distinct(
  NewestStudentTest$award_binary,
  na.rm = TRUE
) < 2) {
  stop("Award variable does not contain both 0 and 1.")
}


# ============================================================
# 8. RUN FOUR MAIN REGRESSIONS
# SCHOOL-CLUSTERED ROBUST STANDARD ERRORS
# ============================================================

# 1. Award rate (linear probability model)

award_rate_model <- feols(
  award_binary ~ distance_10mi,
  data = NewestStudentTest,
  vcov = ~school_id
)


# 2. Odds of receiving an award (logistic model)

award_chance_model <- feglm(
  award_binary ~ distance_10mi,
  data = NewestStudentTest,
  family = binomial("logit"),
  vcov = ~school_id
)


# 3. Award amount for all applicants

award_amount_model <- feols(
  total_awarded ~ distance_10mi,
  data = NewestStudentTest,
  vcov = ~school_id
)


# 4. Award amount for scholarship winners only

award_winners <- NewestStudentTest %>%
  filter(award_binary == 1)

winner_amount_model <- feols(
  total_awarded ~ distance_10mi,
  data = award_winners,
  vcov = ~school_id
)


# ============================================================
# 9. EXTRACT REGRESSION RESULTS
# ============================================================

# Extract coefficient, clustered SE, and p-value

extract_distance <- function(model) {
  
  ct <- fixest::coeftable(model)
  
  c(
    estimate = as.numeric(
      ct["distance_10mi", "Estimate"]
    ),
    se = as.numeric(
      ct["distance_10mi", "Std. Error"]
    ),
    p_value = as.numeric(
      ct["distance_10mi", ncol(ct)]
    ),
    observations = as.numeric(nobs(model))
  )
  
}

rate <- extract_distance(award_rate_model)
odds <- extract_distance(award_chance_model)
amount <- extract_distance(award_amount_model)
winner_amount <- extract_distance(winner_amount_model)


# ============================================================
# 10. CREATE MAIN RESULTS TABLE
# ============================================================

main_results <- tibble(
  Model = c(
    "Award Rate",
    "Odds of Receiving Award",
    "Award Amount - All Applicants",
    "Award Amount - Winners Only"
  ),
  
  Effect_Type = c(
    "Percentage Points",
    "Odds Ratio",
    "Dollar Change",
    "Dollar Change"
  ),
  
  Effect = c(
    100 * rate["estimate"],
    exp(odds["estimate"]),
    amount["estimate"],
    winner_amount["estimate"]
  ),
  
  Clustered_SE = c(
    100 * rate["se"],
    odds["se"],
    amount["se"],
    winner_amount["se"]
  ),
  
  CI_Lower = c(
    100 * (rate["estimate"] - 1.96 * rate["se"]),
    exp(odds["estimate"] - 1.96 * odds["se"]),
    amount["estimate"] - 1.96 * amount["se"],
    winner_amount["estimate"] - 1.96 * winner_amount["se"]
  ),
  
  CI_Upper = c(
    100 * (rate["estimate"] + 1.96 * rate["se"]),
    exp(odds["estimate"] + 1.96 * odds["se"]),
    amount["estimate"] + 1.96 * amount["se"],
    winner_amount["estimate"] + 1.96 * winner_amount["se"]
  ),
  
  P_Value = c(
    rate["p_value"],
    odds["p_value"],
    amount["p_value"],
    winner_amount["p_value"]
  ),
  
  Observations = as.integer(c(
    rate["observations"],
    odds["observations"],
    amount["observations"],
    winner_amount["observations"]
  ))
) %>%
  mutate(
    Significant_05 = ifelse(
      P_Value < 0.05,
      "Yes",
      "No"
    ),
    
    across(
      c(Effect, Clustered_SE, CI_Lower, CI_Upper, P_Value),
      ~round(.x, 4)
    )
  )


# ============================================================
# 11. DISPLAY MAIN RESULTS TABLE
# ============================================================

cat("\n========================================\n")
cat("MAIN SCHOLARSHIP DISTANCE RESULTS\n")
cat("========================================\n")

print(
  main_results,
  n = Inf,
  width = Inf
)

# Open table in RStudio
View(main_results)


# ============================================================
# 12. CREATE 10-MILE DISTANCE BINS
# ============================================================

bubble_data <- NewestStudentTest %>%
  filter(
    !is.na(distance_miles),
    distance_miles >= 0,
    distance_miles < 40,
    !is.na(award_binary)
  ) %>%
  mutate(
    distance_bin = floor(distance_miles / 10) * 10
  ) %>%
  group_by(distance_bin) %>%
  summarise(
    Applicants = n(),
    Winners = sum(award_binary == 1),
    Award_Rate = 100 * Winners / Applicants,
    .groups = "drop"
  ) %>%
  mutate(
    Distance_Midpoint = distance_bin + 5
  ) %>%
  arrange(distance_bin)


# ============================================================
# 13. CREATE BUBBLE CHART
# ============================================================

bubble_chart <- ggplot(
  bubble_data,
  aes(
    x = Distance_Midpoint,
    y = Award_Rate,
    size = Applicants
  )
) +
  geom_point(
    color = "#2166AC",
    alpha = 0.75
  ) +
  scale_size_area(
    max_size = 20,
    name = "Applicants"
  ) +
  scale_x_continuous(
    breaks = c(5, 15, 25, 35),
    labels = c(
      "0-10",
      "10-20",
      "20-30",
      "30-40"
    ),
    limits = c(0, 40)
  ) +
  scale_y_continuous(
    limits = c(0, 100),
    breaks = seq(0, 100, 10),
    labels = function(x) paste0(x, "%")
  ) +
  labs(
    title = "Scholarship Award Rate by Distance from Worcester",
    subtitle = "Scholarship award rates in 10-mile distance groups",
    x = "Distance from Worcester (miles)",
    y = "Scholarship Award Rate",
    caption = "Bubble size represents the number of applicants"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    plot.title = element_text(face = "bold"),
    legend.position = "right"
  )


# ============================================================
# 14. DISPLAY BUBBLE CHART
# ============================================================

print(bubble_chart)


# ============================================================
# 15. SAVE ONLY THE TWO FINAL OUTPUTS
# ============================================================

output_dir <- "scholarship_distance_results"

dir.create(
  output_dir,
  showWarnings = FALSE,
  recursive = TRUE
)

write.csv(
  main_results,
  file.path(output_dir, "main_results.csv"),
  row.names = FALSE
)

ggsave(
  filename = file.path(
    output_dir,
    "award_rate_bubble_chart.png"
  ),
  plot = bubble_chart,
  width = 10,
  height = 6,
  dpi = 300
)


# ============================================================
# 16. FINISHED
# ============================================================

cat("\n========================================\n")
cat("ANALYSIS COMPLETE\n")
cat("========================================\n")

cat("Applicants:", nrow(NewestStudentTest), "\n")

cat(
  "Schools:",
  n_distinct(NewestStudentTest$school_id),
  "\n"
)

cat("\nMain results table:\n")
print(main_results, n = Inf, width = Inf)

cat("\nFiles saved in:\n")
cat(normalizePath(output_dir), "\n")

print(bubble_chart)