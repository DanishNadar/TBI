# Cross-sell recommendations: four candidate recommenders, a gradient-boosted reranker, evaluation on later purchases, and final top-5 lists.

source("R/common.R")
suppressPackageStartupMessages({
  library(Matrix)
  library(irlba)
  library(gbm)
})

sources <- c("popularity", "associationRules", "itemCF", "matrixFactorization")
methodLabels <- c(popularity = "Popularity", associationRules = "Association rules", itemCF = "Item-item CF", matrixFactorization = "Matrix factorization (SVD)",
                  rankFusion = "Rank fusion (untrained hybrid)", reranker = "Learned reranker (GBM)")
# Purchase times are POSIXct, whose arithmetic is in seconds
secondsPerDay <- 86400
rerankFeatures <- c(paste0(sources, "Score"), paste0(sources, "Rank"), "ruleLift", "customerOrders", "customerRecencyDays", "customerItemsOwned",
                    "categoryAffinity", "itemMedianPrice", "itemTrend", "itemCustomers")

# History before a cutoff as a customer x item matrix of distinct-invoice counts, restricted to items bought by enough customers
interactionData <- function(lines, cutoff, minItemCustomers) {
  history <- lines[lines$invoiceDate < cutoff, ]
  itemCustomers <- tapply(history$customerId, history$stockCode, function(ids) length(unique(ids)))
  history <- history[history$stockCode %in% names(itemCustomers)[itemCustomers >= minItemCustomers], ]
  items <- sort(unique(history$stockCode))
  customers <- sort(unique(history$customerId))
  pairs <- unique(history[, c("customerId", "stockCode", "invoice")])
  counts <- aggregate(invoice ~ customerId + stockCode, data = pairs, FUN = length)
  matrix <- sparseMatrix(i = match(counts$customerId, customers), j = match(counts$stockCode, items), x = counts$invoice, dims = c(length(customers), length(items)))
  list(cutoff = cutoff, history = history, items = items, customers = customers, counts = matrix, binary = (matrix > 0) * 1)
}

# Already-bought items are removed, because the goal is cross-selling products that are new to the customer
maskOwned <- function(data, scores) {
  owned <- summary(data$binary)
  scores[cbind(owned$i, owned$j)] <- -Inf
  scores
}

ownedItems <- function(data) {
  owned <- summary(data$binary)
  split(owned$j, factor(owned$i, levels = seq_along(data$customers)))
}

fitPopularity <- function(data, windowDays = 90) {
  recent <- data$history[data$history$invoiceDate >= data$cutoff - windowDays * secondsPerDay, ]
  reach <- tapply(recent$customerId, recent$stockCode, function(ids) length(unique(ids)))
  scores <- numeric(length(data$items))
  scores[match(names(reach), data$items)] <- reach / length(data$customers)
  list(itemScores = scores)
}

# Pairwise rules A -> B from invoice baskets; pairs seen in fewer baskets than the minimum are dropped as unstable
fitAssociationRules <- function(data, minSupportCount) {
  history <- data$history
  invoices <- factor(history$invoice)
  baskets <- sparseMatrix(i = as.integer(invoices), j = match(history$stockCode, data$items), x = 1, dims = c(nlevels(invoices), length(data$items)))
  baskets@x[] <- 1
  coOccurrence <- as.matrix(crossprod(baskets))
  itemCounts <- diag(coOccurrence)
  diag(coOccurrence) <- 0
  coOccurrence[coOccurrence < minSupportCount] <- 0
  confidence <- coOccurrence / itemCounts
  confidence[!is.finite(confidence)] <- 0
  lift <- sweep(confidence, 2, itemCounts / nlevels(invoices), "/")
  lift[!is.finite(lift)] <- 0
  list(pairCounts = coOccurrence, itemCounts = itemCounts, confidence = confidence, lift = lift, basketCount = nlevels(invoices))
}

# For every customer, the best value over the items they own, for each candidate item
rowMaxOverOwned <- function(values, owned, itemCount) {
  t(vapply(owned, function(items) if (length(items)) do.call(pmax, lapply(items, function(item) values[item, ])) else numeric(itemCount), numeric(itemCount)))
}

