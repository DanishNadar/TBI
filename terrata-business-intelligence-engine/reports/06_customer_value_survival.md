# 6. Customer value and survival analysis

## Customer value: spend in the next 90 days
**Methods.** Same leakage-safe snapshots as report 5, with a 90-day horizon (target = US dollars spent, zero if no order). Observed historical value (spend to date, last-90-day spend) is a *feature*; predicted future spend is the *target*. Models (`R/customerValue.R`): last-90-day spend persistence baseline; linear (`lm`), ridge, and lasso (`glmnet`) regression on log1p(spend) back-transformed with a ratio-of-means calibration factor (Duan's smearing factor exploded on this zero-inflated target) and capped at the training maximum; random forest (`randomForest`) on dollars; gradient boosting (`gbm`) with Poisson loss on whole dollars. Hyperparameters by validation MAE; the production model is chosen by **value-weighted MAE** (absolute errors weighted by each customer's share of actual future revenue), because plain MAE rewards predicting about zero for everyone.

Zero-spend share by split: train 51.9%, validation 64.9%, test 61.8%.

| label | mae | maeCiLow | maeCiHigh | rmse | valueWeightedMae | top10RevenueCapture | totalBias | spearman | params |
|---|---|---|---|---|---|---|---|---|---|
| Historical spend baseline | $318 | $287 | $363 | $1,544 | $8,577 | 80.6% | -20.4% | 0.502 | {} |
| Gradient boosting (Poisson) | $381 | $344 | $427 | $1,733 | $10,024 | 84.6% | +17.0% | 0.539 | {shrinkage: 0.03} |
| Random forest | $469 | $435 | $512 | $1,627 | $9,193 | 84.3% | +53.6% | 0.511 | {nodesize: 30} |
| Ridge regression (log target) | $807 | $595 | $1,075 | $8,587 | $27,726 | 81.5% | +108.4% | 0.557 | {lambda: 1} |
| Lasso regression (log target) | $1,069 | $799 | $1,333 | $9,933 | $32,367 | 81.3% | +170.6% | 0.557 | {lambda: 0.01} |
| Linear regression (log target) | $1,192 | $943 | $1,435 | $9,953 | $31,267 | 81.0% | +198.2% | 0.556 | {} |

![Future 90-day spend: model comparison](../outputs/figures/value_model_comparison.png)

*Figure: Future 90-day spend: model comparison.* The last-90-day spend baseline has the lowest plain MAE ($318) because most customers spend nothing in a given quarter. Random forest is better where revenue is: value-weighted MAE $9.2k vs $8.6k, and its predicted top 10% hold 84% of the revenue an oracle top 10% would hold (baseline 81%). **Business relevance:** Ranking customers by predicted future spend, not past spend, focuses account management on where the next quarter's revenue will come from.

![Decile calibration of predicted spend](../outputs/figures/value_decile_calibration.png)

*Figure: Decile calibration of predicted spend.* The top predicted decile spends $2.7k on average in the next 90 days versus $63 in the bottom decile; predicted and actual means track each other across deciles. **Business relevance:** Predicted spend is usable as an expected-value input to opportunity scoring, with the caveat that individual predictions are noisy.

![Lasso coefficient path](../outputs/figures/value_lasso_path.png)

*Figure: Lasso coefficient path.* As the penalty relaxes, frequency, monetary, ordersLast90 enter first: they carry the most signal about next-quarter spend. Many features stay near zero until the penalty is small. **Business relevance:** Shrinkage shows that a handful of recent-activity measures explain most of future value, which keeps the scoring model explainable.


**Interpretation.** Random forest is selected: value-weighted MAE $9,193 and 84.3% top-decile revenue capture. Log-linear models rank customers about as well (Spearman ~0.56) but over-predict totals badly after back-transformation, a known weakness of log-scale regression with many zeros. All models over-predict total spend in the test window (bias +54% for the selected model), so predicted spend is used for **ranking and relative value**, with empirical 80% ranges attached (report 10).

