# PCA, K-Means, and Gaussian mixtures (ISLR Ch. 12) on the customer segmentation features. Same 16 features, log transforms, and k as models/segmentation/segmentation.py.
source("r_analysis/00_setup.R")

frame <- readInput("segmentation_features.csv")
logFeatures <- c("frequency", "monetary", "avgOrderValue", "avgDistinctProducts", "productDiversity", "meanIntervalDays", "recencyDays", "tenureDays")
linearFeatures <- c("intervalCv", "returnRate", "revenueTrend", "share_home_decor", "share_kitchen_dining", "share_bags", "share_seasonal", "share_stationery_party")
design <- frame[, c(logFeatures, linearFeatures)]
for (column in logFeatures) design[[column]] <- log1p(pmax(design[[column]], 0))
scaled <- scale(design)

pca <- prcomp(scaled)
explained <- pca$sdev^2 / sum(pca$sdev^2)
print(round(pca$rotation[, 1:3], 3))

k <- length(unique(frame$cluster))
kmeansFit <- kmeans(scaled, centers = k, nstart = 20, iter.max = 100)
silhouetteMean <- mean(silhouette(kmeansFit$cluster, dist(scaled[sample(nrow(scaled), 3000), ]))[, 3], na.rm = TRUE)
agreement <- adjustedRandIndex(kmeansFit$cluster, frame$cluster)

# mclust chooses covariance structure and component count by BIC
mixture <- Mclust(scaled, G = 2:8, verbose = FALSE)

pdf(NULL)
scores <- data.frame(pc1 = pca$x[, 1], pc2 = pca$x[, 2], cluster = factor(kmeansFit$cluster))
plot <- ggplot(scores, aes(pc1, pc2, colour = cluster)) + geom_point(size = 0.7, alpha = 0.5) + scale_colour_manual(values = PALETTE) +
  labs(title = sprintf("R: PCA projection with K-Means (k = %d)", k), x = sprintf("PC1 (%.0f%%)", 100 * explained[1]), y = sprintf("PC2 (%.0f%%)", 100 * explained[2])) + themeEngine
ggsave(file.path(FIGURE_DIR, "r_pca_kmeans.png"), plot, width = 7, height = 5, dpi = 150)

pythonSegmentation <- fromJSON(file.path("outputs", "metrics", "segmentation.json"))
result <- list(
  explainedVariance = explained[1:6], pythonExplainedVariance = pythonSegmentation$pcaExplainedVariance[1:6],
  kmeansK = k, kmeansSizes = as.list(table(kmeansFit$cluster)), adjustedRandWithPython = agreement, silhouetteSample = silhouetteMean,
  mclustModel = mixture$modelName, mclustComponents = mixture$G, mclustBic = max(mixture$BIC, na.rm = TRUE),
  note = "PCA variance shares should match Python exactly (same scaling up to the n vs n-1 SD convention). K-Means labels are compared with the adjusted Rand index because label numbers are arbitrary."
)
saveResult(result, "pca_clustering")
print(result[c("explainedVariance", "pythonExplainedVariance", "adjustedRandWithPython", "mclustModel", "mclustComponents")])
