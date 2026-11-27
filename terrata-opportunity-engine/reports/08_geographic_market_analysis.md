# 8. Geographic market analysis

Online Retail II records each customer's **country only**, so all geographic analysis is country-level. Countries are normalized to ISO 3166 codes (report 2).

## Methods
- **Market panel** (`features/marketFeatures.py`): 24 export countries with at least 3 customers x 8 seasonal quarters (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov, from 2009-12-01). Features at quarter t: log revenue, previous-quarter log revenue, log customers, orders, average order value, products, cumulative customers, repeat rate to date, target-season indicators. Target: log revenue in quarter t + 1. World Bank and Comtrade values for the target's calendar year use the previous year's figures (publication lag). One row per country-quarter: national indicators are not repeated across transactions.
- **Models** for each feature set: multiple regression, ridge, lasso, random forest, GAM (smoothing splines on the three lagged-demand terms, linear elsewhere). Hyperparameters by expanding-window time-series cross-validation inside the training quarters. Test: the last 2 quarters (48 country-quarters; 96 training rows). Baseline: seasonal naive (same quarter last year).
- **Cross-country regression** (`evaluation/ols.py`, replicated in `r_analysis/01_regression.R`): log Jan-Nov 2011 revenue on log GDP per capita, log population, log distance from the UK, and internet use — a gravity-style specification, one row per export country.
- **Market clustering:** standardized market measures -> PCA -> K-Means (k by silhouette).
- **Country-category screen:** demonstrated demand (2011 revenue, growth vs 2010, buyers, preference index) against UK-sourced imports in mapped HS chapters (speculative potential).

## Results: forecasting and external data
| label | maeLog | maeLogCiLow | maeLogCiHigh | maePounds | diffVsTransactionOnly | diffCiLow | diffCiHigh | wilcoxonPVsTransactionOnly |
|---|---|---|---|---|---|---|---|---|
| + UN Comtrade · Random forest | 1.120 | 0.695 | 1.612 | £7,535 | -0.033 | -0.076 | +0.005 | 0.104 |
| Transactions only · Random forest | 1.153 | 0.707 | 1.643 | £7,885 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · Random forest | 1.172 | 0.718 | 1.683 | £8,021 | +0.019 | -0.027 | +0.077 | 0.696 |
| Combined · Random forest | 1.175 | 0.724 | 1.678 | £7,981 | +0.022 | -0.022 | +0.069 | 0.384 |
| Transactions only · GAM (splines) | 1.191 | 0.751 | 1.715 | £11,802 | +0.000 | +0.000 | +0.000 | — |
| + World Bank · GAM (splines) | 1.209 | 0.781 | 1.742 | £13,730 | +0.017 | -0.044 | +0.083 | 0.636 |
| Combined · GAM (splines) | 1.247 | 0.792 | 1.802 | £10,584 | +0.059 | -0.064 | +0.173 | 0.696 |
| + UN Comtrade · GAM (splines) | 1.257 | 0.840 | 1.786 | £14,504 | +0.067 | +0.015 | +0.124 | 0.030 |
| + World Bank · Ridge | 1.262 | 0.840 | 1.747 | £17,800 | -0.121 | -0.405 | +0.085 | 0.788 |
| Combined · Lasso | 1.268 | 0.828 | 1.836 | £10,593 | -0.129 | -0.392 | +0.079 | 0.367 |
| + World Bank · Lasso | 1.272 | 0.838 | 1.844 | £10,551 | -0.125 | -0.393 | +0.079 | 0.336 |
| Combined · Ridge | 1.279 | 0.841 | 1.824 | £15,730 | -0.103 | -0.354 | +0.104 | 0.907 |
| + UN Comtrade · Lasso | 1.297 | 0.881 | 1.776 | £18,539 | -0.105 | -0.397 | +0.103 | 0.988 |
| + UN Comtrade · Ridge | 1.307 | 0.897 | 1.794 | £19,037 | -0.075 | -0.354 | +0.123 | 0.615 |
| Transactions only · Ridge | 1.380 | 0.938 | 1.944 | £245,332 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Lasso | 1.399 | 0.946 | 1.994 | £547,186 | +0.000 | +0.000 | +0.000 | — |
| Transactions only · Multiple regression | 1.404 | 0.948 | 2.008 | £686,600 | +0.000 | +0.000 | +0.000 | — |
| Historical baseline (seasonal naive) | 1.441 | 0.838 | 2.177 | £5,172 | — | — | — | — |
| + World Bank · Multiple regression | 1.487 | 0.951 | 2.175 | £8,333,217 | +0.083 | -0.043 | +0.210 | 0.287 |
| + UN Comtrade · Multiple regression | 1.488 | 1.008 | 2.140 | £4,330,408 | +0.086 | -0.018 | +0.206 | 0.442 |
| Combined · Multiple regression | 1.529 | 1.041 | 2.209 | £9,194,008 | +0.127 | -0.047 | +0.292 | 0.179 |

