# Generalization tests: countries the retailer never served, customer models across countries and businesses, and gravity across Brazilian states.

source("R/common.R")
suppressPackageStartupMessages({
  library(glmnet)
  library(randomForest)
  library(gbm)
})

portableFeatures <- c("recencyDays", "frequency", "logMonetary", "tenureDays", "logAvgOrderValue", "meanIntervalDays", "ordersLast90", "logRevenueLast90")

# ---------------------------------------------------------------- small-sample regressors used across countries and states

standardizer <- function(frame, columns) fitScaler(frame, columns, logColumns = character(0))

# Ridge with an unpenalized intercept on standardized predictors, the closed form of penalty alpha * ||beta||^2
fitRidge <- function(frame, columns, target, alpha) {
  scaler <- standardizer(frame, columns)
  design <- applyScaler(scaler, frame)
  response <- frame[[target]]
  beta <- solve(crossprod(design) + alpha * diag(ncol(design)), crossprod(design, response - mean(response)))
  list(kind = "ridge", scaler = scaler, beta = as.numeric(beta), intercept = mean(response))
}

# Distance-weighted k nearest neighbours in standardized feature space
fitNeighbours <- function(frame, columns, target, k = 5) list(kind = "neighbours", scaler = standardizer(frame, columns), train = frame, columns = columns, target = target, k = k)

fitRegressor <- function(name, frame, columns, target) {
  set.seed(seed)
  switch(name,
    "OLS" = list(kind = "ols", fit = lm(reformulate(columns, target), data = frame)),
    "ridge" = fitRidge(frame, columns, target, alpha = 3),
    "random forest" = list(kind = "forest", fit = randomForest(frame[, columns, drop = FALSE], frame[[target]], ntree = 400, nodesize = 3), columns = columns),
    "nearest markets (k=5)" = fitNeighbours(frame, columns, target)
  )
}

predictRegressor <- function(model, frame) {
  switch(model$kind,
    ols = as.numeric(predict(model$fit, frame)),
    ridge = as.numeric(applyScaler(model$scaler, frame) %*% model$beta) + model$intercept,
    forest = as.numeric(predict(model$fit, frame[, model$columns, drop = FALSE])),
    neighbours = {
      train <- applyScaler(model$scaler, model$train)
      query <- applyScaler(model$scaler, frame)
      apply(query, 1, function(point) {
        distances <- sqrt(colSums((t(train) - point)^2))
        nearest <- order(distances)[seq_len(model$k)]
        if (any(distances[nearest] == 0)) return(mean(model$train[[model$target]][nearest][distances[nearest] == 0]))
        weights <- 1 / distances[nearest]
        sum(weights * model$train[[model$target]][nearest]) / sum(weights)
      })
    }
  )
}

# ---------------------------------------------------------------- which countries become markets

stratifiedFolds <- function(labels, folds, repeats) {
  set.seed(seed)
  lapply(seq_len(repeats), function(draw) {
    assignment <- integer(length(labels))
    for (value in unique(labels)) {
      rows <- which(labels == value)
      rows <- rows[sample.int(length(rows))]
      assignment[rows] <- rep_len(seq_len(folds), length(rows))
    }
    assignment
  })
}

fitPresence <- function(kind, frame, columns) {
  set.seed(seed)
  if (kind == "forest") return(list(kind = kind, fit = randomForest(frame[, columns, drop = FALSE], factor(frame$present), ntree = 400, nodesize = 3), columns = columns))
  scaler <- standardizer(frame, columns)
  design <- applyScaler(scaler, frame)
  if (ncol(design) == 1) design <- cbind(design, zero = 0)
  # L2-penalized logistic regression with C = 1, i.e. lambda = 1 / n in glmnet's per-observation scaling
  fit <- glmnet(design, frame$present, family = "binomial", alpha = 0, lambda = 1 / nrow(frame), standardize = FALSE)
  list(kind = kind, fit = fit, scaler = scaler)
}

predictPresence <- function(model, frame) {
  if (model$kind == "forest") return(predict(model$fit, frame[, model$columns, drop = FALSE], type = "prob")[, "1"])
  design <- applyScaler(model$scaler, frame)
  if (ncol(design) == 1) design <- cbind(design, zero = 0)
  as.numeric(predict(model$fit, design, type = "response"))
}

