# 4. Customer segmentation

## Methods
**A. RFM baseline** (`models/baselines/rfm.py`): recency, frequency, and monetary value as of 2011-12-10, each scored 1-5 by rank quintiles; segments from ordered rules:

| segment | rule | meaning |
|---|---|---|
| Champions | R>=4 and F>=4 and M>=4 | Recent, frequent, high spenders. |
| Loyal | R>=3 and F>=4 | Order often and still active. |
| At risk (high value) | R<=2 and (F>=4 or M>=4) | Valuable customers who have not ordered recently. |
| New | R>=4 and F==1 | First order was recent. |
| Potential loyalists | R>=4 and F>=2 | Recent customers with a few orders. |
| Needs attention | R==3 | Average recency, below-average frequency. |
| Hibernating | R<=2 | Low recency, frequency, and spend. |

**B. Behavioural features** (`features/customerFeatures.py`): average order value, items per order, product range, mean and coefficient of variation of inter-order gaps, return rate, recent-vs-prior 90-day spend trend, tenure, and category shares. Eight skewed measures are log-transformed and all 16 are standardized.

**C. PCA** on the standardized features. **D. K-Means** for k = 2-10 with elbow, silhouette (4,000-customer sample), Calinski-Harabasz, Davies-Bouldin, and stability (20 refits on 80% subsamples, adjusted Rand index against the full-data labels). **E. Gaussian mixtures** (full covariance, 0.001 diagonal regularization) for 2-8 components compared by BIC/AIC and silhouette.

**Choice of k:** the most granular solution with bootstrap ARI >= 0.80 and no cluster under 3% of customers. Silhouette alone favours k = 3, which only reproduces RFM's active/lapsed split.

## Results
| k | inertia | silhouette | calinskiHarabasz | daviesBouldin | stabilityAriMean | stabilityAriStd | smallestClusterShare |
|---|---|---|---|---|---|---|---|
| 2 | 76,774 | 0.179 | 1272 | 1.95 | 0.99 | 0.01 | 0.475 |
| 3 | 69,434 | 0.200 | 1012 | 1.75 | 0.98 | 0.01 | 0.116 |
| 4 | 65,183 | 0.152 | 845 | 2.08 | 0.89 | 0.11 | 0.107 |
| 5 | 61,289 | 0.156 | 767 | 1.80 | 0.66 | 0.15 | 0.005 |
| 6 | 58,041 | 0.123 | 713 | 1.93 | 0.74 | 0.19 | 0.005 |
| 7 | 55,446 | 0.128 | 667 | 1.87 | 0.65 | 0.20 | 0.005 |
| 8 | 52,919 | 0.139 | 639 | 1.68 | 0.62 | 0.12 | 0.003 |
| 9 | 50,104 | 0.141 | 631 | 1.71 | 0.80 | 0.10 | 0.005 |
| 10 | 47,735 | 0.144 | 621 | 1.61 | 0.88 | 0.05 | 0.005 |

Chosen **k = 4**. PCA: the first two components explain 26.2% and 12.1% of variance.

| components | bic | aic | silhouette | meanMaxPosterior |
|---|---|---|---|---|
| 2 | 144,099 | 142,064 | 0.161 | 0.997 |
| 3 | 127,661 | 124,605 | 0.065 | 0.971 |
| 4 | 118,166 | 114,089 | 0.119 | 0.978 |
| 5 | 109,225 | 104,127 | 0.073 | 0.960 |
| 6 | 96,171 | 90,052 | 0.040 | 0.967 |
| 7 | 97,320 | 90,180 | 0.025 | 0.949 |
| 8 | 90,244 | 82,082 | 0.035 | 0.948 |

| method | silhouette | daviesBouldin | calinskiHarabasz | ariWithRfm | ariKMeansVsGmm |
|---|---|---|---|---|---|
| K-Means (k=4) | 0.153 | 2.07 | 845 | 0.295 | 0.370 |
| GMM full covariance (k=4) | 0.119 | 3.07 | 541 | 0.290 | 0.370 |

### Segment profiles (names generated from measured medians after clustering)
| cluster | name | customers | revenueShare | medianSpend | medianOrders | medianRecencyDays | medianOrderValue | topCategories | topCountries |
|---|---|---|---|---|---|---|---|---|---|
| 0 | High-value active frequent buyers (high order-timing variability) | 2425 | 87.6% | $4,075 | 8 | 33 | $506 | home decor 23%, kitchen dining 22%, lighting candles 9% | United Kingdom 92%, Germany 2%, France 2% |
| 3 | Mid-value lapsed occasional buyers (low order-timing variability) | 1760 | 7.8% | $849 | 2 | 373 | $476 | kitchen dining 22%, home decor 22%, stationery party 10% | United Kingdom 90%, Germany 2%, France 1% |
| 2 | Low-value active one-off buyers (low tenure) | 625 | 2.6% | $660 | 1 | 26 | $446 | home decor 21%, kitchen dining 20%, seasonal 12% | United Kingdom 89%, Germany 3%, France 3% |
| 1 | Low-value lapsed one-off buyers (low product range) | 1033 | 2.0% | $302 | 1 | 366 | $203 | kitchen dining 25%, home decor 20%, lighting candles 13% | United Kingdom 94%, France 1%, Germany 1% |

