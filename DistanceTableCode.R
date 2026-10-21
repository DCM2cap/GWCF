# ============================================================
# PUBLICATION-READY MAIN EFFECTS TABLE
# SCHOLARSHIP DISTANCE ANALYSIS
# ============================================================

# 1. Install and load packages

packages <- c("dplyr", "tibble", "gt")

missing_packages <- setdiff(
  packages,
  rownames(installed.packages())
)

if (length(missing_packages) > 0) {
  install.packages(missing_packages)
}

library(dplyr)
library(tibble)
library(gt)


# 2. Extract results from existing regression models

extract_effect <- function(model, type, label) {
  
  ct <- summary(model)$coeftable
  
  beta <- as.numeric(ct["distance_10mi", "Estimate"])
  se <- as.numeric(ct["distance_10mi", "Std. Error"])
  p <- as.numeric(ct["distance_10mi", ncol(ct)])
  
  if (type == "odds") {
    
    effect <- exp(beta)
    lower <- exp(beta - 1.96 * se)
    upper <- exp(beta + 1.96 * se)
    display_se <- se
    
  } else if (type == "percentage") {
    
    effect <- 100 * beta
    lower <- 100 * (beta - 1.96 * se)
    upper <- 100 * (beta + 1.96 * se)
    display_se <- 100 * se
    
  } else {
    
    effect <- beta
    lower <- beta - 1.96 * se
    upper <- beta + 1.96 * se
    display_se <- se
    
  }
  
  tibble(
    Outcome = label,
    Estimate = effect,
    SE = display_se,
    CI_Lower = lower,
    CI_Upper = upper,
    P_Value = p,
    N = nobs(model)
  )
}


# 3. Combine the four main models

publication_results <- bind_rows(
  
  extract_effect(
    award_rate_model,
    "percentage",
    "Probability of Receiving Award (pp)"
  ),
  
  extract_effect(
    award_chance_model,
    "odds",
    "Odds of Receiving Award (OR)"
  ),
  
  extract_effect(
    award_amount_model,
    "dollars",
    "Award Amount - All Applicants ($)"
  ),
  
  extract_effect(
    winner_amount_model,
    "dollars",
    "Award Amount - Recipients Only ($)"
  )
  
)


# 4. Add significance stars and formatting

publication_results <- publication_results %>%
  mutate(
    Stars = case_when(
      P_Value < 0.01 ~ "***",
      P_Value < 0.05 ~ "**",
      P_Value < 0.10 ~ "*",
      TRUE ~ ""
    ),
    
    Effect = paste0(
      sprintf("%.3f", Estimate),
      Stars
    ),
    
    Standard_Error = sprintf(
      "(%.3f)",
      SE
    ),
    
    Confidence_Interval = sprintf(
      "[%.3f, %.3f]",
      CI_Lower,
      CI_Upper
    ),
    
    P = ifelse(
      P_Value < 0.001,
      "<0.001",
      sprintf("%.3f", P_Value)
    )
  ) %>%
  select(
    Outcome,
    Effect,
    Standard_Error,
    Confidence_Interval,
    P,
    N
  )


# 5. Create formatted publication table

publication_table <- publication_results %>%
  gt() %>%
  
  tab_header(
    title = md("**Table 1. Distance from Worcester and Scholarship Outcomes**"),
    subtitle = "Estimated effects of an additional 10 miles"
  ) %>%
  
  cols_label(
    Outcome = "Outcome",
    Effect = "Estimate",
    Standard_Error = "Clustered SE",
    Confidence_Interval = "95% CI",
    P = "p-value",
    N = "Observations"
  ) %>%
  
  fmt_number(
    columns = N,
    decimals = 0,
    use_seps = TRUE
  ) %>%
  
  tab_source_note(
    source_note = md(
      paste0(
        "**Notes:** Estimates are from separate regressions. ",
        "The award probability model is a linear probability model ",
        "(reported in percentage points); the odds model is logistic ",
        "(reported as an odds ratio); and award amount models are OLS ",
        "(reported in dollars). All models use standard errors ",
        "clustered by high school. Standard errors for the odds ratio ",
        "are on the log-odds scale. ",
        "95% confidence intervals use the normal approximation. ",
        "*** p < 0.01, ** p < 0.05, * p < 0.10."
      )
    )
  ) %>%
  
  tab_options(
    table.font.size = px(12),
    heading.title.font.size = px(16),
    heading.subtitle.font.size = px(12),
    data_row.padding = px(8),
    table.border.top.width = px(2),
    table.border.bottom.width = px(2),
    column_labels.border.bottom.width = px(1),
    row.striping.include_table_body = FALSE
  )


# 6. Display table in RStudio Viewer

publication_table


# 7. Save publication table

dir.create(
  "scholarship_distance_results",
  showWarnings = FALSE
)

gtsave(
  publication_table,
  "scholarship_distance_results/main_effects_publication.html"
)

# Word format for your paper
gtsave(
  publication_table,
  "scholarship_distance_results/main_effects_publication.docx"
)