# Repeated stratified 5-fold cross-validation, so every country is scored by a model that never saw it
presenceTest <- function(world, theories) {
  labels <- world$present
  assignments <- stratifiedFolds(labels, 5, 10)
  candidates <- c(setNames(lapply(theories, function(columns) list(columns = columns, kind = "logistic")), paste("logistic ·", names(theories))),
                  list("random forest · all theories" = list(columns = theories[["all theories"]], kind = "forest")))
  rows <- list()
  scores <- data.frame(iso3 = world$iso3)
  for (label in names(candidates)) {
    candidate <- candidates[[label]]
    aucs <- c()
    precisions <- c()
    outOfFold <- numeric(nrow(world))
    for (assignment in assignments) {
      for (fold in 1:5) {
        test <- assignment == fold
        model <- fitPresence(candidate$kind, world[!test, ], candidate$columns)
        probability <- predictPresence(model, world[test, ])
        outOfFold[test] <- outOfFold[test] + probability / length(assignments)
        aucs <- c(aucs, rocAuc(labels[test], probability))
        precisions <- c(precisions, averagePrecision(labels[test], probability))
      }
    }
    scores[[paste0("oof_", label)]] <- outOfFold
    rows[[label]] <- data.frame(model = label, theory = strsplit(label, " · ")[[1]][2], rocAuc = mean(aucs), rocAucSd = sqrt(mean((aucs - mean(aucs))^2)),
                                prAuc = mean(precisions), baseRate = mean(labels), countries = nrow(world), positives = sum(labels))
    logStep("presence", label, round(mean(aucs), 3))
  }
  table <- do.call(rbind, rows)
  list(table = table[order(-table$rocAuc), ], scores = scores)
}

# ---------------------------------------------------------------- leave one country out

leaveOneOut <- function(data, target, columns, name) {
  sapply(seq_len(nrow(data)), function(position) {
    train <- data[-position, , drop = FALSE]
    if (name == "naive mean") return(mean(train[[target]]))
    predictRegressor(fitRegressor(name, train, columns, target), data[position, , drop = FALSE])
  })
}

pairedMaeDifference <- function(actual, first, second, draws = 2000) {
  gap <- abs(actual - first) - abs(actual - second)
  set.seed(seed)
  boots <- replicate(draws, mean(gap[sample.int(length(gap), length(gap), replace = TRUE)]))
  c(mean(gap), quantile(boots, c(0.025, 0.975), names = FALSE))
}

locoTest <- function(world, theories) {
  targets <- c(logRevenue = 1, logCustomers = 1, repeatRate = 5, logMedianOrderValue = 5)
  models <- c("naive mean", "OLS", "ridge", "random forest", "nearest markets (k=5)")
  rows <- list()
  predictions <- list()
  for (target in names(targets)) {
    data <- world[world$present == 1 & !is.na(world$customers) & world$customers >= targets[[target]] & !is.na(world[[target]]), ]
    actual <- data[[target]]
    naive <- leaveOneOut(data, target, character(0), "naive mean")
    for (theory in names(theories)) {
      for (name in models) {
        if (name == "naive mean" && theory != "gravity") next
        predicted <- if (name == "naive mean") naive else leaveOneOut(data, target, theories[[theory]], name)
        difference <- pairedMaeDifference(actual, predicted, naive)
        rows[[length(rows) + 1]] <- data.frame(target = target, theory = if (name == "naive mean") "none" else theory, model = name, countries = nrow(data),
                                               mae = mean(abs(actual - predicted)), spearman = if (name == "naive mean") NA else cor(actual, predicted, method = "spearman"),
                                               maeDiffVsNaive = difference[1], diffCiLow = difference[2], diffCiHigh = difference[3], beatsNaive = difference[3] < 0)
        if (target == "logRevenue") {
          predictions[[length(predictions) + 1]] <- data.frame(iso3 = data$iso3, theory = if (name == "naive mean") "none" else theory, model = name,
                                                               actual = actual, predicted = predicted)
        }
      }
    }
    logStep("leave one country out", target)
  }
  list(table = do.call(rbind, rows), predictions = do.call(rbind, predictions))
}

# ---------------------------------------------------------------- scoring the whole world

