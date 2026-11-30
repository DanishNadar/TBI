# Component reports 01-13, rendered from the latest pipeline outputs.

from __future__ import annotations

import pandas as pd

from opportunityEngine.config import loadConfig, loadJson
from opportunityEngine.data.productCategories import categoryHsTable
from opportunityEngine.reporting.common import checklist, figure, metrics, pct, readTable, usd, table, write


def datasetProfile() -> None:
    raw = metrics("rawProfile")
    schema = metrics("rawSchema")
    sheets = pd.DataFrame([{"sheet": name, "rows": info["rows"], "first invoice": info["minDate"][:16], "last invoice": info["maxDate"][:16]} for name, info in schema["sheets"].items()])
    columns = pd.DataFrame([{"column": column, "dtype": dtype, "missing": raw["missing"][column], "missing %": raw["missingPct"][column]} for column, dtype in raw["columns"].items()])
    countries = readTable("raw_country_counts").head(12)
    write("01_dataset_profile.md", f"""
# 1. Dataset profile: Online Retail II

**Source:** UCI Machine Learning Repository #502 (CC BY 4.0), file `online_retail_II.xlsx` extracted from the supplied `online+retail+ii.zip`. Only this course dataset is used; World Bank and UN Comtrade data are supplemental (see `docs/data_sources.md`).

## Methods
`data/ingest.py` reads both workbook sheets with explicit string types for invoice, stock code, description, and country, keeps the sheet name and Excel row of every record, and stores an untouched copy (`data/interim/rawTransactions.pkl`). `data/profiling.py` computes the profile below from that copy.

## Results
{table(sheets, {"rows": "{:,}"})}
The two sheets overlap: both contain 1-9 December 2010. In total there are **{raw['rows']:,} rows**, {raw['invoices']:,} invoice numbers, {raw['customers']:,} customer IDs, {raw['stockCodes']:,} stock codes, and {raw['countries']} country labels, from {raw['dateMin'][:10]} to {raw['dateMax'][:10]}.

{table(columns, {"missing": "{:,}", "missing %": "{:.2f}"})}
| Quality issue | Rows |
|---|---|
| Exact duplicate rows (all eight fields) | {raw['exactDuplicateRows']:,} |
| Cancellation lines (invoice prefix C) | {raw['cancellationLines']:,} in {raw['cancellationInvoices']:,} invoices |
| Bad-debt adjustments (prefix A) | {raw['adjustmentLines']:,} |
| Negative quantity | {raw['negativeQuantityLines']:,} |
| Price <= 0 | {raw['nonPositivePriceLines']:,} |
| Non-standard stock codes (postage, fees, samples, gift vouchers, dog-collar sets `DCGS…`) | {raw['nonStandardStockCodeLines']:,} |
| Quantity above 3x IQR fence ({raw['quantityIqr3UpperFence']:.0f} units) | {raw['quantityOutlierLinesIqr3']:,} |

Line revenue (quantity x price) is heavily skewed: median {usd(raw['lineRevenue']['median'], 2)}, 99th percentile {usd(raw['lineRevenue']['p99'])}, maximum {usd(raw['lineRevenue']['max'])}. Quantity quantiles: {', '.join(f"{float(key):.1%}: {value:,.0f}" for key, value in raw['quantityQuantiles'].items())}.

### Rows by country label (raw)
{table(countries, {"rows": "{:,}", "invoices": "{:,}", "customers": "{:,}"})}
{figure('dq_missing_and_issues')}
{figure('dq_returns_and_outliers')}

## Interpretation
The data describe a UK-based online wholesaler of giftware selling mostly to businesses (median order around $300, no Saturday trading). About a fifth of rows have no customer ID; they can count toward revenue and product analysis but not toward customer models. Country is the only location attribute.

## Limitations
One retailer, two years, no product hierarchy, no prices before discounts, no margins, and no customer attributes beyond country. Missing customer IDs are not random (they concentrate in some invoices), so customer-level totals understate revenue.
""")


def dataCleaning() -> None:
    summary = metrics("cleaningSummary")
    log = readTable("cleaning_log")
    validation = loadJson("metrics", "dataValidation")
    passed = sum(item["passed"] for item in validation)
    settings = loadConfig("models")["cleaning"]
    write("02_data_cleaning.md", f"""
# 2. Data cleaning

## Methods
`data/cleaning.py` applies ordered, logged rules; each step records the rows it touched, so this report is generated from the run itself. Raw rows are never edited: cleaned tables are new files in `data/processed/`.

1. **Text standardization:** trim invoices, upper-case stock codes, collapse whitespace in descriptions and country labels.
2. **Sheet overlap:** both sheets hold 1-9 December 2010. The rows are verified to be identical as a multiset, then the second copy is dropped.
3. **Exact duplicates within a sheet** (same invoice, item, quantity, price, timestamp, customer, country) are dropped.
4. **Cancellations** (prefix C) move to a separate returns table used for return-behaviour features; **bad-debt adjustments** (prefix A) are dropped.
5. **Non-product codes** ({', '.join(settings['nonProductStockCodes'][:12])}, …) move to a fees table.
6. **Invalid values:** unit price <= 0 and non-cancellation quantity <= 0 (stock write-offs, none with a customer) are dropped.
7. **Descriptions:** each stock code receives its most frequent description (fixes missing and variant spellings).
8. **Reversed orders:** a purchase exactly reversed by a cancellation from the same customer, for the same item and quantity, within {settings['reversalWindowDays']} days is removed together with its cancellation (one-to-one matching). This removes order-entry errors such as the 80,995-unit line, whose net revenue is zero.
9. **Invoice consistency:** each invoice gets one timestamp (its first line) and one country label.
10. **Enrichment:** revenue, ISO-3166 country codes (`EIRE` -> IRL, `RSA` -> ZAF, `Channel Islands` -> CHI as published by the World Bank; `Unspecified`, `European Community`, `West Indies` stay unmapped), keyword product category, and day/month keys.

Lines without a customer ID are **kept** in the sales table (flag `hasCustomer`) and excluded only from customer-level models.

## Results
{table(log[['step', 'rowsAffected', 'rowsRemaining', 'lineRevenueAffected']], {'rowsAffected': '{:,}', 'rowsRemaining': '{:,}', 'lineRevenueAffected': '{:,.0f}'})}
Outputs: **{summary['salesLines']:,} sales lines**, {summary['returnLines']:,} return lines, {summary['orders']:,} customer orders, {summary['customers']:,} customers, {summary['products']:,} products, {summary['countries']} ISO countries; net merchandise revenue {usd(summary['netSalesRevenue'])}, of which {pct(summary['identifiedCustomerRevenueShare'])} is attributable to identified customers. {summary['quantityOutlierLines']} lines above {settings['outlierQuantityFlag']:,} units remain, flagged (`isQuantityOutlier`) rather than removed, because they are genuine wholesale orders.

Processed datasets: `salesLines` (transaction analysis), `customerOrders` (invoice-level, customer analysis), `returnLines`, `feeLines`; customer, product, and market tables are derived in the feature modules.

**Automated validation** (`data/validation.py`, also run in `tests/`): {passed} of {len(validation)} checks passed — no cancellations or non-products in sales, positive prices and quantities, revenue = quantity x price, one date and one country per invoice, every named country has an ISO code, order revenue reconciles with lines, and every source row appears once.

{figure('dq_cleaning_impact')}

## Interpretation
Cleaning removes about {pct(1 - summary['salesLines'] / log['rowsRemaining'].iloc[0])} of raw rows. The most consequential decisions are keeping anonymous lines for revenue analysis and matching reversals, which prevents a few cancelled bulk orders from distorting customer value.

## Limitations
Reversal matching only catches exact quantity matches; partial returns stay in the returns table. Within-sheet exact duplicates could occasionally be genuine repeated scans; removing them is the conservative choice. Category labels come from keyword rules (see report 7) and leave about 10% of revenue as "other".
""")


