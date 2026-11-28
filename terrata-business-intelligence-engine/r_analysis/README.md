# R Markdown reports

Each report is an R Markdown source (`.Rmd`) and its knitted, GitHub-readable result (`.md` plus figures in `<report>_files/`). Open the `.md` files to read the analysis with its charts.

| Report | What it covers |
|---|---|
| [01 · Raw data profile and cleaning](01_data_profile_and_cleaning.md) | The eight original fields, missing values, country coverage, the ten logged cleaning rules, validation checks |
| [02 · Exploratory data analysis](02_exploratory_analysis.md) | Revenue concentration (Lorenz curve), order intervals, seasonality, cohort retention, country differences, hypothesis tests reproduced in R |
| [03 · Customer segmentation](03_customer_segmentation.md) | RFM baseline, scaling, PCA, choice of k, K-Means and Gaussian mixtures refit in R, segment profiles |
| [04 · Repeat purchase](04_repeat_purchase.md) | Chronological splits, model comparison, logistic regression with ridge and lasso in R, ROC curves, feature importance |
| [05 · Customer value and survival](05_customer_value_and_survival.md) | Value-model metrics, lasso path, decile calibration, Kaplan-Meier, log-rank, Cox model in R |
| [06 · Product intelligence](06_product_intelligence.md) | Association rules, recommendation methods and Hit Rate@10, the learned reranker, cold start |
| [07 · Geographic markets and external data](07_geographic_and_external_data.md) | Country-quarter panel, gravity regression in R, market clusters, forecasts, the annual external-data ablation |
| [08 · Daily context enrichment](08_daily_context_enrichment.md) | Currency restatement and FX elasticity in R, holiday event study, Christmas timing, weather, daily forecast errors, product families |
| [09 · Opportunity engine](09_opportunity_engine.md) | Score construction, opportunity counts, ranking backtest, retention flags, weight sensitivity, market playbook |
| [10 · Generalization](10_generalization.md) | Market presence for 208 countries, leave-one-country-out models (also refit in R), unseen-country scores against UK exports, customer models across countries, Olist and CDNOW transfer, gravity across Brazilian states, product semantics |

To re-knit everything from the repository root after running the Python pipeline (requires R 4.x and pandoc; RStudio includes pandoc):

```bash
Rscript r_analysis/render_all.R
```

Packages: rmarkdown, knitr, readr, dplyr, tidyr, ggplot2, scales, jsonlite, glmnet, mclust, cluster, survival.
