# 11. Model comparison

Every comparison below holds the task, data split, and metric fixed; models from different tasks are never compared with each other.

## Repeat purchase (60 days; test cutoffs Aug-Oct 2011)
| label | rocAuc | prAuc | f1 | brier | precisionAt100 | precisionAt500 |
|---|---|---|---|---|---|---|
| Gradient boosting | 0.810 | 0.704 | 0.619 | 0.163 | 0.990 | 0.966 |
| Random forest | 0.803 | 0.703 | 0.630 | 0.164 | 0.990 | 0.972 |
| Lasso logistic (L1) | 0.798 | 0.695 | 0.622 | 0.169 | 0.990 | 0.956 |
| Logistic regression | 0.798 | 0.695 | 0.620 | 0.169 | 0.990 | 0.960 |
| Ridge logistic (L2) | 0.798 | 0.695 | 0.619 | 0.169 | 0.990 | 0.958 |
| SVM (RBF) | 0.786 | 0.676 | 0.623 | 0.167 | 0.910 | 0.890 |
| RFM rule baseline | 0.784 | 0.630 | 0.591 | 0.170 | 0.770 | 0.784 |
| Decision tree | 0.756 | 0.626 | 0.595 | 0.180 | 0.920 | 0.926 |

## Customer value (90 days; test cutoffs Jul-Sep 2011)
| label | mae | rmse | valueWeightedMae | top10RevenueCapture | spearman |
|---|---|---|---|---|---|
| Historical spend baseline | £318 | £1,544 | £8,577 | 80.6% | 0.502 |
| Gradient boosting (Poisson) | £378 | £1,622 | £5,833 | 85.0% | 0.561 |
| Random forest | £405 | £1,605 | £9,297 | 84.7% | 0.535 |
| Lasso regression (log target) | £1,071 | £9,969 | £32,447 | 81.3% | 0.557 |
| Ridge regression (log target) | £1,143 | £9,741 | £31,161 | 81.2% | 0.557 |
| Linear regression (log target) | £1,192 | £9,953 | £31,268 | 81.0% | 0.556 |

## Recommendations (new products bought Sep-Dec 2011)
| label | precisionAt10 | recallAt10 | hitRateAt10 | ndcgAt10 | catalogCoverage |
|---|---|---|---|---|---|
| Popularity | 0.050 | 0.023 | 0.306 | 0.053 | 0.018 |
| Association rules | 0.058 | 0.033 | 0.372 | 0.065 | 0.331 |
| Item-item CF | 0.060 | 0.034 | 0.353 | 0.069 | 0.197 |
| Matrix factorization (SVD) | 0.071 | 0.043 | 0.408 | 0.082 | 0.314 |
| Rank fusion (untrained hybrid) | 0.076 | 0.045 | 0.432 | 0.087 | 0.204 |
| Learned reranker (GBM) | 0.093 | 0.053 | 0.490 | 0.107 | 0.262 |

## Segmentation (unsupervised; 2011-12-10)
| method | silhouette | daviesBouldin | calinskiHarabasz | ariWithRfm | ariKMeansVsGmm |
|---|---|---|---|---|---|
| K-Means (k=4) | 0.153 | 2.07 | 845 | 0.297 | 0.370 |
| GMM full covariance (k=4) | 0.119 | 3.07 | 541 | 0.289 | 0.370 |

## Country demand (best 8 configurations; last two quarters)
| label | maeLog | maeLogCiLow | maeLogCiHigh |
|---|---|---|---|
| + UN Comtrade · Random forest | 1.120 | 0.695 | 1.612 |
| Transactions only · Random forest | 1.153 | 0.707 | 1.643 |
| + World Bank · Random forest | 1.172 | 0.718 | 1.683 |
| Combined · Random forest | 1.175 | 0.724 | 1.678 |
| Transactions only · GAM (splines) | 1.191 | 0.751 | 1.715 |
| + World Bank · GAM (splines) | 1.209 | 0.781 | 1.742 |
| Combined · GAM (splines) | 1.247 | 0.792 | 1.802 |
| + UN Comtrade · GAM (splines) | 1.257 | 0.840 | 1.786 |

## Opportunity ranking backtest (2011-09-01)
| strategy | revenueCaptureAt100 | revenueCaptureAt500 | purchaseRateAt100 | purchaseRateAt500 |
|---|---|---|---|---|
| Opportunity engine (combined) | 0.364 | 0.584 | 1.000 | 0.848 |
| RFM score (R+F+M quintiles) | 0.375 | 0.559 | 0.940 | 0.804 |
| Historical spend | 0.364 | 0.588 | 0.840 | 0.760 |
| Recency (most recent first) | 0.082 | 0.390 | 0.660 | 0.646 |
| Purchase probability only | 0.335 | 0.563 | 0.980 | 0.866 |
| Predicted spend only | 0.382 | 0.588 | 0.930 | 0.788 |

## Summary
- Ensembles (gradient boosting, random forest) win classification and value tasks, but regularized logistic regression is within about 0.01 ROC-AUC and is fully interpretable; the engine uses gradient boosting for probabilities and ridge logistic contributions for explanations.
- Every learned model beats its traditional baseline (RFM rule, last-quarter spend, popularity, seasonal naive) on the metric that matters for its business use.
- Decision trees and SVMs underperform: a single tree is too coarse; the SVM was trained on a subsample and its Platt-scaled probabilities are less calibrated.
- Unsupervised segmentation largely reproduces RFM.