| name | interpretation | strategy |
|---|---|---|
| High-value active frequent buyers (high order-timing variability) | Core accounts that drive most revenue and are buying now. | Protect: account management, early access to seasonal ranges, and cross-sell from co-purchase rules. |
| Mid-value lapsed occasional buyers (low order-timing variability) | Moderate customers with average activity. | Nurture: seasonal reminders and category-based recommendations. |
| Low-value active one-off buyers (low tenure) | Mostly single-order customers; many are first-time or occasional buyers. | Convert: a second-order incentive within 30-60 days and bestseller recommendations. |
| Low-value lapsed one-off buyers (low product range) | Mostly single-order customers; many are first-time or occasional buyers. | Convert: a second-order incentive within 30-60 days and bestseller recommendations. |

### RFM baseline segments
| rfmSegment | customers | revenue | medianRecency | medianFrequency |
|---|---|---|---|---|
| Champions | 1279 | $18,068,328 | 16 | 11 |
| Loyal | 705 | $2,897,798 | 78 | 6 |
| At risk (high value) | 518 | $2,198,872 | 369 | 5 |
| Hibernating | 1819 | $1,093,614 | 423 | 1 |
| Potential loyalists | 705 | $978,350 | 24 | 3 |
| Needs attention | 649 | $785,658 | 99 | 2 |
| New | 168 | $85,968 | 29 | 1 |

![RFM baseline segments](../outputs/figures/seg_rfm_segments.png)

*Figure: RFM baseline segments.* Champions are 22% of customers but 69% of revenue. 'At risk (high value)' customers hold 8% of historical revenue. **Business relevance:** RFM answers who was valuable; it cannot say who will buy next or what to offer, which is what the predictive models add.

![Choosing the number of segments](../outputs/figures/seg_model_selection.png)

*Figure: Choosing the number of segments.* The elbow has no sharp kink and silhouettes are low everywhere (0.12-0.20): customers form a continuum, not islands. k = 4 is the most granular solution that stays stable under resampling (bootstrap ARI 0.89) with no cluster under 3% of customers. GMM BIC is lowest at 8 components, but those mixtures fit density detail rather than better-separated groups (see comparison table). **Business relevance:** A small number of stable, interpretable segments is more actionable than the statistically finest partition.

![PCA scree plot](../outputs/figures/seg_pca_variance.png)

*Figure: PCA scree plot.* PC1 explains 26% and PC2 12% of variance; 8 components are needed for 80%. Customer behaviour has one dominant engagement axis plus several independent product-mix dimensions. **Business relevance:** A single engagement score summarizes much of RFM, but product-mix dimensions carry extra information for recommendations.

![PCA loadings](../outputs/figures/seg_pca_loadings.png)

*Figure: PCA loadings.* PC1 is driven by total spend, product range, orders: an overall engagement axis. PC2 is driven by tenure, recent spend trend, days since last order. **Business relevance:** Loadings show which behaviours move together, so segment descriptions rest on measured structure rather than labels chosen up front.

![PCA projection with K-Means segments](../outputs/figures/seg_pca_projection.png)

*Figure: PCA projection with K-Means segments.* Segments separate mainly along PC1 (engagement); overlap in two dimensions is expected because clustering uses all 16 standardized features. **Business relevance:** Clusters are gradients of engagement and product mix rather than sharply separated groups, so segment boundaries should guide, not dictate, treatment.

![Segment profile heatmap](../outputs/figures/seg_profiles.png)

*Figure: Segment profile heatmap.* Each row shows how a segment differs from the average customer. Names were generated from these measured profiles after clustering. **Business relevance:** Profiles translate clusters into concrete differences in spend, timing, and product mix that a marketing team can act on.


## Interpretation
Customers form a continuum dominated by one engagement axis (PC1); silhouettes are low for every k, and K-Means separates engagement tiers more cleanly than GMM. Segments are stable but overlap substantially with RFM (ARI 0.29). **Unsupervised segmentation adds little beyond RFM** for this population; this motivates the predictive models, which do measurably better (reports 5, 10, 11).

| Aspect | Description |
|---|---|
| Purpose | Describe customer groups for differentiated retention and marketing. |
| Inputs | 16 standardized behaviour features per customer at 2011-12-10. |
| Statistical concept | PCA (orthogonal variance decomposition); K-Means (within-cluster sum of squares); GMM (likelihood of a Gaussian mixture, BIC penalty). |
| Methodology | Log transforms, standardization, k selection by stability and size constraints, generated segment names. |
| Training | Unsupervised fit on all identified customers (no outcome used). |
| Evaluation | Silhouette, Davies-Bouldin, Calinski-Harabasz, bootstrap ARI, BIC/AIC, agreement with RFM. |
| Results | k = 4; silhouette 0.153; ARI with RFM 0.29. |
| Interpretation | Segments are engagement tiers plus a recent one-off-buyer group. |
| Business implications | Use segments for messaging tone; use predicted probability and value for targeting. |
| Limitations | Cross-sectional snapshot; continuum structure; names summarize medians and hide within-segment spread. |