# Item-item cosine similarity of log-dampened purchase vectors, so one bulk buyer does not dominate an item
fitItemSimilarity <- function(data) {
  weighted <- data$counts
  weighted@x <- log1p(weighted@x)
  itemVectors <- t(weighted)
  norms <- sqrt(rowSums(itemVectors^2))
  norms[norms == 0] <- 1
  itemVectors <- Diagonal(x = 1 / norms) %*% itemVectors
  similarity <- as.matrix(tcrossprod(itemVectors))
  diag(similarity) <- 0
  list(similarity = similarity)
}

# Truncated SVD of the log-count purchase matrix weighted by inverse customer frequency
fitFactorModel <- function(data, components) {
  weighted <- data$counts
  weighted@x <- log1p(weighted@x)
  idf <- log(length(data$customers) / (1 + colSums(data$binary)))
  weighted <- weighted %*% Diagonal(x = idf)
  set.seed(seed)
  decomposition <- irlba(weighted, nv = components)
  customerFactors <- decomposition$u %*% diag(decomposition$d)
  columnVariance <- colMeans(weighted^2) - colMeans(weighted)^2
  list(customerFactors = customerFactors, itemFactors = decomposition$v,
       explainedVariance = sum(apply(customerFactors, 2, function(column) mean(column^2) - mean(column)^2)) / sum(columnVariance))
}

fitAndScore <- function(data, config) {
  owned <- ownedItems(data)
  popularity <- fitPopularity(data)
  rules <- fitAssociationRules(data, config$minRuleSupportCount)
  similarity <- fitItemSimilarity(data)
  factors <- fitFactorModel(data, config$svdComponents)
  ownedCount <- pmax(rowSums(data$binary), 1)
  scores <- list(
    popularity = maskOwned(data, matrix(popularity$itemScores, nrow = length(data$customers), ncol = length(data$items), byrow = TRUE)),
    associationRules = maskOwned(data, rowMaxOverOwned(rules$confidence, owned, length(data$items))),
    itemCF = maskOwned(data, as.matrix(data$binary %*% similarity$similarity) / ownedCount),
    matrixFactorization = maskOwned(data, factors$customerFactors %*% t(factors$itemFactors))
  )
  list(scores = scores, popularity = popularity, rules = rules, similarity = similarity, factors = factors, owned = owned,
       ruleLiftMax = rowMaxOverOwned(rules$lift, owned, length(data$items)))
}

# Column indices of the k highest scores in every row, best first (ties broken by column index)
topItems <- function(scores, k) t(apply(scores, 1, function(row) order(-row, method = "radix")[seq_len(k)]))

topLists <- function(data, top) setNames(lapply(seq_len(nrow(top)), function(row) data$items[top[row, ]]), data$customers)

# Items each known customer bought in [start, end) that they had not bought before start
futureNewItems <- function(lines, data, start, end) {
  future <- lines[lines$invoiceDate >= start & lines$invoiceDate < end & lines$customerId %in% data$customers & lines$stockCode %in% data$items, ]
  owned <- split(data$history$stockCode, data$history$customerId)
  bought <- split(future$stockCode, future$customerId)
  setNames(lapply(names(bought), function(customer) setdiff(unique(bought[[customer]]), owned[[customer]])), names(bought))
}

# Precision, recall, hit rate, and NDCG at k over customers with at least one new future item, with bootstrap intervals over customers
recommendationMetrics <- function(lists, truth, k, catalogSize, draws = 0) {
  truth <- truth[sapply(truth, length) > 0]
  perCustomer <- t(sapply(names(truth), function(customer) {
    relevant <- truth[[customer]]
    recommended <- head(lists[[customer]], k)
    hits <- recommended %in% relevant
    ideal <- sum(1 / log2(seq_len(min(length(relevant), k)) + 1))
    c(precision = sum(hits) / k, recall = sum(hits) / length(relevant), hitRate = as.numeric(any(hits)), ndcg = sum(hits / log2(seq_along(recommended) + 1)) / ideal)
  }))
  recommended <- unique(unlist(lapply(names(truth), function(customer) head(lists[[customer]], k))))
  result <- setNames(as.list(colMeans(perCustomer)), paste0(colnames(perCustomer), "At", k))
  result$catalogCoverage <- length(recommended) / catalogSize
  result$evaluatedCustomers <- nrow(perCustomer)
  if (draws) {
    set.seed(seed)
    samples <- replicate(draws, sample.int(nrow(perCustomer), nrow(perCustomer), replace = TRUE))
    for (metric in colnames(perCustomer)) {
      means <- apply(samples, 2, function(index) mean(perCustomer[index, metric]))
      result[[paste0(metric, "At", k, "CiLow")]] <- quantile(means, 0.025, names = FALSE)
      result[[paste0(metric, "At", k, "CiHigh")]] <- quantile(means, 0.975, names = FALSE)
    }
  }
  result
}

