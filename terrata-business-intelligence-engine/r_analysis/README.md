# R Markdown reports

The models are trained and evaluated by the scripts in `../R/`. These ten R Markdown reports explain what those models found, with charts and written interpretation, and refit the core course methods step by step so each one can be read on its own. Each report is an `.Rmd` source with a knitted `.md` next to it (figures are in `<report>_files/`). To read the results with their charts, open the `.md` files, which display on GitHub.

The reports read the model results in `../outputs/` and the prepared inputs in `../data/features/r/`, so they use exactly the data the models were trained on. Each report states what it found and what that means, not only the numbers.

| Report | What it fits and evaluates |
|---|---|
| [01 · Raw data profile and cleaning](01_data_profile_and_cleaning.md) | The eight original fields, missing values, country coverage, the ten logged cleaning rules and how many rows each touched, validation checks |
| [02 · Exploratory data analysis](02_exploratory_analysis.md) | Revenue concentration (Lorenz curve), order intervals, seasonality, cohort retention, country differences; t-test, Wilcoxon, chi-squared, and Kruskal-Wallis tests |
| [03 · Customer segmentation](03_customer_segmentation.md) | RFM baseline, log-scaling, PCA (`prcomp`), choosing k, K-Means and Gaussian mixtures (`mclust`), silhouette, segment profiles |
| [04 · Repeat purchase](04_repeat_purchase.md) | Time-based train, validation, and test windows; logistic regression and ridge and lasso (`glmnet`, cross-validated); ROC curves; comparison with the Python models; feature importance; errors by customer group |
| [05 · Customer value and survival](05_customer_value_and_survival.md) | Value-model metrics, lasso path, decile calibration, Kaplan-Meier, log-rank test, Cox model (`survival`) |
| [06 · Product intelligence](06_product_intelligence.md) | Association rules, Hit Rate@10 for each recommender, what the reranker relies on, cold start |
| [07 · Geographic markets and external data](07_geographic_and_external_data.md) | Country-quarter panel, gravity regression (`lm`) and its residuals, market clusters, forecasts, the annual external-data ablation |
| [08 · Daily context enrichment](08_daily_context_enrichment.md) | Revenue at daily vs fixed exchange rates, exchange-rate elasticity (`lm`), holiday event study, Christmas timing, weather sensitivity, daily forecast errors, product families |
| [09 · Opportunity engine](09_opportunity_engine.md) | How the scores are built, opportunity counts, the ranking backtest against RFM, retention flags against outcomes, sensitivity to the score weights |
| [10 · Generalization](10_generalization.md) | Market presence for 208 countries (`glm`), leave-one-country-out gravity (`lm`), unseen-country scores against UK exports, customer models across countries, Olist and CDNOW transfer, gravity across Brazilian states, product semantics |

## Running

Run the pipeline first (`python -m opportunityEngine.pipeline`), because it trains the models these reports read. Then, from `terrata-business-intelligence-engine/`:

```bash
Rscript r_analysis/render_all.R
```

This needs R 4.x and pandoc (RStudio includes pandoc). `setup.R` loads the packages, sets the seed to 571, and defines the shared helpers: AUC, ROC curves, formatting, and the chart theme.

Packages: rmarkdown, knitr, readr, dplyr, tidyr, ggplot2, scales, jsonlite, glmnet, mclust, cluster, survival (all installed by `Rscript R/install.R`).
