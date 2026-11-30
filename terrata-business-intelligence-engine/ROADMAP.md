# Roadmap

## Built so far

| Area | What exists | Where |
|---|---|---|
| Data preparation | Ingestion of both workbook sheets, 10 logged cleaning rules, 21 validation checks, currency restatement in US dollars, leakage-safe customer snapshots | `src/opportunityEngine/data/`, `features/`, `reports/01-02` |
| Outside data | World Bank and UN Comtrade collectors with resumable caches, daily exchange rates, public holidays, daily weather, consumer confidence | `src/opportunityEngine/data/`, `docs/data_sources.md` |
| Exploratory analysis | Revenue, customer, product, geography, and time analyses; six hypothesis tests with Holm and Benjamini-Hochberg correction | `reports/03_eda.md`, `r_analysis/02` |
| Models (R) | Segmentation, repeat purchase, customer value, survival, recommendations, country demand, daily nowcast, experiments A-D, generalization tests | `R/`, `r_analysis/03-10` |
| Opportunity engine | 674 ranked opportunities with decomposed scores, evidence, confidence, and suggested actions; backtest against RFM, spend, and recency | `models/opportunityRanking/`, `reports/10` |
| Generalization | 208 World Bank countries, leave-one-country-out models, countries never served checked against UK exports, CDNOW and Olist, Brazilian states | `R/generalization.R`, `reports/15` |
| Serving | Versioned JSON contracts, REST API, React dashboard, interactive presentation | `export/`, `dashboard/`, `../deck/` |

## Problems I ran into and how I fixed them

- **Overlapping sheets:** 22,523 December 2010 rows appear in both workbook sheets; the second copy is removed.
- **Reversed purchases:** taking them out of sales but leaving their cancellations in returns inflated December 2011 return rates, so both sides are removed together.
- **Overlapping windows:** the customer-value validation labels overlapped the first test cutoff, so the validation cutoffs moved to March and April 2011. A test now checks that split windows never overlap.
- **Choosing the value model:** plain MAE favours the "same as last quarter" baseline because most customers spend nothing, so the value model is chosen by value-weighted error on the validation window.
- **Hong Kong and Bermuda:** they have sales but no identified customers, so they first looked like countries the retailer never served. A country now counts as served if it has any sales line.
- **Comtrade quota:** the free API quota ran out mid-download, so the collector now asks for about 21 reporters per call and caches each batch.
- **Dates in R:** purchase times are POSIXct, whose arithmetic is in seconds, so a 90-day window first came out as 90 seconds. An R unit test now checks the popularity window.

## Known limitations

- Comtrade figures come from the free preview API and may have been revised since 2011.
- The pseudonym salt is a constant in the repository; a real deployment needs a secret one.
- The dashboard bundle is large (about 5.7 MB, mostly Plotly) and would benefit from splitting by page.
- On the customer-value test window, the last-quarter baseline has lower average error than every model; the models only win at ranking the top spenders.

## Next

- **Terrata integration:** serve the opportunity contracts to the Terrata map interface and make the pipeline run end to end on a schedule.
- **More businesses:** bring in other businesses' sales through APIs and scraping, so the models are tested on more than one retailer.
- **Product meaning:** keyword and stem matching did not carry across catalogues; a shared product taxonomy or text embeddings are needed.
- **Live local context:** daily weather, events, and news, since day-level context helped where annual data did not.
- **Real experiments:** validate unseen-country scores and the opportunity ranking with controlled tests instead of backtests.
- **Customer value:** try a two-part model (chance of ordering times spend if ordering) to beat the baseline on average error.
- **Market panel:** move to monthly periods if more countries or years of data become available.
