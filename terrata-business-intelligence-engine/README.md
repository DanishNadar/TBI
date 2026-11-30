# Terrata Business Intelligence Engine

This folder holds the analysis code for my CSP 571 / DS 451 final project. With it, I cleaned the Online Retail II dataset (UCI #502), joined it to outside data, built and evaluated the models, and produced a ranked list of business opportunities. Every model is trained and evaluated in R (`R/`), and the R Markdown reports in `r_analysis/` explain the results. The Python package in `src/opportunityEngine/` prepares the data, collects the outside sources, draws the figures, and serves the results through an API.

Each opportunity has a 0-100 priority score broken into its parts, a predicted outcome (with an interval where the model gives one), the evidence behind it, a confidence label, and a suggested action. All money is in US dollars, converted from sterling at each invoice day's exchange rate.

**Research question:** can customer purchasing behaviour, product relationships, and external geographic and economic data identify actionable business opportunities better than traditional descriptive analytics and customer segmentation?

<!-- KEY-RESULTS:START -->
## Key results (generated from the latest run)

| Question | Traditional baseline | Opportunity Engine component | Evidence |
|---|---|---|---|
| Who will order in the next 60 days? | RFM rule: ROC-AUC 0.784, precision@100 0.77 | Gradient boosting: ROC-AUC 0.792, precision@100 0.99 | [report 5](reports/05_repeat_purchase.md) |
| Who will spend most next quarter? | Last-quarter spend: value-weighted MAE $8,577, top-decile capture 80.6% | Random forest: $9,193, 84.3% | [report 6](reports/06_customer_value_survival.md) |
| What should we offer? | Bestsellers: hit rate@10 30.6% | Learned reranker: 49.5% | [report 7](reports/07_product_intelligence.md) |
| Whom to contact first? (top 500) | RFM score: 55.9% of next-90-day revenue | Combined score: 58.3% (+2.4 pts, 95% CI +1.3 to +4.2) | [report 10](reports/10_opportunity_engine.md) |
| Does external context help? | Behaviour-only models | +World Bank ΔPR-AUC -0.0010; +Comtrade -0.0004; no reliable market-level gain (best: + UN Comtrade · Random forest) | [report 9](reports/09_external_data_ablation.md) |
| Does high-frequency context help? (daily UK orders) | Calendar-only model: MAE 11.16 orders/day | + holidays + weather: 9.37 (-1.78, 95% CI -2.65 to -0.86) | [report 14](reports/14_enrichment.md) |
| How much of 2011 growth was real? | Reported USD growth 5.6% | Constant-currency growth 2.2%; new products $3.04M vs discontinued $1.02M | [report 14](reports/14_enrichment.md) |

Behaviour and product relationships beat descriptive baselines on every task; annual national context did not improve predictions and is shown as labelled context, while day-level holiday and weather context did. All money is in US dollars, converted at the invoice-day exchange rate. 674 opportunities are exported. Full write-up: [final report](reports/final_report.md).
<!-- KEY-RESULTS:END -->

## What's where

```
config/            datasets.yaml, models.yaml (time windows, grids, score weights, seed 571), experiments.yaml
data/              raw/ (the workbook, untouched; olist/ and cdnow/ are downloaded and git-ignored),
                   interim/, processed/, features/ (features/r/ is the input for the R reports), external/ (cached API responses)
R/                 model scripts: segmentation, repeatPurchase, customerValue, survival, recommendations, marketModels, demandNowcast,
                   experiments, generalization; common.R (metrics, bootstrap, OLS); tests/ (testthat); install.R
r_analysis/        R Markdown reports 01-10 with knitted .md files and figures, setup.R, render_all.R
src/opportunityEngine/
  data/            ingest, cleaning rules, validation, profiling, country and product mapping, external sources
  features/        customer snapshots, targets, country context, market features
  rModels.py       writes each R script's inputs, runs it, and reads its results
  analysis/        EDA and statistical tests
  models/          figures and outputs for each R model stage (segmentation, repeat purchase, customer value and survival,
                   recommendations, geographic), the RFM rules, and the opportunity ranking
  enrichment/      exchange rates, holidays, weather, product-name text model, daily nowcast inputs, market playbook
  generalization/  World Bank for every country, UK exports, Olist, CDNOW, IBGE, and the inputs for R/generalization.R
  evaluation/      experiments A-E (fit in R/experiments.R)
  explainability/  evidence, confidence labels, pseudonymized customer IDs
  export/          versioned JSON contracts for the API and the R inputs
  reporting/       component reports and the final report, generated from the outputs
  pipeline.py      runs everything
tests/             pytest suite (cleaning, features, targets, time splits, leakage, ranking, API, schemas); also runs R/tests
outputs/           figures, tables, metrics, models (.rds), predictions, recommendations, api, r/ (raw R results)
reports/           15 component reports and final_report.md
dashboard/         FastAPI backend and React frontend
docs/              architecture, data sources and licences, Terrata integration plan
```

## Setup

R 4.x, Python 3.11 or newer (I developed on 3.12 on Windows ARM64), pandoc for knitting the reports, and Node 18+ if you want the dashboard.

```bash
Rscript R/install.R
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install --no-deps -e .
```

On first run the workbook is extracted from the course archive. Its path is `onlineRetail.archivePath` in `config/datasets.yaml`. Outside API responses are cached in `data/external/`, so reruns work offline. The free Comtrade API has a call quota. If a download is interrupted, rerunning resumes from the cache. Delete `data/external/comtradeImports.json` to force a fresh download.

## Run

The pipeline runs both languages: Python prepares each stage's data, then calls that stage's R script. If `Rscript` is not on the PATH, set `RSCRIPT` to its full path.

```bash
python -m opportunityEngine.pipeline                  # everything
python -m opportunityEngine.pipeline --list           # list the stages
python -m opportunityEngine.pipeline --stage eda      # one stage (its inputs must already exist)
python -m opportunityEngine.pipeline --from models    # a stage and everything after it
Rscript R/repeatPurchase.R                            # any model script on its own, once its inputs exist
Rscript R/tests/runTests.R                            # R unit tests
Rscript r_analysis/render_all.R                       # knit all R Markdown reports, from this folder
python -m pytest                                      # Python tests (also runs the R tests)
```

Stages: `ingest → clean → external → eda → segmentation → customerModels → productModels → geographicModels → enrichment → opportunities → experiments → generalization → export → reports`. Each stage writes its outputs and a metrics JSON. `outputs/metrics/pipelineRunHistory.json` logs every run with its timings.

### What the R code does

`R/` is the training and evaluation pipeline; see [R/README.md](R/README.md) for what each script fits. The R Markdown reports read the model results in `outputs/` and the inputs in `data/features/r/`, and refit the core course methods step by step:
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
- **Windows ARM64:** there is no `pyarrow` build for it, so Python data frames are stored as pickles. R runs as the standard x64 build.
- **Saved models:** every model is an `.rds` file in `outputs/models/`; `R/tests/test-models.R` reloads each one in a fresh session.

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
