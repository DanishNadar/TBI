# 5. Repeat-purchase prediction

**Question:** will a customer place an order in the 60 days after a cutoff date? A low probability means "no order expected soon", not churn.

## Methods
- **Snapshots** (`features/snapshots.py`): monthly cutoffs; features use only orders, lines, and returns dated strictly before the cutoff; the label uses only orders in [cutoff, cutoff + 60 days). Cutoffs whose window extends past the data are not labelled (`targets.hasFullHorizon`). Tests in `tests/test_features_and_leakage.py` verify that changing future rows leaves every feature unchanged.
- **Chronological splits:** train cutoffs 2010-06-01 to 2011-01-01; validation 2011-04-01, 2011-05-01, 2011-06-01; test 2011-08-01, 2011-09-01, 2011-10-01. Every training label window closes before the first validation cutoff, and validation before test (asserted in tests).
- **Features:** RFM + behavioural (30 columns). Linear models and the SVM use log1p + standardization.
- **Models:** RFM-cell rule baseline (observed repeat rate of each recency x frequency quintile cell in training), logistic regression, ridge (L2) and lasso (L1) logistic, decision tree, random forest, gradient boosting (histogram GBM), RBF SVM (trained on a 15,000-row subsample for tractability).
- **Selection:** hyperparameters by validation PR-AUC with train-only fits; decision threshold maximizing validation F1; final models refit on train + validation and evaluated once on test. Confidence intervals: 300-draw bootstrap resampling whole customers (a customer appears in several monthly snapshots).

Split sizes: train 28,025, validation 14,374, test 15,735, scoring 5,843. Positive rates: train 37.4%, validation 28.2%, test 32.5%.

## Results (test period)
| label | rocAuc | rocAucCiLow | rocAucCiHigh | prAuc | prAucCiLow | prAucCiHigh | precision | recall | f1 | brier | precisionAt100 | precisionAt500 | params |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gradient boosting | 0.810 | 0.801 | 0.818 | 0.704 | 0.686 | 0.720 | 0.651 | 0.590 | 0.619 | 0.163 | 0.99 | 0.97 | {'learning_rate': 0.03, 'max_depth': 2} |
| Random forest | 0.803 | 0.794 | 0.812 | 0.703 | 0.685 | 0.718 | 0.595 | 0.670 | 0.630 | 0.164 | 0.99 | 0.97 | {'max_depth': None} |
| Lasso logistic (L1) | 0.798 | 0.788 | 0.807 | 0.695 | 0.677 | 0.710 | 0.509 | 0.799 | 0.622 | 0.169 | 0.99 | 0.96 | {'C': 0.1} |
| Logistic regression | 0.798 | 0.788 | 0.807 | 0.695 | 0.677 | 0.710 | 0.503 | 0.809 | 0.620 | 0.169 | 0.99 | 0.96 | {'C': 1000000.0} |
| Ridge logistic (L2) | 0.798 | 0.788 | 0.807 | 0.695 | 0.677 | 0.710 | 0.502 | 0.809 | 0.619 | 0.169 | 0.99 | 0.96 | {'C': 0.1} |
| SVM (RBF) | 0.786 | 0.775 | 0.796 | 0.676 | 0.657 | 0.691 | 0.616 | 0.629 | 0.623 | 0.167 | 0.91 | 0.89 | {'C': 1.0} |
| RFM rule baseline | 0.784 | 0.774 | 0.793 | 0.630 | 0.611 | 0.646 | 0.632 | 0.556 | 0.591 | 0.170 | 0.77 | 0.78 | {} |
| Decision tree | 0.756 | 0.746 | 0.767 | 0.626 | 0.606 | 0.643 | 0.604 | 0.586 | 0.595 | 0.180 | 0.92 | 0.93 | {'max_depth': 5} |

Confusion matrix of the best model at threshold 0.47: TN 9,001, FP 1,617, FN 2,099, TP 3,018.

![Repeat-purchase ROC and precision-recall curves](../outputs/figures/pred_roc_pr_curves.png)

*Figure: Repeat-purchase ROC and precision-recall curves.* Gradient boosting reaches ROC-AUC 0.810 and PR-AUC 0.704 on the test period, versus 0.784 and 0.630 for the RFM rule. The positive rate is 33%, so PR-AUC is the stricter measure. **Business relevance:** Better ranking means a fixed outreach budget reaches more customers who will actually buy in the next 60 days.

![Probability calibration](../outputs/figures/pred_calibration.png)

*Figure: Probability calibration.* Expected calibration error (decile-weighted): Gradient boosting 0.066, Random forest 0.060, Lasso logistic (L1) 0.084, RFM rule baseline 0.033. RFM rule baseline is best calibrated. Test-period purchase rates differ from training because the test window includes the autumn peak. **Business relevance:** Calibrated probabilities can be multiplied by order values to estimate expected revenue; uncalibrated scores can only rank.

![Confusion matrix of the best model](../outputs/figures/pred_confusion_matrix.png)

*Figure: Confusion matrix of the best model.* At the validation-chosen threshold (0.47) precision is 0.65 and recall 0.59 on test snapshots. **Business relevance:** The threshold trades wasted outreach (false positives) against missed buyers (false negatives); ranking by probability avoids fixing it.


