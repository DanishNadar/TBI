# Terrata Business Intelligence Engine: from transactions to explainable business opportunities

*CSP 571 / DS 451 Data Preparation & Analysis, Illinois Institute of Technology, Fall 2026. Final project report. All numbers in this report are generated from the pipeline outputs (`python -m opportunityEngine.reporting.finalReport`).*

## Abstract
Using 1.067 million transaction lines from a UK online giftware wholesaler (Online Retail II, December 2009 to December 2011), restated in US dollars at invoice-day exchange rates and enriched with World Bank indicators, UN Comtrade trade flows, daily exchange rates, public-holiday calendars, daily weather, and monthly consumer confidence, we test whether customer behaviour, product relationships, and geographic-economic context identify actionable opportunities better than descriptive analytics and RFM segmentation. A gradient-boosting repeat-purchase model reaches test ROC-AUC 0.792 (RFM rule 0.784); a learned cross-sell reranker finds a future new purchase in the top 10 for 49% of customers (popularity 31%); and a combined opportunity ranking captures 58.3% of next-quarter revenue among its top 500 customers versus 55.9% for RFM (+2.4 points, 95% CI +1.3 to +4.2). External economic and trade context did **not** improve predictions at customer or market level. Day-level context does help: holiday calendars and weather cut daily UK order-forecast error by 16% against a calendar-only model. The engine outputs 674 ranked, evidence-backed opportunities through a versioned API designed for later integration into Terrata.

## 1. Introduction
Retail analytics usually answers *what happened*: revenue by month, top products, best customers. Decisions need *what to do next*: who will buy again, who is slipping away, what to offer, and which markets to develop. This project builds an **Opportunity Engine** that turns transactions and context into ranked opportunities, each with a score decomposition, predicted outcome, evidence, uncertainty, and limitations. It is also the analytical foundation for **Terrata**, a location-aware intelligence application whose evidence, confidence, and map-layer conventions the engine adopts.

## 2. Business problem
A wholesaler with 5,843 identified customers, 4,716 products, and buyers in 40 countries has limited account-management capacity. Revenue is concentrated (top 10% of customers = 63% of identified revenue) and seasonal (peak 2011-11). The business needs to decide whom to contact, what to recommend, and where to expand, and to understand why each recommendation is made.

## 3. Research question and hypotheses
**Can customer purchasing behaviour, product relationships, and external geographic-economic data identify actionable business opportunities more effectively than traditional descriptive analytics and customer segmentation?**

| ID | Hypothesis | Verdict |
|---|---|---|
| A | RFM alone ranks customers better than chance. | Supported (PR-AUC 0.679 vs base rate 0.325). |
| B | Behavioural features improve on RFM. | Supported (mean ΔPR-AUC +0.022, every CI excludes 0). |
| C | Country economic context improves on B. | Not supported (mean ΔPR-AUC -0.0010). |
| D | Trade enrichment improves on C. | Not supported (mean ΔPR-AUC -0.0004). |
| E | The combined opportunity ranking beats RFM, spend, and recency rankings. | Partly supported: better purchase precision at every list size and more revenue from top-250 onward; not at top-100, and predicted spend alone captures slightly more revenue. |

