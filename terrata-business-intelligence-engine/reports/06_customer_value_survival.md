# 6. Customer value and survival analysis

## Customer value: spend in the next 90 days
**Methods.** Same leakage-safe snapshots as report 5, with a 90-day horizon (target = US dollars spent, zero if no order). Observed historical value (spend to date, last-90-day spend) is a *feature*; predicted future spend is the *target*. Models: last-90-day spend persistence baseline; linear, ridge, and lasso regression on log1p(spend) back-transformed with a ratio-of-means calibration factor (Duan's smearing factor exploded on this zero-inflated target) and capped at the training maximum; random forest on dollars; gradient boosting with Poisson loss on dollars. Hyperparameters by validation MAE; the production model is chosen by **value-weighted MAE** (absolute errors weighted by each customer's share of actual future revenue), because plain MAE rewards predicting about zero for everyone.

Zero-spend share by split: train 51.9%, validation 64.9%, test 61.8%.

| label | mae | maeCiLow | maeCiHigh | rmse | valueWeightedMae | top10RevenueCapture | totalBias | spearman | params |
|---|---|---|---|---|---|---|---|---|---|
| Historical spend baseline | $318 | $285 | $358 | $1,544 | $8,577 | 80.6% | -20.4% | 0.502 | {} |
| Gradient boosting (Poisson) | $378 | $340 | $420 | $1,622 | $5,833 | 85.0% | +31.6% | 0.561 | {'learning_rate': 0.03} |
| Random forest | $405 | $369 | $448 | $1,605 | $9,297 | 84.7% | +31.2% | 0.535 | {'min_samples_leaf': 10} |
| Lasso regression (log target) | $1,071 | $803 | $1,292 | $9,969 | $32,447 | 81.3% | +171.1% | 0.557 | {'alpha': 0.01} |
| Ridge regression (log target) | $1,143 | $880 | $1,355 | $9,741 | $31,161 | 81.2% | +187.0% | 0.557 | {'alpha': 100.0} |
| Linear regression (log target) | $1,192 | $925 | $1,414 | $9,953 | $31,268 | 81.0% | +198.3% | 0.556 | {} |

![Future 90-day spend: model comparison](../outputs/figures/value_model_comparison.png)

*Figure: Future 90-day spend: model comparison.* The last-90-day spend baseline has the lowest plain MAE ($318) because most customers spend nothing in a given quarter. Gradient boosting (Poisson) is better where revenue is: value-weighted MAE $5.8k vs $8.6k, and its predicted top 10% hold 85% of the revenue an oracle top 10% would hold (baseline 81%). **Business relevance:** Ranking customers by predicted future spend, not past spend, focuses account management on where the next quarter's revenue will come from.

![Decile calibration of predicted spend](../outputs/figures/value_decile_calibration.png)

*Figure: Decile calibration of predicted spend.* The top predicted decile spends $2.7k on average in the next 90 days versus $16 in the bottom decile; predicted and actual means track each other across deciles. **Business relevance:** Predicted spend is usable as an expected-value input to opportunity scoring, with the caveat that individual predictions are noisy.

![Lasso coefficient path](../outputs/figures/value_lasso_path.png)

*Figure: Lasso coefficient path.* As the penalty relaxes, frequency, monetary, ordersLast90 enter first: they carry the most signal about next-quarter spend. Many features stay near zero until the penalty is small. **Business relevance:** Shrinkage shows that a handful of recent-activity measures explain most of future value, which keeps the scoring model explainable.


**Interpretation.** Gradient boosting (Poisson) is selected: value-weighted MAE $5,833 and 85.0% top-decile revenue capture. Log-linear models rank customers about as well (Spearman ~0.56) but over-predict totals badly after back-transformation, a known weakness of log-scale regression with many zeros. All models over-predict total spend in the test window (bias +32% for the selected model), so predicted spend is used for **ranking and relative value**, with empirical 80% ranges attached (report 10).

| Aspect | Description |
|---|---|
| Purpose | Estimate each customer's spend in the next 90 days. |
| Inputs | Same 30 pre-cutoff features as the repeat-purchase model. |
| Statistical concept | Linear regression, ridge/lasso shrinkage (with the lasso path), random forest and Poisson gradient boosting for skewed, zero-inflated targets. |
| Methodology | Monthly snapshots, chronological splits, validation tuning, refit on train + validation. |
| Training | 32,907 customer-snapshots. |
| Evaluation | MAE (customer-clustered bootstrap CI), RMSE, value-weighted MAE, top-decile revenue capture, total bias, Spearman. |
| Results | Gradient boosting (Poisson): value-weighted MAE $5,833, capture 85.0%. |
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

Cox proportional hazards (lifelines, penalizer 0.01), standardized covariates, fit on customers acquired before 2011 and checked on 2011 acquisitions (holdout concordance 0.528; training 0.572):

| covariate | hazardRatio | hrLow | hrHigh | pValue | phTestP |
|---|---|---|---|---|---|
| logFirstOrderValue | 1.196 | 1.132 | 1.263 | 1.72e-10 | 0.401 |
| logFirstOrderItems | 1.091 | 1.033 | 1.152 | 1.73e-03 | 0.904 |
| isUk | 1.051 | 1.003 | 1.100 | 3.61e-02 | 0.168 |
| acquiredInAutumn | 0.878 | 0.835 | 0.923 | 3.73e-07 | 0.000 |
| firstOrderSeasonalShare | 0.978 | 0.927 | 1.031 | 4.05e-01 | 0.682 |
| firstOrderAvgUnitPrice | 1.017 | 0.972 | 1.064 | 4.71e-01 | 0.069 |

Assumption check: Schoenfeld-residual tests (`phTestP`) flag first order Sep-Nov as violating proportional hazards at 5%; that ratio is a time-averaged effect.

![Kaplan-Meier curves: time to second order](../outputs/figures/surv_kaplan_meier.png)

*Figure: Kaplan-Meier curves: time to second order.* Overall, 40% of new customers place a second order within 90 days; the median time to a second order is 140 days. Log-rank tests find a difference by first-order value (p < 0.05) and no clear difference by market (UK vs export), acquisition season; customers whose first order was large return sooner. **Business relevance:** The first 90 days after acquisition are the window in which a second order is most likely; onboarding offers belong there.

![Cox model hazard ratios](../outputs/figures/surv_cox_hazard_ratios.png)

*Figure: Cox model hazard ratios.* Holdout concordance (customers acquired in 2011) is 0.528. The proportional-hazards assumption is questionable for first order Sep-Nov (Schoenfeld test p < 0.05), so those ratios are time-averaged effects. **Business relevance:** First-order characteristics give an early, modest signal of which new customers will come back; they complement, not replace, behavioural models.


**Interpretation.** A larger first order predicts a faster second order; country does not. Customers acquired in the autumn peak return more slowly, consistent with seasonal stock-up buyers. First-order information gives a modest early signal (concordance ~0.53).