def eda() -> None:
    revenue, customers, products, geography, time = (metrics(name) for name in ("edaRevenue", "edaCustomers", "edaProducts", "edaGeography", "edaTime"))
    tests = readTable("stats_hypothesis_tests")
    concentration = revenue["concentration"]
    write("03_eda.md", f"""
# 3. Exploratory data analysis

Each analysis has its own module in `src/opportunityEngine/analysis/` and writes its own figures, tables, and metrics JSON.

## Revenue (`edaRevenue.py`)
Net merchandise revenue is {usd(revenue['totalRevenue'])} ({usd(revenue['revenue2010Full'])} in 2010; {usd(revenue['revenue2011ToDec9'])} in 2011 up to 9 December). The median customer order is {usd(revenue['medianOrderValue'])} and the mean {usd(revenue['meanOrderValue'])}. The peak month is {revenue['peakMonth'][:7]}. The UK supplies {pct(revenue['ukRevenueShare'])} of revenue. Revenue is concentrated: the top 10% of customers produce {pct(concentration['customerTop10Share'])} of identified revenue (Gini {concentration['customerGini']:.2f}) and the top 20% of products {pct(concentration['productTop20Share'])}.

{figure('rev_monthly_trend')}
{figure('rev_seasonality_yoy')}
{figure('rev_concentration_lorenz')}
{figure('rev_country_contribution')}
{figure('rev_returns_by_category')}

## Customers (`edaCustomers.py`)
{customers['customers']:,} identified customers; {pct(customers['repeatCustomerShare'])} ordered more than once. Median orders per customer {customers['medianOrders']:.0f}, median spend {usd(customers['medianSpend'])} (mean {usd(customers['meanSpend'])}). Median days since last order at the end of the data: {customers['medianRecencyDays']:.0f}. Median gap between order days {customers['medianIntervalDays']:.0f} days; {pct(customers['shareWithin60Days'])} of repeat orders arrive within 60 days. A median {pct(customers['medianMonth1Retention'])} of a monthly cohort orders again the next month.

{figure('cust_rfm_distributions')}
{figure('cust_cohort_retention')}
{figure('cust_purchase_intervals')}

## Products (`edaProducts.py`)
{products['products']:,} products; {products['productsFor80PctRevenue']:,} ({pct(products['shareOfProductsFor80PctRevenue'])}) generate 80% of revenue. The median invoice contains {products['medianBasketItems']:.0f} distinct products. The strongest frequent pair is {products['topLiftPairs'][0]['first'].title()} with {products['topLiftPairs'][0]['second'].title()} (lift {products['topLiftPairs'][0]['lift']:.1f}).

{figure('prod_top_products')}
{figure('prod_basket_composition')}
{figure('prod_copurchase_heatmap')}
{figure('prod_category_seasonality')}

## Geography (`edaGeography.py`)
{geography['countries']} countries, {geography['countriesWith10PlusCustomers']} with 10+ customers. Export markets provide {pct(geography['exportRevenueShare'])} of revenue; their median order ({usd(geography['exportMedianOrderValue'])}) is larger than the UK's ({usd(geography['ukMedianOrderValue'])}), while repeat rates are similar ({pct(geography['exportRepeatRate'])} vs {pct(geography['ukRepeatRate'])}). Largest export markets: {', '.join(geography['topExportMarkets'])}.

{figure('geo_choropleth_revenue')}
{figure('geo_country_comparison')}
{figure('geo_category_index')}

## Time (`edaTime.py`)
{time['tradingDays']} trading days with a median of {time['medianInvoicesPerTradingDay']:.0f} invoices per day; the busiest slot is {time['busiestWeekday']} at {time['busiestHour']}:00 and there are only {time['saturdayOrders']} Saturday orders. {len(time['anomalousWeeks'])} weeks are flagged as anomalies (robust z > 3 against a rolling median).

{figure('time_weekly_anomalies')}
{figure('time_weekday_hour')}

## Inferential statistics (`statisticalTests.py`)
Six pre-specified tests, adjusted for multiple comparisons (Holm for the family-wise error rate, Benjamini-Hochberg for the false discovery rate). The unit of analysis is stated for each; the country-level test uses one row per country.

{table(tests[['id', 'question', 'test', 'unit', 'n', 'pValue', 'pHolm', 'pBH', 'effect']], {'pValue': '{:.2e}', 'pHolm': '{:.2e}', 'pBH': '{:.2e}'})}
{figure('stats_hypothesis_tests')}
{figure('geo_gdp_vs_order_value')}

## Business implications
Demand is seasonal and concentrated in a minority of customers and products, so prioritization matters more than broad campaigns. Export customers place larger orders. Repeat buying is common over two years but slow month to month, which motivates predicting *who* will order next and *what* to offer.

## Limitations
Descriptive patterns are associations. December 2011 is partial. Significance tests on hundreds of thousands of lines detect trivially small effects; effect sizes are reported for that reason.
""")


def segmentationReport() -> None:
    seg = metrics("segmentation")
    profiles = readTable("seg_kmeans_profiles")
    selection = readTable("seg_kmeans_selection")
    gmm = readTable("seg_gmm_selection")
    comparison = readTable("seg_method_comparison")
    rfm = readTable("seg_rfm_summary")
    rules = readTable("seg_rfm_rules")
    write("04_customer_segmentation.md", f"""
# 4. Customer segmentation

## Methods
**A. RFM baseline** (`models/baselines/rfm.py`): recency, frequency, and monetary value as of {seg['asOf']}, each scored 1-5 by rank quintiles; segments from ordered rules:

{table(rules)}
**B. Behavioural features** (`features/customerFeatures.py`): average order value, items per order, product range, mean and coefficient of variation of inter-order gaps, return rate, recent-vs-prior 90-day spend trend, tenure, and category shares. Eight skewed measures are log-transformed and all 16 are standardized.

**C. PCA** on the standardized features. **D. K-Means** for k = 2-10 with elbow, silhouette (4,000-customer sample), Calinski-Harabasz, Davies-Bouldin, and stability (20 refits on 80% subsamples, adjusted Rand index against the full-data labels). **E. Gaussian mixtures** (full covariance, 0.001 diagonal regularization) for 2-8 components compared by BIC/AIC and silhouette.

**Choice of k:** the most granular solution with bootstrap ARI >= 0.80 and no cluster under 3% of customers. Silhouette alone favours k = 3, which only reproduces RFM's active/lapsed split.

## Results
{table(selection, {'inertia': '{:,.0f}', 'silhouette': '{:.3f}', 'calinskiHarabasz': '{:.0f}', 'daviesBouldin': '{:.2f}', 'stabilityAriMean': '{:.2f}', 'stabilityAriStd': '{:.2f}', 'smallestClusterShare': '{:.3f}'})}
Chosen **k = {seg['chosenK']}**. PCA: the first two components explain {pct(seg['pcaExplainedVariance'][0])} and {pct(seg['pcaExplainedVariance'][1])} of variance.

{table(gmm, {'bic': '{:,.0f}', 'aic': '{:,.0f}', 'silhouette': '{:.3f}', 'meanMaxPosterior': '{:.3f}'})}
{table(comparison, {'silhouette': '{:.3f}', 'daviesBouldin': '{:.2f}', 'calinskiHarabasz': '{:.0f}', 'ariWithRfm': '{:.3f}', 'ariKMeansVsGmm': '{:.3f}'})}
### Segment profiles (names generated from measured medians after clustering)
{table(profiles[['cluster', 'name', 'customers', 'revenueShare', 'medianSpend', 'medianOrders', 'medianRecencyDays', 'medianOrderValue', 'topCategories', 'topCountries']],
       {'revenueShare': '{:.1%}', 'medianSpend': '${:,.0f}', 'medianOrders': '{:.0f}', 'medianRecencyDays': '{:.0f}', 'medianOrderValue': '${:,.0f}'})}
{table(profiles[['name', 'interpretation', 'strategy']])}
### RFM baseline segments
{table(rfm, {'revenue': '${:,.0f}', 'medianRecency': '{:.0f}', 'medianFrequency': '{:.0f}'})}
{figure('seg_rfm_segments')}
{figure('seg_model_selection')}
{figure('seg_pca_variance')}
{figure('seg_pca_loadings')}
{figure('seg_pca_projection')}
{figure('seg_profiles')}

## Interpretation
Customers form a continuum dominated by one engagement axis (PC1); silhouettes are low for every k, and K-Means separates engagement tiers more cleanly than GMM. Segments are stable but overlap substantially with RFM (ARI {comparison['ariWithRfm'].iloc[0]:.2f}). **Unsupervised segmentation adds little beyond RFM** for this population; this motivates the predictive models, which do measurably better (reports 5, 10, 11).

{checklist({
    'Purpose': 'Describe customer groups for differentiated retention and marketing.',
    'Inputs': '16 standardized behaviour features per customer at 2011-12-10.',
    'Statistical concept': 'PCA (orthogonal variance decomposition); K-Means (within-cluster sum of squares); GMM (likelihood of a Gaussian mixture, BIC penalty).',
    'Methodology': 'Log transforms, standardization, k selection by stability and size constraints, generated segment names.',
    'Training': 'Unsupervised fit on all identified customers (no outcome used).',
    'Evaluation': 'Silhouette, Davies-Bouldin, Calinski-Harabasz, bootstrap ARI, BIC/AIC, agreement with RFM.',
    'Results': f'k = {seg["chosenK"]}; silhouette {comparison["silhouette"].iloc[0]:.3f}; ARI with RFM {comparison["ariWithRfm"].iloc[0]:.2f}.',
    'Interpretation': 'Segments are engagement tiers plus a recent one-off-buyer group.',
    'Business implications': 'Use segments for messaging tone; use predicted probability and value for targeting.',
    'Limitations': 'Cross-sectional snapshot; continuum structure; names summarize medians and hide within-segment spread.'})}
""")


