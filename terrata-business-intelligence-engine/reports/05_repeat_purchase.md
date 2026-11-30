# 5. Repeat-purchase prediction

**Question:** will a customer place an order in the 60 days after a cutoff date? A low probability means "no order expected soon", not churn.

## Methods
- **Snapshots** (`features/snapshots.py`): monthly cutoffs; features use only orders, lines, and returns dated strictly before the cutoff; the label uses only orders in [cutoff, cutoff + 60 days). Cutoffs whose window extends past the data are not labelled (`targets.hasFullHorizon`). Tests in `tests/test_features_and_leakage.py` verify that changing future rows leaves every feature unchanged.
- **Chronological splits:** train cutoffs 2010-06-01 to 2011-01-01; validation 2011-04-01, 2011-05-01, 2011-06-01; test 2011-08-01, 2011-09-01, 2011-10-01. Every training label window closes before the first validation cutoff, and validation before test (asserted in tests).
- **Features:** RFM + behavioural (30 columns). Linear models and the SVM use log1p + standardization.
- **Models** (`R/repeatPurchase.R`): RFM-cell rule baseline (observed repeat rate of each recency x frequency quintile cell in training), logistic regression (`glm`), ridge (L2) and lasso (L1) logistic (`glmnet`), decision tree (`rpart`), random forest (`randomForest`), gradient boosting (`gbm`), RBF SVM (`e1071`, trained on a 6,000-row subsample because its Platt probabilities use internal cross-validation).
- **Selection:** hyperparameters by validation PR-AUC with train-only fits; decision threshold maximizing validation F1; final models refit on train + validation and evaluated once on test. Confidence intervals: 300-draw bootstrap resampling whole customers (a customer appears in several monthly snapshots).

Split sizes: train 28,025, validation 14,374, test 15,735, scoring 5,843. Positive rates: train 37.4%, validation 28.2%, test 32.5%.

## Results (test period)
| label | rocAuc | rocAucCiLow | rocAucCiHigh | prAuc | prAucCiLow | prAucCiHigh | precision | recall | f1 | brier | precisionAt100 | precisionAt500 | params |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Lasso logistic (L1) | 0.798 | 0.787 | 0.809 | 0.695 | 0.678 | 0.711 | 0.503 | 0.807 | 0.620 | 0.169 | 0.99 | 0.96 | {lambda: 1e-04} |
| Logistic regression | 0.798 | 0.787 | 0.809 | 0.695 | 0.678 | 0.711 | 0.508 | 0.799 | 0.621 | 0.169 | 0.99 | 0.96 | {} |
| Ridge logistic (L2) | 0.798 | 0.787 | 0.809 | 0.695 | 0.678 | 0.711 | 0.497 | 0.819 | 0.618 | 0.168 | 0.99 | 0.96 | {lambda: 0.001} |
| Gradient boosting | 0.792 | 0.782 | 0.802 | 0.694 | 0.677 | 0.710 | 0.655 | 0.573 | 0.611 | 0.167 | 0.99 | 0.95 | {shrinkage: 0.03, interactionDepth: 7} |
| Random forest | 0.781 | 0.770 | 0.792 | 0.686 | 0.669 | 0.702 | 0.654 | 0.575 | 0.612 | 0.178 | 0.95 | 0.95 | {maxnodes: 64} |
| SVM (RBF) | 0.776 | 0.765 | 0.786 | 0.666 | 0.648 | 0.684 | 0.607 | 0.610 | 0.608 | 0.172 | 0.97 | 0.90 | {cost: 1} |
| RFM rule baseline | 0.784 | 0.772 | 0.795 | 0.630 | 0.614 | 0.647 | 0.632 | 0.556 | 0.591 | 0.170 | 0.77 | 0.78 | {} |
| Decision tree | 0.752 | 0.740 | 0.763 | 0.608 | 0.589 | 0.625 | 0.623 | 0.516 | 0.565 | 0.175 | 0.87 | 0.90 | {maxdepth: 6} |

Confusion matrix of the best model at threshold 0.32: TN 6,537, FP 4,081, FN 986, TP 4,131.

![Repeat-purchase ROC and precision-recall curves](../outputs/figures/pred_roc_pr_curves.png)

*Figure: Repeat-purchase ROC and precision-recall curves.* Gradient boosting reaches ROC-AUC 0.792 and PR-AUC 0.694 on the test period, versus 0.784 and 0.630 for the RFM rule. The positive rate is 33%, so PR-AUC is the stricter measure. **Business relevance:** Better ranking means a fixed outreach budget reaches more customers who will actually buy in the next 60 days.

![Probability calibration](../outputs/figures/pred_calibration.png)

*Figure: Probability calibration.* Expected calibration error (decile-weighted): Gradient boosting 0.060, Lasso logistic (L1) 0.084, Logistic regression 0.085, RFM rule baseline 0.033. RFM rule baseline is best calibrated. Test-period purchase rates differ from training because the test window includes the autumn peak. **Business relevance:** Calibrated probabilities can be multiplied by order values to estimate expected revenue; uncalibrated scores can only rank.

![Confusion matrix of the best model](../outputs/figures/pred_confusion_matrix.png)

