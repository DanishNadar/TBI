# TBI: Terrata Business Intelligence Engine

Final project for CSP 571 / DS 451 (Data Preparation and Analysis, Illinois Institute of Technology).

The project starts from one dataset, Online Retail II (UCI #502), which has about 1.07 million transaction lines from a UK online gift wholesaler between December 2009 and December 2011. It cleans that data, joins it to outside country and daily data, predicts what customers and markets will do next, and turns the predictions into ranked business opportunities. It then tests how far the models generalize: to countries the retailer never sold to, and to two other businesses (CDNOW and Olist).

**Research question:** can customer purchasing behaviour, product relationships, and external geographic and economic data identify actionable business opportunities better than traditional descriptive analytics and customer segmentation?

It is also the analytical groundwork for Terrata, a location-intelligence app I'm building.

## How the code is organized

| Part | Where | What it does |
|---|---|---|
| README | this file, plus one in each folder | Overview of the codebase and how to run it |
| R (primary) | [`terrata-business-intelligence-engine/r_analysis/`](terrata-business-intelligence-engine/r_analysis/) | Training and evaluation analysis: 10 R Markdown reports that fit, test, and interpret the models |
| Python (secondary) | [`terrata-business-intelligence-engine/src/opportunityEngine/`](terrata-business-intelligence-engine/src/opportunityEngine/) | Data preparation, outside data collection, the gradient-boosting and recommendation models, the opportunity engine, and the API |
| Other | `requirements.txt`, `r_analysis/setup.R`, [`deck/`](deck/), `dashboard/` | Dependencies, the interactive presentation, and the dashboard |

## R: training and evaluation

Each report is an `.Rmd` file with a knitted `.md` beside it, so the code, charts, and written interpretation can all be read on GitHub.

| Report | What it covers (R functions are the models refit in R) |
|---|---|
| 01 Data profile and cleaning | Missing values, country coverage, the logged cleaning rules and how many rows each one removed |
| 02 Exploratory analysis | Lorenz curve, order intervals, cohort retention; t-test, Wilcoxon, chi-squared, and Kruskal-Wallis tests |
| 03 Customer segmentation | RFM baseline, PCA (`prcomp`), K-Means, Gaussian mixtures (`mclust`), silhouette |
| 04 Repeat purchase | Logistic regression, ridge and lasso (`glmnet` with cross-validation), ROC curves on a time-based test set |
| 05 Customer value and survival | Lasso path, decile calibration, Kaplan-Meier, log-rank test, Cox model |
| 06 Product intelligence | Evaluation of association rules, each recommender's Hit Rate@10, and the reranker |
| 07 Geography and external data | Gravity regression (`lm`), market clusters, forecasts, the annual external-data ablation |
| 08 Daily context | Exchange-rate elasticity (`lm`), holiday event study, Christmas timing, weather, daily forecast errors |
| 09 Opportunity engine | Evaluation of score construction, the ranking backtest against RFM, and weight sensitivity |
| 10 Generalization | Market presence for 208 countries (`glm`), leave-one-country-out gravity, checks against UK exports, Olist and CDNOW transfer, Brazilian states |

The R reports read the cleaned tables and features that the Python pipeline writes. Python writes them with the same definitions, so both languages work on identical data.

## Python: data preparation and specific components

The package is `src/opportunityEngine/`. One command runs the whole pipeline in about 12 minutes:

```
ingest → clean → external → eda → segmentation → customerModels → productModels
→ geographicModels → enrichment → opportunities → experiments → generalization → export → reports
```

- `data/`: reads the raw workbook, applies the cleaning rules, maps countries to ISO codes, and converts prices to US dollars at each invoice day's exchange rate.
- `features/`: builds customer snapshots with a strict time cutoff, so features only use orders before it and targets only use orders after it.
- `models/`: gradient boosting, random forest, SVM, recommenders, the learned reranker, and the opportunity ranking.
- `enrichment/`: FRED and ECB exchange rates, Nager.Date holidays, Open-Meteo weather, and the daily nowcast.
- `generalization/`: World Bank data for every country, UK exports from UN Comtrade, the Olist, CDNOW, and IBGE (Brazil) data, and the transfer tests.
- `export/`: versioned JSON for the REST API and the dashboard.

`tests/` has 53 pytest tests, including checks that no future data leaks into features and that a held-out country never informs its own prediction.

## Other: dependencies

- **Python 3.11+:** packages pinned in `terrata-business-intelligence-engine/requirements.txt` (pandas, numpy, scipy, scikit-learn, lifelines, pygam, matplotlib, FastAPI, pytest).
- **R 4.x and pandoc:** rmarkdown, knitr, readr, dplyr, tidyr, ggplot2, scales, jsonlite, glmnet, mclust, cluster, survival. RStudio includes pandoc.
- **Node 18+:** only needed for the presentation in `deck/` (React, Vite, D3) and the dashboard.
- **Outside data:**
  - Sources: World Bank WDI, UN Comtrade, FRED, ECB, Nager.Date, Open-Meteo, OECD, Olist, CDNOW, and IBGE.
  - API responses are cached in `data/external/`, so reruns work offline.
  - Sources and licences are listed in `docs/data_sources.md`.

## Running it

From `terrata-business-intelligence-engine/`:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt    # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install --no-deps -e .
.venv/Scripts/python -m opportunityEngine.pipeline          # Python first: cleaning, features, models
Rscript r_analysis/render_all.R                            # then R: training and evaluation reports
.venv/Scripts/python -m pytest
```

The presentation runs locally with `cd deck && npm install && npm run dev`. It is also live at https://tbi-presentation.vercel.app.

## Main results

| Question | Baseline | This project |
|---|---|---|
| Who orders in the next 60 days? | RFM rule, ROC-AUC 0.784 | Gradient boosting, 0.810 |
| What should we recommend? | Bestsellers, Hit Rate@10 30.6% | Learned reranker, 48.5% |
| Whom to contact first (top 500)? | RFM, 55.9% of next-quarter revenue | Opportunity engine, 58.4% (historical spend alone: 58.8%) |
| Does outside data help? | Annual World Bank and Comtrade data: no reliable gain | Daily holidays and weather: UK daily-order error 11.7 → 9.7 |
| Which countries become markets? | Distance alone, ROC-AUC 0.72 | Gravity model, 0.95, scored only on countries each model never saw |
| Does the customer model transfer? | CDNOW's own model, 0.81 | The UK model without retraining, 0.81; Olist fails because only 3% of its customers return |

The full write-ups are in `terrata-business-intelligence-engine/reports/`, and the R versions are in `r_analysis/`.