def repeatPurchaseReport() -> None:
    repeat = metrics("repeatPurchase")
    table_ = readTable("pred_model_comparison")
    importance = readTable("pred_feature_importance").head(12)
    errors = readTable("pred_error_analysis")
    settings = loadConfig("models")["repeatPurchase"]
    best = table_.iloc[0]
    rfm = table_.set_index("model").loc["rfmRule"]
    write("05_repeat_purchase.md", f"""
# 5. Repeat-purchase prediction

**Question:** will a customer place an order in the {repeat['horizonDays']} days after a cutoff date? A low probability means "no order expected soon", not churn.

## Methods
- **Snapshots** (`features/snapshots.py`): monthly cutoffs; features use only orders, lines, and returns dated strictly before the cutoff; the label uses only orders in [cutoff, cutoff + {repeat['horizonDays']} days). Cutoffs whose window extends past the data are not labelled (`targets.hasFullHorizon`). Tests in `tests/test_features_and_leakage.py` verify that changing future rows leaves every feature unchanged.
- **Chronological splits:** train cutoffs {settings['trainCutoffs'][0]} to {settings['trainCutoffs'][-1]}; validation {', '.join(settings['validationCutoffs'])}; test {', '.join(settings['testCutoffs'])}. Every training label window closes before the first validation cutoff, and validation before test (asserted in tests).
- **Features:** RFM + behavioural ({len(repeat['features'])} columns). Linear models and the SVM use log1p + standardization.
- **Models** (`R/repeatPurchase.R`): RFM-cell rule baseline (observed repeat rate of each recency x frequency quintile cell in training), logistic regression (`glm`), ridge (L2) and lasso (L1) logistic (`glmnet`), decision tree (`rpart`), random forest (`randomForest`), gradient boosting (`gbm`), RBF SVM (`e1071`, trained on a {settings['svmMaxTrainRows']:,}-row subsample because its Platt probabilities use internal cross-validation).
- **Selection:** hyperparameters by validation PR-AUC with train-only fits; decision threshold maximizing validation F1; final models refit on train + validation and evaluated once on test. Confidence intervals: 300-draw bootstrap resampling whole customers (a customer appears in several monthly snapshots).

Split sizes: {', '.join(f"{split} {size:,}" for split, size in repeat['splitSizes'].items())}. Positive rates: {', '.join(f"{split} {pct(rate)}" for split, rate in repeat['positiveRates'].items())}.

## Results (test period)
{table(table_[['label', 'rocAuc', 'rocAucCiLow', 'rocAucCiHigh', 'prAuc', 'prAucCiLow', 'prAucCiHigh', 'precision', 'recall', 'f1', 'brier', 'precisionAt100', 'precisionAt500', 'params']],
       {c: '{:.3f}' for c in ['rocAuc', 'rocAucCiLow', 'rocAucCiHigh', 'prAuc', 'prAucCiLow', 'prAucCiHigh', 'precision', 'recall', 'f1', 'brier']} | {'precisionAt100': '{:.2f}', 'precisionAt500': '{:.2f}'})}
Confusion matrix of the best model at threshold {best['threshold']:.2f}: TN {best['cm_tn']:,}, FP {best['cm_fp']:,}, FN {best['cm_fn']:,}, TP {best['cm_tp']:,}.

{figure('pred_roc_pr_curves')}
{figure('pred_calibration')}
{figure('pred_confusion_matrix')}

### Feature importance (permutation on test, best model)
{table(importance[['feature', 'importance', 'std', 'lassoCoefficient']], {'importance': '{:.4f}', 'std': '{:.4f}', 'lassoCoefficient': '{:.3f}'})}
{figure('pred_feature_importance')}

### Error analysis by customer group
{table(errors, {'actualRate': '{:.3f}', 'meanPredicted': '{:.3f}', 'rocAuc': '{:.3f}', 'falseNegativeRate': '{:.3f}', 'falsePositiveRate': '{:.3f}'})}
{figure('pred_error_analysis')}

### Plain-language explanations
Each scored customer receives the three largest contributions of the ridge logistic model (coefficient x standardized value), phrased as, for example, "last ordered 12 days ago (raises the likelihood); placed 4 orders in the last 90 days (raises the likelihood)". The ridge model is used for explanations because its contributions are additive and exact; its test ROC-AUC is within {abs(best['rocAuc'] - table_.set_index('model').loc['ridgeLogistic', 'rocAuc']):.3f} of the best model.

## Interpretation
{best['label']} is best (ROC-AUC {best['rocAuc']:.3f}, PR-AUC {best['prAuc']:.3f}) against {rfm['rocAuc']:.3f} / {rfm['prAuc']:.3f} for the RFM rule. The gain is largest at the top of the ranking: precision among the 100 highest-scored snapshots is {best['precisionAt100']:.2f} versus {rfm['precisionAt100']:.2f}. Linear, regularized, and ensemble models perform within a few thousandths of each other, so the signal is largely captured by a few monotone features (recency, recent order counts, ordering rhythm).

{checklist({
    'Purpose': f'Rank customers by likelihood of ordering within {repeat["horizonDays"]} days.',
    'Inputs': f'{len(repeat["features"])} pre-cutoff RFM and behaviour features.',
    'Statistical concept': 'Binary classification: logistic GLM, L1/L2 shrinkage, CART, bagging (random forest), boosting, maximum-margin SVM.',
    'Methodology': 'Monthly snapshots, chronological splits, validation-based tuning, refit on train + validation.',
    'Training': f'{repeat["splitSizes"]["train"] + repeat["splitSizes"]["validation"]:,} customer-snapshots (2010-06 to 2011-06 cutoffs).',
    'Evaluation': 'ROC-AUC, PR-AUC, precision/recall/F1, Brier, calibration, precision@K, customer-clustered bootstrap CIs.',
    'Results': f'{best["label"]}: ROC-AUC {best["rocAuc"]:.3f}, PR-AUC {best["prAuc"]:.3f}, precision@100 {best["precisionAt100"]:.2f}.',
    'Interpretation': 'Recency relative to each customer\'s own cycle and recent activity drive the next order.',
    'Business implications': 'A fixed outreach list built from probabilities reaches more buyers than RFM scores.',
    'Limitations': 'Probabilities shift with season (test window includes the autumn peak); single-order customers are hardest to predict.'})}
""")


