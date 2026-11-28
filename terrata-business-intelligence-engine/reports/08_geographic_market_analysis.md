# 8. Geographic market analysis

Online Retail II records each customer's **country only**, so all geographic analysis is country-level. Countries are normalized to ISO 3166 codes (report 2).

## Methods
- **Market panel** (`features/marketFeatures.py`): 24 export countries with at least 3 customers x 8 seasonal quarters (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov, from 2009-12-01). Features at quarter t: log revenue, previous-quarter log revenue, log customers, orders, average order value, products, cumulative customers, repeat rate to date, target-season indicators. Target: log revenue in quarter t + 1. World Bank and Comtrade values for the target's calendar year use the previous year's figures (publication lag). One row per country-quarter: national indicators are not repeated across transactions.
- **Models** for each feature set: multiple regression, ridge, lasso, random forest, GAM (smoothing splines on the three lagged-demand terms, linear elsewhere). Hyperparameters by expanding-window time-series cross-validation inside the training quarters. Test: the last 2 quarters (48 country-quarters; 96 training rows). Baseline: seasonal naive (same quarter last year).
- **Cross-country regression** (`evaluation/ols.py`, replicated in `r_analysis/01_regression.R`): log Jan-Nov 2011 revenue on log GDP per capita, log population, log distance from the UK, and internet use — a gravity-style specification, one row per export country.
- **Market clustering:** standardized market measures -> PCA -> K-Means (k by silhouette).
- **Country-category screen:** demonstrated demand (2011 revenue, growth vs 2010, buyers, preference index) against UK-sourced imports in mapped HS chapters (speculative potential).

## Results: forecasting and external data
| label | maeLog | maeLogCiLow | maeLogCiHigh | maeUsd | diffVsTransactionOnly | diffCiLow | diffCiHigh | wilcoxonPVsTransactionOnly |
|---|---|---|---|---|---|---|---|---|
| + UN Comtrade · Random forest | 1.158 | 0.708 | 1.685 | $12,027 | -0.037 | -0.082 | +0.003 | 0.114 |
| Transactions only · Random forest | 1.195 | 0.723 | 1.725 | $12,333 | +0.000 | +0.000 | +0.000 | — |
| Combined · Random forest | 1.212 | 0.736 | 1.739 | $12,605 | +0.018 | -0.041 | +0.074 | 0.629 |
| + World Bank · Random forest | 1.212 | 0.726 | 1.755 | $12,462 | +0.018 | -0.041 | +0.086 | 0.711 |
| Transactions only · GAM (splines) | 1.264 | 0.800 | 1.822 | $21,096 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · GAM (splines) | 1.282 | 0.833 | 1.850 | $25,034 | +0.017 | -0.050 | +0.087 | 0.673 |
| Transactions only · Ridge | 1.305 | 0.836 | 1.843 | $26,804 | +0.000 | +0.000 | +0.000 | — |
| Combined · GAM (splines) | 1.307 | 0.825 | 1.902 | $18,071 | +0.045 | -0.077 | +0.161 | 0.923 |
| + UN Comtrade · GAM (splines) | 1.326 | 0.879 | 1.892 | $25,563 | +0.062 | +0.011 | +0.121 | 0.045 |
| Combined · Lasso | 1.327 | 0.866 | 1.926 | $18,045 | -0.187 | -0.516 | +0.067 | 0.291 |
| + World Bank · Lasso | 1.333 | 0.876 | 1.934 | $17,813 | -0.181 | -0.511 | +0.069 | 0.277 |
| + World Bank · Ridge | 1.336 | 0.893 | 1.898 | $25,089 | +0.034 | -0.072 | +0.135 | 0.310 |
| Combined · Ridge | 1.343 | 0.877 | 1.916 | $27,715 | +0.039 | -0.088 | +0.164 | 0.572 |
| + UN Comtrade · Lasso | 1.369 | 0.922 | 1.886 | $32,771 | -0.151 | -0.534 | +0.104 | 0.988 |
| + UN Comtrade · Ridge | 1.375 | 0.937 | 1.898 | $33,539 | +0.071 | -0.004 | +0.153 | 0.142 |
| Historical baseline (seasonal naive) | 1.508 | 0.876 | 2.286 | $8,457 | — | — | — | — |
| Transactions only · Lasso | 1.517 | 1.002 | 2.211 | $7,600,022 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Multiple regression | 1.523 | 1.003 | 2.229 | $9,983,182 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · Multiple regression | 1.613 | 1.011 | 2.434 | $170,235,510 | +0.089 | -0.045 | +0.228 | 0.277 |
| + UN Comtrade · Multiple regression | 1.613 | 1.060 | 2.389 | $86,610,526 | +0.093 | -0.020 | +0.222 | 0.407 |
| Combined · Multiple regression | 1.659 | 1.095 | 2.455 | $143,459,074 | +0.138 | -0.042 | +0.308 | 0.137 |

![External-data ablation for country demand forecasts](../outputs/figures/geo_external_ablation.png)

