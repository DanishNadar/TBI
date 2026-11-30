# Project status

Last updated: 2026-11-30.

## What's done

| Part | What I built | Where to look |
|---|---|---|
| 1. Data inspection | Read through the Online Retail II workbook (2 sheets, 1,067,371 rows, 2009-12-01 to 2011-12-09) and mapped the course topics (ISLR chapters 1-13) to the methods I planned to use. | `outputs/metrics/rawSchema.json`, `docs/architecture.md` |
| 2. Data engineering | Ingestion, 10 logged cleaning rules, 21 validation checks, World Bank and UN Comtrade collectors with caches that resume if interrupted, lagged country context, and customer snapshots that can't leak future data. | `reports/01`, `reports/02`, `docs/data_sources.md`, tests |
| 3. EDA | Five analysis modules and six hypothesis tests with Holm and Benjamini-Hochberg correction. Every figure is logged with its interpretation. | `reports/03_eda.md`, `outputs/figures/figureCatalog.json` |
| 4. Customer models | RFM, PCA, K-Means, and GMM. Repeat purchase with 8 models, including SVM. Customer value with 6 models. Kaplan-Meier, log-rank, and Cox. | `reports/04-06`, `r_analysis/03-05` |
| 5. Product models | Association rules, popularity, item-item CF, SVD, rank fusion, and a learned reranker, all evaluated on a later time period, plus cold start. | `reports/07`, `r_analysis/06` |
| 6. Geographic models | Country-quarter panel with 5 model families × 4 feature sets against a seasonal-naive baseline, gravity OLS, market PCA and K-Means, forecasts, and a country-category screen. | `reports/08`, `reports/09`, `r_analysis/07` |
| 7. Opportunity engine | 8 opportunity types with decomposed scores, confidence, and evidence. Backtested against RFM, spend, and recency, with sensitivity analysis and a retention backtest. | `reports/10`, `r_analysis/09` |
| 8. Daily enrichment | Daily exchange rates, holiday calendars, weather, consumer confidence, product semantics, and a daily nowcast. | `reports/14`, `r_analysis/08` |
| 9. Generalization | Market presence for 208 World Bank countries (repeated CV, six theory blocks). Leave-one-country-out size and behaviour models. Scores for 170 countries outside the data, checked against UK export flows. A UK-only customer model tested on export customers. Transfer to Olist (Brazil) and CDNOW (US). Gravity across 27 Brazilian states. Cross-catalogue semantics with a hand audit. | `reports/15`, `r_analysis/10`, `tests/test_generalization.py` |
| 10. R Markdown reports | Ten knitted reports that refit and evaluate the course models in R. | `r_analysis/` |
| 11. API and dashboard | Versioned pydantic contracts, an export adapter, a REST API with pseudonymized customer IDs, and a React dashboard. | `export/schemas.py`, `dashboard/`, `tests/test_models_and_api.py` |
| 12. Documentation | 15 component reports and the final report, all generated from pipeline outputs. | `reports/` |

The full pipeline (`python -m opportunityEngine.pipeline`) runs in about 12 minutes, and every run is logged in `outputs/metrics/pipelineRunHistory.json`. All 53 tests pass with `python -m pytest`.

## Problems I found and fixed

- **Overlapping sheets:** the two workbook sheets overlap. 22,523 identical December 2010 rows appear in both, so I removed the second copy.
- **Reversed purchases:** these were taken out of sales, but their cancellations stayed in returns, which inflated December 2011 return rates. Both sides are now removed together.
- **Overlapping validation window:** the customer-value validation labels (2011-05-01 + 90 days) overlapped the first test cutoff, so I moved the validation cutoffs to March and April 2011. `test_chronological_splits_do_not_overlap` caught this.
- **Models that wouldn't load:** a model pickled while its module ran as `__main__` couldn't be loaded anywhere else. Every module now runs through its package import path, and a test loads every saved model.
- **Exploding value predictions:** Duan smearing blew up for the log-target value models, because most customers spend zero. I replaced it with a ratio-of-means calibration, capped on the log scale.
- **Choosing the value model:** plain MAE favoured the "same as last quarter" baseline, because most customers spend nothing. The value model is now chosen by value-weighted MAE.
- **Hong Kong and Bermuda:** both have sales but no identified customers, so the generalization study first labelled them as never served. A country now counts as served if it has any sales line.
- **Stalled generalization run:** parallel random forests (`n_jobs=-1`) hung it for hours on Windows ARM64. It now runs single-threaded in about 12 minutes.
- **Comtrade quota:** the free UN Comtrade quota ran out partway through the download. The collector now requests about 21 reporters per call (8 calls instead of about 156) and caches each batch.

## Known limitations

- Comtrade figures come from the free preview API, so they are published series that may have been revised after 2011.
- The pseudonym salt is a constant in the repository. A real deployment would need a secret salt.
- The dashboard bundle is large (about 5.7 MB, mostly Plotly). Splitting the code by page would shrink it.

## Next steps

- **Product semantics:** keyword and stem matching didn't carry across catalogues. A shared product ontology or multilingual text embeddings would be needed.
- **Unseen countries:** their scores can only really be validated by selling there, with a controlled market-entry test.
- **Opportunity backtest:** it uses one cutoff (2011-09-01), and more cutoffs would make the comparison stronger.
- **Market panel:** a monthly panel instead of a quarterly one, if more countries or years of data become available.