worldScores <- function(world, presence, loco, theories) {
  bestPresence <- presence$table[1, ]
  presenceColumns <- theories[[bestPresence$theory]]
  presenceModel <- fitPresence(if (startsWith(bestPresence$model, "logistic")) "logistic" else "forest", world, presenceColumns)
  revenueRows <- loco$table[loco$table$target == "logRevenue" & loco$table$model != "naive mean", ]
  bestSize <- revenueRows[order(revenueRows$mae), ][1, ]
  sizeColumns <- theories[[bestSize$theory]]
  present <- world[world$present == 1 & !is.na(world$logRevenue), ]
  sizeModel <- fitRegressor(bestSize$model, present, sizeColumns, "logRevenue")

  scored <- world[, c("iso3", "name", "region", "incomeLevel", "present", "revenue", "customers", theories[["all theories"]], "ukGiftExports", "ukTotalExports")]
  scored$presenceProbability <- predictPresence(presenceModel, world)
  scored$predictedLogRevenue <- predictRegressor(sizeModel, world)
  scored$expectedRevenue <- scored$presenceProbability * exp(scored$predictedLogRevenue)
  # Applicability domain: distance to the nearest training market in standardized feature space, against the spacing of training markets
  scaler <- standardizer(present, sizeColumns)
  trainSpace <- applyScaler(scaler, present)
  allSpace <- applyScaler(scaler, world)
  gaps <- as.matrix(dist(rbind(allSpace, trainSpace)))[seq_len(nrow(allSpace)), nrow(allSpace) + seq_len(nrow(trainSpace)), drop = FALSE]
  trainGaps <- as.matrix(dist(trainSpace))
  diag(trainGaps) <- Inf
  threshold <- quantile(apply(trainGaps, 1, min), 0.95, names = FALSE)
  gaps[gaps < 1e-9] <- Inf
  scored$nearestMarketDistance <- apply(gaps, 1, min)
  scored$extrapolation <- scored$nearestMarketDistance > threshold
  scored$nearestMarket <- present$iso3[apply(gaps, 1, which.min)]
  scored$logUkGiftExports <- ifelse(!is.na(scored$ukGiftExports) & scored$ukGiftExports > 0, log(scored$ukGiftExports), NA)

  unseen <- scored[scored$present == 0, ]
  checked <- unseen[!is.na(unseen$logUkGiftExports), ]
  inDomain <- checked[!checked$extrapolation, ]
  seen <- scored[scored$present == 1 & !is.na(scored$logUkGiftExports) & !is.na(scored$revenue), ]
  spearman <- function(x, y) cor(x, y, method = "spearman")
  top <- head(unseen[order(-unseen$expectedRevenue), c("iso3", "name", "presenceProbability", "expectedRevenue", "extrapolation", "nearestMarket")], 12)
  summary <- list(
    presenceModel = bestPresence$model, presenceColumns = I(presenceColumns), sizeModel = paste(bestSize$model, "·", bestSize$theory), sizeColumns = I(sizeColumns),
    scoredCountries = nrow(scored), unseenCountries = nrow(unseen), unseenInDomain = sum(!unseen$extrapolation), domainThreshold = threshold,
    exportCheck = list(countries = nrow(checked), spearmanExpectedRevenue = spearman(checked$expectedRevenue, checked$logUkGiftExports),
                       spearmanPresence = spearman(checked$presenceProbability, checked$logUkGiftExports),
                       spearmanDistanceOnly = spearman(-checked$logDistanceKm, checked$logUkGiftExports),
                       spearmanInDomain = if (nrow(inDomain) > 5) spearman(inDomain$expectedRevenue, inDomain$logUkGiftExports) else NA,
                       inDomainCountries = nrow(inDomain), seenCountriesRevenueVsExports = spearman(seen$revenue, seen$logUkGiftExports)),
    topUnseen = top
  )
  list(scored = scored[order(-scored$expectedRevenue), ], summary = summary)
}

# ---------------------------------------------------------------- customer models across countries

fitBoostedClassifier <- function(frame, columns) {
  set.seed(seed)
  gbm.fit(frame[, columns], frame$purchased, distribution = "bernoulli", n.trees = 300, interaction.depth = 3, shrinkage = 0.05,
          n.minobsinnode = 20, bag.fraction = 0.8, verbose = FALSE)
}

boostedScores <- function(model, frame, columns) predict(model, frame[, columns], n.trees = model$n.trees, type = "response")