def valueSurvivalReport() -> None:
    value = metrics("customerValue")
    survival = metrics("survival")
    table_ = readTable("value_model_comparison")
    cox = readTable("surv_cox_summary")
    km = survival["kaplanMeier"]
    best = table_.set_index("model").loc[value["bestModel"]]
    write("06_customer_value_survival.md", f"""
# 6. Customer value and survival analysis

## Customer value: spend in the next {value['horizonDays']} days
**Methods.** Same leakage-safe snapshots as report 5, with a {value['horizonDays']}-day horizon (target = US dollars spent, zero if no order). Observed historical value (spend to date, last-90-day spend) is a *feature*; predicted future spend is the *target*. Models (`R/customerValue.R`): last-90-day spend persistence baseline; linear (`lm`), ridge, and lasso (`glmnet`) regression on log1p(spend) back-transformed with a ratio-of-means calibration factor (Duan's smearing factor exploded on this zero-inflated target) and capped at the training maximum; random forest (`randomForest`) on dollars; gradient boosting (`gbm`) with Poisson loss on whole dollars. Hyperparameters by validation MAE; the production model is chosen by **value-weighted MAE** (absolute errors weighted by each customer's share of actual future revenue), because plain MAE rewards predicting about zero for everyone.

Zero-spend share by split: {', '.join(f"{split} {pct(share)}" for split, share in value['zeroSpendShare'].items())}.

{table(table_[['label', 'mae', 'maeCiLow', 'maeCiHigh', 'rmse', 'valueWeightedMae', 'top10RevenueCapture', 'totalBias', 'spearman', 'params']],
       {'mae': '${:,.0f}', 'maeCiLow': '${:,.0f}', 'maeCiHigh': '${:,.0f}', 'rmse': '${:,.0f}', 'valueWeightedMae': '${:,.0f}', 'top10RevenueCapture': '{:.1%}', 'totalBias': '{:+.1%}', 'spearman': '{:.3f}'})}
{figure('value_model_comparison')}
{figure('value_decile_calibration')}
{figure('value_lasso_path')}

**Interpretation.** {best['label']} is selected: value-weighted MAE {usd(best['valueWeightedMae'])} and {pct(best['top10RevenueCapture'])} top-decile revenue capture. Log-linear models rank customers about as well (Spearman ~{table_.set_index('model').loc['ridge', 'spearman']:.2f}) but over-predict totals badly after back-transformation, a known weakness of log-scale regression with many zeros. All models over-predict total spend in the test window (bias {best['totalBias']:+.0%} for the selected model), so predicted spend is used for **ranking and relative value**, with empirical 80% ranges attached (report 10).

{checklist({
    'Purpose': 'Estimate each customer\'s spend in the next 90 days.',
    'Inputs': 'Same 30 pre-cutoff features as the repeat-purchase model.',
    'Statistical concept': 'Linear regression, ridge/lasso shrinkage (with the lasso path), random forest and Poisson gradient boosting for skewed, zero-inflated targets.',
    'Methodology': 'Monthly snapshots, chronological splits, validation tuning, refit on train + validation.',
    'Training': f'{value["splitSizes"]["train"] + value["splitSizes"]["validation"]:,} customer-snapshots.',
    'Evaluation': 'MAE (customer-clustered bootstrap CI), RMSE, value-weighted MAE, top-decile revenue capture, total bias, Spearman.',
    'Results': f'{best["label"]}: value-weighted MAE {usd(best["valueWeightedMae"])}, capture {pct(best["top10RevenueCapture"])}.',
    'Interpretation': 'Recent spend and order rhythm predict next-quarter value; the level is harder than the ranking.',
    'Business implications': 'Rank accounts by predicted spend for account management; do not treat predictions as revenue forecasts.',
    'Limitations': 'Over-prediction of totals; heavy-tailed errors for the largest wholesale accounts.'})}

## Survival analysis: time to second order
**Event:** {survival['event']}; **origin:** {survival['origin']}; **censoring:** customers without a second order by {survival['studyEnd']} are right-censored. Customers first seen before {survival['firstOrderAfter']} are excluded (their true first order may predate the data). This models time to the next purchase, **not permanent churn**.

{survival['customers']:,} customers: {survival['events']:,} events, {survival['censored']:,} censored. Kaplan-Meier: {pct(km['secondOrderWithin90Days'])} place a second order within 90 days, {pct(km['secondOrderWithin180Days'])} within 180; median time to second order {km['overallMedianDays']:.0f} days.

| Log-rank test | chi-square | df | p |
|---|---|---|---|
| First-order value tercile | {km['valueTercile']['testStatistic']:.1f} | {km['valueTercile']['degreesOfFreedom']} | {km['valueTercile']['pValue']:.2e} |
| UK vs export | {km['isUk']['testStatistic']:.2f} | {km['isUk']['degreesOfFreedom']} | {km['isUk']['pValue']:.3f} |
| Acquired Sep-Nov vs other months | {km['acquiredInAutumn']['testStatistic']:.2f} | {km['acquiredInAutumn']['degreesOfFreedom']} | {km['acquiredInAutumn']['pValue']:.3f} |

Cox proportional hazards (`survival::coxph` in `R/survival.R`), standardized covariates, fit on customers acquired before 2011 and checked on 2011 acquisitions (holdout concordance {survival['cox']['holdoutConcordance']:.3f}; training {survival['cox']['trainConcordance']:.3f}):

{table(cox[['covariate', 'hazardRatio', 'hrLow', 'hrHigh', 'pValue', 'phTestP']], {'hazardRatio': '{:.3f}', 'hrLow': '{:.3f}', 'hrHigh': '{:.3f}', 'pValue': '{:.2e}', 'phTestP': '{:.3f}'})}
Assumption check: Schoenfeld-residual tests (`phTestP`) flag {', '.join(survival['cox']['phViolations']) or 'no covariate'} as violating proportional hazards at 5%; that ratio is a time-averaged effect.

{figure('surv_kaplan_meier')}
{figure('surv_cox_hazard_ratios')}

**Interpretation.** A larger first order predicts a faster second order; country does not. Customers acquired in the autumn peak return more slowly, consistent with seasonal stock-up buyers. First-order information gives a modest early signal (concordance ~{survival['cox']['holdoutConcordance']:.2f}).
""")


