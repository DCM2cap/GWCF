# =============================================================================
# K-means clustering on financial variables, with award and background
# outcomes by cluster on individual level
# =============================================================================
#
# PURPOSE
#   Group scholarship applicants by their financial situation alone, then see
#   how award outcomes and student backgrounds differ between those groups.
#
# CLUSTERING VARIABLES (used to FORM the groups)
#   - AGI (adjusted gross income), on a log scale
#   - Household size
#   - Public benefits (yes/no)
#
# OUTCOMES (NOT used to form the groups; compared across them afterward)
#   - Award rate and average award size
#   - Household makeup (members in college relative to household size)
#   - Sex, ethnicity, Hispanic ethnicity
#   - Intended career
#
# Award variables are kept out of the clustering on purpose. Comparing award
# rates across groups is only meaningful if awards didn't help create them.
#
# BEFORE RUNNING
#   `individual_data` must already exist: one row per student, created by the
#   restructuring script INCLUDING the fix that keeps repeated award amounts
#   (e.g., two $1,000 awards) in `amount_awarded`.
#
#   Run this script from top to bottom. Re-running only part of it can leave
#   cluster labels attached to the wrong students.
# =============================================================================


# -----------------------------------------------------------------------------
# 0. Load packages
# -----------------------------------------------------------------------------
library(dplyr)    # data manipulation: mutate, filter, group_by, summarise, count
library(tidyr)    # pivot_wider(): turns long tables into wide, readable ones
library(cluster)  # silhouette(): measures how well-separated clusters are
library(ggplot2)  # figures
library(gridExtra)# tableGrob(): draws a data frame as a table image
library(scales)   # dollar() and percent() formatting for labels
# kmeans() itself is part of base R, so it needs no package.
# If a package is missing, install it once with e.g. install.packages("gridExtra")

# --- Output folder ----------------------------------------------------------
# All PNG tables and figures are saved here (relative to R's working
# directory; run getwd() to see where that is). dir.create() makes the folder
# if it doesn't exist; recursive = TRUE also creates "output" if needed.
output_dir <- "output/kmeans_financial"
dir.create(output_dir, recursive = TRUE, showWarnings = FALSE)


# -----------------------------------------------------------------------------
# 1. Build the variables
# -----------------------------------------------------------------------------
# mutate() adds new columns to the data. Each new column is explained below.

kmeans_data <- individual_data %>%
  mutate(
    
    # --- Clustering variable: public benefits as 0/1 ---------------------
    # k-means only works with numbers, so the text answers are converted:
    #   0 = no public benefits ("None of the Above")
    #   1 = receives at least one benefit (Medicaid, SNAP, SSI, WIC, etc.)
    # case_when() checks conditions in order and uses the first one that's
    # TRUE. This version works whether the column holds the original survey
    # answers or was already recoded to "Yes"/"No" earlier.
    public_benefits_num = case_when(
      is.na(public_benefits) ~ NA_real_,                         # keep missing as missing
      public_benefits %in% c("None of the Above", "No") ~ 0,     # no benefits
      TRUE ~ 1                                                   # anything else = benefits
    ),
    
    # --- Clustering variable: log AGI ------------------------------------
    # AGI is very skewed: most families earn under $200K, but a few report
    # up to about $1.9M. Without a log, k-means would put those few very
    # high incomes in a cluster of their own. The log compresses the high
    # end so that, e.g., $50K vs. $100K counts about as much as $100K vs. $200K.
    #
    # AGI of $0 or less is set to missing (NA). The log of 0 can't be
    # calculated, and on a log scale near-zero values sit so far from
    # everyone else that they form their own cluster. About half of these
    # students report no public benefits, so many zeros likely mean "not
    # reported" rather than truly no income. They're summarized separately
    # in section 2 instead of being dropped silently.
    log_agi = if_else(agi > 0, log(agi), NA_real_),
    
    # --- Outcome: was the student ever awarded? -------------------------
    # After restructuring, `awarded` holds all of a student's results in one
    # text cell, e.g. "FALSE; TRUE". grepl() checks whether "TRUE" appears
    # anywhere, so a student counts as awarded if ANY application won.
    ever_awarded = grepl("TRUE", awarded),
    
    # --- Outcome: total award dollars per student -----------------------
    # `amount_awarded` holds amounts as text, e.g. "1000; 500". This:
    #   strsplit()   splits the text at each ";"  -> "1000", " 500"
    #   trimws()     removes extra spaces          -> "1000", "500"
    #   as.numeric() turns text into numbers       -> 1000, 500
    #   sum()        adds them up                  -> 1500
    # Students with no awards have NA, which sum(na.rm = TRUE) turns into 0.
    # sapply() repeats this for every student.
    total_awarded_per_student = sapply(
      strsplit(amount_awarded, ";"),
      function(x) sum(as.numeric(trimws(x)), na.rm = TRUE)
    ),
    
    # --- Outcome: share of the household in college ---------------------
    # E.g., 2 members in college in a household of 4 = 0.5.
    # Captures household makeup better than either number alone.
    college_share = household_members_in_college / household_size
  )


