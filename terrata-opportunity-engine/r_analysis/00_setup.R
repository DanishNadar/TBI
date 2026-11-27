# Shared setup for the R replication scripts (CSP 571 course methods in R). Inputs are CSVs written by the Python pipeline (data/features/r/), so both languages use identical data definitions. Run from the repository root: Rscript r_analysis/run_all.R

required <- c("readr", "dplyr", "ggplot2", "glmnet", "survival", "mclust", "cluster", "jsonlite")
missing <- required[!vapply(required, requireNamespace, logical(1), quietly = TRUE)]
if (length(missing) > 0) {
  install.packages(missing, repos = "https://cloud.r-project.org")
}
suppressPackageStartupMessages({
  library(readr); library(dplyr); library(ggplot2); library(glmnet)
  library(survival); library(mclust); library(cluster); library(jsonlite)
})

set.seed(571)
INPUT_DIR <- file.path("data", "features", "r")
TABLE_DIR <- file.path("outputs", "tables")
FIGURE_DIR <- file.path("outputs", "figures")
R_OUT <- file.path("outputs", "r")
dir.create(R_OUT, showWarnings = FALSE, recursive = TRUE)

readInput <- function(name) read_csv(file.path(INPUT_DIR, name), show_col_types = FALSE)

# Same palette as the Python figures (validated categorical order, blue then orange)
PALETTE <- c("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
themeEngine <- theme_minimal(base_size = 11) +
  theme(panel.grid.minor = element_blank(), panel.grid.major = element_line(colour = "#e1e0d9"),
        plot.title = element_text(face = "bold"), plot.background = element_rect(fill = "#fcfcfb", colour = NA))

saveResult <- function(object, name) write_json(object, file.path(R_OUT, paste0(name, ".json")), auto_unbox = TRUE, digits = 8, pretty = TRUE)

aucScore <- function(labels, scores) {
  # Mann-Whitney formulation of ROC-AUC (no extra package needed)
  ranks <- rank(scores)
  positives <- sum(labels == 1); negatives <- sum(labels == 0)
  (sum(ranks[labels == 1]) - positives * (positives + 1) / 2) / (positives * negatives)
}

LOG_FEATURES <- c("recencyDays", "frequency", "monetary", "tenureDays", "avgOrderValue", "avgDistinctProducts", "avgUnitsPerOrder", "avgUnitPrice",
                  "meanIntervalDays", "recencyToIntervalRatio", "productDiversity", "ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90", "returnOrders")

prepareDesign <- function(frame, columns, reference = NULL) {
  # log1p for skewed non-negative features, then standardize with training means/SDs (as in Python)
  design <- as.data.frame(frame[, columns])
  for (column in intersect(columns, LOG_FEATURES)) design[[column]] <- log1p(pmax(design[[column]], 0))
  if (is.null(reference)) reference <- list(center = colMeans(design), scale = apply(design, 2, sd))
  scaled <- scale(design, center = reference$center, scale = ifelse(reference$scale == 0, 1, reference$scale))
  list(matrix = scaled, reference = reference)
}