rfmRankScore <- function(recency, frequency, monetary) -rank(recency) + rank(frequency) + rank(monetary)

# A repeat-purchase model trained only on UK customers, scored on export customers it never saw, and leave-one-country-out across exports
customerTransfer <- function(columns) {
  train <- readInput("repeatPurchase_train.csv")
  test <- readInput("repeatPurchase_test.csv")
  isExport <- !is.na(test$iso3) & test$iso3 != "GBR"
  exportsTest <- test[isExport, ]
  ukOnly <- fitBoostedClassifier(train[!is.na(train$iso3) & train$iso3 == "GBR", ], columns)
  pooled <- fitBoostedClassifier(train, columns)
  ukScores <- boostedScores(ukOnly, exportsTest, columns)
  pooledScores <- boostedScores(pooled, exportsTest, columns)
  rfm <- rfmRankScore(exportsTest$recencyDays, exportsTest$frequency, exportsTest$monetary)
  rows <- list()
  for (iso3 in names(sort(table(exportsTest$iso3), decreasing = TRUE))) {
    part <- exportsTest$iso3 == iso3
    if (sum(part) < 40 || length(unique(exportsTest$purchased[part])) < 2) next
    others <- fitBoostedClassifier(train[is.na(train$iso3) | train$iso3 != iso3, ], columns)
    labels <- exportsTest$purchased[part]
    rows[[iso3]] <- data.frame(iso3 = iso3, testRows = sum(part), positiveRate = mean(labels), aucUkOnly = rocAuc(labels, ukScores[part]),
                               aucLeaveCountryOut = rocAuc(labels, boostedScores(others, exportsTest[part, ], columns)), aucPooled = rocAuc(labels, pooledScores[part]),
                               aucRfmRule = rocAuc(labels, rfm[part]))
  }
  ukTest <- test[!is.na(test$iso3) & test$iso3 == "GBR", ]
  labels <- exportsTest$purchased
  summary <- list(exportTestRows = nrow(exportsTest), exportCountries = length(unique(exportsTest$iso3)), aucUkOnlyOnExports = rocAuc(labels, ukScores),
                  aucPooledOnExports = rocAuc(labels, pooledScores), aucRfmOnExports = rocAuc(labels, rfm),
                  aucUkOnlyOnUk = rocAuc(ukTest$purchased, boostedScores(ukOnly, ukTest, columns)), featureCount = length(columns))
  list(table = do.call(rbind, rows), summary = summary)
}

# ---------------------------------------------------------------- other businesses

# Percentile of each feature within its business and cutoff: relative behaviour, free of currency and catalogue scale
percentileFeatures <- function(frame) {
  for (column in portableFeatures) {
    frame[[column]] <- ave(frame[[column]], frame$cutoff, FUN = function(values) rank(values, na.last = "keep") / sum(!is.na(values)))
  }
  frame
}

customerAuc <- function(labels, scores, groups, draws = 300) {
  interval <- bootstrapMetric(rocAuc, labels, scores, groups, draws = draws, seed = seed)
  c(rocAuc(labels, scores), interval)
}

repeatPurchaseTransfer <- function(snapshots, repeatShares) {
  businesses <- unique(snapshots$business)
  home <- "UK gift wholesaler"
  rows <- list()
  for (variant in c("raw features", "within-business percentiles")) {
    transform <- if (variant == "raw features") identity else percentileFeatures
    prepared <- lapply(setNames(businesses, businesses), function(name) {
      list(train = transform(snapshots[snapshots$business == name & snapshots$split == "train", ]),
           test = transform(snapshots[snapshots$business == name & snapshots$split == "test", ]),
           raw = snapshots[snapshots$business == name & snapshots$split == "test", ])
    })
    ukModel <- fitBoostedClassifier(prepared[[home]]$train, portableFeatures)
    for (name in businesses) {
      test <- prepared[[name]]$test
      raw <- prepared[[name]]$raw
      own <- fitBoostedClassifier(prepared[[name]]$train, portableFeatures)
      candidates <- list("UK-trained model (zero-shot)" = boostedScores(ukModel, test, portableFeatures),
                         "model trained on this business" = boostedScores(own, test, portableFeatures),
                         "RFM rank rule" = rfmRankScore(raw$recencyDays, raw$frequency, raw$logMonetary),
                         "recency only" = -raw$recencyDays)
      for (method in names(candidates)) {
        if ((variant != "raw features" && method %in% c("RFM rank rule", "recency only")) || (name == home && startsWith(method, "UK-trained"))) next
        auc <- customerAuc(test$purchased, candidates[[method]], test$customerId)
        rows[[length(rows) + 1]] <- data.frame(business = name, variant = variant, method = method, rocAuc = auc[1], ciLow = auc[2], ciHigh = auc[3],
                                               prAuc = averagePrecision(test$purchased, candidates[[method]]), baseRate = mean(test$purchased),
                                               testSnapshots = nrow(test), customers = length(unique(test$customerId)), repeatCustomerShare = repeatShares[[name]])
      }
      logStep("business transfer", variant, name)
    }
  }
  do.call(rbind, rows)
}

