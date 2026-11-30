# Repeat-purchase models: will a customer order in the 60 days after a cutoff? Tuned on validation, refit on train + validation, tested once.

source("R/common.R")
suppressPackageStartupMessages({
  library(glmnet)
  library(rpart)
  library(randomForest)
  library(gbm)
  library(e1071)
})

repeatLabels <- c(rfmRule = "RFM rule baseline", logistic = "Logistic regression", ridgeLogistic = "Ridge logistic (L2)", lassoLogistic = "Lasso logistic (L1)",
                  decisionTree = "Decision tree", randomForest = "Random forest", gradientBoosting = "Gradient boosting", svm = "SVM (RBF)")

paramText <- function(params) {
  if (!length(params)) return("{}")
  values <- sapply(params, function(value) if (is.null(value)) "none" else format(value))
  paste0("{", paste(names(params), values, sep = ": ", collapse = ", "), "}")
}

repeatCandidates <- function(grid) {
  list(
    rfmRule = list(list()),
    logistic = list(list()),
    ridgeLogistic = lapply(grid$ridgeLogistic$lambda, function(lambda) list(lambda = lambda)),
    lassoLogistic = lapply(grid$lassoLogistic$lambda, function(lambda) list(lambda = lambda)),
    decisionTree = lapply(grid$decisionTree$maxdepth, function(depth) list(maxdepth = depth)),
    randomForest = lapply(grid$randomForest$maxnodes, function(nodes) list(maxnodes = nodes)),
    gradientBoosting = unlist(lapply(grid$gradientBoosting$shrinkage, function(rate) {
      lapply(grid$gradientBoosting$interactionDepth, function(depth) list(shrinkage = rate, interactionDepth = depth))
    }), recursive = FALSE),
    svm = lapply(grid$svm$cost, function(cost) list(cost = cost))
  )
}

fitRepeatModel <- function(name, params, frame, labels, columns, config) {
  grid <- config$models
  set.seed(seed)
  if (name == "rfmRule") return(list(name = name, fit = fitRfmRule(frame, labels)))
  if (name %in% c("decisionTree", "randomForest", "gradientBoosting")) {
    data <- frame[, columns]
    if (name == "decisionTree") {
      fit <- rpart(factor(labels) ~ ., data = data, method = "class",
                   control = rpart.control(maxdepth = params$maxdepth, minbucket = grid$decisionTree$minbucket, cp = 0, xval = 0))
    } else if (name == "randomForest") {
      fit <- randomForest(data, factor(labels), ntree = grid$randomForest$ntree, maxnodes = params$maxnodes, nodesize = grid$randomForest$nodesize)
    } else {
      fit <- gbm.fit(data, labels, distribution = "bernoulli", n.trees = grid$gradientBoosting$nTrees, interaction.depth = params$interactionDepth,
                     shrinkage = params$shrinkage, n.minobsinnode = grid$gradientBoosting$minObsInNode, bag.fraction = 0.8, verbose = FALSE)
    }
    return(list(name = name, fit = fit, columns = columns))
  }
  if (name == "svm" && nrow(frame) > config$svmMaxTrainRows) {
    keep <- sample.int(nrow(frame), config$svmMaxTrainRows)
    frame <- frame[keep, ]
    labels <- labels[keep]
  }
  scaler <- fitScaler(frame, columns)
  design <- applyScaler(scaler, frame)
  fit <- switch(name,
    logistic = suppressWarnings(glm(label ~ ., data = data.frame(design, label = labels), family = binomial())),
    ridgeLogistic = glmnet(design, labels, family = "binomial", alpha = 0, lambda = params$lambda, standardize = FALSE),
    lassoLogistic = glmnet(design, labels, family = "binomial", alpha = 1, lambda = params$lambda, standardize = FALSE),
    svm = svm(design, factor(labels), kernel = grid$svm$kernel, cost = params$cost, probability = TRUE, scale = FALSE)
  )
  list(name = name, fit = fit, scaler = scaler, columns = columns)
}

