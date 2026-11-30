# Country-level market models: next-quarter demand with an external-data ablation, a gravity regression, market clusters, and a forecast.

source("R/common.R")
suppressPackageStartupMessages({
  library(glmnet)
  library(randomForest)
  library(mgcv)
  library(cluster)
})

familyLabels <- c(ols = "Multiple regression", ridge = "Ridge", lasso = "Lasso", randomForest = "Random forest", gam = "GAM (splines)")
setLabels <- c(historicalBaseline = "Historical baseline (seasonal naive)", transactionOnly = "Transactions only", transactionWorldBank = "+ World Bank",
               transactionComtrade = "+ UN Comtrade", combined = "Combined")
laggedDemand <- c("logRevenue", "logRevenuePrev", "logCustomers")

familyCandidates <- function(family, config) {
  switch(family,
    ols = list(list()),
    ridge = lapply(config$ridgeLambda, function(lambda) list(lambda = lambda)),
    lasso = lapply(config$lassoLambda, function(lambda) list(lambda = lambda)),
    randomForest = lapply(config$randomForest$nodesize, function(size) list(nodesize = size)),
    gam = list(list())
  )
}

paramText <- function(params) if (!length(params)) "{}" else paste0("{", paste(names(params), sapply(params, format), sep = ": ", collapse = ", "), "}")

# Splines on the three lagged-demand terms and linear terms elsewhere; mgcv picks the smoothness by REML
gamFormula <- function(columns) {
  smooth <- intersect(laggedDemand, columns)
  as.formula(paste("target ~", paste(c(sprintf("s(%s, k = 5)", smooth), setdiff(columns, smooth)), collapse = " + ")))
}

fitFamily <- function(family, params, train, columns, config) {
  set.seed(seed)
  scaler <- fitScaler(train, columns, logColumns = character(0))
  design <- applyScaler(scaler, train)
  target <- train$targetLogRevenue
  fit <- switch(family,
    ols = lm(target ~ ., data = data.frame(design, target = target)),
    ridge = glmnet(design, target, alpha = 0, lambda = params$lambda, standardize = FALSE),
    lasso = glmnet(design, target, alpha = 1, lambda = params$lambda, standardize = FALSE),
    randomForest = randomForest(train[, columns], target, ntree = config$randomForest$ntree, nodesize = params$nodesize,
                                mtry = max(1, floor(config$randomForest$mtryShare * length(columns)))),
    # The earliest validation folds can have fewer rows than spline coefficients; those folds fall back to the linear terms
    gam = tryCatch(gam(gamFormula(columns), data = data.frame(design, target = target), method = "REML"),
                   error = function(error) lm(target ~ ., data = data.frame(design, target = target)))
  )
  list(family = family, fit = fit, scaler = scaler, columns = columns, params = params)
}

predictFamily <- function(model, frame) {
  design <- applyScaler(model$scaler, frame)
  switch(model$family,
    ols = as.numeric(predict(model$fit, data.frame(design))),
    ridge = ,
    lasso = as.numeric(predict(model$fit, design)),
    randomForest = as.numeric(predict(model$fit, frame[, model$columns])),
    gam = as.numeric(predict(model$fit, data.frame(design)))
  )
}

# Time-series validation inside training: fit on earlier periods, validate on the next one
expandingWindowSelect <- function(family, rows, columns, config) {
  periods <- sort(unique(rows$period))
  folds <- lapply(3:length(periods), function(index) list(train = periods[1:(index - 1)], valid = periods[index]))
  scored <- lapply(familyCandidates(family, config), function(params) {
    errors <- sapply(folds, function(fold) {
      model <- fitFamily(family, params, rows[rows$period %in% fold$train, ], columns, config)
      valid <- rows[rows$period == fold$valid, ]
      mean(abs(predictFamily(model, valid) - valid$targetLogRevenue))
    })
    list(params = params, cvMae = mean(errors))
  })
  scored[[which.min(sapply(scored, `[[`, "cvMae"))]]
}

