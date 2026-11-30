# Shared setup for the R model scripts: paths, settings, inputs written by the Python data stage, and evaluation metrics.

suppressPackageStartupMessages({
  library(jsonlite)
  library(yaml)
})

settings <- read_yaml("config/models.yaml")
seed <- settings$randomSeed
inputDir <- file.path("data", "features", "r")

readInput <- function(name) {
  path <- file.path(inputDir, name)
  if (!file.exists(path)) stop(path, " is missing; run the Python stage that writes it first")
  read.csv(path, stringsAsFactors = FALSE, check.names = FALSE)
}

readInputJson <- function(name) fromJSON(file.path(inputDir, name), simplifyVector = TRUE)

resultDir <- function(task) {
  path <- file.path("outputs", "r", task)
  dir.create(path, recursive = TRUE, showWarnings = FALSE)
  path
}

writeResult <- function(payload, task, name) {
  write_json(payload, file.path(resultDir(task), paste0(name, ".json")), auto_unbox = TRUE, digits = NA, na = "null", null = "null", pretty = TRUE)
}

writeResultTable <- function(frame, task, name) write.csv(frame, file.path(resultDir(task), paste0(name, ".csv")), row.names = FALSE, na = "")

writeTable <- function(frame, name) write.csv(frame, file.path("outputs", "tables", paste0(name, ".csv")), row.names = FALSE, na = "")

# lm and glm keep copies of the training data; dropping them keeps saved models small while predict() still works
trimLinearModel <- function(fit) {
  if (!inherits(fit, "lm")) return(fit)
  for (part in c("model", "data", "y", "residuals", "fitted.values", "effects", "weights", "prior.weights", "linear.predictors")) fit[[part]] <- NULL
  attr(fit$terms, ".Environment") <- globalenv()
  fit
}

trimModels <- function(object) {
  if (inherits(object, "lm")) return(trimLinearModel(object))
  if (is.list(object) && !is.data.frame(object) && is.null(attr(object, "class"))) return(lapply(object, trimModels))
  if (is.list(object) && !is.null(object$fit) && inherits(object$fit, "lm")) object$fit <- trimLinearModel(object$fit)
  object
}

saveModel <- function(object, name) saveRDS(trimModels(object), file.path("outputs", "models", paste0(name, ".rds")))

featureGroups <- function() readInputJson("featureGroups.json")

featureColumns <- function(...) unlist(featureGroups()[c(...)], use.names = FALSE)

logStep <- function(...) cat(format(Sys.time(), "%H:%M:%S"), ..., "\n")

# ---------------------------------------------------------------- preprocessing for linear models and SVMs

# Non-negative, right-skewed features are log1p-transformed before scaling
skewedFeatures <- c("recencyDays", "frequency", "monetary", "tenureDays", "avgOrderValue", "avgDistinctProducts", "avgUnitsPerOrder", "avgUnitPrice",
                    "meanIntervalDays", "recencyToIntervalRatio", "productDiversity", "ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90", "returnOrders")

fitScaler <- function(frame, columns, logColumns = intersect(columns, skewedFeatures)) {
  values <- as.matrix(frame[, columns, drop = FALSE])
  values[, logColumns] <- log1p(pmax(values[, logColumns], 0))
  centers <- colMeans(values)
  scales <- apply(values, 2, function(column) sqrt(mean((column - mean(column))^2)))
  scales[scales == 0] <- 1
  list(columns = columns, logColumns = logColumns, centers = centers, scales = scales)
}

applyScaler <- function(scaler, frame) {
  values <- as.matrix(frame[, scaler$columns, drop = FALSE])
  values[, scaler$logColumns] <- log1p(pmax(values[, scaler$logColumns], 0))
  sweep(sweep(values, 2, scaler$centers, "-"), 2, scaler$scales, "/")
}

# ---------------------------------------------------------------- classification metrics

rocAuc <- function(labels, scores) {
  positives <- sum(labels == 1)
  negatives <- sum(labels == 0)
  ranks <- rank(scores)
  (sum(ranks[labels == 1]) - positives * (positives + 1) / 2) / (positives * negatives)
}

# Average precision as a step function over distinct score thresholds (ties share one step)
averagePrecision <- function(labels, scores) {
  ordering <- order(scores, decreasing = TRUE)
  labels <- labels[ordering]
  scores <- scores[ordering]
  groupEnd <- c(diff(scores) != 0, TRUE)
  truePositives <- cumsum(labels)[groupEnd]
  falsePositives <- cumsum(1 - labels)[groupEnd]
  precision <- truePositives / (truePositives + falsePositives)
  recall <- truePositives / sum(labels)
  sum(diff(c(0, recall)) * precision)
}