# Reciprocal-rank fusion of the four sources without training: sum of 1 / (60 + rank)
rankFusion <- function(scores, depth) {
  fused <- matrix(0, nrow(scores[[1]]), ncol(scores[[1]]))
  for (source in sources) {
    top <- topItems(scores[[source]], depth)
    fused[cbind(rep(seq_len(nrow(top)), each = depth), as.vector(t(top)))] <- fused[cbind(rep(seq_len(nrow(top)), each = depth), as.vector(t(top)))] +
      rep(1 / (60 + seq_len(depth)), nrow(top))
  }
  fused
}

# Union of each source's top items per customer, with the reranker's features
candidateFrame <- function(data, fitted, lines, depth) {
  scores <- fitted$scores
  tops <- lapply(scores, topItems, k = depth)
  pairs <- unique(do.call(rbind, lapply(tops, function(top) cbind(row = rep(seq_len(nrow(top)), each = depth), column = as.vector(t(top))))))
  pairs <- pairs[order(pairs[, "row"], pairs[, "column"]), ]
  frame <- data.frame(row = pairs[, "row"], column = pairs[, "column"])
  for (source in sources) {
    values <- scores[[source]][pairs]
    frame[[paste0(source, "Score")]] <- ifelse(is.finite(values), values, 0)
    rankMatrix <- matrix(depth + 1L, nrow(scores[[source]]), ncol(scores[[source]]))
    rankMatrix[cbind(rep(seq_len(nrow(tops[[source]])), each = depth), as.vector(t(tops[[source]])))] <- rep(seq_len(depth), nrow(tops[[source]]))
    frame[[paste0(source, "Rank")]] <- rankMatrix[pairs]
  }
  frame$ruleLift <- fitted$ruleLiftMax[pairs]
  history <- data$history
  frame$customerId <- data$customers[frame$row]
  frame$stockCode <- data$items[frame$column]
  orders <- tapply(history$invoice, history$customerId, function(ids) length(unique(ids)))
  last <- tapply(history$invoiceDate, history$customerId, max)
  frame$customerOrders <- as.numeric(orders[as.character(frame$customerId)])
  frame$customerRecencyDays <- floor(as.numeric(data$cutoff - as.POSIXct(last[as.character(frame$customerId)], origin = "1970-01-01", tz = "UTC"), units = "days"))
  frame$customerItemsOwned <- rowSums(data$binary)[frame$row]

  itemCategory <- tapply(lines$category, lines$stockCode, `[`, 1)
  spend <- tapply(history$revenue, list(history$customerId, history$category), sum)
  spend[is.na(spend)] <- 0
  shares <- spend / rowSums(spend)
  category <- itemCategory[frame$stockCode]
  frame$categoryAffinity <- ifelse(category %in% colnames(shares), shares[cbind(match(as.character(frame$customerId), rownames(shares)), match(category, colnames(shares)))], 0)
  frame$categoryAffinity[is.na(frame$categoryAffinity)] <- 0

  medianPrice <- tapply(history$price, history$stockCode, median)
  customersPerItem <- tapply(history$customerId, history$stockCode, function(ids) length(unique(ids)))
  distinctBuyers <- function(rows) tapply(history$customerId[rows], history$stockCode[rows], function(ids) length(unique(ids)))
  recent <- distinctBuyers(history$invoiceDate >= data$cutoff - 30 * secondsPerDay)
  prior <- distinctBuyers(history$invoiceDate < data$cutoff - 30 * secondsPerDay & history$invoiceDate >= data$cutoff - 90 * secondsPerDay)
  valueOrZero <- function(table, keys) ifelse(is.na(table[keys]), 0, table[keys])
  frame$itemMedianPrice <- as.numeric(medianPrice[frame$stockCode])
  frame$itemCustomers <- as.numeric(customersPerItem[frame$stockCode])
  frame$itemTrend <- log1p(valueOrZero(recent, frame$stockCode)) - log1p(valueOrZero(prior, frame$stockCode) / 2)
  frame
}

labelCandidates <- function(frame, truth) {
  truthKeys <- unlist(lapply(names(truth), function(customer) paste(customer, truth[[customer]])))
  frame$label <- as.integer(paste(frame$customerId, frame$stockCode) %in% truthKeys)
  frame
}

