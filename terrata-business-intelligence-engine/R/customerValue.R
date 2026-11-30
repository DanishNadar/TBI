# Future customer value: spend in the 90 days after a cutoff (zero for customers who do not order), from the same leakage-safe snapshots.

source("R/common.R")
suppressPackageStartupMessages({
  library(glmnet)
  library(randomForest)
  library(gbm)
})

valueLabels <- c(historicalBaseline = "Historical spend baseline", linear = "Linear regression (log target)", ridge = "Ridge regression (log target)",
                 lasso = "Lasso regression (log target)", randomForest = "Random forest", gradientBoosting = "Gradient boosting (Poisson)")

paramText <- function(params) {
  if (!length(params)) return("{}")
  paste0("{", paste(names(params), sapply(params, format), sep = ": ", collapse = ", "), "}")
}

valueCandidates <- function(config) {
  list(
    historicalBaseline = list(list()),
    linear = list(list()),
    ridge = lapply(config$ridgeLambda, function(lambda) list(lambda = lambda)),
    lasso = lapply(config$lassoLambda, function(lambda) list(lambda = lambda)),
    randomForest = lapply(config$randomForest$nodesize, function(size) list(nodesize = size)),
    gradientBoosting = lapply(config$gradientBoosting$shrinkage, function(rate) list(shrinkage = rate))
  )
}

# Log-target fit, rescaled so mean prediction equals mean training spend (Duan smearing explodes on a mostly-zero target) and capped at the largest training log value
fitLogTarget <- function(name, params, frame, target, columns) {
  scaler <- fitScaler(frame, columns)
  design <- applyScaler(scaler, frame)
  logTarget <- log1p(target)
  fit <- switch(name,
    linear = lm(logTarget ~ ., data = data.frame(design, logTarget = logTarget)),
    ridge = glmnet(design, logTarget, alpha = 0, lambda = params$lambda, standardize = FALSE),
    lasso = glmnet(design, logTarget, alpha = 1, lambda = params$lambda, standardize = FALSE)
  )
  model <- list(name = name, fit = fit, scaler = scaler, logCap = max(logTarget), factor = 1)
  fitted <- predictValueModel(model, frame)
  model$factor <- mean(target) / max(mean(fitted), 1e-9)
  model
}

fitValueModel <- function(name, params, frame, target, columns, config) {
  set.seed(seed)
  if (name == "historicalBaseline") return(list(name = name))
  if (name %in% c("linear", "ridge", "lasso")) return(fitLogTarget(name, params, frame, target, columns))
  data <- frame[, columns]
  if (name == "randomForest") {
    forest <- config$randomForest
    fit <- randomForest(data, target, ntree = forest$ntree, maxnodes = forest$maxnodes, nodesize = params$nodesize, mtry = floor(forest$mtryShare * length(columns)))
  } else {
    boosting <- config$gradientBoosting
    # gbm's Poisson loss needs whole counts, so spend is rounded to whole dollars
    fit <- gbm.fit(data, round(target), distribution = "poisson", n.trees = boosting$nTrees, interaction.depth = boosting$interactionDepth,
                   shrinkage = params$shrinkage, n.minobsinnode = boosting$minObsInNode, bag.fraction = 0.8, verbose = FALSE)
  }
  list(name = name, fit = fit, columns = columns)
}

predictValueModel <- function(model, frame) {
  if (model$name == "historicalBaseline") return(frame$revenueLast90)
  if (model$name %in% c("linear", "ridge", "lasso")) {
    design <- applyScaler(model$scaler, frame)
    logPrediction <- if (model$name == "linear") predict(model$fit, data.frame(design)) else as.numeric(predict(model$fit, design))
    return(pmax(expm1(pmin(logPrediction, model$logCap)) * model$factor, 0))
  }
  if (model$name == "randomForest") return(as.numeric(predict(model$fit, frame[, model$columns])))
  predict(model$fit, frame[, model$columns], n.trees = model$fit$n.trees, type = "response")
}

fitValueModels <- function(splits, columns, config, modelNames = names(valueCandidates(config))) {
  train <- splits$train
  validation <- splits$validation
  combined <- rbind(train, validation)
  results <- list()
  for (name in modelNames) {
    scored <- lapply(valueCandidates(config)[[name]], function(params) {
      model <- fitValueModel(name, params, train, train$futureRevenue, columns, config)
      predicted <- predictValueModel(model, validation)
      list(params = params, mae = mean(abs(predicted - validation$futureRevenue)), valueWeightedMae = regressionMetrics(validation$futureRevenue, predicted)$valueWeightedMae)
    })
    best <- scored[[which.min(sapply(scored, `[[`, "mae"))]]
    results[[name]] <- list(model = fitValueModel(name, best$params, combined, combined$futureRevenue, columns, config), params = best$params,
                            validationMae = best$mae, validationValueWeightedMae = best$valueWeightedMae)
    logStep(name, paramText(best$params), "validation MAE", round(best$mae, 2))
  }
  results
}