def productReport() -> None:
    recommendations = metrics("recommendations")
    comparison = readTable("rec_model_comparison")
    rules = readTable("rec_association_rules_top500").head(15)
    importance = readTable("rec_reranker_importance").head(10)
    settings = loadConfig("models")["recommendations"]
    best = comparison.set_index("method").loc["reranker"]
    popularity = comparison.set_index("method").loc["popularity"]
    write("07_product_intelligence.md", f"""
# 7. Product intelligence and recommendations

## Methods
- **Affinity** (`R/recommendations.R`): a sparse invoice x product matrix (`Matrix`) gives exact pair counts; support = pair baskets / all baskets, confidence(A->B) = P(B | A), lift = confidence / P(B). Rules need at least {settings['minRuleSupportCount']} co-occurring baskets.
- **Recommenders** (`R/recommendations.R`), all on purchases before the cutoff and all masking products the customer already bought (the goal is cross-selling *new* products): popularity (distinct buyers in the last 90 days), association rules (highest confidence from any owned product), item-item collaborative filtering (cosine similarity of log-dampened purchase vectors), implicit matrix factorization (truncated SVD with `irlba`, {settings['svdComponents']} factors, of the TF-IDF-weighted customer x product matrix), rank fusion (reciprocal-rank sum, untrained), and a **learned reranker**: gradient boosting (`gbm`) over the union of each source's top {settings['candidatesPerSource']} candidates with source scores and ranks, rule lift, customer activity, category affinity, price, and item trend.
- **Temporal protocol:** reranker trained on history before {recommendations['trainCutoff']} with labels from {recommendations['trainCutoff']} to {recommendations['testCutoff']} (all positives plus {settings['negativesPerPositive']} sampled negatives per positive, negatives drawn from the same customers); evaluated on history before {recommendations['testCutoff']} against products new to each customer bought {recommendations['testCutoff']} to {recommendations['dataEnd']}. Final recommendations refit the reranker on the latest window.
- **Metrics @{recommendations['k']}:** precision, recall, hit rate, NDCG, catalog coverage; 95% intervals from 500 bootstrap draws over customers.
- **Cold start:** customers first seen in the test window get the popularity list; products bought by fewer than {settings['minItemCustomers']} customers are excluded from the candidate catalog.

## Results
{recommendations['customersWithNewPurchases']:,} of {recommendations['testCustomers']:,} customers bought at least one new product in the test window; catalog {recommendations['catalogItems']:,} products. The candidate pool recalls {pct(recommendations['candidateRecall'])} of those future new purchases (the reranker's ceiling).

{table(comparison[['label', 'precisionAt10', 'recallAt10', 'hitRateAt10', 'hitRateAt10CiLow', 'hitRateAt10CiHigh', 'ndcgAt10', 'catalogCoverage']],
       {'precisionAt10': '{:.3f}', 'recallAt10': '{:.3f}', 'hitRateAt10': '{:.3f}', 'hitRateAt10CiLow': '{:.3f}', 'hitRateAt10CiHigh': '{:.3f}', 'ndcgAt10': '{:.3f}', 'catalogCoverage': '{:.3f}'})}
Cold start ({recommendations['coldStart']['newCustomers']} new customers, popularity fallback): hit rate@10 {recommendations['coldStart']['hitRateAt10']:.3f}, NDCG@10 {recommendations['coldStart']['ndcgAt10']:.3f}.

{figure('rec_model_comparison')}

### Strongest association rules
{table(rules[['antecedentDescription', 'consequentDescription', 'pairCount', 'support', 'confidence', 'lift']], {'pairCount': '{:.0f}', 'support': '{:.4f}', 'confidence': '{:.2f}', 'lift': '{:.1f}'})}
{figure('rec_top_rules')}
{figure('prod_copurchase_heatmap')}

### Reranker feature importance
{table(importance, {'importance': '{:.4f}', 'std': '{:.4f}'})}
{figure('rec_reranker_importance')}

## Business outputs
`outputs/recommendations/cross_sell_recommendations.csv` lists five new products per customer with reranker score, the owned product and rule behind it (confidence, lift, basket count), the most similar owned product, and category affinity. Report 10 turns the strongest into cross-sell, bundle, and segment-demand opportunities.

## Interpretation
The learned reranker finds a future new purchase in the top 10 for {pct(best['hitRateAt10'])} of customers versus {pct(popularity['hitRateAt10'])} for a bestseller list, and NDCG improves from {popularity['ndcgAt10']:.3f} to {best['ndcgAt10']:.3f}. Every single source beats popularity; combining them helps most.

{checklist({
    'Purpose': 'Recommend products a customer has not bought but is likely to buy next.',
    'Inputs': 'Invoice baskets and the customer x product purchase matrix before the cutoff.',
    'Statistical concept': 'Association rules (support/confidence/lift), cosine similarity, low-rank matrix factorization (SVD), gradient-boosted classification on candidate pairs.',
    'Methodology': 'Candidate generation from four sources, learned reranking, temporal holdout.',
    'Training': f'{recommendations["trainingPairs"]:,} sampled candidate pairs ({recommendations["trainingPositives"]:,} positives).',
    'Evaluation': 'Precision/recall/hit rate/NDCG@10 and coverage on later purchases of new products, bootstrap CIs.',
    'Results': f'Reranker hit rate@10 {pct(best["hitRateAt10"])}, NDCG@10 {best["ndcgAt10"]:.3f}.',
    'Interpretation': 'Matching designs and similar-customer signals predict cross-sell.',
    'Business implications': 'Personalized add-on suggestions on order confirmations and account calls.',
    'Limitations': 'Co-purchase is not causal; margins and stock are not modelled; candidate recall caps accuracy.'})}
""")


def geographicReport() -> None:
    geo = metrics("geographic")
    ablation = readTable("geo_external_ablation")
    gravity = readTable("geo_gravity_ols")
    trade = readTable("geo_gravity_ols_with_trade")
    clusters = readTable("geo_market_cluster_profiles")
    forecast = readTable("geo_forecast_next_quarter").sort_values("forecastRevenue", ascending=False).head(12)
    screen = readTable("geo_country_category_screen")
    settings = loadConfig("models")["geographic"]
    g = geo["gravity"]["gravity"]
    write("08_geographic_market_analysis.md", f"""
# 8. Geographic market analysis

Online Retail II records each customer's **country only**, so all geographic analysis is country-level. Countries are normalized to ISO 3166 codes (report 2).

## Methods
- **Market panel** (`features/marketFeatures.py`): {geo['countries']} export countries with at least {settings['minCustomersForModel']} customers x {settings['periods']} seasonal quarters (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov, from {settings['periodStart']}). Features at quarter t: log revenue, previous-quarter log revenue, log customers, orders, average order value, products, cumulative customers, repeat rate to date, target-season indicators. Target: log revenue in quarter t + 1. World Bank and Comtrade values for the target's calendar year use the previous year's figures (publication lag). One row per country-quarter: national indicators are not repeated across transactions.
- **Models** for each feature set (`R/marketModels.R`): multiple regression, ridge, lasso, random forest, GAM (`mgcv` smoothing splines on the three lagged-demand terms, linear elsewhere, smoothness by REML). Hyperparameters by expanding-window time-series cross-validation inside the training quarters. Test: the last {settings['testPeriods']} quarters ({geo['testRows']} country-quarters; {geo['trainRows']} training rows). Baseline: seasonal naive (same quarter last year).
- **Cross-country regression** (`lm` in `R/marketModels.R`, discussed in `r_analysis/07_geographic_and_external_data.md`): log Jan-Nov 2011 revenue on log GDP per capita, log population, log distance from the UK, and internet use — a gravity-style specification, one row per export country.
- **Market clustering:** standardized market measures -> PCA -> K-Means (k by silhouette).
- **Country-category screen:** demonstrated demand (2011 revenue, growth vs 2010, buyers, preference index) against UK-sourced imports in mapped HS chapters (speculative potential).

## Results: forecasting and external data
{table(ablation[['label', 'maeLog', 'maeLogCiLow', 'maeLogCiHigh', 'maeUsd', 'diffVsTransactionOnly', 'diffCiLow', 'diffCiHigh', 'wilcoxonPVsTransactionOnly']],
       {'maeLog': '{:.3f}', 'maeLogCiLow': '{:.3f}', 'maeLogCiHigh': '{:.3f}', 'maeUsd': '${:,.0f}', 'diffVsTransactionOnly': '{:+.3f}', 'diffCiLow': '{:+.3f}', 'diffCiHigh': '{:+.3f}', 'wilcoxonPVsTransactionOnly': '{:.3f}'})}
{figure('geo_external_ablation')}
{figure('geo_demand_trends')}

## Results: cross-country regression (n = {g['n']}, R² = {g['rSquared']:.3f}, adjusted R² = {g['adjRSquared']:.3f}, F-test p = {g['fPValue']:.3g}, Shapiro-Wilk residual p = {g['shapiroP']:.3f})
{table(gravity, {'estimate': '{:.3f}', 'stdError': '{:.3f}', 'tValue': '{:.2f}', 'pValue': '{:.4f}', 'ciLow': '{:.3f}', 'ciHigh': '{:.3f}', 'vif': '{:.2f}'})}
Adding UK-sourced imports in mapped chapters (adjusted R² {geo['gravity']['withTrade']['adjRSquared']:.3f}):

{table(trade, {'estimate': '{:.3f}', 'stdError': '{:.3f}', 'tValue': '{:.2f}', 'pValue': '{:.4f}', 'ciLow': '{:.3f}', 'ciHigh': '{:.3f}', 'vif': '{:.2f}'})}
{figure('geo_gravity_regression')}

## Results: market clusters and forecasts
{table(clusters, {'logRevenue': '{:.2f}', 'repeatRate': '{:.2f}', 'revenueGrowth': '{:+.2f}', 'logGdpPerCapita': '{:.2f}', 'logDistanceKm': '{:.2f}'})}
{figure('geo_market_clusters')}

Next-quarter (Dec 2011 - Feb 2012) forecasts, model: {geo['forecastModel']}:

{table(forecast, {'forecastRevenue': '${:,.0f}', 'forecastLow80': '${:,.0f}', 'forecastHigh80': '${:,.0f}', 'sameSeasonLastYearRevenue': '${:,.0f}'})}
{figure('geo_forecast_next_quarter')}

## Country-category opportunities
{(screen['evidenceType'] == 'demonstrated').sum()} country-category pairs show demonstrated demand (>= {settings['minCustomersForModel']} buyers in 2011); the remaining {(screen['evidenceType'] == 'speculative').sum()} are speculative. Speculative pairs are flagged only where the HS mapping confidence is high or medium (see `docs/data_sources.md`), and every such opportunity is labelled "unproven".

{figure('geo_category_index')}
{figure('geo_choropleth_revenue')}

## Interpretation
Quarterly country revenue is volatile (test MAE about {ablation['maeLog'].min():.1f} log units, roughly a factor of {2.718 ** ablation['maeLog'].min():.1f}), because a few importers drive each market. Learned models beat the seasonal-naive baseline, but **adding World Bank or Comtrade context does not reliably improve forecasts**: most differences have bootstrap intervals spanning zero. Across countries, macro indicators explain part of which markets buy (adjusted R² {g['adjRSquared']:.2f}). The engine therefore uses external data as clearly labelled context (10% of the market score) and keeps demonstrated demand separate from speculative potential.

{checklist({
    'Purpose': 'Forecast next-quarter demand by export market and identify attractive markets and categories.',
    'Inputs': 'Country-quarter transaction aggregates; lagged World Bank indicators; lagged Comtrade imports in mapped HS chapters.',
    'Statistical concept': 'Multiple regression with inference, ridge/lasso, random forest, GAM smoothing splines, PCA, K-Means.',
    'Methodology': 'Nested feature sets on one task; expanding-window CV; country-clustered bootstrap and Wilcoxon tests.',
    'Training': f'{geo["trainRows"]} country-quarters.',
    'Evaluation': 'MAE on log revenue and in US dollars versus a seasonal-naive baseline.',
    'Results': f'Best: {ablation.iloc[0]["label"]} (MAE {ablation.iloc[0]["maeLog"]:.3f}).',
    'Interpretation': 'Own transaction history dominates; national context adds little predictive value.',
    'Business implications': 'Prioritize markets by observed demand and repeat behaviour; treat macro context as background.',
    'Limitations': 'Few countries, few quarters, a handful of customers per market; retrospective 2010-2011 data.'})}
""")