# All positives plus a random sample of negatives from customers who had at least one positive
sampleTraining <- function(frame, negativesPerPositive) {
  positives <- frame[frame$label == 1, ]
  negatives <- frame[frame$label == 0 & frame$customerId %in% positives$customerId, ]
  set.seed(seed)
  negatives <- negatives[sample.int(nrow(negatives), min(nrow(negatives), negativesPerPositive * nrow(positives))), ]
  sampled <- rbind(positives, negatives)
  sampled[sample.int(nrow(sampled)), ]
}

fitReranker <- function(sample) {
  set.seed(seed)
  gbm.fit(sample[, rerankFeatures], sample$label, distribution = "bernoulli", n.trees = 300, interaction.depth = 4, shrinkage = 0.05,
          n.minobsinnode = 20, bag.fraction = 0.8, verbose = FALSE)
}

scoreCandidates <- function(frame, reranker) {
  frame$score <- predict(reranker, frame[, rerankFeatures], n.trees = reranker$n.trees, type = "response")
  frame[order(frame$customerId, -frame$score), ]
}

rerankedLists <- function(scored, k) lapply(split(scored$stockCode, scored$customerId), head, k)

# Customers first seen in the test window get the popularity fallback, measured on what they bought
coldStart <- function(lines, data, popularity, start, end, k) {
  future <- lines[lines$invoiceDate >= start & lines$invoiceDate < end, ]
  newCustomers <- setdiff(unique(future$customerId), data$customers)
  known <- future[future$customerId %in% newCustomers & future$stockCode %in% data$items, ]
  truth <- lapply(split(known$stockCode, known$customerId), unique)
  ranking <- data$items[order(-popularity$itemScores, method = "radix")[seq_len(k)]]
  metrics <- recommendationMetrics(setNames(rep(list(ranking), length(truth)), names(truth)), truth, k, length(data$items))
  metrics$newCustomers <- length(newCustomers)
  metrics
}

rulesTable <- function(data, rules) {
  pairs <- which(rules$pairCounts > 0, arr.ind = TRUE)
  table <- data.frame(antecedent = data$items[pairs[, 1]], consequent = data$items[pairs[, 2]], pairCount = rules$pairCounts[pairs],
                      support = rules$pairCounts[pairs] / rules$basketCount, confidence = rules$confidence[pairs], lift = rules$lift[pairs])
  table[order(-table$lift, -table$pairCount), ]
}

# Evidence for a recommendation: the owned item with the strongest rule and the most similar owned item
recommendationEvidence <- function(frame, data, fitted) {
  bestOwned <- function(values) mapply(function(row, item) {
    owned <- fitted$owned[[row]]
    owned[which.max(values[owned, item])]
  }, frame$row, frame$column)
  ruleOwned <- bestOwned(fitted$rules$confidence)
  similarOwned <- bestOwned(fitted$similarity$similarity)
  data.frame(becauseBought = data$items[ruleOwned], confidence = fitted$rules$confidence[cbind(ruleOwned, frame$column)],
             lift = fitted$rules$lift[cbind(ruleOwned, frame$column)], pairBaskets = fitted$rules$pairCounts[cbind(ruleOwned, frame$column)],
             mostSimilarOwned = data$items[similarOwned], similarity = fitted$similarity$similarity[cbind(similarOwned, frame$column)])
}