precisionAtK <- function(labels, scores, k) mean(labels[order(-scores, method = "radix")[seq_len(min(k, length(scores)))]])

f1Score <- function(labels, predicted) {
  truePositives <- sum(predicted == 1 & labels == 1)
  if (truePositives == 0) return(0)
  precision <- truePositives / sum(predicted == 1)
  recall <- truePositives / sum(labels == 1)
  2 * precision * recall / (precision + recall)
}

# Threshold that maximizes F1 on validation data, then frozen for the test period
bestF1Threshold <- function(labels, probabilities) {
  candidates <- unique(quantile(probabilities, seq(0.05, 0.95, length.out = 91), names = FALSE, type = 7))
  scores <- sapply(candidates, function(threshold) f1Score(labels, as.integer(probabilities >= threshold)))
  candidates[which.max(scores)]
}

classificationMetrics <- function(labels, probabilities, threshold, topK) {
  predicted <- as.integer(probabilities >= threshold)
  tp <- sum(predicted == 1 & labels == 1)
  fp <- sum(predicted == 1 & labels == 0)
  fn <- sum(predicted == 0 & labels == 1)
  tn <- sum(predicted == 0 & labels == 0)
  metrics <- list(
    rocAuc = rocAuc(labels, probabilities), prAuc = averagePrecision(labels, probabilities),
    precision = if (tp + fp > 0) tp / (tp + fp) else 0, recall = if (tp + fn > 0) tp / (tp + fn) else 0,
    f1 = f1Score(labels, predicted), brier = mean((pmin(pmax(probabilities, 0), 1) - labels)^2),
    threshold = threshold, positiveRate = mean(labels), cm_tn = tn, cm_fp = fp, cm_fn = fn, cm_tp = tp
  )
  for (k in topK) metrics[[paste0("precisionAt", k)]] <- precisionAtK(labels, probabilities, k)
  metrics
}

# ROC and precision-recall curve points at each distinct threshold, thinned to about 400 points for plotting
curvePoints <- function(labels, scores, points = 400) {
  ordering <- order(scores, decreasing = TRUE)
  labels <- labels[ordering]
  scores <- scores[ordering]
  groupEnd <- which(c(diff(scores) != 0, TRUE))
  truePositives <- cumsum(labels)[groupEnd]
  falsePositives <- cumsum(1 - labels)[groupEnd]
  keep <- unique(round(seq(1, length(groupEnd), length.out = min(points, length(groupEnd)))))
  list(fpr = c(0, (falsePositives / sum(1 - labels))[keep]), tpr = c(0, (truePositives / sum(labels))[keep]),
       recall = (truePositives / sum(labels))[keep], precision = (truePositives / (truePositives + falsePositives))[keep])
}

# Observed rate per probability decile (equal-count bins keep every bin populated)
calibrationTable <- function(labels, probabilities, bins = 10) {
  ranks <- rank(probabilities, ties.method = "first")
  bin <- cut(ranks, quantile(ranks, seq(0, 1, length.out = bins + 1)), include.lowest = TRUE, labels = FALSE) - 1
  data.frame(bin = sort(unique(bin)), meanPredicted = as.numeric(tapply(probabilities, bin, mean)),
             observedRate = as.numeric(tapply(labels, bin, mean)), count = as.integer(tapply(labels, bin, length)))
}

# ---------------------------------------------------------------- bootstrap intervals

# Resample whole groups (customers) so repeated snapshots of one customer stay together
clusteredBootstrapIndices <- function(groups, draws, seed) {
  set.seed(seed)
  members <- split(seq_along(groups), groups)
  lapply(seq_len(draws), function(draw) unlist(members[sample.int(length(members), length(members), replace = TRUE)], use.names = FALSE))
}

bootstrapMetric <- function(metric, labels, scores, groups, draws = 300, seed = 571) {
  values <- sapply(clusteredBootstrapIndices(groups, draws, seed), function(index) {
    if (length(unique(labels[index])) < 2) return(NA_real_)
    metric(labels[index], scores[index])
  })
  quantile(values, c(0.025, 0.975), na.rm = TRUE, names = FALSE)
}

# metric(second) - metric(first) with a customer-clustered bootstrap interval and two-sided p-value
pairedBootstrapDifference <- function(metric, labels, first, second, groups, draws = 500, seed = 571) {
  differences <- sapply(clusteredBootstrapIndices(groups, draws, seed), function(index) {
    if (length(unique(labels[index])) < 2) return(NA_real_)
    metric(labels[index], second[index]) - metric(labels[index], first[index])
  })
  differences <- differences[!is.na(differences)]
  list(difference = metric(labels, second) - metric(labels, first), ciLow = quantile(differences, 0.025, names = FALSE),
       ciHigh = quantile(differences, 0.975, names = FALSE), pValue = min(1, 2 * min(mean(differences <= 0), mean(differences >= 0))))
}