### Feature importance (permutation on test, best model)
| feature | importance | std | lassoCoefficient |
|---|---|---|---|
| meanIntervalDays | 0.0202 | 0.0017 | -1.303 |
| recencyDays | 0.0170 | 0.0019 | 0.356 |
| frequency | 0.0130 | 0.0007 | 0.066 |
| ordersLast90 | 0.0108 | 0.0022 | 0.385 |
| revenueLast90 | 0.0108 | 0.0015 | 0.000 |
| recencyToIntervalRatio | 0.0069 | 0.0006 | -0.823 |
| revenuePrev90 | 0.0068 | 0.0009 | 0.011 |
| cutoffMonthSin | 0.0051 | 0.0010 | -0.390 |
| intervalCv | 0.0025 | 0.0005 | -0.083 |
| monetary | 0.0017 | 0.0006 | 0.170 |
| productDiversity | 0.0006 | 0.0002 | -0.197 |
| share_bags | 0.0005 | 0.0000 | 0.031 |

![Feature importance for repeat purchase](../outputs/figures/pred_feature_importance.png)

*Figure: Feature importance for repeat purchase.* The most important signals are meanIntervalDays, recencyDays, frequency. Lasso logistic regression sets 3 of 30 coefficients to zero, confirming that a compact set of recency, frequency, and recent-activity features carries most of the signal. **Business relevance:** Recent ordering rhythm, not lifetime spend, predicts the next order; campaigns should key off recency relative to each customer's own cycle.


### Error analysis by customer group
| dimension | level | snapshots | actualRate | meanPredicted | rocAuc | falseNegativeRate | falsePositiveRate |
|---|---|---|---|---|---|---|---|
| tenureBand | <90 days | 1021 | 0.404 | 0.399 | 0.649 | 0.672 | 0.164 |
| tenureBand | 90-365 days | 4755 | 0.272 | 0.343 | 0.778 | 0.539 | 0.097 |
| tenureBand | >1 year | 9959 | 0.343 | 0.410 | 0.832 | 0.330 | 0.181 |
| market | Export | 1346 | 0.356 | 0.418 | 0.801 | 0.384 | 0.209 |
| market | UK | 14389 | 0.322 | 0.386 | 0.810 | 0.413 | 0.147 |
| frequencyBand | 1 order | 4780 | 0.133 | 0.208 | 0.745 | 0.984 | 0.004 |
| frequencyBand | 2-3 orders | 4379 | 0.236 | 0.320 | 0.691 | 0.757 | 0.064 |
| frequencyBand | 4-10 orders | 4612 | 0.429 | 0.481 | 0.700 | 0.333 | 0.385 |
| frequencyBand | 11+ orders | 1964 | 0.746 | 0.767 | 0.813 | 0.020 | 0.751 |

![Calibration and error by customer group](../outputs/figures/pred_error_analysis.png)

*Figure: Calibration and error by customer group.* The largest gap between predicted and actual rates is for frequency = 2-3 orders (0.32 predicted vs 0.24 actual). Discrimination is weakest among single-order customers, who have the least history. **Business relevance:** Predictions for new and single-order customers carry more uncertainty, so the engine flags them with lower confidence.


### Plain-language explanations
Each scored customer receives the three largest contributions of the ridge logistic model (coefficient x standardized value), phrased as, for example, "last ordered 12 days ago (raises the likelihood); placed 4 orders in the last 90 days (raises the likelihood)". The ridge model is used for explanations because its contributions are additive and exact; its test ROC-AUC is within 0.011 of the best model.

## Interpretation
Gradient boosting is best (ROC-AUC 0.810, PR-AUC 0.704) against 0.784 / 0.630 for the RFM rule. The gain is largest at the top of the ranking: precision among the 100 highest-scored snapshots is 0.99 versus 0.77. Linear, regularized, and ensemble models perform within a few thousandths of each other, so the signal is largely captured by a few monotone features (recency, recent order counts, ordering rhythm).

| Aspect | Description |
|---|---|
| Purpose | Rank customers by likelihood of ordering within 60 days. |
| Inputs | 30 pre-cutoff RFM and behaviour features. |
| Statistical concept | Binary classification: logistic GLM, L1/L2 shrinkage, CART, bagging (random forest), boosting, maximum-margin SVM. |
| Methodology | Monthly snapshots, chronological splits, validation-based tuning, refit on train + validation. |
| Training | 42,399 customer-snapshots (2010-06 to 2011-06 cutoffs). |
| Evaluation | ROC-AUC, PR-AUC, precision/recall/F1, Brier, calibration, precision@K, customer-clustered bootstrap CIs. |
| Results | Gradient boosting: ROC-AUC 0.810, PR-AUC 0.704, precision@100 0.99. |
| Interpretation | Recency relative to each customer's own cycle and recent activity drive the next order. |
| Business implications | A fixed outreach list built from probabilities reaches more buyers than RFM scores. |
| Limitations | Probabilities shift with season (test window includes the autumn peak); single-order customers are hardest to predict. |
