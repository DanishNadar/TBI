suppressPackageStartupMessages({
  library(readr)
  library(dplyr)
  library(tidyr)
  library(ggplot2)
  library(scales)
  library(jsonlite)
  library(knitr)
})

knitr::opts_chunk$set(echo = TRUE, message = FALSE, warning = FALSE, fig.width = 8, fig.height = 4.5, dpi = 120, fig.align = "center")
options(knitr.kable.NA = "")
set.seed(571)

readTable <- function(name) read_csv(file.path("outputs", "tables", name), show_col_types = FALSE)
readMetric <- function(name) fromJSON(file.path("outputs", "metrics", name))
readFeature <- function(name) read_csv(file.path("data", "features", "r", name), show_col_types = FALSE)

colours <- c(blue = "#2a78d6", orange = "#eb6834", green = "#1baf7a", amber = "#eda100", pink = "#e87ba4", darkGreen = "#008300", violet = "#6250d6", red = "#e34948", grey = "#8c887e")
categorical <- unname(colours[c("blue", "orange", "green", "amber", "pink", "darkGreen", "violet", "red")])

theme_set(
  theme_minimal(base_size = 11) +
    theme(panel.grid.minor = element_blank(), panel.grid.major = element_line(colour = "#e7e5df"),
          plot.title = element_text(face = "bold"), plot.subtitle = element_text(colour = "#5b6273"),
          plot.caption = element_text(colour = "#8c887e", hjust = 0), legend.position = "top")
)

fmtPct <- function(x, digits = 1) sprintf(paste0("%.", digits, "f%%"), 100 * x)
fmtNum <- function(x, digits = 0) format(round(x, digits), big.mark = ",", nsmall = digits, scientific = FALSE, trim = TRUE)
fmtUsd <- function(x, digits = 0) paste0("$", fmtNum(x, digits))

aucScore <- function(labels, scores) {
  ranks <- rank(scores)
  positives <- sum(labels == 1)
  negatives <- sum(labels == 0)
  (sum(ranks[labels == 1]) - positives * (positives + 1) / 2) / (positives * negatives)
}

rocCurve <- function(labels, scores, model) {
  ordered <- order(scores, decreasing = TRUE)
  hits <- labels[ordered]
  data.frame(model = model, fpr = c(0, cumsum(1 - hits) / sum(1 - hits)), tpr = c(0, cumsum(hits) / sum(hits)))
}

logFeatures <- c("recencyDays", "frequency", "monetary", "tenureDays", "avgOrderValue", "avgDistinctProducts", "avgUnitsPerOrder", "avgUnitPrice",
                 "meanIntervalDays", "recencyToIntervalRatio", "productDiversity", "ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90", "returnOrders")

prepareDesign <- function(frame, columns, reference = NULL) {
  design <- as.data.frame(frame[, columns])
  for (column in intersect(columns, logFeatures)) design[[column]] <- log1p(pmax(design[[column]], 0))
  if (is.null(reference)) reference <- list(center = colMeans(design), scale = apply(design, 2, sd))
  scaled <- scale(design, center = reference$center, scale = ifelse(reference$scale == 0, 1, reference$scale))
  list(matrix = scaled, reference = reference)
}