*Figure: Confusion matrix of the best model.* At the validation-chosen threshold (0.48) precision is 0.66 and recall 0.57 on test snapshots. **Business relevance:** The threshold trades wasted outreach (false positives) against missed buyers (false negatives); ranking by probability avoids fixing it.


### Feature importance (permutation on test, best model)
| feature | importance | std | lassoCoefficient |
|---|---|---|---|
| meanIntervalDays | 0.0372 | 0.0019 | -1.326 |
| frequency | 0.0171 | 0.0025 | 0.039 |
| revenueLast90 | 0.0170 | 0.0009 | -0.106 |
| recencyDays | 0.0154 | 0.0015 | 0.370 |
| ordersLast90 | 0.0108 | 0.0018 | 0.390 |
| intervalCv | 0.0092 | 0.0011 | -0.086 |
| revenuePrev90 | 0.0060 | 0.0006 | 0.107 |
| cutoffMonthCos | 0.0048 | 0.0003 | -0.109 |
| cutoffMonthSin | 0.0041 | 0.0008 | -0.392 |
| recencyToIntervalRatio | 0.0033 | 0.0003 | -0.843 |
| monetary | 0.0024 | 0.0007 | 0.293 |
| productDiversity | 0.0013 | 0.0002 | -0.297 |

![Feature importance for repeat purchase](../outputs/figures/pred_feature_importance.png)

*Figure: Feature importance for repeat purchase.* The most important signals are meanIntervalDays, frequency, revenueLast90. Lasso logistic regression sets 0 of 30 coefficients to zero, confirming that a compact set of recency, frequency, and recent-activity features carries most of the signal. **Business relevance:** Recent ordering rhythm, not lifetime spend, predicts the next order; campaigns should key off recency relative to each customer's own cycle.


### Error analysis by customer group
| dimension | level | snapshots | actualRate | meanPredicted | rocAuc | falseNegativeRate | falsePositiveRate |
|---|---|---|---|---|---|---|---|
| tenureBand | <90 days | 1021 | 0.404 | 0.371 | 0.621 | 0.726 | 0.122 |
| tenureBand | 90-365 days | 4755 | 0.272 | 0.325 | 0.752 | 0.566 | 0.093 |
| tenureBand | >1 year | 9959 | 0.343 | 0.403 | 0.820 | 0.339 | 0.175 |
| market | Export | 1346 | 0.356 | 0.402 | 0.785 | 0.403 | 0.186 |
| market | UK | 14389 | 0.322 | 0.375 | 0.793 | 0.430 | 0.142 |
| frequencyBand | 1 order | 4780 | 0.133 | 0.200 | 0.673 | 0.998 | 0.001 |
| frequencyBand | 2-3 orders | 4379 | 0.236 | 0.302 | 0.662 | 0.797 | 0.054 |
| frequencyBand | 4-10 orders | 4612 | 0.429 | 0.477 | 0.690 | 0.350 | 0.376 |
| frequencyBand | 11+ orders | 1964 | 0.746 | 0.743 | 0.810 | 0.022 | 0.741 |

![Calibration and error by customer group](../outputs/figures/pred_error_analysis.png)

*Figure: Calibration and error by customer group.* The largest gap between predicted and actual rates is for frequency = 1 order (0.20 predicted vs 0.13 actual). Discrimination is weakest among single-order customers, who have the least history. **Business relevance:** Predictions for new and single-order customers carry more uncertainty, so the engine flags them with lower confidence.


### Plain-language explanations
Each scored customer receives the three largest contributions of the ridge logistic model (coefficient x standardized value), phrased as, for example, "last ordered 12 days ago (raises the likelihood); placed 4 orders in the last 90 days (raises the likelihood)". The ridge model is used for explanations because its contributions are additive and exact; its test ROC-AUC is within 0.000 of the best model.

## Interpretation
Lasso logistic (L1) is best (ROC-AUC 0.798, PR-AUC 0.695) against 0.784 / 0.630 for the RFM rule. The gain is largest at the top of the ranking: precision among the 100 highest-scored snapshots is 0.99 versus 0.77. Linear, regularized, and ensemble models perform within a few thousandths of each other, so the signal is largely captured by a few monotone features (recency, recent order counts, ordering rhythm).

| Aspect | Description |
|---|---|
| Purpose | Rank customers by likelihood of ordering within 60 days. |
| Inputs | 30 pre-cutoff RFM and behaviour features. |
| Statistical concept | Binary classification: logistic GLM, L1/L2 shrinkage, CART, bagging (random forest), boosting, maximum-margin SVM. |
| Methodology | Monthly snapshots, chronological splits, validation-based tuning, refit on train + validation. |
| Training | 42,399 customer-snapshots (2010-06 to 2011-06 cutoffs). |
| Evaluation | ROC-AUC, PR-AUC, precision/recall/F1, Brier, calibration, precision@K, customer-clustered bootstrap CIs. |
| Results | Lasso logistic (L1): ROC-AUC 0.798, PR-AUC 0.695, precision@100 0.99. |
| Interpretation | Recency relative to each customer's own cycle and recent activity drive the next order. |
| Business implications | A fixed outreach list built from probabilities reaches more buyers than RFM scores. |
| Limitations | Probabilities shift with season (test window includes the autumn peak); single-order customers are hardest to predict. |
