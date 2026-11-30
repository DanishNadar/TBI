# TBI: Terrata Business Intelligence Engine

Final project for CSP 571 / DS 451 (Data Preparation and Analysis, Illinois Institute of Technology).

- **Presentation:** https://tbi-presentation.vercel.app
- **Repository:** https://github.com/DanishNadar/TBI
- **Dataset:** [Online Retail II, UCI #502](https://archive.ics.uci.edu/dataset/502/online+retail+ii)

## Inspiration: Terrata

This project started with a quote I was reminded of: "Information is wealth." Most of the information that could help people make better decisions is already public, as open data on economies, trade, holidays, weather, and local events. But few people get access to it in a form that has been properly computed and given real meaning and purpose. I wanted to give people that access, so I started building Terrata, a location-intelligence platform. It turns open-source information into useful intel that people can act on to make informed decisions.

I got quite far with Terrata, but with limited time I could only get the full visual interface working. There is still a lot to do to make it work end-to-end and at scale. This project builds and tests the analytical engine that Terrata needs underneath, on real business data. It shows how a business's own sales can be combined with open data about the places it sells to. Everything here is designed to plug into Terrata later through a versioned API (see `terrata-business-intelligence-engine/docs/terrata_integration.md`).

## What I did

I started with one dataset, Online Retail II. It has about 1.067 million transaction lines from a UK online gift wholesaler, from December 2009 to December 2011.
1. **Cleaned it:** I removed the overlap between the two workbook sheets, exact duplicates, fees, and reversed orders, and moved cancellations into a returns table.
2. **Converted currency:** I converted every sale to US dollars at that day's exchange rate.
3. **Joined outside data:** I joined it to World Bank, UN Comtrade, exchange-rate, holiday, and weather data, using the country and date fields as join keys.
4. **Built the models:** I built models that predict which customers will order again, what they will spend, and what they will buy next.
5. **Ranked opportunities:** I combined those predictions into 674 ranked business opportunities.
6. **Tested generalization:** I tested how far the models generalize. This covered 208 countries, including 170 the retailer never sold to, and two other businesses, CDNOW (US music) and Olist (a Brazilian marketplace).

Every model was compared against a simple baseline, such as RFM, last quarter's spend, or bestsellers, on data it had never seen.

**Research question:** can customer purchasing behaviour, product relationships, and external geographic and economic data identify actionable business opportunities better than traditional descriptive analytics and customer segmentation?

## How the code is organized

| Part | Where | What it does |
|---|---|---|
| README | this file, plus one in each folder | Overview of the codebase and how to run it |
| R (primary) | [`terrata-business-intelligence-engine/R/`](terrata-business-intelligence-engine/R/) and [`r_analysis/`](terrata-business-intelligence-engine/r_analysis/) | The training and evaluation pipeline: every model is fit, tuned, tested, and saved in R, and 10 R Markdown reports walk through the analysis |
| Python (secondary) | [`terrata-business-intelligence-engine/src/opportunityEngine/`](terrata-business-intelligence-engine/src/opportunityEngine/) | Specific operations around the models: data cleaning and feature building, outside data collection, product-name text processing, figures, the opportunity assembly, and the REST API |
| Other | `R/install.R`, `requirements.txt`, [`deck/`](deck/), `dashboard/` | Dependencies, the interactive presentation, and the dashboard |

## R: training and evaluation

I wrote one R script for each modelling task in [`R/`](terrata-business-intelligence-engine/R/). Each script reads the prepared data, tunes on a validation window, refits, tests once on held-out data, and saves the model (`.rds`), its metrics, and its predictions.

| Script | Models trained and evaluated |
|---|---|
| `segmentation.R` | PCA, K-Means (k chosen by bootstrap stability), Gaussian mixtures (`mclust`), compared with RFM |
| `repeatPurchase.R` | RFM rule, logistic, ridge and lasso logistic (`glmnet`), decision tree (`rpart`), random forest, gradient boosting (`gbm`), SVM (`e1071`) |
| `customerValue.R` | Last-quarter baseline, linear, ridge, lasso, random forest, Poisson gradient boosting |
| `survival.R` | Kaplan-Meier, log-rank tests, Cox model (`survival`) |
| `recommendations.R` | Association rules, item-item CF, SVD (`irlba`), rank fusion, gradient-boosted reranker |
| `marketModels.R` | Regression, ridge, lasso, random forest, and GAM (`mgcv`) for country demand, with and without outside data; gravity regression; market clusters |
| `demandNowcast.R` | Rolling daily Poisson boosting with holiday, weather, and market feature blocks |
| `experiments.R` | Experiments A-D: what each block of information adds, with paired bootstrap tests |
| `generalization.R` | Market presence for 208 countries, leave-one-country-out models, countries never served, other businesses (CDNOW, Olist), Brazilian states |

`common.R` holds the shared evaluation code: ROC-AUC, average precision, precision@k, calibration, customer-clustered bootstrap intervals, regression metrics, and OLS with VIFs. `R/tests/` has testthat unit tests for the metrics, recommenders, and transfer helpers, and checks that every saved model reloads and predicts.

The 10 R Markdown reports in [`r_analysis/`](terrata-business-intelligence-engine/r_analysis/) turn those results into charts and written interpretation, and refit the core course methods step by step (OLS, logistic with ridge and lasso, PCA, K-Means, Gaussian mixtures, hypothesis tests, Kaplan-Meier, Cox). Each `.Rmd` has its knitted `.md` beside it, so the code, charts, and text can all be read on GitHub.

## Python: data preparation and specific components

The package is `src/opportunityEngine/`. One command runs everything, and each model stage calls its R script:

```
ingest → clean → external → eda → segmentation → customerModels → productModels
→ geographicModels → enrichment → opportunities → experiments → generalization → export → reports
```

- `data/`: reads the raw workbook, applies the cleaning rules, maps countries to ISO codes, and converts prices to US dollars at each invoice day's exchange rate.
- `features/`: builds customer snapshots with a strict time cutoff, so features only use orders before it and targets only use orders after it.
- `rModels.py`: writes each R script's inputs, runs it with `Rscript`, and reads its results back.
- `models/`: draws the figures from the R results and assembles the 674 ranked opportunities.
- `enrichment/`: FRED and ECB exchange rates, Nager.Date holidays, Open-Meteo weather, and the TF-IDF model of product names.
- `generalization/`: World Bank data for every country, UK exports from UN Comtrade, and the Olist, CDNOW, and IBGE (Brazil) data.
- `export/`: versioned JSON for the REST API and the dashboard.

`tests/` has pytest tests for cleaning, leakage-safe features, the opportunity ranking, the exported schemas, and the API, and it also runs the R unit tests.

## Other: dependencies

- **R 4.x:** `Rscript R/install.R` installs the packages (glmnet, rpart, randomForest, gbm, e1071, mclust, cluster, survival, mgcv, irlba, Matrix, jsonlite, yaml, testthat, plus rmarkdown, knitr, and the tidyverse pieces for the reports). Knitting the reports also needs pandoc, which RStudio includes.
- **Python 3.11+:** packages pinned in `terrata-business-intelligence-engine/requirements.txt` (pandas, numpy, scipy, scikit-learn for the product-name text model, matplotlib, FastAPI, pytest).
- **Node 18+:** only needed for the presentation in `deck/` (React, Vite, D3) and the dashboard.
- **Outside data:**
  - Sources: World Bank WDI, UN Comtrade, FRED, ECB, Nager.Date, Open-Meteo, OECD, Olist, CDNOW, and IBGE.
  - API responses are cached in `data/external/`, so reruns work offline.
  - Sources and licences are listed in `docs/data_sources.md`.

## Running it

From `terrata-business-intelligence-engine/`:

```bash
Rscript R/install.R                                        # once: R packages
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt    # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install --no-deps -e .
.venv/Scripts/python -m opportunityEngine.pipeline          # data prep in Python, every model in R
Rscript r_analysis/render_all.R                            # knit the R Markdown reports
.venv/Scripts/python -m pytest                             # Python tests, which also run R/tests
```

If `Rscript` is not on the PATH, set the `RSCRIPT` environment variable to its full path. The presentation runs locally with `cd deck && npm install && npm run dev`. It is also live at https://tbi-presentation.vercel.app.

## Main results

| Question | Baseline | This project |
|---|---|---|
| Who orders in the next 60 days? | RFM rule, ROC-AUC 0.784 | Gradient boosting (chosen on validation), 0.792; 99 of its top 100 picks ordered, against 77 for RFM |
| Who will spend most next quarter? | Last quarter's spend: its top 10% hold 80.6% of next-quarter revenue | Random forest: 84.3% (the baseline still has the lower average error) |
| What should we recommend? | Bestsellers, Hit Rate@10 30.6% | Learned reranker, 49.5% |
| Whom to contact first (top 500)? | RFM, 55.9% of next-quarter revenue | Opportunity engine, 58.3% (historical spend alone: 58.8%) |
| Does outside data help? | Annual World Bank and Comtrade data: no reliable gain | Daily holiday calendars: UK daily-order error 11.2 → 9.1 |
| Which countries become markets? | Distance alone, ROC-AUC 0.72 | Gravity model, 0.95, scored only on countries each model never saw |
| Does the customer model transfer? | CDNOW's own model, 0.81 | The UK model without retraining, 0.81; Olist fails because only 3% of its customers return |

The full write-ups are in `terrata-business-intelligence-engine/reports/`, and the R versions are in `r_analysis/`.