# -----------------------------------------------------------------------------
# 2. Set aside students with AGI of $0 or less
# -----------------------------------------------------------------------------
# These students can't be clustered on log AGI (see section 1), but they're
# still a meaningful group, so summarize their outcomes here and report
# them alongside the clusters.

zero_agi_students <- kmeans_data %>%
  filter(agi <= 0)

zero_agi_students %>%
  summarise(
    students            = n(),                                       # how many
    pct_public_benefits = mean(public_benefits_num, na.rm = TRUE) * 100,
    award_rate          = mean(ever_awarded) * 100,                  # % who won
    avg_award_all       = mean(total_awarded_per_student)            # $ per student
  )


# -----------------------------------------------------------------------------
# 3. Keep only students with complete clustering data
# -----------------------------------------------------------------------------
# k-means can't handle missing values. complete.cases() keeps a row only if
# all listed variables are present. This also removes the AGI <= 0 students,
# since their log_agi was set to NA in section 1.

kmeans_data <- kmeans_data %>%
  filter(complete.cases(log_agi, household_size, public_benefits_num))

# Print how many students are in the clustering
cat("Students used for clustering:", nrow(kmeans_data), "of",
    nrow(individual_data), "\n")


# -----------------------------------------------------------------------------
# 4. Scale the clustering variables
# -----------------------------------------------------------------------------
# k-means groups students by "distance": how different their numbers are.
# The three variables are in very different units:
#   log AGI          roughly 8 to 14
#   household size   roughly 1 to 13 people
#   public benefits  0 or 1
# Without scaling, whichever variable has the biggest spread would decide
# the clusters on its own.
#
# scale() converts each variable to standard deviations from its mean
# (mean = 0, SD = 1), so all three count roughly equally.

cluster_matrix <- kmeans_data %>%
  select(log_agi, household_size, public_benefits_num) %>%  # keep only these 3
  scale()                                                   # standardize each


# -----------------------------------------------------------------------------
# 5. Choose the number of clusters (silhouette widths for k = 2 to 6)
# -----------------------------------------------------------------------------
# k-means needs to be told how many clusters (k) to make. To choose, run it
# for k = 2 through 6 and compare average silhouette widths.
#
# Silhouette width: for each student, how close they are to their own
# cluster compared with the next-closest cluster. Ranges from -1 to 1:
#   near 1 = clearly belongs in its cluster
#   near 0 = sits between two clusters
#   below 0 = probably in the wrong cluster
# Rule of thumb for the average: 0.26-0.50 weak but real structure,
# 0.51-0.70 reasonable, above 0.70 strong.
#
# k-means picks random starting points, so results can vary between runs:
#   set.seed(123) makes the random choices repeatable (same result each time)
#   nstart = 25   tries 25 different random starts and keeps the best one

# Distances between every pair of students. Silhouette needs these.
# Computed once here instead of inside the loop to save time.
dist_matrix <- dist(cluster_matrix)

set.seed(123)
silhouette_results <- data.frame(
  k = 2:6,
  avg_silhouette = sapply(2:6, function(k) {
    km <- kmeans(cluster_matrix, centers = k, nstart = 25)       # cluster with k groups
    mean(silhouette(km$cluster, dist_matrix)[, "sil_width"])     # average silhouette
  })
)
silhouette_results

