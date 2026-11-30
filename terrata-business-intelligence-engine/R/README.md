# R model scripts

Every model in the project is trained and evaluated here. The Python pipeline prepares the data and hands it over as CSV files in `data/features/r/`. Each script below fits its models, evaluates them on held-out data, and writes its results:
- comparison tables to `outputs/tables/`
- metrics to `outputs/metrics/`
- saved models (`.rds`) to `outputs/models/`
- predictions and plot data to `outputs/r/<task>/`

Python then reads those results to draw the figures and build the API.

| Script | What it trains and evaluates |
|---|---|
| `common.R` | Shared setup: paths and settings, preprocessing (log1p then standardize), ROC-AUC, average precision, precision@k, F1 threshold, calibration, clustered bootstrap intervals, regression metrics, OLS with VIFs, the RFM rule, permutation importance |
| `segmentation.R` | PCA, K-Means (k chosen by stability and cluster size), Gaussian mixtures (`mclust`), silhouette, Davies-Bouldin, Calinski-Harabasz, agreement with RFM |
| `repeatPurchase.R` | Will a customer order in the next 60 days: RFM rule, logistic, ridge and lasso logistic (`glmnet`), decision tree (`rpart`), random forest, gradient boosting (`gbm`), SVM (`e1071`). Tuned on validation, refit on train + validation, tested once |
| `customerValue.R` | Spend in the next 90 days: last-quarter baseline, linear, ridge and lasso on log spend, random forest, Poisson gradient boosting, plus the lasso path |
| `survival.R` | Time to a second order: Kaplan-Meier curves, log-rank tests, Cox model with Schoenfeld checks and holdout concordance |
| `recommendations.R` | Popularity, association rules, item-item CF, SVD (`irlba`), rank fusion, and a gradient-boosted reranker, evaluated on purchases made after the training window |
| `marketModels.R` | Next-quarter country demand: multiple regression, ridge, lasso, random forest, and GAM (`mgcv`), each with four feature sets (the external-data ablation); also the gravity regression, market clusters, and the forecast |
| `demandNowcast.R` | Daily UK and export orders: rolling-origin Poisson boosting as holiday, weather, and market blocks are added |
| `experiments.R` | Experiments A-D: the same customer models as each information block is added, with paired bootstrap tests |
| `generalization.R` | Market presence for 208 countries, leave-one-country-out models, scoring of countries the retailer never served, and customer models carried to other countries and to CDNOW and Olist; gravity across Brazilian states |

Run order and data hand-off are handled by `python -m opportunityEngine.pipeline`, which calls each script at its stage. A script can also be run on its own once its inputs exist, from the engine folder:

```bash
Rscript R/install.R              # once, installs the packages
Rscript R/repeatPurchase.R       # any single model script
Rscript R/tests/runTests.R       # unit tests for the metrics, recommenders, transfer helpers, and saved models
```
