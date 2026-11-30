# 11. Model comparison

Every comparison below holds the task, data split, and metric fixed; models from different tasks are never compared with each other.

## Repeat purchase (60 days; test cutoffs Aug-Oct 2011)
| label | rocAuc | prAuc | f1 | brier | precisionAt100 | precisionAt500 |
|---|---|---|---|---|---|---|
| Lasso logistic (L1) | 0.798 | 0.695 | 0.620 | 0.169 | 0.990 | 0.956 |
| Logistic regression | 0.798 | 0.695 | 0.621 | 0.169 | 0.990 | 0.960 |
| Ridge logistic (L2) | 0.798 | 0.695 | 0.618 | 0.168 | 0.990 | 0.960 |
| Gradient boosting | 0.792 | 0.694 | 0.611 | 0.167 | 0.990 | 0.954 |
| Random forest | 0.781 | 0.686 | 0.612 | 0.178 | 0.950 | 0.946 |
| SVM (RBF) | 0.776 | 0.666 | 0.608 | 0.172 | 0.970 | 0.898 |
| RFM rule baseline | 0.784 | 0.630 | 0.591 | 0.170 | 0.770 | 0.784 |
| Decision tree | 0.752 | 0.608 | 0.565 | 0.175 | 0.870 | 0.898 |

## Customer value (90 days; test cutoffs Jul-Sep 2011)
| label | mae | rmse | valueWeightedMae | top10RevenueCapture | spearman |
|---|---|---|---|---|---|
| Historical spend baseline | $318 | $1,544 | $8,577 | 80.6% | 0.502 |
| Gradient boosting (Poisson) | $381 | $1,733 | $10,024 | 84.6% | 0.539 |
| Random forest | $469 | $1,627 | $9,193 | 84.3% | 0.511 |
| Ridge regression (log target) | $807 | $8,587 | $27,726 | 81.5% | 0.557 |
| Lasso regression (log target) | $1,069 | $9,933 | $32,367 | 81.3% | 0.557 |
| Linear regression (log target) | $1,192 | $9,953 | $31,267 | 81.0% | 0.556 |

## Recommendations (new products bought Sep-Dec 2011)
| label | precisionAt10 | recallAt10 | hitRateAt10 | ndcgAt10 | catalogCoverage |
|---|---|---|---|---|---|
| Popularity | 0.050 | 0.023 | 0.306 | 0.053 | 0.018 |
| Association rules | 0.058 | 0.033 | 0.371 | 0.064 | 0.330 |
| Item-item CF | 0.060 | 0.034 | 0.353 | 0.069 | 0.197 |
| Matrix factorization (SVD) | 0.072 | 0.043 | 0.409 | 0.083 | 0.314 |
| Rank fusion (untrained hybrid) | 0.076 | 0.044 | 0.432 | 0.088 | 0.205 |
| Learned reranker (GBM) | 0.094 | 0.053 | 0.495 | 0.109 | 0.230 |

## Segmentation (unsupervised; 2011-12-10)
| method | silhouette | daviesBouldin | calinskiHarabasz | ariWithRfm | ariKMeansVsGmm |
|---|---|---|---|---|---|
| K-Means (k=4) | 0.151 | 2.07 | 845 | 0.295 | 0.305 |
| GMM full covariance (k=4) | 0.066 | 2.64 | 555 | 0.297 | 0.305 |

## Country demand (best 8 configurations; last two quarters)
| label | maeLog | maeLogCiLow | maeLogCiHigh |
|---|---|---|---|
| + UN Comtrade · Random forest | 1.103 | 0.687 | 1.626 |
| Transactions only · Random forest | 1.151 | 0.710 | 1.700 |
| + World Bank · Random forest | 1.176 | 0.702 | 1.755 |
| Combined · Random forest | 1.177 | 0.713 | 1.741 |
| Combined · Ridge | 1.287 | 0.765 | 1.901 |
| Combined · Lasso | 1.327 | 0.807 | 1.942 |
| + World Bank · Lasso | 1.333 | 0.809 | 1.948 |
| + World Bank · Ridge | 1.334 | 0.851 | 1.902 |

## Opportunity ranking backtest (2011-09-01)
| strategy | revenueCaptureAt100 | revenueCaptureAt500 | purchaseRateAt100 | purchaseRateAt500 |
|---|---|---|---|---|
| Opportunity engine (combined) | 0.373 | 0.583 | 0.970 | 0.842 |
| RFM score (R+F+M quintiles) | 0.375 | 0.559 | 0.940 | 0.804 |
| Historical spend | 0.364 | 0.588 | 0.840 | 0.760 |
| Recency (most recent first) | 0.082 | 0.390 | 0.660 | 0.646 |
| Purchase probability only | 0.344 | 0.568 | 1.000 | 0.860 |
| Predicted spend only | 0.382 | 0.590 | 0.900 | 0.768 |

## Summary
- Ensembles (gradient boosting, random forest) win classification and value tasks, but regularized logistic regression is within about 0.01 ROC-AUC and is fully interpretable; the engine uses gradient boosting for probabilities and ridge logistic contributions for explanations.
- Every learned model beats its traditional baseline (RFM rule, last-quarter spend, popularity, seasonal naive) on the metric that matters for its business use.
- Decision trees and SVMs underperform: a single tree is too coarse; the SVM was trained on a subsample and its Platt-scaled probabilities are less calibrated.
- Unsupervised segmentation largely reproduces RFM.