main <- function() {
  config <- settings$recommendations
  k <- config$k
  depth <- config$candidatesPerSource
  lines <- readInput("recommendation_lines.csv")
  lines$invoiceDate <- as.POSIXct(lines$invoiceDate, tz = "UTC")
  lines$stockCode <- as.character(lines$stockCode)
  dates <- lapply(config[c("trainCutoff", "testCutoff", "dataEnd")], as.POSIXct, tz = "UTC")

  logStep("reranker training window")
  trainData <- interactionData(lines, dates$trainCutoff, config$minItemCustomers)
  trainFitted <- fitAndScore(trainData, config)
  trainTruth <- futureNewItems(lines, trainData, dates$trainCutoff, dates$testCutoff)
  trainCandidates <- labelCandidates(candidateFrame(trainData, trainFitted, lines, depth), trainTruth)
  trainSample <- sampleTraining(trainCandidates, config$negativesPerPositive)
  reranker <- fitReranker(trainSample)
  rm(trainFitted)

  logStep("test window")
  testData <- interactionData(lines, dates$testCutoff, config$minItemCustomers)
  testFitted <- fitAndScore(testData, config)
  truth <- futureNewItems(lines, testData, dates$testCutoff, dates$dataEnd)
  catalog <- length(testData$items)
  rows <- lapply(sources, function(source) c(method = source, recommendationMetrics(topLists(testData, topItems(testFitted$scores[[source]], k)), truth, k, catalog, draws = 500)))
  rows[[length(rows) + 1]] <- c(method = "rankFusion", recommendationMetrics(topLists(testData, topItems(rankFusion(testFitted$scores, depth), k)), truth, k, catalog, draws = 500))
  testCandidates <- labelCandidates(candidateFrame(testData, testFitted, lines, depth), truth)
  scoredTest <- scoreCandidates(testCandidates, reranker)
  rows[[length(rows) + 1]] <- c(method = "reranker", recommendationMetrics(rerankedLists(scoredTest, k), truth, k, catalog, draws = 500))
  table <- do.call(rbind, lapply(rows, as.data.frame))
  table$label <- unname(methodLabels[table$method])
  candidateRecall <- sum(testCandidates$label) / sum(sapply(truth, length))

  logStep("reranker importance")
  # Importance on the candidates of 1,500 sampled customers keeps the 48 shuffled predictions affordable
  set.seed(seed)
  sampledCustomers <- sample(unique(testCandidates$customerId), min(1500, length(unique(testCandidates$customerId))))
  importanceRows <- testCandidates[testCandidates$customerId %in% sampledCustomers, ]
  importance <- permutationImportance(function(frame) predict(reranker, frame[, rerankFeatures], n.trees = reranker$n.trees, type = "response"),
                                      importanceRows, importanceRows$label, rerankFeatures, averagePrecision, repeats = 3, seed = seed)
  rules <- rulesTable(testData, testFitted$rules)
  writeTable(table, "rec_model_comparison")
  writeTable(importance, "rec_reranker_importance")
  writeResultTable(head(rules, 500), "recommendations", "topRules")
  coldStartMetrics <- coldStart(lines, testData, testFitted$popularity, dates$testCutoff, dates$dataEnd, k)
  svdExplained <- testFitted$factors$explainedVariance
  rm(testFitted)

  logStep("final recommendations")
  finalSample <- sampleTraining(testCandidates, config$negativesPerPositive)
  finalReranker <- fitReranker(finalSample)
  finalData <- interactionData(lines, dates$dataEnd, config$minItemCustomers)
  finalFitted <- fitAndScore(finalData, config)
  finalScored <- scoreCandidates(candidateFrame(finalData, finalFitted, lines, depth), finalReranker)
  recommendations <- do.call(rbind, lapply(split(finalScored, finalScored$customerId), head, 5))
  recommendations$rank <- ave(recommendations$score, recommendations$customerId, FUN = seq_along)
  recommendations <- cbind(recommendations, recommendationEvidence(recommendations, finalData, finalFitted))
  keep <- c("customerId", "rank", "stockCode", "score", "becauseBought", "confidence", "lift", "pairBaskets", "mostSimilarOwned", "similarity",
            "categoryAffinity", "popularityRank", "itemCustomers")
  writeResultTable(recommendations[, keep], "recommendations", "finalRecommendations")
  saveModel(list(reranker = finalReranker, features = rerankFeatures, trainedOnWindow = c(config$testCutoff, config$dataEnd)), "recommendation_reranker")

  write_json(list(k = k, trainCutoff = config$trainCutoff, testCutoff = config$testCutoff, dataEnd = config$dataEnd, catalogItems = catalog,
                  testCustomers = length(testData$customers), customersWithNewPurchases = sum(sapply(truth, length) > 0), candidateRecall = candidateRecall,
                  trainingPairs = nrow(trainSample), trainingPositives = sum(trainSample$label), comparison = table, coldStart = coldStartMetrics,
                  svdExplainedVariance = svdExplained, rulesWithMinSupport = nrow(rules), finalRecommendationCustomers = length(unique(recommendations$customerId))),
             "outputs/metrics/recommendations.json", auto_unbox = TRUE, digits = NA, na = "null", pretty = TRUE)
  print(table[, c("label", paste0(c("precision", "recall", "hitRate", "ndcg"), "At", k), "catalogCoverage")], row.names = FALSE)
}

if (sys.nframe() == 0) main()
