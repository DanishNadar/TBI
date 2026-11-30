# Behavioural segmentation: log-scaled, standardized features -> PCA -> K-Means, compared with Gaussian mixtures and the RFM segments.

source("R/common.R")
suppressPackageStartupMessages({
  library(cluster)
  library(mclust)
})

logFeatures <- c("frequency", "monetary", "avgOrderValue", "avgDistinctProducts", "productDiversity", "meanIntervalDays", "recencyDays", "tenureDays")
linearFeatures <- c("intervalCv", "returnRate", "revenueTrend", "share_home_decor", "share_kitchen_dining", "share_bags", "share_seasonal", "share_stationery_party")
segmentFeatures <- c(logFeatures, linearFeatures)

sampledSilhouette <- function(scaled, labels, sampleSize, seed) {
  if (length(unique(labels)) < 2) return(NA_real_)
  set.seed(seed)
  index <- sample.int(nrow(scaled), min(sampleSize, nrow(scaled)))
  mean(silhouette(labels[index], dist(scaled[index, ]))[, "sil_width"])
}

calinskiHarabasz <- function(scaled, labels) {
  overall <- colMeans(scaled)
  groups <- split(seq_len(nrow(scaled)), labels)
  between <- sum(sapply(groups, function(rows) length(rows) * sum((colMeans(scaled[rows, , drop = FALSE]) - overall)^2)))
  within <- sum(sapply(groups, function(rows) sum(sweep(scaled[rows, , drop = FALSE], 2, colMeans(scaled[rows, , drop = FALSE]))^2)))
  (between / (length(groups) - 1)) / (within / (nrow(scaled) - length(groups)))
}

daviesBouldin <- function(scaled, labels) {
  groups <- split(seq_len(nrow(scaled)), labels)
  centers <- t(sapply(groups, function(rows) colMeans(scaled[rows, , drop = FALSE])))
  spread <- sapply(seq_along(groups), function(i) mean(sqrt(rowSums(sweep(scaled[groups[[i]], , drop = FALSE], 2, centers[i, ])^2))))
  separation <- as.matrix(dist(centers))
  mean(sapply(seq_along(groups), function(i) max((spread[i] + spread[-i]) / separation[i, -i])))
}

nearestCenter <- function(scaled, centers) {
  distances <- sapply(seq_len(nrow(centers)), function(i) rowSums(sweep(scaled, 2, centers[i, ])^2))
  max.col(-distances)
}

# Fit quality and stability (bootstrap refits on 80% subsamples compared on the full data) for each k
selectKMeans <- function(scaled, config) {
  rows <- lapply(config$kRange, function(k) {
    set.seed(seed)
    model <- kmeans(scaled, k, nstart = 10, iter.max = 100)
    agreements <- sapply(seq_len(config$stabilityBootstraps), function(draw) {
      set.seed(seed + draw)
      index <- sample.int(nrow(scaled), floor(0.8 * nrow(scaled)))
      refit <- kmeans(scaled[index, ], k, nstart = 3, iter.max = 100)
      adjustedRandIndex(model$cluster, nearestCenter(scaled, refit$centers))
    })
    data.frame(k = k, inertia = model$tot.withinss, silhouette = sampledSilhouette(scaled, model$cluster, config$silhouetteSample, seed),
               calinskiHarabasz = calinskiHarabasz(scaled, model$cluster), daviesBouldin = daviesBouldin(scaled, model$cluster),
               stabilityAriMean = mean(agreements), stabilityAriStd = sqrt(mean((agreements - mean(agreements))^2)),
               smallestClusterShare = min(table(model$cluster)) / nrow(scaled))
  })
  do.call(rbind, rows)
}

# Most granular k >= 3 that is stable under resampling and has no tiny cluster; silhouette alone picks k = 3, which repeats RFM's recency split
chooseK <- function(selection, config) {
  eligible <- selection[selection$k >= 3 & selection$stabilityAriMean >= config$minStabilityAri & selection$smallestClusterShare >= config$minClusterShare, ]
  if (!nrow(eligible)) eligible <- head(selection[selection$k >= 3, ][order(-selection$silhouette[selection$k >= 3]), ], 1)
  max(eligible$k)
}

