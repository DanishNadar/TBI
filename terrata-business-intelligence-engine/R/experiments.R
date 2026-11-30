# Experiments A-D: the same customer tasks, splits, and model families, adding one block of information at a time.

source("R/repeatPurchase.R")
source("R/customerValue.R")

experimentGroups <- list(A = c("rfm"), B = c("rfm", "behavioral"), C = c("rfm", "behavioral", "geographic"), D = c("rfm", "behavioral", "geographic", "trade"))
comparedWith <- c(B = "A", C = "B", D = "C")

maeDifference <- function(actual, first, second, groups, draws) {
  differences <- sapply(clusteredBootstrapIndices(groups, draws, seed), function(index) mean(abs(actual[index] - second[index])) - mean(abs(actual[index] - first[index])))
  list(difference = mean(abs(actual - second)) - mean(abs(actual - first)), ciLow = quantile(differences, 0.025, names = FALSE),
       ciHigh = quantile(differences, 0.975, names = FALSE), pValue = min(1, 2 * min(mean(differences <= 0), mean(differences >= 0))))
}

main <- function() {
  design <- read_yaml("config/experiments.yaml")
  draws <- design$bootstrapDraws
  repeatSplits <- readSplits("repeatPurchase")
  valueSplits <- lapply(c(train = "train", validation = "validation", test = "test"), function(split) readInput(paste0("customerValue_", split, ".csv")))
  repeatTest <- repeatSplits$test
  valueTest <- valueSplits$test
  outputs <- list()
  rows <- list()
  for (experiment in names(experimentGroups)) {
    columns <- featureColumns(experimentGroups[[experiment]])
    repeatResults <- fitRepeatModels(repeatSplits, columns, settings$repeatPurchase, modelNames = design$tasks$repeatPurchase$models)
    valueResults <- fitValueModels(valueSplits, columns, settings$customerValue, modelNames = design$tasks$customerValue$models)
    outputs[[experiment]] <- list(
      repeatPurchase = lapply(repeatResults, function(result) predictRepeatModel(result$model, repeatTest)),
      customerValue = lapply(valueResults, function(result) predictValueModel(result$model, valueTest))
    )
    previous <- if (experiment %in% names(comparedWith)) comparedWith[[experiment]] else NULL
    for (model in names(repeatResults)) {
      probabilities <- outputs[[experiment]]$repeatPurchase[[model]]
      comparison <- if (is.null(previous)) list() else pairedBootstrapDifference(averagePrecision, repeatTest$purchased, outputs[[previous]]$repeatPurchase[[model]],
                                                                                 probabilities, repeatTest$customerId, draws, seed)
      rows[[length(rows) + 1]] <- data.frame(experiment = experiment, task = "repeatPurchase", model = model, features = length(columns),
                                             rocAuc = rocAuc(repeatTest$purchased, probabilities), prAuc = averagePrecision(repeatTest$purchased, probabilities),
                                             mae = NA, top10RevenueCapture = NA, deltaPrimary = if (length(comparison)) comparison$difference else NA,
                                             deltaCiLow = if (length(comparison)) comparison$ciLow else NA, deltaCiHigh = if (length(comparison)) comparison$ciHigh else NA,
                                             pValue = if (length(comparison)) comparison$pValue else NA, params = paramText(repeatResults[[model]]$params))
    }
    for (model in names(valueResults)) {
      predicted <- outputs[[experiment]]$customerValue[[model]]
      metrics <- regressionMetrics(valueTest$futureRevenue, predicted)
      comparison <- if (is.null(previous)) list() else maeDifference(valueTest$futureRevenue, outputs[[previous]]$customerValue[[model]], predicted, valueTest$customerId, draws)
      rows[[length(rows) + 1]] <- data.frame(experiment = experiment, task = "customerValue", model = model, features = length(columns), rocAuc = NA, prAuc = NA,
                                             mae = metrics$mae, top10RevenueCapture = metrics$top10RevenueCapture,
                                             deltaPrimary = if (length(comparison)) comparison$difference else NA,
                                             deltaCiLow = if (length(comparison)) comparison$ciLow else NA, deltaCiHigh = if (length(comparison)) comparison$ciHigh else NA,
                                             pValue = if (length(comparison)) comparison$pValue else NA, params = paramText(valueResults[[model]]$params))
    }
    logStep("experiment", experiment, "done")
  }
  table <- do.call(rbind, rows)
  writeTable(table, "exp_customer_ablation")
  print(table[, c("experiment", "task", "model", "rocAuc", "prAuc", "mae", "deltaPrimary", "deltaCiLow", "deltaCiHigh")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