| Aspect | Description |
|---|---|
| Purpose | Estimate each customer's spend in the next 90 days. |
| Inputs | Same 30 pre-cutoff features as the repeat-purchase model. |
| Statistical concept | Linear regression, ridge/lasso shrinkage (with the lasso path), random forest and Poisson gradient boosting for skewed, zero-inflated targets. |
| Methodology | Monthly snapshots, chronological splits, validation tuning, refit on train + validation. |
| Training | 32,907 customer-snapshots. |
| Evaluation | MAE (customer-clustered bootstrap CI), RMSE, value-weighted MAE, top-decile revenue capture, total bias, Spearman. |
| Results | Random forest: value-weighted MAE $9,193, capture 84.3%. |
| Interpretation | Recent spend and order rhythm predict next-quarter value; the level is harder than the ranking. |
| Business implications | Rank accounts by predicted spend for account management; do not treat predictions as revenue forecasts. |
| Limitations | Over-prediction of totals; heavy-tailed errors for the largest wholesale accounts. |


## Survival analysis: time to second order
**Event:** second order on a later day; **origin:** first observed order day; **censoring:** customers without a second order by 2011-12-09 are right-censored. Customers first seen before 2010-03-01 are excluded (their true first order may predate the data). This models time to the next purchase, **not permanent churn**.

4,150 customers: 2,665 events, 1,485 censored. Kaplan-Meier: 40.5% place a second order within 90 days, 55.6% within 180; median time to second order 140 days.

| Log-rank test | chi-square | df | p |
|---|---|---|---|
| First-order value tercile | 107.6 | 2 | 4.41e-24 |
| UK vs export | 0.06 | 1 | 0.813 |
| Acquired Sep-Nov vs other months | 3.63 | 1 | 0.057 |

Cox proportional hazards (`survival::coxph` in `R/survival.R`), standardized covariates, fit on customers acquired before 2011 and checked on 2011 acquisitions (holdout concordance 0.528; training 0.572):

| covariate | hazardRatio | hrLow | hrHigh | pValue | phTestP |
|---|---|---|---|---|---|
| logFirstOrderValue | 1.200 | 1.135 | 1.268 | 1.40e-10 | 0.246 |
| logFirstOrderItems | 1.091 | 1.032 | 1.153 | 1.99e-03 | 0.462 |
| isUk | 1.052 | 1.004 | 1.102 | 3.28e-02 | 0.190 |
| acquiredInAutumn | 0.876 | 0.832 | 0.921 | 3.01e-07 | 0.000 |
| firstOrderSeasonalShare | 0.978 | 0.927 | 1.032 | 4.18e-01 | 0.039 |
| firstOrderAvgUnitPrice | 1.017 | 0.972 | 1.065 | 4.61e-01 | 0.089 |

Assumption check: Schoenfeld-residual tests (`phTestP`) flag acquiredInAutumn, firstOrderSeasonalShare as violating proportional hazards at 5%; that ratio is a time-averaged effect.

![Kaplan-Meier curves: time to second order](../outputs/figures/surv_kaplan_meier.png)

*Figure: Kaplan-Meier curves: time to second order.* Overall, 40% of new customers place a second order within 90 days; the median time to a second order is 140 days. Log-rank tests find a difference by first-order value (p < 0.05) and no clear difference by market (UK vs export), acquisition season; customers whose first order was large return sooner. **Business relevance:** The first 90 days after acquisition are the window in which a second order is most likely; onboarding offers belong there.

![Cox model hazard ratios](../outputs/figures/surv_cox_hazard_ratios.png)

*Figure: Cox model hazard ratios.* Holdout concordance (customers acquired in 2011) is 0.528. The proportional-hazards assumption is questionable for first order Sep-Nov, Christmas share of first order (Schoenfeld test p < 0.05), so those ratios are time-averaged effects. **Business relevance:** First-order characteristics give an early, modest signal of which new customers will come back; they complement, not replace, behavioural models.


**Interpretation.** A larger first order predicts a faster second order; country does not. Customers acquired in the autumn peak return more slowly, consistent with seasonal stock-up buyers. First-order information gives a modest early signal (concordance ~0.53).