predictRepeatModel <- function(model, frame) {
  switch(model$name,
    rfmRule = predictRfmRule(model$fit, frame),
    decisionTree = predict(model$fit, frame[, model$columns], type = "prob")[, "1"],
    randomForest = predict(model$fit, frame[, model$columns], type = "prob")[, "1"],
    gradientBoosting = predict(model$fit, frame[, model$columns], n.trees = model$fit$n.trees, type = "response"),
    logistic = suppressWarnings(predict(model$fit, data.frame(applyScaler(model$scaler, frame)), type = "response")),
    ridgeLogistic = ,
    lassoLogistic = as.numeric(predict(model$fit, applyScaler(model$scaler, frame), type = "response")),
    svm = attr(predict(model$fit, applyScaler(model$scaler, frame), probability = TRUE), "probabilities")[, "1"]
  )
}

# Validation-based selection, then a train + validation refit per model family
fitRepeatModels <- function(splits, columns, config, modelNames = names(repeatCandidates(config$models))) {
  train <- splits$train
  validation <- splits$validation
  combined <- rbind(train, validation)
  results <- list()
  for (name in modelNames) {
    started <- Sys.time()
    scored <- lapply(repeatCandidates(config$models)[[name]], function(params) {
      model <- fitRepeatModel(name, params, train, train$purchased, columns, config)
      probabilities <- predictRepeatModel(model, validation)
      list(params = params, prAuc = averagePrecision(validation$purchased, probabilities), probabilities = probabilities)
    })
    best <- scored[[which.max(sapply(scored, `[[`, "prAuc"))]]
    final <- fitRepeatModel(name, best$params, combined, combined$purchased, columns, config)
    results[[name]] <- list(model = final, params = best$params, validationPrAuc = best$prAuc,
                            validationRocAuc = rocAuc(validation$purchased, best$probabilities),
                            threshold = bestF1Threshold(validation$purchased, best$probabilities),
                            fitSeconds = round(as.numeric(difftime(Sys.time(), started, units = "secs")), 1))
    logStep(name, paramText(best$params), "validation PR-AUC", round(best$prAuc, 4))
  }
  results
}

evaluateRepeatModels <- function(results, test, config) {
  labels <- test$purchased
  probabilities <- lapply(results, function(result) predictRepeatModel(result$model, test))
  rows <- lapply(names(results), function(name) {
    result <- results[[name]]
    predicted <- probabilities[[name]]
    rocInterval <- bootstrapMetric(rocAuc, labels, predicted, test$customerId, draws = 300, seed = seed)
    prInterval <- bootstrapMetric(averagePrecision, labels, predicted, test$customerId, draws = 300, seed = seed)
    data.frame(model = name, label = repeatLabels[[name]], classificationMetrics(labels, predicted, result$threshold, config$topK),
               rocAucCiLow = rocInterval[1], rocAucCiHigh = rocInterval[2], prAucCiLow = prInterval[1], prAucCiHigh = prInterval[2],
               validationPrAuc = result$validationPrAuc, params = paramText(result$params), fitSeconds = result$fitSeconds)
  })
  table <- do.call(rbind, rows)
  list(table = table[order(-table$prAuc), ], probabilities = probabilities)
}

errorAnalysis <- function(test, probabilities, threshold) {
  test$probability <- probabilities
  test$predicted <- as.integer(probabilities >= threshold)
  test$tenureBand <- as.character(cut(test$tenureDays, c(0, 90, 365, 10000), labels = c("<90 days", "90-365 days", ">1 year")))
  test$market <- ifelse(!is.na(test$iso3) & test$iso3 == "GBR", "UK", "Export")
  test$frequencyBand <- as.character(cut(test$frequency, c(0, 1, 3, 10, 10000), labels = c("1 order", "2-3 orders", "4-10 orders", "11+ orders")))
  levelOrder <- list(tenureBand = c("<90 days", "90-365 days", ">1 year"), market = c("Export", "UK"),
                     frequencyBand = c("1 order", "2-3 orders", "4-10 orders", "11+ orders"))
  rows <- list()
  for (dimension in names(levelOrder)) {
    for (level in levelOrder[[dimension]]) {
      group <- test[!is.na(test[[dimension]]) & test[[dimension]] == level, ]
      if (!nrow(group)) next
      positives <- sum(group$purchased)
      rows[[length(rows) + 1]] <- data.frame(
        dimension = dimension, level = level, snapshots = nrow(group), actualRate = mean(group$purchased), meanPredicted = mean(group$probability),
        rocAuc = if (length(unique(group$purchased)) == 2) rocAuc(group$purchased, group$probability) else NA,
        falseNegativeRate = if (positives) sum(group$predicted == 0 & group$purchased == 1) / positives else NA,
        falsePositiveRate = sum(group$predicted == 1 & group$purchased == 0) / max(1, sum(group$purchased == 0)))
    }
  }
  do.call(rbind, rows)
}