# Results from the last run:
#   k = 2: 0.59   k = 3: 0.40   k = 4: 0.43   k = 5: 0.40   k = 6: 0.40
# k = 2 scored highest, but it only separates students on public benefits
# from those who aren't. k = 3 keeps moderate structure (0.40) and also
# separates non-recipients by income and household size, which is more
# informative. k = 3 is used below.


# -----------------------------------------------------------------------------
# 6. Run the final k-means
# -----------------------------------------------------------------------------
final_k <- 3

# Same seed and nstart as above, so this matches the silhouette run for k = 3
set.seed(123)
final_km <- kmeans(cluster_matrix, centers = final_k, nstart = 25)

# Attach each student's cluster number (1, 2, or 3) to the data.
# factor() tells R these are group labels, not quantities.
# cluster_matrix was built from kmeans_data in the same row order, so the
# labels line up with the right students.
kmeans_data$cluster <- factor(final_km$cluster)

# Check: does public benefits decide the clusters on its own?
# Yes/no variables create a big gap that k-means tends to split on. If one
# cluster is all 1s and the others all 0s, report that benefits receipt is
# the main dividing line.
table(cluster = kmeans_data$cluster,
      public_benefits = kmeans_data$public_benefits_num)

# NOTE: k-means numbers clusters arbitrarily. If the data changes, cluster 1
# might come out as cluster 3. Always read the profile table (section 7)
# before describing the clusters.


# -----------------------------------------------------------------------------
# 7. Cluster profiles: what each group looks like
# -----------------------------------------------------------------------------
# Summarize the clustering variables in their ORIGINAL units (dollars,
# people, %) so the groups are easy to describe.
#   median_agi is used instead of the mean because a few very high incomes
#   would pull the mean up.

cluster_profiles <- kmeans_data %>%
  group_by(cluster) %>%                 # do the calculations separately per cluster
  summarise(
    students            = n(),                         # cluster size
    median_agi          = median(agi),                 # typical income
    mean_household_size = mean(household_size),        # average household size
    pct_public_benefits = mean(public_benefits_num) * 100,  # % on benefits
    .groups = "drop"                    # remove grouping after summarising
  )
cluster_profiles

# From the last run:
#   1 = on public benefits, median AGI about $43K, about 4 people
#   2 = no benefits, smaller households (about 3), median AGI about $84K
#   3 = no benefits, larger households (about 4.7), median AGI about $178K


# -----------------------------------------------------------------------------
# 8. Outcomes: award rate and average award size
# -----------------------------------------------------------------------------
#   award_rate           % of students in the cluster who won at least once.
#                        mean() of TRUE/FALSE gives the proportion TRUE.
#   avg_award_recipients average total dollars among WINNERS only:
#                        how much a typical winner receives.
#   avg_award_all        average dollars across ALL students, with
#                        non-winners counted as $0: combines how often and
#                        how much a cluster wins.

cluster_awards <- kmeans_data %>%
  group_by(cluster) %>%
  summarise(
    students             = n(),
    award_rate           = mean(ever_awarded) * 100,
    avg_award_recipients = mean(total_awarded_per_student[ever_awarded]),  # winners only
    avg_award_all        = mean(total_awarded_per_student),                # everyone
    .groups = "drop"
  )
cluster_awards


# -----------------------------------------------------------------------------
# 9. Outcomes: household makeup
# -----------------------------------------------------------------------------
#   mean_household_size   average number of people in the household
#   mean_college_members  average number of household members in college
#   pct_multiple_college  % of households with 2+ members in college.
#                         (household_members_in_college >= 2) is TRUE/FALSE,
#                         so mean() gives the proportion TRUE.
#   mean_college_share    average share of the household in college
#
# na.rm = TRUE skips the few students missing household_members_in_college.

cluster_household <- kmeans_data %>%
  group_by(cluster) %>%
  summarise(
    mean_household_size  = mean(household_size),
    mean_college_members = mean(household_members_in_college, na.rm = TRUE),
    pct_multiple_college = mean(household_members_in_college >= 2, na.rm = TRUE) * 100,
    mean_college_share   = mean(college_share, na.rm = TRUE),
    .groups = "drop"
  )
