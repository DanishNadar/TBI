# 8. Geographic market analysis

Online Retail II records each customer's **country only**, so all geographic analysis is country-level. Countries are normalized to ISO 3166 codes (report 2).

## Methods
- **Market panel** (`features/marketFeatures.py`): 24 export countries with at least 3 customers x 8 seasonal quarters (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov, from 2009-12-01). Features at quarter t: log revenue, previous-quarter log revenue, log customers, orders, average order value, products, cumulative customers, repeat rate to date, target-season indicators. Target: log revenue in quarter t + 1. World Bank and Comtrade values for the target's calendar year use the previous year's figures (publication lag). One row per country-quarter: national indicators are not repeated across transactions.
- **Models** for each feature set (`R/marketModels.R`): multiple regression, ridge, lasso, random forest, GAM (`mgcv` smoothing splines on the three lagged-demand terms, linear elsewhere, smoothness by REML). Hyperparameters by expanding-window time-series cross-validation inside the training quarters. Test: the last 2 quarters (48 country-quarters; 96 training rows). Baseline: seasonal naive (same quarter last year).
- **Cross-country regression** (`lm` in `R/marketModels.R`, discussed in `r_analysis/07_geographic_and_external_data.md`): log Jan-Nov 2011 revenue on log GDP per capita, log population, log distance from the UK, and internet use — a gravity-style specification, one row per export country.
- **Market clustering:** standardized market measures -> PCA -> K-Means (k by silhouette).
- **Country-category screen:** demonstrated demand (2011 revenue, growth vs 2010, buyers, preference index) against UK-sourced imports in mapped HS chapters (speculative potential).

## Results: forecasting and external data
| label | maeLog | maeLogCiLow | maeLogCiHigh | maeUsd | diffVsTransactionOnly | diffCiLow | diffCiHigh | wilcoxonPVsTransactionOnly |
|---|---|---|---|---|---|---|---|---|
| + UN Comtrade · Random forest | 1.103 | 0.687 | 1.626 | $10,393 | -0.048 | -0.119 | +0.009 | 0.600 |
| Transactions only · Random forest | 1.151 | 0.710 | 1.700 | $10,734 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · Random forest | 1.176 | 0.702 | 1.755 | $10,849 | +0.028 | -0.048 | +0.119 | 0.883 |
| Combined · Random forest | 1.177 | 0.713 | 1.741 | $10,863 | +0.028 | -0.053 | +0.114 | 0.572 |
| Combined · Ridge | 1.287 | 0.765 | 1.901 | $16,782 | -0.216 | -0.552 | +0.021 | 0.277 |
| Combined · Lasso | 1.327 | 0.807 | 1.942 | $18,038 | -0.181 | -0.537 | +0.059 | 0.320 |
| + World Bank · Lasso | 1.333 | 0.809 | 1.948 | $17,819 | -0.174 | -0.526 | +0.064 | 0.301 |
| + World Bank · Ridge | 1.334 | 0.851 | 1.902 | $27,759 | -0.169 | -0.548 | +0.079 | 0.980 |
| + UN Comtrade · Ridge | 1.359 | 0.858 | 1.923 | $29,148 | -0.144 | -0.536 | +0.101 | 0.915 |
| + UN Comtrade · Lasso | 1.362 | 0.901 | 1.895 | $32,633 | -0.150 | -0.569 | +0.099 | 0.996 |
| Transactions only · GAM (splines) | 1.491 | 0.991 | 2.116 | $2,031,366 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Ridge | 1.493 | 0.992 | 2.122 | $2,747,510 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Lasso | 1.500 | 0.992 | 2.142 | $3,737,536 | +0.000 | +0.000 | +0.000 | — |
| Historical baseline (seasonal naive) | 1.508 | 0.856 | 2.294 | $8,457 | — | — | — | — |
| Transactions only · Multiple regression | 1.523 | 0.995 | 2.194 | $9,983,182 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · GAM (splines) | 1.568 | 1.012 | 2.264 | $17,932,914 | +0.080 | -0.039 | +0.225 | 0.260 |
| + UN Comtrade · GAM (splines) | 1.569 | 1.054 | 2.242 | $7,345,245 | +0.080 | -0.029 | +0.206 | 0.412 |
| Combined · GAM (splines) | 1.582 | 1.056 | 2.240 | $2,533,922 | +0.093 | -0.078 | +0.252 | 0.234 |
| + World Bank · Multiple regression | 1.613 | 1.027 | 2.352 | $170,235,510 | +0.093 | -0.034 | +0.258 | 0.277 |
| + UN Comtrade · Multiple regression | 1.613 | 1.071 | 2.380 | $86,610,526 | +0.093 | -0.028 | +0.237 | 0.407 |
| Combined · Multiple regression | 1.659 | 1.115 | 2.432 | $143,459,074 | +0.140 | -0.044 | +0.331 | 0.137 |