def verdict(row: pd.Series) -> str:
    # Direction of a paired difference whose 95% CI excludes zero (PR-AUC: up is better; MAE: down is better).
    better = (row["deltaCiLow"] > 0) if row["task"] == "repeatPurchase" else (row["deltaCiHigh"] < 0)
    worse = (row["deltaCiHigh"] < 0) if row["task"] == "repeatPurchase" else (row["deltaCiLow"] > 0)
    return "improved" if better else ("worsened" if worse else "no significant change")


def ablationVerdicts(customer: pd.DataFrame) -> str:
    names = {"B": "Behavioural features (B vs A)", "C": "World Bank context (C vs B)", "D": "Comtrade trade features (D vs C)"}
    tasks = {"repeatPurchase": "repeat purchase (PR-AUC)", "customerValue": "customer value (MAE)"}
    lines = []
    for experiment, label in names.items():
        parts = []
        for task, taskLabel in tasks.items():
            rows = customer.loc[(customer["experiment"] == experiment) & (customer["task"] == task)]
            parts.append(f"{taskLabel}: " + ", ".join(f"{row['model']} {verdict(row)} ({row['deltaPrimary']:+.4g})" for _, row in rows.iterrows()))
        lines.append(f"- **{label}:** " + "; ".join(parts) + ".")
    return "\n".join(lines)


def netExternal(customer: pd.DataFrame) -> str:
    parts = []
    for task, metric in (("repeatPurchase", "prAuc"), ("customerValue", "mae")):
        for model in customer.loc[customer["task"] == task, "model"].unique():
            b = customer.loc[(customer["experiment"] == "B") & (customer["task"] == task) & (customer["model"] == model), metric].iloc[0]
            d = customer.loc[(customer["experiment"] == "D") & (customer["task"] == task) & (customer["model"] == model), metric].iloc[0]
            better = d > b if metric == "prAuc" else d < b
            parts.append(f"{task} {model}: {metric} {b:,.4g} -> {d:,.4g} ({'better' if better else 'worse'})")
    return "; ".join(parts) + "."


def marketVerdict(market: pd.DataFrame) -> str:
    external = market.loc[market["featureSet"].isin(["transactionWorldBank", "transactionComtrade", "combined"])]
    helped = external.loc[external["diffCiHigh"] < 0, "label"].tolist()
    hurt = external.loc[external["diffCiLow"] > 0, "label"].tolist()
    return (f"{len(helped)} of {len(external)} external configurations reduce error with a bootstrap interval below zero"
            + (f" ({', '.join(helped)})" if helped else "") + f", and {len(hurt)} increase it" + (f" ({', '.join(hurt)})" if hurt else "")
            + "; the rest are indistinguishable from transactions-only models.")


def ablationReport() -> None:
    experiments = metrics("experiments")
    coverage = metrics("externalDataCoverage")
    customer = pd.DataFrame(experiments["customerAblation"])
    market = readTable("geo_external_ablation")
    wb = coverage["worldBank"]
    write("09_external_data_ablation.md", f"""
# 9. External data ablation

**Question:** does external geographic-economic context improve predictions over transaction data alone?

## Data
- **World Bank WDI** (CC BY 4.0): {', '.join(loadConfig('datasets')['worldBank']['indicators'].values())}, 2008-2011, for {coverage['studyCountries']} study countries. Coverage per variable: {', '.join(f"{name} {pct(value, 0)}" for name, value in wb['coverageShareByVariable'].items())}. Missing: {', '.join(f"{name}: {', '.join(countries)}" for name, countries in wb['missingCountryYearsByVariable'].items())}.
- **UN Comtrade** (public preview API): imports by {coverage['comtrade']['reportersWithData']} reporters from the UK and from the world, HS chapters {', '.join(loadConfig('datasets')['comtrade']['hsChapters'])}, 2008-2011 ({coverage['comtrade']['rows']:,} tidy rows). Missing reporters: {', '.join(coverage['comtrade']['missingReporters'])} (Channel Islands are not a Comtrade reporter).
- **Publication lag:** a snapshot in calendar year t uses indicator year t - 1. **Imputation:** missing values take the same year's cross-country median, and `tradeMissing` flags absent trade data (including the UK, which cannot import from itself).

## Customer-level experiments (A-D)
Same customers, cutoffs, splits, and model families; only the feature set changes. Δ compares each experiment with the previous one (PR-AUC: higher is better; MAE: lower is better) with customer-clustered bootstrap 95% CIs.

{table(customer[['experiment', 'task', 'model', 'features', 'rocAuc', 'prAuc', 'mae', 'deltaPrimary', 'deltaCiLow', 'deltaCiHigh', 'pValue']],
       {'rocAuc': '{:.4f}', 'prAuc': '{:.4f}', 'mae': '${:,.1f}', 'deltaPrimary': '{:+.4f}', 'deltaCiLow': '{:+.4f}', 'deltaCiHigh': '{:+.4f}', 'pValue': '{:.3f}'})}
{figure('exp_feature_ablation')}

## Market-level experiment
{table(market[['label', 'maeLog', 'diffVsTransactionOnly', 'diffCiLow', 'diffCiHigh', 'wilcoxonPVsTransactionOnly']],
       {'maeLog': '{:.3f}', 'diffVsTransactionOnly': '{:+.3f}', 'diffCiLow': '{:+.3f}', 'diffCiHigh': '{:+.3f}', 'wilcoxonPVsTransactionOnly': '{:.3f}'})}

## Conclusion
{ablationVerdicts(customer)}

Net effect of all external context (D vs B): {netExternal(customer)}

At market level, {marketVerdict(market)} The likely reasons: most customers are in the UK (no variation in context), national indicators barely change over two years, and a customer's own history already reveals what its market's context implies. The engine therefore uses behaviour-only customer models (Experiment B feature set) and shows external indicators as labelled context.

## Limitations
Small number of export countries; indicators are annual and national; HS-chapter mapping is approximate; Comtrade preview data are the published (possibly revised) series, not the vintages available in 2010-2011.
""")


