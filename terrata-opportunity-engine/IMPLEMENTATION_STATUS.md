# Implementation status

Last updated: 2026-11-10.

## Completed

| Phase | Status | Verification |
|---|---|---|
| 1. Inspection | Done. Online Retail II workbook (2 sheets, 1,067,371 rows, 2009-12-01 to 2011-12-09), Terrata snapshot (all 16 referenced paths exist), and syllabus (ISLR Ch. 1-13 topics) reviewed. | `outputs/metrics/rawSchema.json`, `docs/terrata_integration.md` §1, `docs/architecture.md` |
| 2. Data engineering | Done. Ingestion, 10-step logged cleaning, 21 validation checks, World Bank and UN Comtrade collectors with resumable caches, lagged country context, leakage-safe snapshots. | `reports/01`, `reports/02`, `docs/data_sources.md`, tests |
| 3. EDA | Done. Five analysis modules plus six hypothesis tests with Holm/BH correction; every figure registered with interpretation. | `reports/03_eda.md`, `outputs/figures/figureCatalog.json` |
| 4. Customer models | Done. RFM, PCA, K-Means, GMM; repeat purchase (8 models incl. SVM); customer value (6 models); Kaplan-Meier, log-rank, Cox. | `reports/04-06` |
| 5. Product models | Done. Association rules, popularity, item-item CF, SVD, rank fusion, learned reranker; temporal evaluation; cold start. | `reports/07` |
| 6. Geographic models | Done. Country-quarter panel, 5 model families x 4 feature sets + seasonal-naive baseline, gravity OLS, market PCA/K-Means, forecasts, country-category screen. | `reports/08`, `reports/09` |
| 7. Opportunity Engine | Done. 8 opportunity types, decomposed scores, confidence, evidence, backtest vs RFM/spend/recency, sensitivity analysis, retention backtest. | `reports/10` |
| 8. Dashboard | Done. FastAPI backend + React/TypeScript frontend (7 pages, Plotly, MapLibre). Type-checked, built, endpoints smoke-tested, pages screenshot-verified in headless Edge. | `dashboard/` |
| 9. Documentation | Done. 13 component reports, final CSP 571 / DS 451 report, presentation outline with speaker notes, README; all generated from pipeline outputs. | `reports/`, `presentation/` |
| 10. Integration readiness | Done. Versioned pydantic contracts, export adapter, REST API, pseudonymization, schema/API tests, Terrata integration guide. | `export/schemas.py`, `tests/test_models_and_api.py` |

Full pipeline: `python -m opportunityEngine.pipeline` completed all 22 steps in 691 s (log: `outputs/metrics/pipeline_full_run.log`); later fixes were applied with `--stage customerModels` and `--from opportunities` (log: `outputs/metrics/pipeline_rerun.log`). Runs are recorded in `outputs/metrics/pipelineRunHistory.json`. Test suite: `python -m pytest` — 43 passed.

## Issues found and fixed during implementation
- Sheet overlap (22,523 identical December 2010 rows) verified and removed.
- Reversed purchases were removed from sales but their cancellations stayed in returns, inflating December 2011 return rates; both sides are now removed together.
- Customer-value validation labels (2011-05-01 + 90 days) overlapped the first test cutoff; validation cutoffs moved to 2011-03/04. Caught by `test_chronological_splits_do_not_overlap`.
- Models pickled while a module ran as `__main__` could not be loaded elsewhere; every module now runs through its canonical import path, and a test loads every serialized model.
- Duan smearing exploded for log-target value models on the zero-inflated target; replaced by a ratio-of-means calibration with a log-scale cap.
- Plain MAE favoured the persistence baseline; the production value model is chosen by value-weighted MAE (documented).
- UN Comtrade preview quota was exhausted mid-download; the collector now batches ~21 reporters per request (8 calls instead of ~156) and caches each batch.

## Open issues
- **R scripts not executed.** R is not installed and the winget package has no per-user installer (system install needs administrator rights). Scripts are complete; run `Rscript r_analysis/run_all.R` after installing R 4.x. Results will land in `outputs/r/`.
- Comtrade data come from the free preview API (published series, possibly revised after 2011).
- The pseudonym salt is a repository constant; a production deployment must use a secret salt.
- The frontend bundle is large (~5.7 MB, mostly Plotly); code-splitting per page would reduce it.

## Remaining work (optional extensions)
- Execute and record the R replications (above).
- Additional backtest cutoffs for the opportunity ranking (currently one, 2011-09-01).
- Monthly rather than quarterly market panel if more countries or years become available.