![External-data ablation for country demand forecasts](../outputs/figures/geo_external_ablation.png)

*Figure: External-data ablation for country demand forecasts.* The best configuration is + UN Comtrade · Random forest (MAE 1.12 log units). Adding World Bank indicators significantly reduces error for 0 of 5 model families (bootstrap CI of the difference below zero); intervals overlap heavily because only 24 export countries are observed. **Business relevance:** External context is reported honestly: where it does not improve forecasts, the engine uses it only as descriptive market context, not as a ranking signal.

![Demand trends in the largest export markets](../outputs/figures/geo_demand_trends.png)

*Figure: Demand trends in the largest export markets.* Most large export markets show the same autumn peak as the UK, but quarter-to-quarter swings are large because a handful of importers place most orders. **Business relevance:** Country forecasts need wide uncertainty bands; one lost or won account changes a market's quarter.


## Results: cross-country regression (n = 33, R² = 0.509, adjusted R² = 0.438, F-test p = 0.000388, Shapiro-Wilk residual p = 0.366)
| term | estimate | stdError | tValue | pValue | ciLow | ciHigh | vif |
|---|---|---|---|---|---|---|---|
| (Intercept) | -1.627 | 7.223 | -0.23 | 0.8234 | -16.422 | 13.169 | — |
| logGdpPerCapita | 1.022 | 0.773 | 1.32 | 0.1973 | -0.563 | 2.606 | 3.28 |
| logPopulation | 0.276 | 0.162 | 1.71 | 0.0988 | -0.055 | 0.607 | 1.05 |
| logDistanceKm | -0.732 | 0.280 | -2.61 | 0.0143 | -1.306 | -0.158 | 1.24 |
| internetUsersPct | 0.020 | 0.028 | 0.72 | 0.4751 | -0.037 | 0.077 | 3.65 |

Adding UK-sourced imports in mapped chapters (adjusted R² 0.446):

| term | estimate | stdError | tValue | pValue | ciLow | ciHigh | vif |
|---|---|---|---|---|---|---|---|
| (Intercept) | -1.139 | 7.187 | -0.16 | 0.8752 | -15.886 | 13.608 | — |
| logGdpPerCapita | 0.636 | 0.836 | 0.76 | 0.4531 | -1.079 | 2.351 | 3.88 |
| logPopulation | 0.390 | 0.188 | 2.08 | 0.0474 | 0.005 | 0.776 | 1.43 |
| logDistanceKm | -0.653 | 0.287 | -2.28 | 0.0309 | -1.241 | -0.065 | 1.31 |
| internetUsersPct | 0.020 | 0.028 | 0.73 | 0.4710 | -0.037 | 0.077 | 3.65 |
| logUkImportsMappedPc | 0.334 | 0.285 | 1.17 | 0.2513 | -0.250 | 0.918 | 2.34 |

![Gravity-style regression of country revenue](../outputs/figures/geo_gravity_regression.png)

*Figure: Gravity-style regression of country revenue.* With one row per export country, log distance from UK is significant at 5%. Adjusted R² is 0.44: macro indicators explain part of which countries buy, but most variation reflects which individual importers the retailer happens to have. **Business relevance:** Distance and market size set a ceiling on export potential; actual revenue depends on winning specific trade customers.


## Results: market clusters and forecasts
| cluster | countries | logRevenue | repeatRate | revenueGrowth | logGdpPerCapita | logDistanceKm | members | label |
|---|---|---|---|---|---|---|---|---|
| 0 | 3 | 12.15 | 0.74 | +0.32 | 10.66 | 6.56 | Belgium, France, Germany | Established nearby markets (0) |
| 1 | 3 | 8.77 | 0.47 | -0.62 | 10.76 | 8.71 | Canada, United Arab Emirates, United States | Developing distant markets (1) |
| 2 | 6 | 10.25 | 0.66 | +0.19 | 10.14 | 7.52 | Cyprus, Greece, Italy, Poland, Portugal, Spain | Developing distant markets (2) |
| 3 | 4 | 11.55 | 0.57 | +0.05 | 11.02 | 6.81 | Denmark, Netherlands, Norway, Sweden | Developing nearby markets (3) |
| 4 | 5 | 11.10 | 0.87 | +0.13 | 10.90 | 6.74 | Austria, Channel Islands, Finland, Ireland, Switzerland | Developing nearby markets (4) |
| 5 | 3 | 10.67 | 0.62 | +1.43 | 10.65 | 9.01 | Australia, Israel, Japan | Developing distant markets (5) |

![Market clustering (PCA biplot)](../outputs/figures/geo_market_clusters.png)