cluster_household


# -----------------------------------------------------------------------------
# 10. Outcomes: sex, ethnicity, and Hispanic ethnicity
# -----------------------------------------------------------------------------
# Each table shows the percentage of each cluster in each category, so each
# row adds to 100%. How the code works:
#   count()       counts students in each cluster-category combination
#   group_by()    + mutate() turns counts into % within each cluster
#   select(-n)    drops the raw counts, keeping only %
#   pivot_wider() makes one column per category, for one row per cluster
#                 (values_fill = 0 fills in 0% where a category has no one)

# --- Sex ---
sex_by_cluster <- kmeans_data %>%
  count(cluster, sex) %>%
  group_by(cluster) %>%
  mutate(pct = round(n / sum(n) * 100, 1)) %>%
  select(-n) %>%
  pivot_wider(names_from = sex, values_from = pct, values_fill = 0)
sex_by_cluster

# --- Ethnicity ---
# Students could select more than one race, and each combination (e.g.
# "Asian;White") became its own category: 27 columns in total. To keep the
# table readable, any answer containing ";" (more than one selection) is
# grouped as "Two or more races".
eth_by_cluster <- kmeans_data %>%
  mutate(eth_group = case_when(
    is.na(eth)      ~ "Missing",              # no answer
    grepl(";", eth) ~ "Two or more races",    # multiple selections
    TRUE            ~ eth                     # single selection: keep as is
  )) %>%
  count(cluster, eth_group) %>%
  group_by(cluster) %>%
  mutate(pct = round(n / sum(n) * 100, 1)) %>%
  select(-n) %>%
  pivot_wider(names_from = eth_group, values_from = pct, values_fill = 0)
eth_by_cluster

# --- Hispanic ethnicity ---
# Recorded as a separate question from race, so it gets its own table.
hisp_by_cluster <- kmeans_data %>%
  mutate(hisp = if_else(is.na(hisp), "Missing", hisp)) %>%
  count(cluster, hisp) %>%
  group_by(cluster) %>%
  mutate(pct = round(n / sum(n) * 100, 1)) %>%
  select(-n) %>%
  pivot_wider(names_from = hisp, values_from = pct, values_fill = 0)
hisp_by_cluster


# -----------------------------------------------------------------------------
# 11. Outcomes: intended career
# -----------------------------------------------------------------------------
# Career has many different answers, so a full table would be unreadable.
# Instead, list the 5 most common careers in each cluster.
#   tolower() + trimws()  standardize text so "Nurse" and "nurse " match
#   filter()              drops blank or missing answers
#   pct                   % of the cluster's students who chose that career
#   slice_max()           keeps the top 5 per cluster
#                         (with_ties = FALSE: exactly 5, even if tied)

career_by_cluster <- kmeans_data %>%
  mutate(career_clean = tolower(trimws(career))) %>%
  filter(!is.na(career_clean), career_clean != "") %>%
  count(cluster, career_clean) %>%
  group_by(cluster) %>%
  mutate(pct = round(n / sum(n) * 100, 1)) %>%
  slice_max(n, n = 5, with_ties = FALSE) %>%
  ungroup()

# print(n = Inf) shows every row instead of R's default first 10
print(career_by_cluster, n = Inf)


# =============================================================================
# 12. Save tables and figures as PNG files
# =============================================================================
# Everything below writes image files to `output_dir` (set in section 0).
# Re-running the script overwrites them with the latest results.


# -----------------------------------------------------------------------------
# 12a. Shared settings
# -----------------------------------------------------------------------------

# Cluster colors. Each cluster keeps the SAME color in every figure, so
# readers can follow a group across charts. These are the first three slots
# of a colorblind-checked palette (blue, orange, aqua).
cluster_colors <- c("1" = "#257de0", "2" = "#f47230", "3" = "#00b894",
                    "4" = "#f2a600", "5" = "#ee7fac", "6" = "#008a17")

