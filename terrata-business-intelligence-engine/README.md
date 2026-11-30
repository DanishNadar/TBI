# Terrata Business Intelligence Engine

This folder holds the analysis code for my CSP 571 / DS 451 final project. With it, I cleaned the Online Retail II dataset (UCI #502), joined it to outside data, built and evaluated the models, and produced a ranked list of business opportunities. The R Markdown reports in `r_analysis/` fit and evaluate the models. The Python package in `src/opportunityEngine/` prepares the data and runs the parts R doesn't cover.

Each opportunity has a 0-100 priority score broken into its parts, a predicted outcome (with an interval where the model gives one), the evidence behind it, a confidence label, and a suggested action. All money is in US dollars, converted from sterling at each invoice day's exchange rate.

**Research question:** can customer purchasing behaviour, product relationships, and external geographic and economic data identify actionable business opportunities better than traditional descriptive analytics and customer segmentation?

<!-- KEY-RESULTS:START -->
## Key results (generated from the latest run)

| Question | Traditional baseline | Opportunity Engine component | Evidence |
|---|---|---|---|
| Who will order in the next 60 days? | RFM rule: ROC-AUC 0.784, precision@100 0.77 | Gradient boosting: ROC-AUC 0.810, precision@100 0.99 | [report 5](reports/05_repeat_purchase.md) |
| Who will spend most next quarter? | Last-quarter spend: value-weighted MAE $8,577, top-decile capture 80.6% | Gradient boosting (Poisson): $5,833, 85.0% | [report 6](reports/06_customer_value_survival.md) |
| What should we offer? | Bestsellers: hit rate@10 30.6% | Learned reranker: 48.5% | [report 7](reports/07_product_intelligence.md) |
| Whom to contact first? (top 500) | RFM score: 55.9% of next-90-day revenue | Combined score: 58.4% (+2.5 pts, 95% CI +1.4 to +4.2) | [report 10](reports/10_opportunity_engine.md) |
| Does external context help? | Behaviour-only models | +World Bank ΔPR-AUC -0.0010; +Comtrade -0.0006; no reliable market-level gain (best: + UN Comtrade · Random forest) | [report 9](reports/09_external_data_ablation.md) |
| Does high-frequency context help? (daily UK orders) | Calendar-only model: MAE 11.66 orders/day | + holidays + weather: 9.70 (-1.96, 95% CI -3.00 to -0.97) | [report 14](reports/14_enrichment.md) |
| How much of 2011 growth was real? | Reported USD growth 5.6% | Constant-currency growth 2.2%; new products $3.04M vs discontinued $1.02M | [report 14](reports/14_enrichment.md) |

Behaviour and product relationships beat descriptive baselines on every task; annual national context did not improve predictions and is shown as labelled context, while day-level holiday and weather context did. All money is in US dollars, converted at the invoice-day exchange rate. 674 opportunities are exported. Full write-up: [final report](reports/final_report.md).
<!-- KEY-RESULTS:END -->

## What's where

```
config/            datasets.yaml, models.yaml (time windows, grids, score weights, seed 571), experiments.yaml
data/              raw/ (the workbook, untouched; olist/ and cdnow/ are downloaded and git-ignored),
                   interim/, processed/, features/ (features/r/ is the input for the R reports), external/ (cached API responses)
r_analysis/        R Markdown reports 01-10 with knitted .md files and figures, setup.R, render_all.R
src/opportunityEngine/
  data/            ingest, cleaning rules, validation, profiling, country and product mapping, external sources
  features/        customer snapshots, targets, country context, market features
  analysis/        EDA and statistical tests
  models/          RFM baseline, segmentation, repeat purchase, customer value and survival,
                   recommendations (rules, collaborative filtering, SVD, reranker), geographic models, opportunity ranking
  enrichment/      exchange rates, holidays, weather, product semantics, daily nowcast, market playbook
  generalization/  World Bank for every country, UK exports, Olist, CDNOW, IBGE; country and business transfer tests
  evaluation/      metrics, bootstrap intervals, OLS (evaluation/ols.py), experiments A-E
  explainability/  evidence, confidence labels, pseudonymized customer IDs
  export/          versioned JSON contracts for the API and the R inputs
  reporting/       component reports and the final report, generated from the outputs
  pipeline.py      runs everything
tests/             pytest suite (cleaning, features, targets, time splits, leakage, models, ranking, API, schemas)
outputs/           figures, tables, metrics, models, predictions, recommendations, api
reports/           15 component reports and final_report.md
dashboard/         FastAPI backend and React frontend
docs/              architecture, data sources and licences, Terrata integration plan
```

## Setup

Python 3.11 or newer (I developed on 3.12 on Windows ARM64), R 4.x with pandoc, and Node 18+ if you want the dashboard.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install --no-deps -e .
```

On first run the workbook is extracted from the course archive. Its path is `onlineRetail.archivePath` in `config/datasets.yaml`. Outside API responses are cached in `data/external/`, so reruns work offline. The free Comtrade API has a call quota. If a download is interrupted, rerunning resumes from the cache. Delete `data/external/comtradeImports.json` to force a fresh download.

## Run

Python goes first because the R reports read its outputs.

```bash
python -m opportunityEngine.pipeline                  # everything, about 12 minutes
python -m opportunityEngine.pipeline --list           # list the stages
python -m opportunityEngine.pipeline --stage eda      # one stage (its inputs must already exist)
python -m opportunityEngine.pipeline --from models    # a stage and everything after it
Rscript r_analysis/render_all.R                       # knit all R reports, from this folder
python -m pytest                                      # 53 tests
```

Stages: `ingest → clean → external → eda → segmentation → customerModels → productModels → geographicModels → enrichment → opportunities → experiments → generalization → export → reports`. Each stage writes its outputs and a metrics JSON. `outputs/metrics/pipelineRunHistory.json` logs every run with its timings.

### What the R reports do

They read `outputs/` and `data/features/r/`. Python writes those files with the same definitions, so the R reports refit the models on the same data:
- OLS and gravity regressions
- logistic regression with ridge and lasso
- PCA, K-Means, and Gaussian mixtures
- hypothesis tests
- Kaplan-Meier and Cox models
- the leave-one-country-out models

Every report knits to a `.md` that can be read on GitHub. See [r_analysis/README.md](r_analysis/README.md).

## Dashboard and API

```bash
cd dashboard/frontend && npm install && npm run build && cd ../..
python -m uvicorn app:app --app-dir dashboard/backend --port 8571    # http://127.0.0.1:8571
```

The API serves:
- `GET /api/opportunities`, filtered by `type`, `category`, `countryCode`, `confidence`, `evidenceType`, `minScore`, `q`, `limit`, `offset`
- `/api/opportunities/{id}`
- `/api/markets` and `/api/markets/{countryCode}`
- `/api/customers/{customerRef}/insights`
- `/api/products/{productId}/opportunities`
- `/api/models/performance`
- `/api/overview`, `/api/segments`, `/api/research`, and `/api/figures`

Responses use `{data, meta}`. The contracts are in `src/opportunityEngine/export/schemas.py` (schema 1.0.0), and interactive docs are at `/docs`.

## Reports

| # | Report |
|---|---|
| 1 | [Dataset profile](reports/01_dataset_profile.md) |
| 2 | [Data cleaning](reports/02_data_cleaning.md) |
| 3 | [EDA](reports/03_eda.md) |
| 4 | [Customer segmentation](reports/04_customer_segmentation.md) |
| 5 | [Repeat-purchase prediction](reports/05_repeat_purchase.md) |
| 6 | [Customer value and survival](reports/06_customer_value_survival.md) |
| 7 | [Product intelligence](reports/07_product_intelligence.md) |
| 8 | [Geographic market analysis](reports/08_geographic_market_analysis.md) |
| 9 | [External data ablation](reports/09_external_data_ablation.md) |
| 10 | [Opportunity engine](reports/10_opportunity_engine.md) |
| 11 | [Model comparison](reports/11_model_comparison.md) |
| 12 | [Limitations and ethics](reports/12_limitations_ethics.md) |
| 13 | [Terrata integration](reports/13_terrata_integration.md) |
| 14 | [Enrichment: currency, calendars, weather, nowcast, product semantics](reports/14_enrichment.md) |
| 15 | [Generalization: unseen countries, other businesses, other catalogues](reports/15_generalization.md) |
| — | [Final report](reports/final_report.md) |

The `reports` stage regenerates these from the metrics files, so their numbers always match the latest run.

## Reproducibility

- **Run settings:** seed 571 everywhere. Settings are in `config/`, dataset versions in `config/datasets.yaml`, saved models in `outputs/models/`, experiment records in `experiments/`, and exact package versions in `requirements.txt`.
- **Windows ARM64:** there are no `pyarrow` or `statsmodels` builds for it, so data frames are stored as pickles and OLS inference is written by hand in `evaluation/ols.py`. The R reports cross-check it.

## Data and licences

| Source | Licence |
|---|---|
| Online Retail II, World Bank WDI, Open-Meteo | CC BY 4.0 |
| UN Comtrade | Public preview API, under UN Comtrade terms |
| FRED, Natural Earth | Public domain |
| ECB reference rates, OECD | Free reuse with attribution |
| Nager.Date | MIT |
| Olist | CC BY-NC-SA 4.0 |
| CDNOW sample | Fader and Hardie |
| IBGE SIDRA tables 6579 and 5938 | — |
| mledoze/countries | ODbL |

Customer IDs are pseudonymized in every export. Terrata itself was only read for reference and was not modified.