runAblation <- function(panel, featureSets, config) {
  rows <- panel[!is.na(panel$targetLogRevenue) & !is.na(panel$logRevenuePrev), ]
  lastPeriod <- max(rows$period)
  testPeriods <- (lastPeriod - config$testPeriods + 1):lastPeriod
  train <- rows[!rows$period %in% testPeriods, ]
  test <- rows[rows$period %in% testPeriods, ]
  predictions <- test[, c("iso3", "period", "targetLogRevenue", "targetRevenue")]
  baseline <- ifelse(is.na(test$sameSeasonLastYearLogRevenue), test$logRevenue, test$sameSeasonLastYearLogRevenue)
  predictions$historicalBaseline <- baseline
  fitted <- list()
  for (featureSet in names(featureSets)) {
    for (family in names(familyLabels)) {
      choice <- expandingWindowSelect(family, train, featureSets[[featureSet]], config)
      model <- fitFamily(family, choice$params, train, featureSets[[featureSet]], config)
      key <- paste(featureSet, family, sep = "|")
      predictions[[key]] <- predictFamily(model, test)
      fitted[[key]] <- list(params = choice$params, cvMae = choice$cvMae)
    }
    logStep("ablation", featureSet)
  }
  actual <- test$targetLogRevenue
  set.seed(seed)
  countries <- unique(test$iso3)
  members <- split(seq_len(nrow(test)), test$iso3)
  draws <- lapply(1:500, function(draw) unlist(members[sample(countries, length(countries), replace = TRUE)], use.names = FALSE))
  keys <- c("historicalBaseline", grep("\\|", names(predictions), value = TRUE))
  table <- do.call(rbind, lapply(keys, function(key) {
    parts <- strsplit(key, "|", fixed = TRUE)[[1]]
    featureSet <- parts[1]
    family <- if (length(parts) > 1) parts[2] else ""
    errors <- abs(actual - predictions[[key]])
    comparison <- if (nzchar(family)) abs(actual - predictions[[paste("transactionOnly", family, sep = "|")]]) else abs(actual - baseline)
    maeDraws <- sapply(draws, function(index) mean(errors[index]))
    differenceDraws <- sapply(draws, function(index) mean(errors[index]) - mean(comparison[index]))
    data.frame(key = key, featureSet = featureSet, family = if (nzchar(family)) family else "baseline",
               label = paste0(setLabels[[featureSet]], if (nzchar(family)) paste0(" · ", familyLabels[[family]]) else ""),
               maeLog = mean(errors), maeLogCiLow = quantile(maeDraws, 0.025, names = FALSE), maeLogCiHigh = quantile(maeDraws, 0.975, names = FALSE),
               rmseLog = sqrt(mean(errors^2)), maeUsd = mean(abs(expm1(actual) - expm1(predictions[[key]]))),
               diffVsTransactionOnly = if (nzchar(family)) mean(differenceDraws) else NA,
               diffCiLow = if (nzchar(family)) quantile(differenceDraws, 0.025, names = FALSE) else NA,
               diffCiHigh = if (nzchar(family)) quantile(differenceDraws, 0.975, names = FALSE) else NA,
               wilcoxonPVsTransactionOnly = if (nzchar(family) && featureSet != "transactionOnly") suppressWarnings(wilcox.test(errors, comparison, paired = TRUE)$p.value) else NA,
               cvMae = if (nzchar(family)) fitted[[key]]$cvMae else NA, params = if (nzchar(family)) paramText(fitted[[key]]$params) else "")
  }))
  list(table = table[order(table$maeLog), ], predictions = predictions, fitted = fitted, trainRows = nrow(train), testRows = nrow(test),
       testPeriods = testPeriods, countries = length(unique(rows$iso3)))
}

gravitySummary <- function(result) {
  list(n = result$n, rSquared = result$rSquared, adjRSquared = result$adjRSquared, fPValue = result$fPValue, shapiroP = result$shapiroP,
       coefficients = result$coefficients)
}

# Gravity-style cross-section: log 2011 revenue on market size, income, distance, and internet use
crossSection <- function(countries) {
  gravity <- olsSummary(countries, "logRevenue2011", c("logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct"))
  withTrade <- olsSummary(countries, "logRevenue2011", c("logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct", "logUkImportsMappedPc"))
  countries$logRevenuePerCustomer <- countries$logRevenue2011 - countries$logCustomers
  perCustomer <- olsSummary(countries, "logRevenuePerCustomer", c("logGdpPerCapita", "logDistanceKm"))
  list(gravity = gravity, withTrade = withTrade, perCustomer = perCustomer)
}