![External-data ablation for country demand forecasts](../outputs/figures/geo_external_ablation.png)

*Figure: External-data ablation for country demand forecasts.* The best configuration is + UN Comtrade · Random forest (MAE 1.10 log units). Adding World Bank indicators significantly reduces error for 0 of 5 model families (bootstrap CI of the difference below zero); intervals overlap heavily because only 24 export countries are observed. **Business relevance:** External context is reported honestly: where it does not improve forecasts, the engine uses it only as descriptive market context, not as a ranking signal.

![Demand trends in the largest export markets](../outputs/figures/geo_demand_trends.png)

*Figure: Demand trends in the largest export markets.* Most large export markets show the same autumn peak as the UK, but quarter-to-quarter swings are large because a handful of importers place most orders. **Business relevance:** Country forecasts need wide uncertainty bands; one lost or won account changes a market's quarter.


## Results: cross-country regression (n = 33, R² = 0.509, adjusted R² = 0.439, F-test p = 0.000385, Shapiro-Wilk residual p = 0.364)
| term | estimate | stdError | tValue | pValue | ciLow | ciHigh | vif |
|---|---|---|---|---|---|---|---|
| (Intercept) | -1.127 | 7.213 | -0.16 | 0.8770 | -15.901 | 13.647 | — |
| logGdpPerCapita | 1.017 | 0.772 | 1.32 | 0.1984 | -0.565 | 2.600 | 3.28 |
| logPopulation | 0.275 | 0.161 | 1.70 | 0.0996 | -0.056 | 0.605 | 1.05 |
| logDistanceKm | -0.730 | 0.280 | -2.61 | 0.0145 | -1.303 | -0.156 | 1.24 |
| internetUsersPct | 0.020 | 0.028 | 0.73 | 0.4699 | -0.037 | 0.077 | 3.65 |

Adding UK-sourced imports in mapped chapters (adjusted R² 0.447):

| term | estimate | stdError | tValue | pValue | ciLow | ciHigh | vif |
|---|---|---|---|---|---|---|---|
| (Intercept) | -0.636 | 7.174 | -0.09 | 0.9300 | -15.355 | 14.083 | — |
| logGdpPerCapita | 0.629 | 0.834 | 0.75 | 0.4571 | -1.082 | 2.341 | 3.88 |
| logPopulation | 0.390 | 0.188 | 2.08 | 0.0471 | 0.005 | 0.775 | 1.43 |
| logDistanceKm | -0.649 | 0.286 | -2.27 | 0.0314 | -1.236 | -0.062 | 1.31 |
| internetUsersPct | 0.020 | 0.028 | 0.74 | 0.4655 | -0.036 | 0.077 | 3.65 |
| logUkImportsMappedPc | 0.336 | 0.284 | 1.18 | 0.2473 | -0.247 | 0.919 | 2.34 |

![Gravity-style regression of country revenue](../outputs/figures/geo_gravity_regression.png)

*Figure: Gravity-style regression of country revenue.* With one row per export country, log distance from UK is significant at 5%. Adjusted R² is 0.44: macro indicators explain part of which countries buy, but most variation reflects which individual importers the retailer happens to have. **Business relevance:** Distance and market size set a ceiling on export potential; actual revenue depends on winning specific trade customers.


## Results: market clusters and forecasts
| cluster | countries | logRevenue | repeatRate | revenueGrowth | logGdpPerCapita | logDistanceKm | members | label |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 12.27 | 0.93 | -0.01 | 11.00 | 6.31 | Channel Islands, Ireland, Switzerland | Established nearby markets (0) |
| 1 | 4 | 9.38 | 0.47 | -0.20 | 10.66 | 8.59 | Canada, Israel, United Arab Emirates, United States | Developing distant markets (1) |
| 2 | 2 | 11.81 | 0.68 | +1.71 | 10.79 | 9.39 | Australia, Japan | Developing distant markets (2) |
| 3 | 6 | 11.77 | 0.74 | +0.44 | 10.63 | 6.95 | Austria, Belgium, Finland, France, Germany, Spain | Developing nearby markets (3) |
| 4 | 4 | 12.01 | 0.57 | +0.07 | 11.02 | 6.81 | Denmark, Netherlands, Norway, Sweden | Developing nearby markets (4) |
| 5 | 5 | 10.49 | 0.66 | +0.12 | 10.10 | 7.58 | Cyprus, Greece, Italy, Poland, Portugal | Developing distant markets (5) |

![Market clustering (PCA biplot)](../outputs/figures/geo_market_clusters.png)