def opportunityReport() -> None:
    engine = metrics("opportunityEngine")
    comparison = pd.DataFrame(engine["rankingComparison"])
    sensitivity = readTable("opp_sensitivity")
    opportunities = loadJson("recommendations", "opportunities")
    flat = pd.DataFrame([{"type": item["type"], "confidence": item["confidence"]["label"], "evidenceType": item["evidenceType"], "score": item["score"]["value"]} for item in opportunities])
    counts = flat.groupby(["type", "evidenceType"]).agg(count=("score", "size"), medianScore=("score", "median")).reset_index()
    settings = loadConfig("models")["opportunities"]
    examples = {kind: next(item for item in opportunities if item["type"] == kind) for kind in ("customer_growth", "customer_retention", "cross_sell", "market_growth")}
    retention = engine["retentionBacktest"]
    test = engine["engineVsRfm"]
    write("10_opportunity_engine.md", f"""
# 10. Business Opportunity Engine

## Design
`models/opportunityRanking/opportunityEngine.py` combines validated outputs into three opportunity categories and eight types. Every score is a **0-100 priority index** = 100 x Σ weight x normalized component, with components normalized by percentile rank (robust to heavy tails) or, for calibrated probabilities, used directly. Scores rank within a type; they are **not probabilities**. Calibrated quantities appear separately as `predictedOutcome`.

| Type | Score definition | Validated inputs |
|---|---|---|
| customer_growth | 100 x ({settings['customerWeights']['predictedSpend']} x pct(predicted 90-day spend) + {settings['customerWeights']['purchaseProbability']} x P(order in 60 days) + {settings['customerWeights']['historicalValue']} x pct(spend to date)) | repeat-purchase and value models |
| customer_retention | 100 x pct(value at risk), value at risk = 12-month spend x (1 - P(order in 60 days)); only top {pct(1 - settings['retentionValueQuantile'], 0)} spenders with P < {settings['retentionMaxProbability']} | repeat-purchase model |
| cross_sell | 100 x (0.5 pct(reranker score) + 0.5 pct(customer engine score)) | recommendation reranker |
| product_bundle | 100 x (0.5 pct(lift) + 0.5 pct(basket count)) among frequent pairs | association rules |
| segment_product_demand | 100 x (0.6 pct(buyer growth vs same season last year) + 0.4 pct(recent buyers)) | segmentation + observed sales |
| market_growth / market_investigate | 100 x weighted percentiles: {', '.join(f"{k} {v}" for k, v in settings['marketWeights'].items())}; repeat rate shrunk toward 0.7 with 10 pseudo-customers | demand forecast, observed markets, World Bank context |
| market_category | demonstrated: revenue, growth, preference index; speculative: UK-import market size and existing customers | country-category screen |

Confidence follows Terrata's `ConfidenceBreakdown`: weighted factors (order history, recency, probability certainty; customer base and forecast precision for markets; buyer counts and HS-mapping quality for categories) -> 0-100 -> HIGH / MEDIUM / LOW / EMERGING. Each opportunity carries evidence items with sources, an explanation built only from that evidence, uncertainty, limitations, a suggested action, the model versions, and the analysis period. Customer references are pseudonyms.

**Value estimates** are illustrative and assumption-labelled: outreach uplift {pct(settings['assumedCampaignUplift'], 0)} of predicted spend (or of value at risk) x gross margin {pct(settings['assumedGrossMargin'], 0)}. Predicted sales are not incremental sales or profit.

## Validation (Experiment E): ranking backtest at {engine['backtestCutoff']}
Models trained only on labels observed before the cutoff score {engine['backtestCustomers']:,} customers; outcomes are actual orders (60 days) and spend (90 days) afterwards.

{table(comparison, {c: '{:.3f}' for c in comparison.columns if c != 'strategy'})}
Engine vs RFM revenue capture at top {test['k']}: {test['difference'] * 100:+.1f} points (95% bootstrap CI {test['ciLow'] * 100:+.1f} to {test['ciHigh'] * 100:+.1f}; p {test['pValue']:.3f}).

**Retention flag backtest:** among {retention['highValueCustomers']:,} top-20% customers, {retention['flagged']} were flagged; {pct(retention['flaggedNoOrderRate60d'])} of them did not order in the next 60 days, versus {pct(retention['highValueNoOrderRate60d'])} of all high-value customers and {pct(retention['rfmAtRiskNoOrderRate60d'])} of RFM's "at risk" rule ({retention['rfmAtRiskCustomers']} customers).

{figure('opp_backtest_rankings')}

## Sensitivity
{len(sensitivity) - 1} weight scenarios (each weight ±{pct(settings['sensitivityPerturbation'], 0)} one at a time, plus 100 Dirichlet draws around the base): revenue captured at top 250 ranges {pct(engine['sensitivity']['captureMin'])}-{pct(engine['sensitivity']['captureMax'])}; median top-100 Jaccard overlap with the base list {engine['sensitivity']['medianTop100Jaccard']:.2f}.

{figure('opp_sensitivity')}

## Output
{len(opportunities)} opportunities (`outputs/recommendations/opportunities.json` and `.csv`, served by the API):

{table(counts, {'medianScore': '{:.1f}'})}
{figure('opp_score_decomposition')}
{figure('opp_mix_and_markets')}

### Example opportunities (verbatim from the output)
""" + "\n".join(f"**{kind}: {item['title']}** (score {item['score']['value']:.1f}, {item['confidence']['label']} confidence, {item['evidenceType']})\n\n> {item['explanation']}\n>\n> *Action:* {item['suggestedAction']} *Uncertainty:* {item['uncertainty']}\n" for kind, item in examples.items()) + f"""

## Interpretation
The combined ranking beats RFM on purchase precision at every list size and on revenue captured from top-250 onward, with a significant gain at top {test['k']}. It does not beat RFM on revenue at the very top of the list (top 100), and ranking by predicted spend alone captures marginally more revenue at most list sizes: the engine deliberately trades a little revenue concentration for customers who are more likely to actually order. Retention flags identify customers far more likely to go quiet than high-value customers in general.

## Limitations
Weights are judgement-based (documented, tested for sensitivity, not optimized on the test data). The backtest is one cutoff in one season. Value estimates rest on assumed uplift and margin.
""")