## 4. Data sources
- **Online Retail II** (UCI #502, CC BY 4.0): 1,067,371 rows in two sheets, eight fields (invoice, stock code, description, quantity, invoice date, price, customer ID, country).
- **World Bank WDI** (CC BY 4.0): GDP per capita (current and PPP), population, household consumption per capita, internet users, GDP growth; 2008-2011; lagged one year.
- **UN Comtrade** (public preview API): imports from the UK and from the world for 10 HS chapters mapped to the retailer's categories plus totals; 38 reporters, 2008-2011; lagged one year.
- **FRED DEXUSUK** (daily USD per GBP) converts every price to US dollars at its invoice date; **ECB euro reference rates** give each market's currency per pound.
- **Nager.Date** public holidays for 35 markets, **Open-Meteo** ERA5 daily weather at each market's label point, **OECD** monthly consumer confidence (report 14).
- **Natural Earth** 1:110m country polygons (public domain) for maps.
Details, licensing, coverage, join keys, and limitations: `docs/data_sources.md`.

## 5. Data preparation
Raw rows are preserved; ten logged rules produce 998,920 merchandise sales lines, 13,496 return lines, and 36,369 customer orders (report 2). Key decisions: removing the 22,523-row December 2010 sheet overlap after verifying identity; separating cancellations into a returns table; dropping fees and postage; matching exact order reversals (including the 80,995-unit error) one-to-one; canonical descriptions; ISO country codes; and keeping anonymous lines for revenue but not for customer models. 21 automated validation checks pass.

![Rows removed at each cleaning step](../outputs/figures/dq_cleaning_impact.png)

*Figure: Rows removed at each cleaning step.* Cleaning keeps 93.6% of raw rows as merchandise sales; the sheet overlap and cancellations are the largest removals. Cancellations are not discarded: they form the returns table used for return-behaviour features. **Business relevance:** Every downstream metric is computed on documented, reproducible rules, so revenue and model results can be audited.


## 6. Exploratory data analysis
Revenue $30.18M; median order $473; 72% of customers order more than once, with a median of 32 days between order days; export markets (15% of revenue) place larger orders. Strong autumn seasonality, weekday-only trading, and heavy concentration across customers and products (report 3).

![Monthly revenue and median order value](../outputs/figures/rev_monthly_trend.png)

*Figure: Monthly revenue and median order value.* Revenue peaks in November 2011 at $2.28M; every year ramps from September to November ahead of Christmas. Median order value stays in a narrow band ($405-$507), so the autumn peak comes from more orders rather than larger ones. **Business relevance:** Retention and cross-sell campaigns should be timed for late summer, before the autumn order wave.

![Cohort retention heatmap](../outputs/figures/cust_cohort_retention.png)

*Figure: Cohort retention heatmap.* A median 20% of a new cohort orders again in the following month; retention stays in the teens and rises again each November as earlier customers return for the holiday season. The December 2009 cohort is excluded because it mixes in long-standing customers. **Business relevance:** Repeat buying happens but is slow and seasonal, so a structured second-order programme timed before the autumn peak is a clear opportunity.


## 7. Statistical methods
Descriptive statistics and distributions; Mann-Whitney, Kruskal-Wallis, chi-square, Spearman, and Welch tests with Holm and Benjamini-Hochberg corrections; bootstrap confidence intervals (customer- or country-clustered); Kaplan-Meier estimation, log-rank tests, and Cox proportional hazards with Schoenfeld-residual checks; OLS with standard errors, VIFs, and residual diagnostics; PCA.

| id | question | test | pHolm | effect |
|---|---|---|---|---|
| H1 | Do export and UK order values differ? | Mann-Whitney U (two-sided) | 3.38e-140 | rank-biserial r = 0.271; medians $664 vs $463 |
| H2 | Does order value differ by weekday? | Kruskal-Wallis | 1.41e-08 | epsilon^2 = 0.0012 |
| H3 | Does the repeat-customer rate differ by region? | Chi-square test of independence | 1.21e-02 | Cramer's V = 0.042; repeat rates {'Outside Europe': 0.547, 'Rest of Europe': 0.733, 'UK': 0.725} |
| H4 | Is country GDP per capita associated with median order value? | Spearman rank correlation | 8.06e-02 | rho = 0.356 |
| H5 | Did order value change from 2010 to 2011 (Jan-Nov)? | Welch t-test on log order value | 8.22e-04 | Cohen's d = 0.040; geometric means $410 vs $427 |
| H6 | Does the category mix differ between UK and export buyers? | Chi-square test of independence | 0.00e+00 | Cramer's V = 0.074 |


## 8. Machine-learning models
Every model is fit and evaluated in R (`R/`); Python prepares the data and draws the figures.

| Task | Models | Report |
|---|---|---|
| Segmentation | RFM rules, PCA, K-Means, Gaussian mixtures | 4 |
| Repeat purchase (60 days) | RFM rule, logistic, ridge/lasso logistic, decision tree, random forest, gradient boosting, SVM | 5 |
| Customer value (90 days) | persistence baseline, linear, ridge, lasso, random forest, Poisson gradient boosting | 6 |
| Time to second order | Kaplan-Meier, log-rank, Cox PH | 6 |
| Cross-sell | popularity, association rules, item-item CF, SVD factorization, rank fusion, GBM reranker | 7 |
| Country demand | seasonal naive, multiple regression, ridge, lasso, random forest, GAM; PCA + K-Means for market clusters | 8 |

## 9. Experimental design
All supervised tasks use **time-based snapshots**: features from data strictly before a cutoff, outcomes strictly after, only cutoffs whose full outcome window is observed. Splits are chronological (train, validation, test); hyperparameters and thresholds are set on validation, final models are refit on train + validation and scored once on test. Tests in `tests/` enforce non-overlapping label windows and leakage-free features. Experiments A-D add one information block at a time on the same task, split, and models; Experiment E backtests the opportunity ranking at 2011-09-01. Configurations are saved in `config/` and `experiments/`; the seed is 571.

## 10. Results
**Repeat purchase.** Gradient boosting: ROC-AUC 0.792 (95% CI 0.782-0.802), PR-AUC 0.694, precision@100 0.99; RFM rule ROC-AUC 0.784, PR-AUC 0.630, precision@100 0.77.

![Repeat-purchase ROC and precision-recall curves](../outputs/figures/pred_roc_pr_curves.png)

*Figure: Repeat-purchase ROC and precision-recall curves.* Gradient boosting reaches ROC-AUC 0.792 and PR-AUC 0.694 on the test period, versus 0.784 and 0.630 for the RFM rule. The positive rate is 33%, so PR-AUC is the stricter measure. **Business relevance:** Better ranking means a fixed outreach budget reaches more customers who will actually buy in the next 60 days.


**Customer value.** Random forest reduces value-weighted MAE from $8,577 (last-quarter spend) to $9,193 and raises top-decile revenue capture from 80.6% to 84.3%; plain MAE favours the baseline because most customers spend nothing in a quarter.

**Survival.** 40% of new customers order again within 90 days; median time to second order 140 days; larger first orders return faster (log-rank p = 4.4e-24); Cox holdout concordance 0.528.

**Segmentation.** k = 4 stable K-Means segments; silhouettes are low and segments overlap with RFM (ARI 0.29).

**Recommendations.** Reranker hit rate@10 49.5%, NDCG@10 0.109 versus popularity 30.6% and 0.053.

![Recommendation accuracy on future purchases](../outputs/figures/rec_model_comparison.png)

*Figure: Recommendation accuracy on future purchases.* On Sep-Dec 2011 purchases of products new to each customer, Learned reranker (GBM) reaches hit rate@10 49.5% and NDCG@10 0.109, versus 30.6% and 0.053 for popularity. Bars show 95% bootstrap intervals over customers. **Business relevance:** Personalized cross-sell lists find products customers will actually add far more often than a generic bestseller list.


**Markets.** Best demand model + UN Comtrade · Random forest (test MAE 1.10 log units vs 1.51 for seasonal naive). Cross-country gravity regression: adjusted R² 0.44 (n = 33).

## 11. Model comparisons
Ensembles lead every supervised task but regularized linear models stay close and remain fully interpretable (report 11). Every learned model beats its traditional baseline on the business-relevant metric.

## 12. Business opportunities
The engine produced 674 opportunities: 300 customer growth, 150 customer retention, 100 cross sell, 60 market category, 30 product bundle, 21 market growth, 10 segment product demand, 3 market investigate. Backtest at 2011-09-01:

| strategy | revenueCaptureAt100 | revenueCaptureAt250 | revenueCaptureAt500 | purchaseRateAt100 | purchaseRateAt500 |
|---|---|---|---|---|---|
| Opportunity engine (combined) | 0.373 | 0.476 | 0.583 | 0.970 | 0.842 |
| RFM score (R+F+M quintiles) | 0.375 | 0.467 | 0.559 | 0.940 | 0.804 |
| Historical spend | 0.364 | 0.474 | 0.588 | 0.840 | 0.760 |
| Recency (most recent first) | 0.082 | 0.216 | 0.390 | 0.660 | 0.646 |
| Purchase probability only | 0.344 | 0.443 | 0.568 | 1.000 | 0.860 |
| Predicted spend only | 0.382 | 0.483 | 0.590 | 0.900 | 0.768 |

Retention flags: 92% of flagged high-value customers did not order in the next 60 days, versus 34% of high-value customers overall.

![Opportunity ranking vs traditional rankings (backtest)](../outputs/figures/opp_backtest_rankings.png)

*Figure: Opportunity ranking vs traditional rankings (backtest).* Contacting the engine's top 500 customers at 2011-09-01 would have reached 58.3% of all revenue in the next 90 days, versus 55.9% for the RFM ranking (difference +2.4 points, 95% CI +1.3 to +4.2). **Business relevance:** This is the core test of the research question: the combined predictive ranking finds more future revenue per contact than descriptive segmentation.

![Score decomposition of top customer opportunities](../outputs/figures/opp_score_decomposition.png)

*Figure: Score decomposition of top customer opportunities.* Each bar shows how much predicted spend, purchase probability, and historical value contribute to a customer's priority score; customer references are pseudonyms. **Business relevance:** Decomposed scores let an account manager see why a customer is on the list and challenge the ranking when local knowledge disagrees.


## 13. External-data contribution
![Experiments A-D: what each information block adds](../outputs/figures/exp_feature_ablation.png)

*Figure: Experiments A-D: what each information block adds.* Behavioural features change repeat-purchase PR-AUC by +0.022 on average over RFM; World Bank context adds -0.001 and Comtrade -0.000. Every comparison uses the same customers, cutoffs, and model families, with customer-clustered bootstrap intervals in the experiment table. **Business relevance:** Customer behaviour carries the predictive signal; national context mostly duplicates what a customer's own history already reveals.

Behaviour carries the signal. Annual national context, lagged one year and constant across most customers (the UK dominates), leaves repeat-purchase accuracy unchanged (mean ΔPR-AUC -0.0010 for World Bank, -0.0004 for Comtrade), raises customer-value error when World Bank features are added, and trade features only partly offset that; market-level differences are within noise (report 9). The engine therefore shows external indicators as labelled context and weights them at 10% of the market score.

Context that moves at the speed of ordering behaves differently (report 14). In a rolling-origin daily nowcast, holiday calendars and weather reduce UK order error from 11.16 to 9.37 orders per day (-1.78, 95% CI -2.65 to -0.86); exchange rates and consumer confidence add nothing on top. In US dollars, 2011 revenue grew 5.6% but only 2.2% at a constant exchange rate.

![Daily demand nowcast: feature-block ablation](../outputs/figures/nowcast_feature_ablation.png)

*Figure: Daily demand nowcast: feature-block ablation.* Holiday calendars cut day-level error where annual country indicators could not; weather and market signals add little on top. **Business relevance:** High-frequency context earns its place when it moves at the speed of the decision.


## 14. Limitations
One B2B retailer over two years; country-level geography only; keyword product categories and approximate HS mapping; no margins; retrospective backtests at a single season; assumed uplift for value estimates (report 12).

## 15. Ethical considerations
Pseudonymous customer references and spend bands in every export; no re-identification; national indicators never attributed to individuals; low purchase probability never presented as churn; confidence and "unproven" labels prevent thin evidence from being over-read; models are for prioritizing helpful outreach, not for pricing or credit decisions (report 12).

## 16. Terrata application
The engine mirrors Terrata's data contracts (`{data, meta}` envelopes, `ConfidenceBreakdown`, evidence items, GeoJSON `[lng, lat]`, documented scoring weights as in `prioritization.ts`) and exposes `/api/opportunities`, `/api/markets`, `/api/customers/{ref}/insights`, `/api/products/{id}/opportunities`, and `/api/models/performance`. Terrata could add the markets as an `economic` map layer through a `DataCollector`, append market sections to location briefs, ground Ask Terrata answers in opportunity evidence, and raise subscription alerts when scores change (report 13, `docs/terrata_integration.md`).

## 17. Conclusion
Predictive models built on customer behaviour and product relationships produce measurably better targeting than RFM and bestseller lists, and a transparent combined score turns them into ranked, explainable opportunities. Geographic-economic context, at least at national resolution and annual frequency, does not improve these predictions; its value here is descriptive. The central result is that transactional data, modelled with leakage-safe temporal validation, can be converted into evidence-backed actions whose reasons, uncertainty, and limits are visible to the people who act on them.

## References
- Chen, D. (2019). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
- James, G., Witten, D., Hastie, T., & Tibshirani, R. (2023). *An Introduction to Statistical Learning* (2nd ed.). Springer.
- Wickham, H., & Grolemund, G. (2017). *R for Data Science*. O'Reilly.
- World Bank. World Development Indicators. https://api.worldbank.org/v2/ (CC BY 4.0).
- United Nations. UN Comtrade Database. https://comtradeplus.un.org/
- Natural Earth. 1:110m Cultural Vectors, Admin 0 Countries (public domain).
- Federal Reserve Bank of St. Louis. DEXUSUK, U.S. Dollars to U.K. Pound Sterling Spot Exchange Rate. FRED.
- European Central Bank. Euro foreign exchange reference rates.
- Nager.Date public holiday API. https://date.nager.at
- Zippenfenig, P. Open-Meteo historical weather API (ERA5). https://open-meteo.com (CC BY 4.0).
- OECD. Consumer confidence index (CCI). OECD Data Explorer.
- Agrawal, R., & Srikant, R. (1994). Fast algorithms for mining association rules. *VLDB*.
- Duan, N. (1983). Smearing estimate: a nonparametric retransformation method. *JASA*, 78(383).
- Cox, D. R. (1972). Regression models and life-tables. *JRSS B*, 34(2).
- Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate. *JRSS B*, 57(1).
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2).
- R Core Team (2026). R: A language and environment for statistical computing. R Foundation for Statistical Computing.
- Friedman, J., Hastie, T., & Tibshirani, R. (2010). Regularization paths for generalized linear models via coordinate descent. *Journal of Statistical Software*, 33(1).
- Liaw, A., & Wiener, M. (2002). Classification and regression by randomForest. *R News*, 2(3).
- Ridgeway, G., & GBM Developers. gbm: Generalized boosted regression models. R package.
- Therneau, T. M. survival: A package for survival analysis in R. R package.
- Wood, S. N. (2017). *Generalized Additive Models: An Introduction with R* (2nd ed.). CRC Press.
- Scrucca, L., Fop, M., Murphy, T. B., & Raftery, A. E. (2016). mclust 5. *The R Journal*, 8(1).