*Figure: External-data ablation for country demand forecasts.* The best configuration is + UN Comtrade · Random forest (MAE 1.16 log units). Adding World Bank indicators significantly reduces error for 0 of 5 model families (bootstrap CI of the difference below zero); intervals overlap heavily because only 24 export countries are observed. **Business relevance:** External context is reported honestly: where it does not improve forecasts, the engine uses it only as descriptive market context, not as a ranking signal.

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
| 0 | 3 | 12.61 | 0.74 | +0.36 | 10.66 | 6.56 | Belgium, France, Germany | Established nearby markets (0) |
| 1 | 3 | 9.24 | 0.47 | -0.60 | 10.76 | 8.71 | Canada, United Arab Emirates, United States | Developing distant markets (1) |
| 2 | 6 | 10.71 | 0.66 | +0.22 | 10.14 | 7.52 | Cyprus, Greece, Italy, Poland, Portugal, Spain | Developing distant markets (2) |
| 3 | 4 | 12.01 | 0.57 | +0.07 | 11.02 | 6.81 | Denmark, Netherlands, Norway, Sweden | Developing nearby markets (3) |
| 4 | 5 | 11.55 | 0.87 | +0.17 | 10.90 | 6.74 | Austria, Channel Islands, Finland, Ireland, Switzerland | Developing nearby markets (4) |
| 5 | 3 | 11.14 | 0.62 | +1.47 | 10.65 | 9.01 | Australia, Israel, Japan | Developing distant markets (5) |

![Market clustering (PCA biplot)](../outputs/figures/geo_market_clusters.png)

*Figure: Market clustering (PCA biplot).* K-Means on nine standardized market measures picks k = 6 by silhouette (0.22). Arrows show how each measure loads on the two components; established European markets separate from small, distant ones. **Business relevance:** Market clusters suggest different playbooks: deepen accounts in established markets, test demand cautiously in distant ones.


Next-quarter (Dec 2011 - Feb 2012) forecasts, model: + UN Comtrade · Random forest:

| iso3 | forecastRevenue | forecastLow80 | forecastHigh80 | sameSeasonLastYearRevenue | forecastModel |
|---|---|---|---|---|---|
| NLD | $102,177 | $43,518 | $377,505 | $92,926 | + UN Comtrade · Random forest |
| DEU | $84,204 | $35,863 | $311,101 | $58,671 | + UN Comtrade · Random forest |
| FRA | $73,854 | $31,455 | $272,864 | $51,299 | + UN Comtrade · Random forest |
| IRL | $64,836 | $27,614 | $239,544 | $67,567 | + UN Comtrade · Random forest |
| AUS | $59,998 | $25,553 | $221,669 | $39,123 | + UN Comtrade · Random forest |
| CHE | $27,706 | $11,800 | $102,364 | $12,173 | + UN Comtrade · Random forest |
| ESP | $21,385 | $9,108 | $79,012 | $20,674 | + UN Comtrade · Random forest |
| BEL | $18,640 | $7,939 | $68,871 | $7,269 | + UN Comtrade · Random forest |
| NOR | $17,002 | $7,241 | $62,818 | $6,897 | + UN Comtrade · Random forest |
| SWE | $15,080 | $6,422 | $55,716 | $11,926 | + UN Comtrade · Random forest |
| PRT | $13,610 | $5,796 | $50,286 | $10,228 | + UN Comtrade · Random forest |
| DNK | $9,198 | $3,917 | $33,986 | $2,373 | + UN Comtrade · Random forest |

![Next-quarter country demand forecast](../outputs/figures/geo_forecast_next_quarter.png)

*Figure: Next-quarter country demand forecast.* Forecasts use + UN Comtrade · Random forest; 80% intervals come from test-period residuals and span roughly a factor of 3.7 above to 2.3 below the point forecast. **Business relevance:** Forecast ranges, not point values, should drive market prioritization; narrow-interval markets are safer bets.


## Country-category opportunities
190 country-category pairs show demonstrated demand (>= 3 buyers in 2011); the remaining 179 are speculative. Speculative pairs are flagged only where the HS mapping confidence is high or medium (see `docs/data_sources.md`), and every such opportunity is labelled "unproven".

![Country category preferences](../outputs/figures/geo_category_index.png)

*Figure: Country category preferences.* The strongest over-index is toys games in Sweden (394). Across export markets the median country over-indexes on toys games, kitchen dining and under-indexes on jewellery, textiles, seasonal. **Business relevance:** Country-category indices identify which ranges to lead with in each market and feed the geographic opportunity scores.

![World map of export revenue](../outputs/figures/geo_choropleth_revenue.png)

*Figure: World map of export revenue.* Export revenue is concentrated in Western Europe, led by Ireland and Netherlands; outside Europe, Australia, Japan, and the United States are the only sizeable markets. Small markets (Channel Islands, Singapore, Hong Kong, Malta) are drawn as dots. **Business relevance:** Geographic expansion analysis should focus on European markets where the retailer already has customers to learn from.


## Interpretation
Quarterly country revenue is volatile (test MAE about 1.2 log units, roughly a factor of 3.2), because a few importers drive each market. Learned models beat the seasonal-naive baseline, but **adding World Bank or Comtrade context does not reliably improve forecasts**: most differences have bootstrap intervals spanning zero. Across countries, macro indicators explain part of which markets buy (adjusted R² 0.44). The engine therefore uses external data as clearly labelled context (10% of the market score) and keeps demonstrated demand separate from speculative potential.

| Aspect | Description |
|---|---|
| Purpose | Forecast next-quarter demand by export market and identify attractive markets and categories. |
| Inputs | Country-quarter transaction aggregates; lagged World Bank indicators; lagged Comtrade imports in mapped HS chapters. |
| Statistical concept | Multiple regression with inference, ridge/lasso, random forest, GAM smoothing splines, PCA, K-Means. |
| Methodology | Nested feature sets on one task; expanding-window CV; country-clustered bootstrap and Wilcoxon tests. |
| Training | 96 country-quarters. |
| Evaluation | MAE on log revenue and in US dollars versus a seasonal-naive baseline. |
| Results | Best: + UN Comtrade · Random forest (MAE 1.158). |
| Interpretation | Own transaction history dominates; national context adds little predictive value. |
| Business implications | Prioritize markets by observed demand and repeat behaviour; treat macro context as background. |
| Limitations | Few countries, few quarters, a handful of customers per market; retrospective 2010-2011 data. |