# Colors for category breakdowns (sex, ethnicity, etc.), in a fixed order.
# The last slot is gray and is always used for "Other".
category_colors <- c("#257de0", "#f47230", "#00b894", "#f2a600",
                     "#ee7fac", "#6a4ce2", "#9a9a9a")

# Descriptive cluster names built automatically from the profile table, e.g.
# "Cluster 1: $43K AGI, 97% benefits". Built from the data (not typed in) so
# they stay correct even if k-means numbers the clusters differently.
cluster_names <- cluster_profiles %>%
  transmute(
    cluster,
    cluster_name = paste0(
      "Cluster ", cluster, "\n",
      dollar(round(median_agi / 1000)), "K median AGI\n",
      round(pct_public_benefits), "% on benefits"
    )
  )

# A clean, minimal look applied to every figure: white background, light
# horizontal gridlines only, larger bold title.
theme_report <- theme_minimal(base_size = 12) +
  theme(
    plot.title         = element_text(face = "bold", size = 14),
    plot.subtitle      = element_text(color = "gray"),
    panel.grid.major.x = element_blank(),
    panel.grid.minor   = element_blank(),
    legend.position    = "right",
    plot.background    = element_rect(fill = "white", color = NA)
  )

# Helper: save a ggplot figure at a consistent size and resolution.
# dpi = 300 gives print-quality images.
save_figure <- function(plot, file_name, width = 8, height = 5) {
  ggsave(file.path(output_dir, file_name), plot,
         width = width, height = height, dpi = 300, bg = "white")
}

# Helper: save a data frame as a PNG table.
#   - rounds numbers to 1 decimal place
#   - wraps long column names onto several lines
#   - estimates the image size from the amount of text, so wide tables
#     aren't cut off
save_table <- function(df, file_name, title) {
  df <- as.data.frame(df)
  df[] <- lapply(df, function(x) if (is.numeric(x)) round(x, 1) else x)
  
  # Wrap column names longer than 14 characters
  names(df) <- vapply(names(df),
                      function(n) paste(strwrap(n, width = 14), collapse = "\n"),
                      character(1))
  
  table_grob <- tableGrob(df, rows = NULL,
                          theme = ttheme_minimal(base_size = 10))
  title_grob <- grid::textGrob(title, x = 0, hjust = 0,
                               gp = grid::gpar(fontsize = 13, fontface = "bold"))
  # Title gets a fixed 2.5 lines of height; the table gets exactly its own
  # height, so there's no large empty gap between them
  full <- arrangeGrob(title_grob, table_grob, ncol = 1,
                      heights = grid::unit.c(grid::unit(2.5, "lines"),
                                             sum(table_grob$heights)))
  
  # Size estimate: column width from its longest text, row height per line
  col_chars    <- mapply(function(col, nm) max(nchar(c(as.character(col),
                                                       strsplit(nm, "\n")[[1]])),
                                               na.rm = TRUE),
                         df, names(df))
  header_lines <- max(lengths(strsplit(names(df), "\n")))
  width_in     <- max(4, sum(col_chars) * 0.085 + 0.25 * ncol(df))
  height_in    <- 0.6 + 0.25 * (nrow(df) + header_lines)
  
  ggsave(file.path(output_dir, file_name), full,
         width = width_in, height = height_in, dpi = 300, bg = "white",
         limitsize = FALSE)
}


# -----------------------------------------------------------------------------
# 12b. Tables
# -----------------------------------------------------------------------------
# Each table from sections 5-11, saved as an image. Dollar and percent
# columns are formatted first so the tables read cleanly.

save_table(silhouette_results, "table_01_silhouette.png",
           "Average silhouette width by number of clusters")

save_table(
  cluster_profiles %>%
    mutate(median_agi = dollar(median_agi),
           pct_public_benefits = paste0(round(pct_public_benefits, 1), "%")) %>%
    rename(Cluster = cluster, Students = students, `Median AGI` = median_agi,
           `Mean household size` = mean_household_size,
           `% on public benefits` = pct_public_benefits),
  "table_02_cluster_profiles.png", "Cluster profiles"
)