def modelComparisonReport() -> None:
    repeat = readTable("pred_model_comparison")
    value = readTable("value_model_comparison")
    recs = readTable("rec_model_comparison")
    geo = readTable("geo_external_ablation").head(8)
    seg = readTable("seg_method_comparison")
    engine = pd.DataFrame(metrics("opportunityEngine")["rankingComparison"])
    write("11_model_comparison.md", f"""
# 11. Model comparison

Every comparison below holds the task, data split, and metric fixed; models from different tasks are never compared with each other.

## Repeat purchase (60 days; test cutoffs Aug-Oct 2011)
{table(repeat[['label', 'rocAuc', 'prAuc', 'f1', 'brier', 'precisionAt100', 'precisionAt500']], {c: '{:.3f}' for c in ['rocAuc', 'prAuc', 'f1', 'brier', 'precisionAt100', 'precisionAt500']})}
## Customer value (90 days; test cutoffs Jul-Sep 2011)
{table(value[['label', 'mae', 'rmse', 'valueWeightedMae', 'top10RevenueCapture', 'spearman']], {'mae': '${:,.0f}', 'rmse': '${:,.0f}', 'valueWeightedMae': '${:,.0f}', 'top10RevenueCapture': '{:.1%}', 'spearman': '{:.3f}'})}
## Recommendations (new products bought Sep-Dec 2011)
{table(recs[['label', 'precisionAt10', 'recallAt10', 'hitRateAt10', 'ndcgAt10', 'catalogCoverage']], {c: '{:.3f}' for c in ['precisionAt10', 'recallAt10', 'hitRateAt10', 'ndcgAt10', 'catalogCoverage']})}
## Segmentation (unsupervised; 2011-12-10)
{table(seg, {'silhouette': '{:.3f}', 'daviesBouldin': '{:.2f}', 'calinskiHarabasz': '{:.0f}', 'ariWithRfm': '{:.3f}', 'ariKMeansVsGmm': '{:.3f}'})}
## Country demand (best 8 configurations; last two quarters)
{table(geo[['label', 'maeLog', 'maeLogCiLow', 'maeLogCiHigh']], {c: '{:.3f}' for c in ['maeLog', 'maeLogCiLow', 'maeLogCiHigh']})}
## Opportunity ranking backtest (2011-09-01)
{table(engine[['strategy', 'revenueCaptureAt100', 'revenueCaptureAt500', 'purchaseRateAt100', 'purchaseRateAt500']], {c: '{:.3f}' for c in ['revenueCaptureAt100', 'revenueCaptureAt500', 'purchaseRateAt100', 'purchaseRateAt500']})}
## Summary
- Ensembles (gradient boosting, random forest) win classification and value tasks, but regularized logistic regression is within about 0.01 ROC-AUC and is fully interpretable; the engine uses gradient boosting for probabilities and ridge logistic contributions for explanations.
- Every learned model beats its traditional baseline (RFM rule, last-quarter spend, popularity, seasonal naive) on the metric that matters for its business use.
- Decision trees and SVMs underperform: a single tree is too coarse; the SVM was trained on a subsample and its Platt-scaled probabilities are less calibrated.
- Unsupervised segmentation largely reproduces RFM.
""")


def ethicsReport() -> None:
    write("12_limitations_ethics.md", """
# 12. Limitations and ethics

## Data limitations
- **One retailer, one period.** A UK giftware wholesaler, December 2009 to December 2011. Customers are mostly small businesses, so results describe B2B wholesale behaviour.
- **Missing customers.** About a fifth of raw lines lack a customer ID; customer models see only identified buyers.
- **Coarse geography.** Country is the only location field; some labels are not countries (Unspecified, European Community, West Indies).
- **Product meaning.** No product hierarchy: categories come from keyword rules and HS-chapter links are approximate.
- **No costs or margins.** Value estimates use an assumed margin and an assumed campaign uplift.
- **Retrospective.** All "forecasts" are backtests on historical data; external indicators are current published series, not the vintages available in 2010-2011.

## Modelling limitations
- A low repeat-purchase probability means no order is expected within 60 days. It is not evidence of permanent churn, and seasonal buyers often return in autumn.
- Predicted spend over-states the test-period total; it is used to rank customers, not as a revenue forecast.
- Recommendations reflect co-purchase, not causation; some pairs are colour variants that may cannibalize each other.
- Country forecasts are volatile because a few importers dominate each market.
- Opportunity scores are relative priority indices with judgement-based weights (sensitivity-tested).

## Privacy
- Raw customer IDs are replaced by salted SHA-256 pseudonyms in every exported document; spend is reported in bands in customer insights; tests assert no raw IDs appear in exports.
- The source contains no names, contact details, or addresses. No attempt is made to re-identify customers or link them to external records.
- Country-level indicators are never attributed to individual customers.
- The pseudonym salt is a constant in the repository; a production deployment must use a secret salt so pseudonyms cannot be recomputed from customer numbers.

## Fairness and responsible use
- Models rank business customers by commercial likelihood; they should not be used to deny service, change credit terms, or set individual prices.
- Smaller export markets carry less data; confidence labels and "unproven" tags exist so that thin evidence is not mistaken for strong evidence.
- Retention outreach should be helpful (stock reminders, relevant ranges), not pressure tactics.
- Every opportunity shows its evidence, uncertainty, and limitations so that a person makes the final decision.

## Reproducibility and research integrity
All results come from `python -m opportunityEngine.pipeline` with fixed seeds (571) and saved configurations: Python prepares the data and R (`R/`) fits and evaluates every model. Null results (segmentation adds little to RFM; external data does not improve predictions) are reported as found. The R Markdown reports in `r_analysis/` walk through the analysis with charts.
""")


def integrationReport() -> None:
    meta = loadJson("api", "meta")
    opportunities = loadJson("api", "opportunities")
    markets = loadJson("api", "markets")
    write("13_terrata_integration.md", f"""
# 13. Terrata integration

The full guide is in [`docs/terrata_integration.md`](../docs/terrata_integration.md). This report summarizes what was built and verified.

## Built
- **Versioned contracts** (`src/opportunityEngine/export/schemas.py`, schema {meta['schemaVersion']}): `Opportunity`, `MarketSummary`, evidence, confidence, and score components, modelled on Terrata's `ApiSuccess`, `ConfidenceBreakdown`, `EventEvidenceItem`, and GeoJSON `[lng, lat]` conventions.
- **Export adapter** (`export/apiExport.py`) writing `outputs/api/*.json`: {len(opportunities)} opportunities, {len(markets)} markets, customer insights (pseudonymized), product documents, model performance, research findings, and a market GeoJSON layer.
- **REST API** (`dashboard/backend/app.py`, FastAPI): `/api/opportunities` (filters, pagination), `/api/opportunities/{{id}}`, `/api/markets`, `/api/markets/{{countryCode}}` (alpha-3 or alpha-2), `/api/markets/geojson`, `/api/customers/{{customerRef}}/insights`, `/api/products/{{productId}}/opportunities`, `/api/models/performance`, plus dashboard documents. Errors use Terrata's `{{error: {{code, message}}}}` shape.
- **Tests** (`tests/test_models_and_api.py`) validate every exported opportunity against the schema, check score decomposition sums, check that no raw customer IDs are exported, and exercise each endpoint, including error envelopes.

## Provenance in every document
`meta` carries schema and engine versions, generation time, and the analysis period ({meta['analysisPeriod']['dataFrom']} to {meta['analysisPeriod']['dataTo']}, scored as of {meta['analysisPeriod']['scoredAsOf']}); each opportunity names its models, evidence sources, and limitations.

## Not done (by design)
No Terrata file was modified and nothing depends on Terrata's database, auth, subscriptions, or frontend. The integration steps in the guide (a `DataCollector` for the market layer, brief sections, Ask Terrata passages, alerts, plan gating) are proposals for later.
""")


def run() -> None:
    for build in (datasetProfile, dataCleaning, eda, segmentationReport, repeatPurchaseReport, valueSurvivalReport, productReport,
                  geographicReport, ablationReport, opportunityReport, modelComparisonReport, ethicsReport, integrationReport):
        build()
    hs = categoryHsTable()
    print(f"Wrote 13 component reports; HS mapping table has {len(hs)} rows")


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.reporting.componentReports").run()