# The gravity theory one level down: Brazilian states buying from a marketplace whose sellers cluster in one hub state
brazilGravity <- function(states, world, theories, hub) {
  columns <- c("logGdpPerCapita", "logPopulation", "logDistanceKm")
  fit <- olsSummary(states, "logRevenue", columns)
  loso <- list()
  for (name in c("naive mean", "OLS gravity", "ridge gravity")) {
    model <- switch(name, "naive mean" = "naive mean", "OLS gravity" = "OLS", "ridge gravity" = "ridge")
    predictions <- leaveOneOut(states, "logRevenue", columns, model)
    loso[[name]] <- list(mae = mean(abs(states$logRevenue - predictions)), spearman = if (name == "naive mean") NULL else cor(states$logRevenue, predictions, method = "spearman"))
    states[[paste0("pred_", name)]] <- predictions
  }
  # The UK wholesaler's country elasticities applied unchanged; only the ranking is compared because the intercepts mean different things
  ukFit <- olsSummary(world[world$present == 1, ], "logRevenue", theories$gravity)
  beta <- setNames(ukFit$coefficients$estimate, ukFit$coefficients$term)
  transferred <- as.numeric(as.matrix(states[, columns]) %*% beta[columns])
  dropVif <- function(table) table[, setdiff(names(table), "vif")]
  summary <- list(states = nrow(states), hubState = hub$state, hubSellerRevenueShare = hub$share, rSquared = fit$rSquared, coefficients = dropVif(fit$coefficients),
                  ukCoefficients = dropVif(ukFit$coefficients), loso = loso,
                  ukElasticitiesSpearman = cor(transferred, states$logRevenue, method = "spearman"),
                  populationOnlySpearman = cor(states$logPopulation, states$logRevenue, method = "spearman"))
  list(states = states, summary = summary)
}

main <- function() {
  theories <- readInputJson("gen_theory_blocks.json")
  theories <- lapply(theories, as.character)
  world <- readInput("gen_world.csv")
  presence <- presenceTest(world, theories)
  loco <- locoTest(world, theories)
  scores <- worldScores(world, presence, loco, theories)
  gravity <- olsSummary(world[world$present == 1, ], "logRevenue", theories$gravity)
  customers <- customerTransfer(featureColumns("rfm", "behavioral"))
  logStep("customer transfer done")

  businessInput <- readInputJson("gen_business_profiles.json")
  repeatTransfer <- repeatPurchaseTransfer(readInput("gen_business_snapshots.csv"), lapply(businessInput, `[[`, "repeatCustomerShare"))
  brazil <- brazilGravity(readInput("gen_brazil_states.csv"), world, theories, readInputJson("gen_brazil_hub.json"))

  writeResultTable(presence$table, "generalization", "presence")
  writeResultTable(presence$scores, "generalization", "presenceScores")
  writeResultTable(loco$table, "generalization", "loco")
  writeResultTable(loco$predictions, "generalization", "locoPredictions")
  writeResultTable(scores$scored, "generalization", "scored")
  writeResultTable(customers$table, "generalization", "customers")
  writeResultTable(repeatTransfer, "generalization", "repeatTransfer")
  writeResultTable(brazil$states, "generalization", "brazilStates")
  writeResult(list(world = scores$summary, gravity = list(n = gravity$n, rSquared = gravity$rSquared, coefficients = gravity$coefficients[, setdiff(names(gravity$coefficients), "vif")]),
                   customers = customers$summary, brazil = brazil$summary), "generalization", "summary")
  print(presence$table[, c("model", "rocAuc", "prAuc")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