# Full-covariance mixtures with a conjugate prior that keeps zero-inflated share features from producing singular components
fitMixture <- function(scaled, components) Mclust(scaled, G = components, modelNames = "VVV", prior = priorControl(), verbose = FALSE)

selectGmm <- function(scaled, config) {
  rows <- lapply(config$gmmComponents, function(components) {
    model <- fitMixture(scaled, components)
    parameters <- nMclustParams("VVV", ncol(scaled), components)
    data.frame(components = components, bic = -model$bic, aic = -2 * model$loglik + 2 * parameters,
               silhouette = sampledSilhouette(scaled, model$classification, config$silhouetteSample, seed), meanMaxPosterior = mean(apply(model$z, 1, max)))
  })
  do.call(rbind, rows)
}

main <- function() {
  config <- settings$segmentation
  features <- readInput("segmentation_input.csv")
  scaler <- fitScaler(features, segmentFeatures, logColumns = logFeatures)
  scaled <- applyScaler(scaler, features)
  pca <- prcomp(scaled, center = FALSE, scale. = FALSE)
  explained <- pca$sdev^2 / sum(pca$sdev^2)

  selection <- selectKMeans(scaled, config)
  chosenK <- chooseK(selection, config)
  set.seed(seed)
  kmeansModel <- kmeans(scaled, chosenK, nstart = 20, iter.max = 100)
  gmmSelection <- selectGmm(scaled, config)
  chosenGmm <- gmmSelection$components[which.min(gmmSelection$bic)]
  gmmModel <- fitMixture(scaled, chosenK)
  kmeansLabels <- kmeansModel$cluster - 1
  gmmLabels <- gmmModel$classification - 1
  rfmCodes <- as.integer(factor(features$rfmSegment))

  comparison <- data.frame(
    method = c(sprintf("K-Means (k=%d)", chosenK), sprintf("GMM full covariance (k=%d)", chosenK)),
    silhouette = c(sampledSilhouette(scaled, kmeansLabels, 4000, seed), sampledSilhouette(scaled, gmmLabels, 4000, seed)),
    daviesBouldin = c(daviesBouldin(scaled, kmeansLabels), daviesBouldin(scaled, gmmLabels)),
    calinskiHarabasz = c(calinskiHarabasz(scaled, kmeansLabels), calinskiHarabasz(scaled, gmmLabels)),
    ariWithRfm = c(adjustedRandIndex(rfmCodes, kmeansLabels), adjustedRandIndex(rfmCodes, gmmLabels)),
    ariKMeansVsGmm = adjustedRandIndex(kmeansLabels, gmmLabels)
  )
  writeTable(selection, "seg_kmeans_selection")
  writeTable(gmmSelection, "seg_gmm_selection")
  writeTable(comparison, "seg_method_comparison")
  loadings <- data.frame(feature = segmentFeatures, pca$rotation[, 1:4], check.names = FALSE)
  names(loadings) <- c("", "PC1", "PC2", "PC3", "PC4")
  writeTable(loadings, "seg_pca_loadings")

  writeResultTable(data.frame(customerId = features$customerId, cluster = kmeansLabels, gmmComponent = gmmLabels,
                              gmmMaxPosterior = apply(gmmModel$z, 1, max), pc1 = pca$x[, 1], pc2 = pca$x[, 2]), "segmentation", "assignments")
  writeResultTable(data.frame(customerId = features$customerId, scaled, check.names = FALSE), "segmentation", "scaledFeatures")
  writeResult(list(chosenK = chosenK, chosenGmmByBic = chosenGmm, explainedVariance = explained), "segmentation", "summary")
  saveModel(list(scaler = scaler, pca = pca, kmeans = kmeansModel, gmm = gmmModel, features = segmentFeatures, asOf = config$asOf), "segmentation")
  print(comparison, row.names = FALSE)
}

if (sys.nframe() == 0) main()