save_table(
  cluster_awards %>%
    mutate(award_rate = paste0(round(award_rate, 1), "%"),
           avg_award_recipients = dollar(round(avg_award_recipients)),
           avg_award_all = dollar(round(avg_award_all))) %>%
    rename(Cluster = cluster, Students = students, `Award rate` = award_rate,
           `Avg award (winners)` = avg_award_recipients,
           `Avg award (all students)` = avg_award_all),
  "table_03_award_outcomes.png", "Award outcomes by cluster"
)

save_table(
  cluster_household %>%
    mutate(pct_multiple_college = paste0(round(pct_multiple_college, 1), "%"),
           mean_college_share = round(mean_college_share, 2)) %>%
    rename(Cluster = cluster, `Mean household size` = mean_household_size,
           `Mean members in college` = mean_college_members,
           `% with 2+ in college` = pct_multiple_college,
           `Mean share in college` = mean_college_share),
  "table_04_household_makeup.png", "Household makeup by cluster"
)

save_table(sex_by_cluster %>% rename(Cluster = cluster),
           "table_05_sex.png", "Sex by cluster (% of cluster)")

save_table(eth_by_cluster %>% rename(Cluster = cluster),
           "table_06_ethnicity.png", "Race/ethnicity by cluster (% of cluster)")

save_table(hisp_by_cluster %>% rename(Cluster = cluster),
           "table_07_hispanic.png", "Hispanic ethnicity by cluster (% of cluster)")

save_table(
  career_by_cluster %>%
    rename(Cluster = cluster, Career = career_clean, Students = n,
           `% of cluster` = pct),
  "table_08_top_careers.png", "Top 5 intended careers by cluster"
)

save_table(
  zero_agi_students %>%
    summarise(
      Students = n(),
      `% on public benefits` = paste0(round(mean(public_benefits_num, na.rm = TRUE) * 100, 1), "%"),
      `Award rate` = paste0(round(mean(ever_awarded) * 100, 1), "%"),
      `Avg award (all students)` = dollar(round(mean(total_awarded_per_student)))
    ),
  "table_09_zero_agi_students.png",
  "Students with AGI of $0 or less (not clustered)"
)


# -----------------------------------------------------------------------------
# 12c. Figure: silhouette width by k
# -----------------------------------------------------------------------------
# Line chart of the section 5 results. The chosen k is marked with a larger
# point and a label so readers can see why it was picked.

fig_silhouette <- ggplot(silhouette_results, aes(x = k, y = avg_silhouette)) +
  geom_line(color = "#257de0", linewidth = 0.8) +
  geom_point(color = "#257de0", size = 2.5) +
  geom_point(data = filter(silhouette_results, k == final_k),
             color = "#257de0", size = 5) +
  geom_text(data = filter(silhouette_results, k == final_k),
            aes(label = paste0("Chosen: k = ", k)),
            vjust = -1.3, size = 3.8) +
  scale_y_continuous(limits = c(0, NA)) +
  labs(title = "Average silhouette width by number of clusters",
       subtitle = "Higher = better-separated clusters",
       x = "Number of clusters (k)", y = "Average silhouette width") +
  theme_report

save_figure(fig_silhouette, "fig_01_silhouette.png", width = 7, height = 4.5)


# -----------------------------------------------------------------------------
# 12d. Figure: the clusters themselves
# -----------------------------------------------------------------------------
# Each dot is one student: income on the x-axis (log scale, matching the
# clustering), household size on the y-axis, colored by cluster.
# Public benefits is shown by point shape, since it's the third variable.
# geom_jitter() nudges points slightly up/down so students with the same
# household size don't sit exactly on top of each other.

fig_clusters <- kmeans_data %>%
  mutate(benefits = if_else(public_benefits_num == 1, "On benefits", "No benefits")) %>%
  ggplot(aes(x = agi, y = household_size, color = cluster, shape = benefits)) +
  geom_jitter(width = 0, height = 0.2, alpha = 0.6, size = 1.8) +
  scale_x_log10(labels = dollar) +
  scale_color_manual(values = cluster_colors, name = "Cluster") +
  scale_shape_manual(values = c("No benefits" = 16, "On benefits" = 17),
                     name = NULL) +
  # Make legend symbols bigger and solid so they're easy to read
  guides(color = guide_legend(override.aes = list(size = 4, alpha = 1)),
         shape = guide_legend(override.aes = list(size = 4, alpha = 1))) +
  labs(title = "Students by income, household size, and benefits",
       subtitle = "Each point is one student; x-axis on a log scale",
       x = "AGI (log scale)", y = "Household size") +
  theme_report +
  theme(panel.grid.major.x = element_line(color = "gray92"))