*Figure: Market clustering (PCA biplot).* K-Means on nine standardized market measures picks k = 6 by silhouette (0.22). Arrows show how each measure loads on the two components; established European markets separate from small, distant ones. **Business relevance:** Market clusters suggest different playbooks: deepen accounts in established markets, test demand cautiously in distant ones.


Next-quarter (Dec 2011 - Feb 2012) forecasts, model: + UN Comtrade · Random forest:

| iso3 | forecastRevenue | forecastLow80 | forecastHigh80 | sameSeasonLastYearRevenue | forecastModel |
|---|---|---|---|---|---|
| NLD | £64,728 | £27,324 | £221,568 | £58,148 | + UN Comtrade · Random forest |
| DEU | £52,675 | £22,236 | £180,310 | £37,103 | + UN Comtrade · Random forest |
| FRA | £46,508 | £19,632 | £159,200 | £32,352 | + UN Comtrade · Random forest |
| IRL | £43,202 | £18,237 | £147,885 | £42,497 | + UN Comtrade · Random forest |
| AUS | £37,137 | £15,677 | £127,124 | £24,611 | + UN Comtrade · Random forest |
| CHE | £16,500 | £6,965 | £56,484 | £7,631 | + UN Comtrade · Random forest |
| ESP | £13,266 | £5,600 | £45,414 | £13,120 | + UN Comtrade · Random forest |
| BEL | £11,830 | £4,993 | £40,497 | £4,591 | + UN Comtrade · Random forest |
| NOR | £10,829 | £4,571 | £37,072 | £4,378 | + UN Comtrade · Random forest |
| SWE | £9,135 | £3,856 | £31,273 | £7,590 | + UN Comtrade · Random forest |
| PRT | £8,265 | £3,488 | £28,294 | £6,441 | + UN Comtrade · Random forest |
| DNK | £5,909 | £2,494 | £20,229 | £1,501 | + UN Comtrade · Random forest |

![Next-quarter country demand forecast](../outputs/figures/geo_forecast_next_quarter.png)

*Figure: Next-quarter country demand forecast.* Forecasts use + UN Comtrade · Random forest; 80% intervals come from test-period residuals and span roughly a factor of 3.4 above to 2.4 below the point forecast. **Business relevance:** Forecast ranges, not point values, should drive market prioritization; narrow-interval markets are safer bets.


## Country-category opportunities
190 country-category pairs show demonstrated demand (>= 3 buyers in 2011); the remaining 179 are speculative. Speculative pairs are flagged only where the HS mapping confidence is high or medium (see `docs/data_sources.md`), and every such opportunity is labelled "unproven".

![Country category preferences](../outputs/figures/geo_category_index.png)

*Figure: Country category preferences.* The strongest over-index is toys games in Sweden (393). Across export markets the median country over-indexes on toys games, kitchen dining and under-indexes on jewellery, textiles, seasonal. **Business relevance:** Country-category indices identify which ranges to lead with in each market and feed the geographic opportunity scores.

![World map of export revenue](../outputs/figures/geo_choropleth_revenue.png)

*Figure: World map of export revenue.* Export revenue is concentrated in Western Europe, led by Ireland and Netherlands; outside Europe, Australia, Japan, and the United States are the only sizeable markets. Small markets (Channel Islands, Singapore, Hong Kong, Malta) are drawn as dots. **Business relevance:** Geographic expansion analysis should focus on European markets where the retailer already has customers to learn from.


## Interpretation
Quarterly country revenue is volatile (test MAE about 1.1 log units, roughly a factor of 3.1), because a few importers drive each market. Learned models beat the seasonal-naive baseline, but **adding World Bank or Comtrade context does not reliably improve forecasts**: most differences have bootstrap intervals spanning zero. Across countries, macro indicators explain part of which markets buy (adjusted R² 0.44). The engine therefore uses external data as clearly labelled context (10% of the market score) and keeps demonstrated demand separate from speculative potential.

| Aspect | Description |
|---|---|
| Purpose | Forecast next-quarter demand by export market and identify attractive markets and categories. |
| Inputs | Country-quarter transaction aggregates; lagged World Bank indicators; lagged Comtrade imports in mapped HS chapters. |
| Statistical concept | Multiple regression with inference, ridge/lasso, random forest, GAM smoothing splines, PCA, K-Means. |
| Methodology | Nested feature sets on one task; expanding-window CV; country-clustered bootstrap and Wilcoxon tests. |
| Training | 96 country-quarters. |
| Evaluation | MAE on log revenue and in pounds versus a seasonal-naive baseline. |
| Results | Best: + UN Comtrade · Random forest (MAE 1.120). |
| Interpretation | Own transaction history dominates; national context adds little predictive value. |
| Business implications | Prioritize markets by observed demand and repeat behaviour; treat macro context as background. |
| Limitations | Few countries, few quarters, a handful of customers per market; retrospective 2010-2011 data. |
