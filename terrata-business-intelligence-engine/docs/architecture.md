# Architecture

## Research questions
**Main question:** can customer purchasing behaviour, product relationships, and external geographic-economic data identify actionable business opportunities more effectively than traditional descriptive analytics and customer segmentation?

Operational questions and where they are answered:

| Question | Component | Report |
|---|---|---|
| Which customers are most likely to purchase again? | repeat-purchase models | 5 |
| Which high-value customers may need retention effort? | retention opportunities (value at risk) | 10 |
| Which products should be recommended to which customers? | recommenders + reranker | 7 |
| Which segments present growth opportunities? | segmentation, segment product demand | 4, 10 |
| Which countries show promising demand? | market panel, forecasts, country-category screen | 8 |
| Does external economic context improve predictions? | Experiments C-D, market ablation | 9 |
| Which opportunities should be prioritized, and on what evidence? | Opportunity Engine | 10 |

## Layers

```
data/raw (xlsx, untouched)
   └─ data/ingest.py ─────────────► data/interim/rawTransactions.pkl
        └─ data/cleaning.py ──────► data/processed/{salesLines, customerOrders, returnLines, feeLines}
             ├─ data/validation.py (21 checks)      data/profiling.py (quality figures)
             └─ data/externalSources.py ─► data/external/{worldBank, comtrade} (cached JSON + tidy tables)
                  └─ features/countryContext.py (lagged country-year context)
features/customerFeatures.py + targets.py + snapshots.py ─► leakage-safe customer snapshots
features/marketFeatures.py ─► country-quarter panel
analysis/eda*.py, statisticalTests.py ─► figures, tables, metrics
rModels.py writes each model stage's inputs to data/features/r/ and runs its R script:
  R/segmentation.R            R/repeatPurchase.R          R/customerValue.R        R/survival.R
  R/recommendations.R         R/marketModels.R            R/demandNowcast.R        R/experiments.R
  R/generalization.R          (shared metrics, bootstrap, OLS: R/common.R; unit tests: R/tests/)
     └─► outputs/models/*.rds, outputs/metrics/*.json, outputs/tables/*.csv, outputs/r/<task>/ (predictions, plot data)
models/ (Python) reads the R results, draws figures, and assembles opportunities:
  baselines/rfm.py            segmentation/segmentation.py   repeatPurchase/   customerValue/{customerValue, survival}.py
  recommendations/recommendationEngine.py   geographic/marketModels.py   opportunityRanking/opportunityEngine.py
evaluation/experiments.py      explainability/evidence.py
export/{schemas, apiExport, rExport}.py ─► outputs/api/*.json (versioned contracts)
reporting/ ─► reports/*.md
dashboard/backend (FastAPI, reads outputs/api only) ◄── dashboard/frontend (React + TS, Plotly, MapLibre)
r_analysis/*.Rmd (reads outputs/ and data/features/r/*.csv, knits to .md reports with figures)
```

## Principles
- **Raw data preserved.** Every stage writes new files; the workbook and interim copy are never modified.
- **Leakage prevention.** Features use rows strictly before a cutoff; targets strictly after; only fully observed windows are labelled; split windows never overlap (tests enforce this).
- **Configuration over code.** Windows, grids, weights, and thresholds live in `config/*.yaml`, read by both the Python and the R code; seed 571.
- **One job per language.** Python prepares data and serves results; every model is trained and evaluated in R, and saved as `.rds`.
- **Explainability.** Scores expose their components; explanations are built only from attached evidence; confidence uses weighted factors.
- **Decoupled serving.** The API reads exported JSON, so the dashboard and Terrata never import modeling code.
- **Honest reporting.** Reports are generated from metrics files, so text and numbers come from the same run.

## Terrata principles reused
Source collectors with `collect / normalize / healthCheck` (from `DataCollector.ts`); documented scoring weights (`prioritization.ts`, `relevanceScoring.ts`); confidence breakdowns and evidence items (`types/events.ts`); `{data, meta}` / `{error}` envelopes (`types/api.ts`); GeoJSON `[lng, lat]` points and map layers (`types/map.ts`, `LayerDock.tsx`); time-window metadata for timeline filtering (`TimelineBar.tsx`). See `docs/terrata_integration.md`.