# Plain-language reasons come from the ridge logistic contributions (coefficient x standardized value)
explanationContributions <- function(ridge, scoring) {
  coefficients <- as.numeric(coef(ridge$fit))[-1]
  contributions <- sweep(applyScaler(ridge$scaler, scoring), 2, coefficients, "*")
  topThree <- t(apply(contributions, 1, function(row) order(-abs(row))[1:3]))
  frame <- data.frame(customerId = scoring$customerId)
  for (position in 1:3) {
    frame[[paste0("feature", position)]] <- ridge$columns[topThree[, position]]
    frame[[paste0("contribution", position)]] <- contributions[cbind(seq_len(nrow(contributions)), topThree[, position])]
  }
  frame
}

readSplits <- function(task) {
  splits <- lapply(c(train = "train", validation = "validation", test = "test", scoring = "scoring"), function(split) readInput(paste0(task, "_", split, ".csv")))
  splits
}

main <- function() {
  config <- settings$repeatPurchase
  splits <- readSplits("repeatPurchase")
  columns <- featureColumns("rfm", "behavioral")
  results <- fitRepeatModels(splits, columns, config)
  evaluation <- evaluateRepeatModels(results, splits$test, config)
  table <- evaluation$table
  # The production model is the one with the best validation PR-AUC, so the test period is never used to choose it
  bestName <- names(results)[which.max(sapply(results, `[[`, "validationPrAuc"))]
  writeTable(table, "pred_model_comparison")

  test <- splits$test
  probabilities <- evaluation$probabilities
  writeResultTable(data.frame(customerId = test$customerId, cutoff = test$cutoff, purchased = test$purchased, probabilities, check.names = FALSE),
                   "repeatPurchase", "testProbabilities")
  plotted <- unique(c(bestName, head(setdiff(table$model, bestName), 2), "rfmRule"))
  calibration <- lapply(setNames(plotted, plotted), function(name) calibrationTable(test$purchased, probabilities[[name]]))
  calibrationError <- lapply(calibration, function(bins) sum(abs(bins$meanPredicted - bins$observedRate) * bins$count) / sum(bins$count))
  curves <- lapply(setNames(plotted, plotted), function(name) curvePoints(test$purchased, probabilities[[name]]))
  writeResult(list(plotted = plotted, calibration = calibration, curves = curves), "repeatPurchase", "curves")

  bestModel <- results[[bestName]]$model
  importance <- permutationImportance(function(frame) predictRepeatModel(bestModel, frame), test, test$purchased, columns, averagePrecision, repeats = 5, seed = seed)
  lasso <- results$lassoLogistic$model
  importance$lassoCoefficient <- setNames(as.numeric(coef(lasso$fit))[-1], lasso$columns)[importance$feature]
  writeTable(importance, "pred_feature_importance")
  writeTable(errorAnalysis(test, probabilities[[bestName]], results[[bestName]]$threshold), "pred_error_analysis")

  scoring <- splits$scoring
  scored <- data.frame(customerId = scoring$customerId, purchaseProbability = predictRepeatModel(bestModel, scoring))
  writeResultTable(merge(scored, explanationContributions(results$ridgeLogistic$model, scoring), by = "customerId", sort = FALSE), "repeatPurchase", "scoring")

  for (name in names(results)) {
    saveModel(list(model = results[[name]]$model, features = columns, params = results[[name]]$params, threshold = results[[name]]$threshold,
                   horizonDays = config$horizonDays, trainedOn = c(config$trainCutoffs, config$validationCutoffs)), paste0("repeatPurchase_", name))
  }
  splitSizes <- lapply(splits, nrow)
  positiveRates <- lapply(splits[c("train", "validation", "test")], function(frame) mean(frame$purchased))
  write_json(list(horizonDays = config$horizonDays, features = columns, bestModel = bestName, splitSizes = splitSizes, positiveRates = positiveRates,
                  testMetrics = table, calibrationError = calibrationError, explanationModel = "ridgeLogistic", scoringCutoff = config$scoringCutoff),
             "outputs/metrics/repeatPurchase.json", auto_unbox = TRUE, digits = NA, na = "null", pretty = TRUE)
  print(table[, c("label", "rocAuc", "prAuc", "f1", "brier", "precisionAt100", "precisionAt500", "params")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