save_figure(fig_clusters, "fig_02_clusters.png", width = 9, height = 5.5)


# -----------------------------------------------------------------------------
# 12e. Figure: award rate by cluster
# -----------------------------------------------------------------------------
# One bar per cluster, value printed above each bar.

fig_award_rate <- cluster_awards %>%
  left_join(cluster_names, by = "cluster") %>%
  ggplot(aes(x = cluster_name, y = award_rate, fill = cluster)) +
  geom_col(width = 0.6) +
  geom_text(aes(label = paste0(round(award_rate, 1), "%")),
            vjust = -0.5, size = 4) +
  scale_fill_manual(values = cluster_colors, guide = "none") +
  scale_y_continuous(labels = function(x) paste0(x, "%"),
                     expand = expansion(mult = c(0, 0.12))) +
  labs(title = "Award rate by financial cluster",
       subtitle = "% of students who won at least one award",
       x = NULL, y = "Award rate") +
  theme_report

save_figure(fig_award_rate, "fig_03_award_rate.png")


# -----------------------------------------------------------------------------
# 12f. Figure: average award size by cluster
# -----------------------------------------------------------------------------
# Two separate panels, one per measure, so each has its own clear meaning:
#   - per winner:  how much a typical winner received
#   - per student: dollars spread across everyone (non-winners = $0)
# pivot_longer() stacks the two measures into one column so ggplot can
# draw them as panels with facet_wrap().

fig_award_size <- cluster_awards %>%
  left_join(cluster_names, by = "cluster") %>%
  pivot_longer(c(avg_award_recipients, avg_award_all),
               names_to = "measure", values_to = "dollars") %>%
  mutate(measure = recode(measure,
                          avg_award_recipients = "Average per winner",
                          avg_award_all = "Average per student (all applicants)"),
         # factor() sets the panel order: per winner on the left
         measure = factor(measure, levels = c("Average per winner",
                                              "Average per student (all applicants)"))) %>%
  ggplot(aes(x = cluster_name, y = dollars, fill = cluster)) +
  geom_col(width = 0.6) +
  geom_text(aes(label = dollar(round(dollars))), vjust = -0.5, size = 3.6) +
  facet_wrap(~ measure, scales = "free_y") +
  scale_fill_manual(values = cluster_colors, guide = "none") +
  scale_y_continuous(labels = dollar, expand = expansion(mult = c(0, 0.12))) +
  labs(title = "Average scholarship dollars by financial cluster",
       x = NULL, y = NULL) +
  theme_report +
  theme(strip.text = element_text(face = "bold", size = 11))

save_figure(fig_award_size, "fig_04_award_size.png", width = 11, height = 5)


# -----------------------------------------------------------------------------
# 12g. Figure: household makeup by cluster
# -----------------------------------------------------------------------------
# % of households with 2+ members in college, per cluster.

fig_household <- cluster_household %>%
  left_join(cluster_names, by = "cluster") %>%
  ggplot(aes(x = cluster_name, y = pct_multiple_college, fill = cluster)) +
  geom_col(width = 0.6) +
  geom_text(aes(label = paste0(round(pct_multiple_college, 1), "%")),
            vjust = -0.5, size = 4) +
  scale_fill_manual(values = cluster_colors, guide = "none") +
  scale_y_continuous(labels = function(x) paste0(x, "%"),
                     expand = expansion(mult = c(0, 0.12))) +
  labs(title = "Households with 2+ members in college",
       x = NULL, y = "% of households") +
  theme_report

save_figure(fig_household, "fig_05_household_multiple_college.png")