# ---------------------------------------------------------------- regression metrics

# MAE and RMSE in dollars plus business-weighted measures of whether value lands in the right customers
regressionMetrics <- function(actual, predicted, topShare = 0.1) {
  count <- max(1, round(length(actual) * topShare))
  topPredicted <- order(-predicted, method = "radix")[seq_len(count)]
  topActual <- order(-actual, method = "radix")[seq_len(count)]
  weights <- if (sum(actual) > 0) actual / sum(actual) else rep(1 / length(actual), length(actual))
  list(
    mae = mean(abs(actual - predicted)), rmse = sqrt(mean((actual - predicted)^2)),
    maeLog = mean(abs(log1p(actual) - log1p(pmax(predicted, 0)))), valueWeightedMae = sum(weights * abs(actual - predicted)),
    totalBias = (sum(predicted) - sum(actual)) / max(sum(actual), 1e-9),
    top10RevenueCapture = sum(actual[topPredicted]) / max(sum(actual[topActual]), 1e-9),
    spearman = cor(actual, predicted, method = "spearman")
  )
}

# ---------------------------------------------------------------- linear regression with classical inference

varianceInflation <- function(data, predictors) {
  sapply(predictors, function(name) {
    others <- setdiff(predictors, name)
    if (!length(others)) return(1)
    rSquared <- summary(lm(reformulate(others, name), data = data))$r.squared
    1 / max(1 - rSquared, 1e-12)
  })
}

# Coefficients with 95% intervals and VIFs, R squared, the F test, and a Shapiro-Wilk check on the residuals
olsSummary <- function(frame, target, predictors) {
  data <- na.omit(frame[, c(target, predictors)])
  fit <- lm(reformulate(predictors, target), data = data)
  details <- summary(fit)
  estimates <- details$coefficients
  intervals <- confint(fit)
  table <- data.frame(term = c("(Intercept)", predictors), estimate = estimates[, 1], stdError = estimates[, 2], tValue = estimates[, 3],
                      pValue = estimates[, 4], ciLow = intervals[, 1], ciHigh = intervals[, 2], vif = c(NA, varianceInflation(data, predictors)), row.names = NULL)
  fStatistic <- details$fstatistic
  list(coefficients = table, n = nrow(data), rSquared = details$r.squared, adjRSquared = details$adj.r.squared, fStatistic = unname(fStatistic[1]),
       fPValue = unname(pf(fStatistic[1], fStatistic[2], fStatistic[3], lower.tail = FALSE)), residualStd = details$sigma,
       shapiroP = if (nrow(data) >= 3) shapiro.test(residuals(fit))$p.value else NA, fit = fit)
}

# ---------------------------------------------------------------- RFM baseline

# 1-5 score from rank quintiles (ranks break the many ties in frequency)
quintileScore <- function(values, higherIsBetter = TRUE) {
  ranks <- rank(if (higherIsBetter) values else -values, ties.method = "first")
  as.integer(cut(ranks, quantile(ranks, seq(0, 1, 0.2)), include.lowest = TRUE, labels = 1:5))
}

rfmCells <- function(frame) paste(quintileScore(frame$recencyDays, higherIsBetter = FALSE), quintileScore(frame$frequency), sep = "-")

# Observed repeat rate of each recency x frequency quintile cell in training
fitRfmRule <- function(frame, labels) {
  rates <- tapply(labels, rfmCells(frame), mean)
  list(rates = rates, prior = mean(labels))
}

predictRfmRule <- function(model, frame) {
  probabilities <- as.numeric(model$rates[rfmCells(frame)])
  probabilities[is.na(probabilities)] <- model$prior
  probabilities
}

# ---------------------------------------------------------------- permutation importance

permutationImportance <- function(predictFunction, frame, labels, columns, score, repeats = 5, seed = 571) {
  set.seed(seed)
  baseline <- score(labels, predictFunction(frame))
  rows <- lapply(columns, function(column) {
    drops <- sapply(seq_len(repeats), function(draw) {
      shuffled <- frame
      shuffled[[column]] <- sample(shuffled[[column]])
      baseline - score(labels, predictFunction(shuffled))
    })
    data.frame(feature = column, importance = mean(drops), std = sqrt(mean((drops - mean(drops))^2)))
  })
  result <- do.call(rbind, rows)
  result[order(-result$importance), ]
}
