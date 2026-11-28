# Terrata Business Intelligence Engine

An explainable business-opportunity engine built on the **Online Retail II** dataset (UCI #502), restated in **US dollars** at invoice-day exchange rates, with **World Bank** and **UN Comtrade** context plus a high-frequency enrichment layer: **FRED** and **ECB** daily exchange rates, **Nager.Date** public holidays, **Open-Meteo** daily weather, **OECD** consumer confidence, and a semantic model of product names. CSP 571 / DS 451 (Data Preparation & Analysis, Illinois Institute of Technology) final project, and the analytical foundation for later integration into **Terrata**, a location-aware intelligence application.

**Research question:** can customer purchasing behaviour, product relationships, and external geographic-economic data identify actionable business opportunities more effectively than traditional descriptive analytics and customer segmentation?

The engine produces ranked customer, product, and market opportunities. Each has a decomposed 0-100 priority score, a predicted outcome with an interval where a model supports one, the evidence behind it, a confidence label, uncertainty, limitations, and a suggested action, served through a versioned REST API and an interactive dashboard.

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

## Repository layout

```
config/             datasets.yaml, models.yaml (windows, grids, weights, seed 571), experiments.yaml
data/               raw/ (workbook untouched; olist/ and cdnow/ downloads, git-ignored), interim/, processed/, features/, external/ (cached API responses)
src/opportunityEngine/
  data/             ingest, cleaning, validation, profiling, countries, productCategories, externalSources
  features/         customerFeatures, targets, snapshots, countryContext, marketFeatures
  analysis/         edaRevenue, edaCustomers, edaProducts, edaGeography, edaTime, statisticalTests
  models/           baselines/rfm, segmentation, repeatPurchase, customerValue (+ survival),
                    recommendations (affinity, recommenders, reranker), geographic, opportunityRanking
  enrichment/       fxIntelligence, calendarIntelligence, weatherIntelligence, productSemantics, demandNowcast, marketPlaybook
  evaluation/       metrics, ols, experiments (A-E)
  generalization/   sources (World Bank for every country, UK exports, Olist, CDNOW, IBGE), countryTransfer, businessTransfer, generalizationStudy
  explainability/   evidence, confidence, pseudonyms
  visualization/    theme, figure export with captions, maps
  export/           schemas (versioned contracts), apiExport, rExport
  reporting/        component and final reports generated from outputs
  pipeline.py       one command for everything
r_analysis/         R Markdown reports 01-10 (rendered .md + figures) and render_all.R
dashboard/backend   FastAPI REST API (reads outputs/api only)
dashboard/frontend  React + TypeScript dashboard (Plotly, MapLibre)
outputs/            figures (PNG + SVG + figureCatalog.json), tables, metrics, models, predictions, recommendations, api
experiments/        saved configuration and results of experiments A-E
reports/            15 component reports + final_report.md
presentation/       outline, chart selection, speaker notes
docs/               architecture, data_sources, terrata_integration
notebooks/          read-only walkthrough of the outputs
tests/              pytest suite (cleaning, features, targets, splits, leakage, models, ranking, API, schemas)
```

## Setup

Python 3.11+ (developed on 3.12, Windows ARM64) and Node 18+.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt     # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pip install --no-deps -e .
```

The workbook is extracted from the course archive on first run; its path is `onlineRetail.archivePath` in `config/datasets.yaml`. World Bank and Comtrade responses are cached in `data/external/`, so reruns work offline. Deleting `data/external/comtradeImports.json` forces a refetch; the free Comtrade preview has a call quota, and the collector resumes from its cache if interrupted.

## Run

```bash
python -m opportunityEngine.pipeline                  # full pipeline (~12 minutes)
python -m opportunityEngine.pipeline --list           # stages
python -m opportunityEngine.pipeline --stage eda      # one stage (inputs must exist)
python -m opportunityEngine.pipeline --from models    # a stage and everything after it
python -m opportunityEngine.models.repeatPurchase.repeatPurchase   # any analysis on its own
python -m pytest                                      # tests
```

Stages: `ingest -> clean -> external -> eda -> segmentation -> customerModels -> productModels -> geographicModels -> enrichment -> opportunities -> experiments -> export -> reports`. Each writes its outputs and a metrics JSON; `outputs/metrics/pipelineRunHistory.json` records every run with timings.

### R Markdown reports

Nine R Markdown reports in `r_analysis/` cover the whole analysis, from the raw data profile to the opportunity engine, with charts and written interpretation. Each `.Rmd` knits to a GitHub-readable `.md` with its figures in `<report>_files/`, so the rendered results can be read directly on GitHub. They read the pipeline outputs in `outputs/` and the R inputs in `data/features/r/` (written by the Python pipeline with identical definitions), and refit the course methods in R: OLS, logistic regression with ridge and lasso, PCA, K-Means, Gaussian mixtures, hypothesis tests, Kaplan-Meier, and Cox models.

```bash
Rscript r_analysis/render_all.R   # from the repository root, after the Python pipeline; needs pandoc
```

## Dashboard

```bash
cd dashboard/frontend && npm install && npm run build && cd ../..
python -m uvicorn app:app --app-dir dashboard/backend --port 8571
# open http://127.0.0.1:8571
```

For frontend development: run the API as above, then `npm run dev` in `dashboard/frontend` (port 5571, proxies `/api` and `/figures`).

Pages: Overview, Opportunity Explorer, Customer Intelligence, Product Intelligence, Global Markets (MapLibre choropleth with country profiles), Model Lab, Research Findings.

## API

`GET /api/opportunities` (filters: `type`, `category`, `countryCode`, `confidence`, `evidenceType`, `minScore`, `q`, `limit`, `offset`), `/api/opportunities/{id}`, `/api/markets`, `/api/markets/{countryCode}`, `/api/markets/geojson`, `/api/customers/{customerRef}/insights`, `/api/products/{productId}/opportunities`, `/api/models/performance`, plus `/api/overview`, `/api/segments`, `/api/research`, `/api/figures`, `/api/meta`. Responses use `{data, meta}`; errors use `{error: {code, message}}`. Interactive docs at `/docs`. Contracts: `src/opportunityEngine/export/schemas.py` (schema 1.0.0). Integration plan: `docs/terrata_integration.md`.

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
| — | [Final CSP 571 / DS 451 report](reports/final_report.md) · [Presentation](presentation/presentation_outline.md) |

Reports are regenerated by the `reports` stage from the metrics files, so their numbers always match the latest run.

## Reproducibility

Seed 571 everywhere; configurations in `config/`; dataset versions in `config/datasets.yaml`; serialized models in `outputs/models/`; experiment records in `experiments/`; exact package versions in `requirements.txt`. Platform note: Windows ARM64 has no wheels for `pyarrow` or `statsmodels`, so data frames are stored as pickles and OLS inference is implemented in `evaluation/ols.py` (cross-checked by the R scripts).

## Data and licences

Online Retail II and World Bank WDI: CC BY 4.0. Generalization study: Olist public dataset (CC BY-NC-SA 4.0, downloaded from github.com/olist/work-at-olist-data), CDNOW sample (Fader and Hardie, brucehardie.com), IBGE SIDRA tables 6579 and 5938, mledoze/countries (ODbL), UN Comtrade UK exports. UN Comtrade: public preview API under UN Comtrade terms. FRED: public domain. ECB reference rates and OECD data: free reuse with attribution. Nager.Date: MIT. Open-Meteo: CC BY 4.0. Natural Earth: public domain. Customer IDs are pseudonymized in all exports. Terrata itself was read for reference only and was not modified.