# -----------------------------------------------------------------------------
# 12h. Figures: background composition (sex, ethnicity, Hispanic)
# -----------------------------------------------------------------------------
# 100% stacked bars: each bar is one cluster, split by category, so you can
# compare the makeup of clusters of different sizes.
#
# To keep charts readable, only the most common categories get their own
# color; everything else is combined into "Other" (always gray, always on
# top). The helper below does this for any background variable.

composition_plot <- function(data, var, title, max_categories = 6) {
  # Find the most common categories across all students
  top <- data %>%
    count(.data[[var]], sort = TRUE) %>%
    filter(!is.na(.data[[var]])) %>%
    slice_head(n = max_categories) %>%
    pull(1)
  
  plot_data <- data %>%
    mutate(category = if_else(.data[[var]] %in% top, .data[[var]], "Other"),
           category = factor(category, levels = c(top, "Other"))) %>%
    count(cluster, category) %>%
    group_by(cluster) %>%
    mutate(pct = n / sum(n)) %>%
    ungroup() %>%
    left_join(cluster_names, by = "cluster")
  
  # Colors: one per top category in fixed order, gray for "Other"
  fills <- c(category_colors[seq_along(top)], "#9a9a9a")
  names(fills) <- c(top, "Other")
  
  ggplot(plot_data, aes(x = cluster_name, y = pct, fill = category)) +
    # color = "white" draws thin white gaps between stacked segments
    geom_col(width = 0.6, color = "white", linewidth = 0.5) +
    scale_fill_manual(values = fills, name = NULL, drop = TRUE) +
    scale_y_continuous(labels = percent, expand = expansion(mult = c(0, 0.02))) +
    labs(title = title, x = NULL, y = "% of cluster") +
    theme_report
}

fig_sex <- composition_plot(kmeans_data, "sex", "Sex by financial cluster",
                            max_categories = 3)
save_figure(fig_sex, "fig_06_sex.png")

# Uses the same "Two or more races" grouping as the ethnicity table
fig_eth <- kmeans_data %>%
  mutate(eth_group = case_when(
    is.na(eth)      ~ "Missing",
    grepl(";", eth) ~ "Two or more races",
    TRUE            ~ eth
  )) %>%
  composition_plot("eth_group", "Race/ethnicity by financial cluster")
save_figure(fig_eth, "fig_07_ethnicity.png", width = 10, height = 5.5)

fig_hisp <- composition_plot(kmeans_data, "hisp",
                             "Hispanic ethnicity by financial cluster",
                             max_categories = 3)
save_figure(fig_hisp, "fig_08_hispanic.png")


# -----------------------------------------------------------------------------
# 12i. Figure: top careers by cluster
# -----------------------------------------------------------------------------
# One small panel per cluster (facet_wrap) with horizontal bars, so long
# career names are easy to read. Bars are sorted within each panel.

fig_careers <- career_by_cluster %>%
  left_join(cluster_names, by = "cluster") %>%
  group_by(cluster) %>%
  # Make career names unique per panel so each panel sorts on its own
  mutate(career_sorted = reorder(paste(career_clean, cluster, sep = "___"), pct)) %>%
  ungroup() %>%
  ggplot(aes(x = pct, y = career_sorted, fill = cluster)) +
  geom_col(width = 0.65) +
  geom_text(aes(label = paste0(pct, "%")), hjust = -0.2, size = 3.3) +
  facet_wrap(~ cluster_name, scales = "free_y") +
  # Strip the "___cluster" suffix back off for display
  scale_y_discrete(labels = function(x) sub("___.*$", "", x)) +
  scale_x_continuous(labels = function(x) paste0(x, "%"),
                     expand = expansion(mult = c(0, 0.2))) +
  scale_fill_manual(values = cluster_colors, guide = "none") +
  labs(title = "Top 5 intended careers by financial cluster",
       x = "% of cluster", y = NULL) +
  theme_report +
  theme(panel.grid.major.y = element_blank(),
        panel.grid.major.x = element_line(color = "gray92"),
        strip.text = element_text(face = "bold"))

save_figure(fig_careers, "fig_09_top_careers.png", width = 12, height = 5)


# -----------------------------------------------------------------------------
# Done: list the saved files
# -----------------------------------------------------------------------------
cat("\nSaved to", normalizePath(output_dir), ":\n")
print(list.files(output_dir))