evaluateValueModels <- function(results, test) {
  actual <- test$futureRevenue
  bootstrap <- clusteredBootstrapIndices(test$customerId, 300, seed)
  predictions <- lapply(results, function(result) predictValueModel(result$model, test))
  rows <- lapply(names(results), function(name) {
    predicted <- predictions[[name]]
    maeDraws <- sapply(bootstrap, function(index) mean(abs(actual[index] - predicted[index])))
    data.frame(model = name, label = valueLabels[[name]], regressionMetrics(actual, predicted),
               maeCiLow = quantile(maeDraws, 0.025, names = FALSE), maeCiHigh = quantile(maeDraws, 0.975, names = FALSE),
               validationMae = results[[name]]$validationMae, validationValueWeightedMae = results[[name]]$validationValueWeightedMae, params = paramText(results[[name]]$params))
  })
  table <- do.call(rbind, rows)
  list(table = table[order(table$mae), ], predictions = predictions)
}

# Order in which features enter the lasso as the penalty relaxes
lassoPath <- function(train, columns) {
  scaler <- fitScaler(train, columns)
  path <- glmnet(applyScaler(scaler, train), log1p(train$futureRevenue), alpha = 1, nlambda = 60, lambda.min.ratio = 1e-3, standardize = FALSE)
  coefficients <- as.matrix(path$beta)
  entry <- apply(coefficients, 1, function(values) if (any(values != 0)) path$lambda[which(values != 0)[1]] else 0)
  table <- data.frame(feature = columns, entryAlpha = entry, coefficientAtSmallestAlpha = coefficients[, ncol(coefficients)])
  list(table = table[order(-table$entryAlpha), ], lambda = path$lambda, coefficients = split(coefficients, rownames(coefficients)))
}

main <- function() {
  config <- settings$customerValue
  splits <- lapply(c(train = "train", validation = "validation", test = "test", scoring = "scoring"), function(split) readInput(paste0("customerValue_", split, ".csv")))
  columns <- featureColumns("rfm", "behavioral")
  results <- fitValueModels(splits, columns, config)
  evaluation <- evaluateValueModels(results, splits$test)
  table <- evaluation$table
  # Plain MAE rewards predicting ~0 for a zero-inflated target, so the production model is the one with the lowest validation value-weighted MAE
  bestName <- names(results)[which.min(sapply(results, `[[`, "validationValueWeightedMae"))]
  writeTable(table, "value_model_comparison")
  test <- splits$test
  writeResultTable(data.frame(customerId = test$customerId, cutoff = test$cutoff, futureRevenue = test$futureRevenue, evaluation$predictions, check.names = FALSE),
                   "customerValue", "testPredictions")
  path <- lassoPath(splits$train, columns)
  writeTable(path$table, "value_lasso_path")
  writeResult(list(lambda = path$lambda, coefficients = path$coefficients), "customerValue", "lassoPath")

  scoring <- splits$scoring
  writeResultTable(data.frame(customerId = scoring$customerId, predictedSpend90d = predictValueModel(results[[bestName]]$model, scoring)), "customerValue", "scoring")
  for (name in names(results)) {
    saveModel(list(model = results[[name]]$model, features = columns, params = results[[name]]$params, horizonDays = config$horizonDays), paste0("customerValue_", name))
  }
  labelled <- splits[c("train", "validation", "test")]
  write_json(list(horizonDays = config$horizonDays, bestModel = bestName, selectionMetric = "valueWeightedMae", features = columns,
                  splitSizes = lapply(splits, nrow), meanFutureSpend = lapply(labelled, function(frame) mean(frame$futureRevenue)),
                  zeroSpendShare = lapply(labelled, function(frame) mean(frame$futureRevenue == 0)), testMetrics = table),
             "outputs/metrics/customerValue.json", auto_unbox = TRUE, digits = NA, na = "null", pretty = TRUE)
  print(table[, c("label", "mae", "rmse", "valueWeightedMae", "top10RevenueCapture", "totalBias", "spearman", "params")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