clusterMarkets <- function(frame) {
  measures <- setdiff(names(frame), "iso3")
  scaled <- applyScaler(fitScaler(frame, measures, logColumns = character(0)), frame)
  pca <- prcomp(scaled, center = FALSE, scale. = FALSE)
  silhouetteByK <- sapply(2:6, function(k) {
    set.seed(seed)
    labels <- kmeans(scaled, k, nstart = 20, iter.max = 100)$cluster
    mean(silhouette(labels, dist(scaled))[, "sil_width"])
  })
  names(silhouetteByK) <- 2:6
  chosen <- as.integer(names(which.max(silhouetteByK)))
  set.seed(seed)
  labels <- kmeans(scaled, chosen, nstart = 20, iter.max = 100)$cluster - 1
  explained <- pca$sdev^2 / sum(pca$sdev^2)
  list(assignments = data.frame(iso3 = frame$iso3, cluster = labels, pc1 = pca$x[, 1], pc2 = pca$x[, 2]),
       info = list(silhouetteByK = as.list(silhouetteByK), chosenK = chosen, explainedVariance = round(explained[1:4], 3),
                   loadings = data.frame(feature = measures, PC1 = pca$rotation[, 1], PC2 = pca$rotation[, 2], row.names = NULL)))
}

# Refit the best learned configuration on every labelled row and forecast the quarter after the data
forecastNextPeriod <- function(panel, ablation, featureSets, config) {
  learned <- ablation$table[ablation$table$family != "baseline", ][1, ]
  parts <- strsplit(learned$key, "|", fixed = TRUE)[[1]]
  columns <- featureSets[[parts[1]]]
  rows <- panel[!is.na(panel$targetLogRevenue) & !is.na(panel$logRevenuePrev), ]
  model <- fitFamily(parts[2], ablation$fitted[[learned$key]]$params, rows, columns, config)
  latest <- panel[panel$period == max(panel$period), ]
  forecast <- predictFamily(model, latest)
  residuals <- ablation$predictions$targetLogRevenue - ablation$predictions[[learned$key]]
  bounds <- quantile(residuals, c(0.1, 0.9), names = FALSE)
  saveModel(list(model = model, features = columns, featureSet = parts[1], family = parts[2], residualQuantiles = bounds), "market_demand_forecast")
  data.frame(iso3 = latest$iso3, forecastLogRevenue = forecast, forecastRevenue = pmax(expm1(forecast), 0), forecastLow80 = pmax(expm1(forecast + bounds[1]), 0),
             forecastHigh80 = pmax(expm1(forecast + bounds[2]), 0), forecastModel = learned$label)
}

main <- function() {
  config <- settings$geographic
  panel <- readInput("market_panel.csv")
  featureSets <- readInputJson("market_feature_sets.json")
  ablation <- runAblation(panel, featureSets, config)
  writeTable(ablation$table, "geo_external_ablation")
  writeTable(ablation$predictions, "geo_ablation_test_predictions")

  regression <- crossSection(readInput("market_cross_section.csv"))
  writeTable(regression$gravity$coefficients, "geo_gravity_ols")
  writeTable(regression$withTrade$coefficients, "geo_gravity_ols_with_trade")
  clusters <- clusterMarkets(readInput("market_cluster_input.csv"))
  writeResultTable(clusters$assignments, "geographic", "clusters")
  writeResultTable(forecastNextPeriod(panel, ablation, featureSets, config), "geographic", "forecast")
  writeResult(list(trainRows = ablation$trainRows, testRows = ablation$testRows, testPeriods = I(ablation$testPeriods), countries = ablation$countries,
                   gravity = lapply(regression, gravitySummary), clusters = clusters$info), "geographic", "summary")
  print(ablation$table[, c("label", "maeLog", "maeLogCiLow", "maeLogCiHigh", "diffVsTransactionOnly", "diffCiLow", "diffCiHigh")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