*Figure: Market clustering (PCA biplot).* K-Means on nine standardized market measures picks k = 6 by silhouette (0.23). Arrows show how each measure loads on the two components; established European markets separate from small, distant ones. **Business relevance:** Market clusters suggest different playbooks: deepen accounts in established markets, test demand cautiously in distant ones.


Next-quarter (Dec 2011 - Feb 2012) forecasts, model: + UN Comtrade · Random forest:

| iso3 | forecastRevenue | forecastLow80 | forecastHigh80 | sameSeasonLastYearRevenue | forecastModel |
|---|---|---|---|---|---|
| NLD | $97,564 | $36,344 | $432,012 | $92,926 | + UN Comtrade · Random forest |
| DEU | $82,951 | $30,900 | $367,306 | $58,671 | + UN Comtrade · Random forest |
| FRA | $76,190 | $28,382 | $337,371 | $51,299 | + UN Comtrade · Random forest |
| AUS | $59,509 | $22,168 | $263,507 | $39,123 | + UN Comtrade · Random forest |
| IRL | $46,828 | $17,444 | $207,355 | $67,567 | + UN Comtrade · Random forest |
| CHE | $29,331 | $10,926 | $129,878 | $12,173 | + UN Comtrade · Random forest |
| ESP | $20,963 | $7,808 | $92,826 | $20,674 | + UN Comtrade · Random forest |
| BEL | $18,009 | $6,708 | $79,747 | $7,269 | + UN Comtrade · Random forest |
| SWE | $14,082 | $5,245 | $62,360 | $11,926 | + UN Comtrade · Random forest |
| PRT | $14,040 | $5,230 | $62,174 | $10,228 | + UN Comtrade · Random forest |
| NOR | $12,720 | $4,738 | $56,326 | $6,897 | + UN Comtrade · Random forest |
| DNK | $8,040 | $2,994 | $35,603 | $2,373 | + UN Comtrade · Random forest |

![Next-quarter country demand forecast](../outputs/figures/geo_forecast_next_quarter.png)

*Figure: Next-quarter country demand forecast.* Forecasts use + UN Comtrade · Random forest; 80% intervals come from test-period residuals and span roughly a factor of 4.4 above to 2.7 below the point forecast. **Business relevance:** Forecast ranges, not point values, should drive market prioritization; narrow-interval markets are safer bets.


## Country-category opportunities
190 country-category pairs show demonstrated demand (>= 3 buyers in 2011); the remaining 179 are speculative. Speculative pairs are flagged only where the HS mapping confidence is high or medium (see `docs/data_sources.md`), and every such opportunity is labelled "unproven".

![Country category preferences](../outputs/figures/geo_category_index.png)

*Figure: Country category preferences.* The strongest over-index is toys games in Sweden (394). Across export markets the median country over-indexes on toys games, kitchen dining and under-indexes on jewellery, textiles, seasonal. **Business relevance:** Country-category indices identify which ranges to lead with in each market and feed the geographic opportunity scores.

![World map of export revenue](../outputs/figures/geo_choropleth_revenue.png)

*Figure: World map of export revenue.* Export revenue is concentrated in Western Europe, led by Ireland and Netherlands; outside Europe, Australia, Japan, and the United States are the only sizeable markets. Small markets (Channel Islands, Singapore, Hong Kong, Malta) are drawn as dots. **Business relevance:** Geographic expansion analysis should focus on European markets where the retailer already has customers to learn from.


## Interpretation
Quarterly country revenue is volatile (test MAE about 1.1 log units, roughly a factor of 3.0), because a few importers drive each market. Learned models beat the seasonal-naive baseline, but **adding World Bank or Comtrade context does not reliably improve forecasts**: most differences have bootstrap intervals spanning zero. Across countries, macro indicators explain part of which markets buy (adjusted R² 0.44). The engine therefore uses external data as clearly labelled context (10% of the market score) and keeps demonstrated demand separate from speculative potential.

| Aspect | Description |
|---|---|
| Purpose | Forecast next-quarter demand by export market and identify attractive markets and categories. |
| Inputs | Country-quarter transaction aggregates; lagged World Bank indicators; lagged Comtrade imports in mapped HS chapters. |
| Statistical concept | Multiple regression with inference, ridge/lasso, random forest, GAM smoothing splines, PCA, K-Means. |
| Methodology | Nested feature sets on one task; expanding-window CV; country-clustered bootstrap and Wilcoxon tests. |
| Training | 96 country-quarters. |
| Evaluation | MAE on log revenue and in US dollars versus a seasonal-naive baseline. |
| Results | Best: + UN Comtrade · Random forest (MAE 1.103). |
| Interpretation | Own transaction history dominates; national context adds little predictive value. |
| Business implications | Prioritize markets by observed demand and repeat behaviour; treat macro context as background. |
| Limitations | Few countries, few quarters, a handful of customers per market; retrospective 2010-2011 data. |
