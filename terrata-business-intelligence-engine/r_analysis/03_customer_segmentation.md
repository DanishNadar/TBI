03 · Customer segmentation: RFM, PCA, K-Means, and Gaussian mixtures
================

- [Baseline: RFM](#baseline-rfm)
- [Preprocessing](#preprocessing)
- [Principal component analysis](#principal-component-analysis)
- [Choosing the number of clusters](#choosing-the-number-of-clusters)
- [Refitting the clusters in R](#refitting-the-clusters-in-r)
- [Segment profiles](#segment-profiles)
- [Verdict](#verdict)

Segmentation asks whether 5,843 identified customers fall into natural
groups. It starts from the traditional RFM baseline and then lets an
unsupervised pipeline look for structure in sixteen behavioural
features.

## Baseline: RFM

Recency, frequency, and monetary value are each scored 1–5 by quintile,
and rules map score combinations to named segments.

``` r
kable(rfmRules, col.names = c("Segment", "Rule", "Meaning"))
```

| Segment | Rule | Meaning |
|:---|:---|:---|
| Champions | R\>=4 and F\>=4 and M\>=4 | Recent, frequent, high spenders. |
| Loyal | R\>=3 and F\>=4 | Order often and still active. |
| At risk (high value) | R\<=2 and (F\>=4 or M\>=4) | Valuable customers who have not ordered recently. |
| New | R\>=4 and F==1 | First order was recent. |
| Potential loyalists | R\>=4 and F\>=2 | Recent customers with a few orders. |
| Needs attention | R==3 | Average recency, below-average frequency. |
| Hibernating | R\<=2 | Low recency, frequency, and spend. |

``` r
rfmShares <- rfmSummary %>%
  mutate(customers = customers / sum(customers), revenue = revenue / sum(revenue)) %>%
  pivot_longer(c(customers, revenue), names_to = "measure", values_to = "share") %>%
  mutate(rfmSegment = reorder(rfmSegment, share))
ggplot(rfmShares, aes(share, rfmSegment, fill = measure)) +
  geom_col(position = position_dodge(width = 0.75), width = 0.7) +
  scale_fill_manual(values = c(customers = colours[["grey"]], revenue = colours[["orange"]]), labels = c("Share of customers", "Share of revenue"), name = NULL) +
  scale_x_continuous(labels = percent) +
  labs(title = "RFM segments: customers versus revenue", x = NULL, y = NULL)
```

<img src="03_customer_segmentation_files/figure-gfm/rfm-1.png" alt="" style="display: block; margin: auto;" />

Champions are 22% of customers and 69% of revenue. RFM is easy to
explain and needs no model, which makes it the baseline every later
method has to beat.

## Preprocessing

The sixteen features mix counts, money, ratios, and category shares on
very different scales. Skewed non-negative features (frequency, spend,
intervals, recency, tenure) are log-transformed with `log1p`, then every
feature is standardised to mean 0 and standard deviation 1. Without
scaling, K-Means would measure distance almost entirely in dollars,
because spend varies by thousands while category shares vary between 0
and 1.

``` r
logColumns <- c("frequency", "monetary", "avgOrderValue", "avgDistinctProducts", "productDiversity", "meanIntervalDays", "recencyDays", "tenureDays")
linearColumns <- c("intervalCv", "returnRate", "revenueTrend", "share_home_decor", "share_kitchen_dining", "share_bags", "share_seasonal", "share_stationery_party")
design <- features[, c(logColumns, linearColumns)]
design[logColumns] <- lapply(design[logColumns], function(x) log1p(pmax(x, 0)))
scaled <- scale(design)
```

## Principal component analysis

``` r
pca <- prcomp(scaled)
explained <- pca$sdev^2 / sum(pca$sdev^2)
tibble(component = seq_along(explained), explained, cumulative = cumsum(explained)) %>%
  ggplot(aes(component)) +
  geom_col(aes(y = explained), fill = colours["blue"], width = 0.7) +
  geom_line(aes(y = cumulative), colour = colours["orange"]) +
  geom_point(aes(y = cumulative), colour = colours["orange"]) +
  scale_y_continuous(labels = percent) +
  scale_x_continuous(breaks = 1:16) +
  labs(title = "Variance explained by each principal component", subtitle = "Bars: per component · line: cumulative", x = "Component", y = NULL)
```

<img src="03_customer_segmentation_files/figure-gfm/pca-1.png" alt="" style="display: block; margin: auto;" />

``` r
loadings <- as_tibble(pca$rotation[, 1:2], rownames = "feature") %>%
  pivot_longer(-feature, names_to = "component", values_to = "loading")
ggplot(loadings, aes(loading, reorder(feature, abs(loading)), fill = loading > 0)) +
  geom_col(width = 0.7) +
  facet_wrap(~component) +
  scale_fill_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), guide = "none") +
  labs(title = "Feature loadings on the first two components", x = "Loading", y = NULL)
```

<img src="03_customer_segmentation_files/figure-gfm/loadings-1.png" alt="" style="display: block; margin: auto;" />

PC1 explains 26.2% of the variance and loads on frequency, spend,
product diversity, and short intervals: it is an *engagement* axis. PC2
(12.1%) contrasts tenure with recent trend. Sixteen correlated features
therefore reduce largely to “how engaged is this customer” plus “how
long have they been around”.

## Choosing the number of clusters

``` r
kmeansSelection %>%
  select(k, silhouette, stabilityAriMean, daviesBouldin) %>%
  pivot_longer(-k) %>%
  mutate(name = recode(name, silhouette = "Silhouette (higher is better)", stabilityAriMean = "Bootstrap stability, ARI (higher is better)", daviesBouldin = "Davies-Bouldin (lower is better)")) %>%
  ggplot(aes(k, value)) +
  geom_line(colour = colours["blue"]) +
  geom_point(aes(colour = k == 4), size = 2.4) +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), guide = "none") +
  facet_wrap(~name, scales = "free_y") +
  scale_x_continuous(breaks = 2:10) +
  labs(title = "K-Means diagnostics for k = 2 to 10", subtitle = "k = 4 (orange) is the finest solution that stays stable across 20 bootstrap refits", x = "k", y = NULL)
```

<img src="03_customer_segmentation_files/figure-gfm/kmeans-selection-1.png" alt="" style="display: block; margin: auto;" />

``` r
ggplot(gmmSelection, aes(components, bic)) +
  geom_line(colour = colours["blue"]) + geom_point(colour = colours["blue"], size = 2.4) +
  scale_y_continuous(labels = label_comma()) +
  labs(title = "Gaussian mixture: BIC by number of components (R/segmentation.R)", x = "Components", y = "BIC (lower is better)")
```

<img src="03_customer_segmentation_files/figure-gfm/gmm-selection-1.png" alt="" style="display: block; margin: auto;" />

## Refitting the clusters in R

``` r
kmeansFit <- kmeans(scaled, centers = 4, nstart = 20, iter.max = 100)
sampleRows <- sample(nrow(scaled), 3000)
silhouetteR <- mean(silhouette(kmeansFit$cluster[sampleRows], dist(scaled[sampleRows, ]))[, 3])
agreementWithPipeline <- adjustedRandIndex(kmeansFit$cluster, features$cluster)
agreementWithRfm <- adjustedRandIndex(kmeansFit$cluster, features$rfmSegment)
mixture <- Mclust(scaled[sampleRows, ], G = 2:8, modelNames = c("EII", "VVI", "VVV"), verbose = FALSE)
kable(tibble(
  measure = c("Silhouette, R K-Means (3,000-customer sample)", "Agreement with the pipeline K-Means labels (ARI)", "Agreement with RFM segments (ARI)", "mclust model chosen by BIC (same sample)"),
  value = c(sprintf("%.3f", silhouetteR), sprintf("%.2f", agreementWithPipeline), sprintf("%.2f", agreementWithRfm), sprintf("%s, %d components", mixture$modelName, mixture$G))
), col.names = c("R replication", ""))
```

| R replication                                    |                   |
|:-------------------------------------------------|:------------------|
| Silhouette, R K-Means (3,000-customer sample)    | 0.148             |
| Agreement with the pipeline K-Means labels (ARI) | 1.00              |
| Agreement with RFM segments (ARI)                | 0.29              |
| mclust model chosen by BIC (same sample)         | VVV, 2 components |

Cluster numbers are arbitrary, so agreement is measured with the
adjusted Rand index (1 = identical partitions, 0 = chance). A fresh
K-Means run here recovers essentially the same partition as the pipeline
model in `R/segmentation.R`, so the segments do not depend on one lucky
start.

``` r
segmentName <- setNames(sub(" buyers.*$", "", profiles$name), profiles$cluster)
tibble(pc1 = pca$x[, 1], pc2 = pca$x[, 2], segment = segmentName[as.character(features$cluster)]) %>%
  ggplot(aes(pc1, pc2, colour = segment)) +
  geom_point(size = 0.8, alpha = 0.5) +
  scale_colour_manual(values = categorical, name = NULL) +
  guides(colour = guide_legend(override.aes = list(size = 3, alpha = 1), nrow = 2)) +
  labs(title = "Customers in PCA space, coloured by K-Means segment",
       x = sprintf("PC1 · engagement (%s)", fmtPct(explained[1])), y = sprintf("PC2 · tenure and trend (%s)", fmtPct(explained[2])))
```

<img src="03_customer_segmentation_files/figure-gfm/scatter-1.png" alt="" style="display: block; margin: auto;" />

## Segment profiles

``` r
kable(profiles %>% transmute(segment = sub(" \\(.*$", "", name), customers = fmtNum(customers), customerShare = fmtPct(customerShare), revenueShare = fmtPct(revenueShare),
                             medianSpend = fmtUsd(medianSpend), medianOrders, medianRecency = round(medianRecencyDays), strategy),
      col.names = c("Segment", "Customers", "Share", "Revenue share", "Median spend", "Median orders", "Days since last order", "Suggested treatment"))
```

| Segment | Customers | Share | Revenue share | Median spend | Median orders | Days since last order | Suggested treatment |
|:---|:---|:---|:---|:---|---:|---:|:---|
| High-value active frequent buyers | 2,422 | 41.5% | 87.6% | \$4,079 | 8 | 33 | Protect: account management, early access to seasonal ranges, and cross-sell from co-purchase rules. |
| Mid-value lapsed occasional buyers | 1,764 | 30.2% | 7.8% | \$852 | 2 | 373 | Nurture: seasonal reminders and category-based recommendations. |
| Low-value active one-off buyers | 623 | 10.7% | 2.6% | \$660 | 1 | 26 | Convert: a second-order incentive within 30-60 days and bestseller recommendations. |
| Low-value lapsed one-off buyers | 1,034 | 17.7% | 2.0% | \$302 | 1 | 366 | Convert: a second-order incentive within 30-60 days and bestseller recommendations. |

## Verdict

``` r
kable(comparison %>% mutate(across(where(is.numeric), ~ round(.x, 3))),
      col.names = c("Method", "Silhouette", "Davies-Bouldin", "Calinski-Harabasz", "ARI with RFM", "ARI K-Means vs GMM"))
```

| Method | Silhouette | Davies-Bouldin | Calinski-Harabasz | ARI with RFM | ARI K-Means vs GMM |
|:---|---:|---:|---:|---:|---:|
| K-Means (k=4) | 0.151 | 2.067 | 845.320 | 0.295 | 0.305 |
| GMM full covariance (k=4) | 0.066 | 2.638 | 554.751 | 0.297 | 0.305 |

A silhouette of 0.15 means the clusters overlap heavily: customers form
a continuum of engagement rather than distinct groups. The richer
pipeline mostly re-describes the engagement tiers RFM already captures
(ARI 0.29), and K-Means and the Gaussian mixture disagree with each
other almost as much. Segments describe who *was* valuable; they do not
say who *will* buy. That limitation is what moved the project from
description to supervised prediction.
