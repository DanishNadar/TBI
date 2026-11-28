# Final CSP 571 / DS 451 research report and presentation materials, rendered from pipeline outputs.

from __future__ import annotations

import pandas as pd

from opportunityEngine.config import REPO_ROOT, loadConfig, loadJson
from opportunityEngine.reporting.common import figure, metrics, pct, readTable, table, usd, write


def collect() -> dict:
    names = ["cleaningSummary", "rawProfile", "edaRevenue", "edaCustomers", "edaProducts", "edaGeography", "segmentation", "repeatPurchase", "customerValue",
             "survival", "recommendations", "geographic", "opportunityEngine", "experiments", "externalDataCoverage"]
    data = {name: metrics(name) for name in names}
    data["repeatTable"] = readTable("pred_model_comparison")
    data["valueTable"] = readTable("value_model_comparison")
    data["recTable"] = readTable("rec_model_comparison")
    data["geoTable"] = readTable("geo_external_ablation")
    data["tests"] = readTable("stats_hypothesis_tests")
    data["experimentTable"] = pd.DataFrame(data["experiments"]["customerAblation"])
    data["engineTable"] = pd.DataFrame(data["opportunityEngine"]["rankingComparison"])
    data["opportunities"] = loadJson("api", "opportunities")
    return data


def headline(data: dict) -> dict:
    repeat = data["repeatTable"].set_index("model")
    bestRepeat = repeat.loc[data["repeatPurchase"]["bestModel"]]
    rec = data["recTable"].set_index("method")
    engine = data["engineTable"]
    test = data["opportunityEngine"]["engineVsRfm"]
    experiments = data["experimentTable"]
    gainB = experiments.loc[(experiments["experiment"] == "B") & (experiments["task"] == "repeatPurchase"), "deltaPrimary"].mean()
    gainC = experiments.loc[(experiments["experiment"] == "C") & (experiments["task"] == "repeatPurchase"), "deltaPrimary"].mean()
    gainD = experiments.loc[(experiments["experiment"] == "D") & (experiments["task"] == "repeatPurchase"), "deltaPrimary"].mean()
    repeatRows = experiments.loc[experiments["task"] == "repeatPurchase"]
    bSignificant = bool((repeatRows.loc[repeatRows["experiment"] == "B", "deltaCiLow"] > 0).all())
    externalHelps = bool((repeatRows.loc[repeatRows["experiment"].isin(["C", "D"]), "deltaCiLow"] > 0).any())
    marketHelps = bool((data["geoTable"].loc[data["geoTable"]["featureSet"].isin(["transactionWorldBank", "transactionComtrade", "combined"]), "diffCiHigh"] < 0).any())
    return {"bSignificant": bSignificant, "externalHelps": externalHelps, "marketHelps": marketHelps, "bestRepeat": bestRepeat, "rfmRepeat": repeat.loc["rfmRule"], "reranker": rec.loc["reranker"], "popularity": rec.loc["popularity"],
            "engine": engine.iloc[0], "rfm": engine.iloc[1], "test": test, "gainB": gainB, "gainC": gainC, "gainD": gainD}


def finalReport(data: dict) -> None:
    h = headline(data)
    clean, raw = data["cleaningSummary"], data["rawProfile"]
    revenue, customers, geography = data["edaRevenue"], data["edaCustomers"], data["edaGeography"]
    seg, value, survival, recs, geo = data["segmentation"], data["customerValue"], data["survival"], data["recommendations"], data["geographic"]
    k = h["test"]["k"]
    valueBest = data["valueTable"].set_index("model").loc[value["bestModel"]]
    valueBase = data["valueTable"].set_index("model").loc["historicalBaseline"]
    gravity = geo["gravity"]["gravity"]
    retention = data["opportunityEngine"]["retentionBacktest"]
    counts = pd.Series([item["type"] for item in data["opportunities"]]).value_counts()
    ukRows = {row["key"]: row for row in metrics("enrichmentNowcast")["uk"]["evaluation"]["rows"]}
    ukC, ukW = ukRows["calendar"], ukRows["weather"]
    fxBridge = metrics("enrichmentFx")["bridge"]
    text = f"""
# Terrata Business Intelligence Engine: from transactions to explainable business opportunities

*CSP 571 / DS 451 Data Preparation & Analysis, Illinois Institute of Technology, Fall 2026. Final project report. All numbers in this report are generated from the pipeline outputs (`python -m opportunityEngine.reporting.finalReport`).*

## Abstract
Using 1.07 million transaction lines from a UK online giftware wholesaler (Online Retail II, December 2009 to December 2011), restated in US dollars at invoice-day exchange rates and enriched with World Bank indicators, UN Comtrade trade flows, daily exchange rates, public-holiday calendars, daily weather, and monthly consumer confidence, we test whether customer behaviour, product relationships, and geographic-economic context identify actionable opportunities better than descriptive analytics and RFM segmentation. A gradient-boosting repeat-purchase model reaches test ROC-AUC {h['bestRepeat']['rocAuc']:.3f} (RFM rule {h['rfmRepeat']['rocAuc']:.3f}); a learned cross-sell reranker finds a future new purchase in the top 10 for {pct(h['reranker']['hitRateAt10'], 0)} of customers (popularity {pct(h['popularity']['hitRateAt10'], 0)}); and a combined opportunity ranking captures {pct(h['engine'][f'revenueCaptureAt{k}'])} of next-quarter revenue among its top {k} customers versus {pct(h['rfm'][f'revenueCaptureAt{k}'])} for RFM ({h['test']['difference'] * 100:+.1f} points, 95% CI {h['test']['ciLow'] * 100:+.1f} to {h['test']['ciHigh'] * 100:+.1f}). {'External economic and trade context did **not** improve predictions at customer or market level.' if not (h['externalHelps'] or h['marketHelps']) else 'External context improved some predictions (see section 13).'} Day-level context does help: holiday calendars and weather cut daily UK order-forecast error by {-ukW['diffVsCalendar'] / ukC['mae']:.0%} against a calendar-only model. The engine outputs {len(data['opportunities'])} ranked, evidence-backed opportunities through a versioned API designed for later integration into Terrata.

## 1. Introduction
Retail analytics usually answers *what happened*: revenue by month, top products, best customers. Decisions need *what to do next*: who will buy again, who is slipping away, what to offer, and which markets to develop. This project builds an **Opportunity Engine** that turns transactions and context into ranked opportunities, each with a score decomposition, predicted outcome, evidence, uncertainty, and limitations. It is also the analytical foundation for **Terrata**, a location-aware intelligence application whose evidence, confidence, and map-layer conventions the engine adopts.

## 2. Business problem
A wholesaler with {clean['customers']:,} identified customers, {clean['products']:,} products, and buyers in {clean['countries']} countries has limited account-management capacity. Revenue is concentrated (top 10% of customers = {pct(revenue['concentration']['customerTop10Share'], 0)} of identified revenue) and seasonal (peak {revenue['peakMonth'][:7]}). The business needs to decide whom to contact, what to recommend, and where to expand, and to understand why each recommendation is made.

## 3. Research question and hypotheses
**Can customer purchasing behaviour, product relationships, and external geographic-economic data identify actionable business opportunities more effectively than traditional descriptive analytics and customer segmentation?**

| ID | Hypothesis | Verdict |
|---|---|---|
| A | RFM alone ranks customers better than chance. | Supported (PR-AUC {data['experimentTable'].query("experiment == 'A' and task == 'repeatPurchase'")['prAuc'].max():.3f} vs base rate {data['repeatPurchase']['positiveRates']['test']:.3f}). |
| B | Behavioural features improve on RFM. | {'Supported' if h['bSignificant'] else 'Not clearly supported'} (mean ΔPR-AUC {h['gainB']:+.3f}{', every CI excludes 0' if h['bSignificant'] else ''}). |
| C | Country economic context improves on B. | Not supported (mean ΔPR-AUC {h['gainC']:+.4f}). |
| D | Trade enrichment improves on C. | Not supported (mean ΔPR-AUC {h['gainD']:+.4f}). |
| E | The combined opportunity ranking beats RFM, spend, and recency rankings. | Partly supported: better purchase precision at every list size and more revenue from top-250 onward; not at top-100, and predicted spend alone captures slightly more revenue. |

## 4. Data sources
- **Online Retail II** (UCI #502, CC BY 4.0): {raw['rows']:,} rows in two sheets, eight fields (invoice, stock code, description, quantity, invoice date, price, customer ID, country).
- **World Bank WDI** (CC BY 4.0): GDP per capita (current and PPP), population, household consumption per capita, internet users, GDP growth; 2008-2011; lagged one year.
- **UN Comtrade** (public preview API): imports from the UK and from the world for 10 HS chapters mapped to the retailer's categories plus totals; {data['externalDataCoverage']['comtrade']['reportersWithData']} reporters, 2008-2011; lagged one year.
- **FRED DEXUSUK** (daily USD per GBP) converts every price to US dollars at its invoice date; **ECB euro reference rates** give each market's currency per pound.
- **Nager.Date** public holidays for {metrics('enrichmentCalendar')['holidayMarkets']} markets, **Open-Meteo** ERA5 daily weather at each market's label point, **OECD** monthly consumer confidence (report 14).
- **Natural Earth** 1:110m country polygons (public domain) for maps.
Details, licensing, coverage, join keys, and limitations: `docs/data_sources.md`.

## 5. Data preparation
Raw rows are preserved; ten logged rules produce {clean['salesLines']:,} merchandise sales lines, {clean['returnLines']:,} return lines, and {clean['orders']:,} customer orders (report 2). Key decisions: removing the {int(readTable('cleaning_log').set_index('step').loc['sheet_overlap', 'rowsAffected']):,}-row December 2010 sheet overlap after verifying identity; separating cancellations into a returns table; dropping fees and postage; matching exact order reversals (including the 80,995-unit error) one-to-one; canonical descriptions; ISO country codes; and keeping anonymous lines for revenue but not for customer models. {sum(item['passed'] for item in loadJson('metrics', 'dataValidation'))} automated validation checks pass.

{figure('dq_cleaning_impact', '../outputs/figures')}

## 6. Exploratory data analysis
Revenue {usd(revenue['totalRevenue'])}; median order {usd(revenue['medianOrderValue'])}; {pct(customers['repeatCustomerShare'], 0)} of customers order more than once, with a median of {customers['medianIntervalDays']:.0f} days between order days; export markets ({pct(geography['exportRevenueShare'], 0)} of revenue) place larger orders. Strong autumn seasonality, weekday-only trading, and heavy concentration across customers and products (report 3).

{figure('rev_monthly_trend', '../outputs/figures')}
{figure('cust_cohort_retention', '../outputs/figures')}

## 7. Statistical methods
Descriptive statistics and distributions; Mann-Whitney, Kruskal-Wallis, chi-square, Spearman, and Welch tests with Holm and Benjamini-Hochberg corrections; bootstrap confidence intervals (customer- or country-clustered); Kaplan-Meier estimation, log-rank tests, and penalized Cox proportional hazards with Schoenfeld-residual checks; OLS with standard errors, VIFs, and residual diagnostics; PCA.

{table(data['tests'][['id', 'question', 'test', 'pHolm', 'effect']], {'pHolm': '{:.2e}'})}

## 8. Machine-learning models
| Task | Models | Report |
|---|---|---|
| Segmentation | RFM rules, PCA, K-Means, Gaussian mixtures | 4 |
| Repeat purchase (60 days) | RFM rule, logistic, ridge/lasso logistic, decision tree, random forest, gradient boosting, SVM | 5 |
| Customer value (90 days) | persistence baseline, linear, ridge, lasso, random forest, Poisson gradient boosting | 6 |
| Time to second order | Kaplan-Meier, log-rank, Cox PH | 6 |
| Cross-sell | popularity, association rules, item-item CF, SVD factorization, rank fusion, GBM reranker | 7 |
| Country demand | seasonal naive, multiple regression, ridge, lasso, random forest, GAM; PCA + K-Means for market clusters | 8 |

## 9. Experimental design
All supervised tasks use **time-based snapshots**: features from data strictly before a cutoff, outcomes strictly after, only cutoffs whose full outcome window is observed. Splits are chronological (train, validation, test); hyperparameters and thresholds are set on validation, final models are refit on train + validation and scored once on test. Tests in `tests/` enforce non-overlapping label windows and leakage-free features. Experiments A-D add one information block at a time on the same task, split, and models; Experiment E backtests the opportunity ranking at 2011-09-01. Configurations are saved in `config/` and `experiments/`; the seed is {loadConfig('models')['randomSeed']}.

## 10. Results
**Repeat purchase.** {h['bestRepeat']['label']}: ROC-AUC {h['bestRepeat']['rocAuc']:.3f} (95% CI {h['bestRepeat']['rocAucCiLow']:.3f}-{h['bestRepeat']['rocAucCiHigh']:.3f}), PR-AUC {h['bestRepeat']['prAuc']:.3f}, precision@100 {h['bestRepeat']['precisionAt100']:.2f}; RFM rule ROC-AUC {h['rfmRepeat']['rocAuc']:.3f}, PR-AUC {h['rfmRepeat']['prAuc']:.3f}, precision@100 {h['rfmRepeat']['precisionAt100']:.2f}.

{figure('pred_roc_pr_curves', '../outputs/figures')}

**Customer value.** {valueBest['label']} reduces value-weighted MAE from {usd(valueBase['valueWeightedMae'])} (last-quarter spend) to {usd(valueBest['valueWeightedMae'])} and raises top-decile revenue capture from {pct(valueBase['top10RevenueCapture'])} to {pct(valueBest['top10RevenueCapture'])}; plain MAE favours the baseline because most customers spend nothing in a quarter.

**Survival.** {pct(survival['kaplanMeier']['secondOrderWithin90Days'], 0)} of new customers order again within 90 days; median time to second order {survival['kaplanMeier']['overallMedianDays']:.0f} days; larger first orders return faster (log-rank p = {survival['kaplanMeier']['valueTercile']['pValue']:.1e}); Cox holdout concordance {survival['cox']['holdoutConcordance']:.3f}.

**Segmentation.** k = {seg['chosenK']} stable K-Means segments; silhouettes are low and segments overlap with RFM (ARI {seg['comparison'][0]['ariWithRfm']:.2f}).

**Recommendations.** Reranker hit rate@10 {pct(h['reranker']['hitRateAt10'])}, NDCG@10 {h['reranker']['ndcgAt10']:.3f} versus popularity {pct(h['popularity']['hitRateAt10'])} and {h['popularity']['ndcgAt10']:.3f}.

{figure('rec_model_comparison', '../outputs/figures')}

**Markets.** Best demand model {data['geoTable'].iloc[0]['label']} (test MAE {data['geoTable'].iloc[0]['maeLog']:.2f} log units vs {data['geoTable'].set_index('key').loc['historicalBaseline', 'maeLog']:.2f} for seasonal naive). Cross-country gravity regression: adjusted R² {gravity['adjRSquared']:.2f} (n = {gravity['n']}).

## 11. Model comparisons
Ensembles lead every supervised task but regularized linear models stay close and remain fully interpretable (report 11). Every learned model beats its traditional baseline on the business-relevant metric.

## 12. Business opportunities
The engine produced {len(data['opportunities'])} opportunities: {', '.join(f'{count} {kind.replace("_", " ")}' for kind, count in counts.items())}. Backtest at 2011-09-01:

{table(data['engineTable'][['strategy', 'revenueCaptureAt100', 'revenueCaptureAt250', 'revenueCaptureAt500', 'purchaseRateAt100', 'purchaseRateAt500']], {c: '{:.3f}' for c in ['revenueCaptureAt100', 'revenueCaptureAt250', 'revenueCaptureAt500', 'purchaseRateAt100', 'purchaseRateAt500']})}
Retention flags: {pct(retention['flaggedNoOrderRate60d'], 0)} of flagged high-value customers did not order in the next 60 days, versus {pct(retention['highValueNoOrderRate60d'], 0)} of high-value customers overall.

{figure('opp_backtest_rankings', '../outputs/figures')}
{figure('opp_score_decomposition', '../outputs/figures')}

## 13. External-data contribution
{figure('exp_feature_ablation', '../outputs/figures')}
Behaviour carries the signal. Annual national context, lagged one year and constant across most customers (the UK dominates), leaves repeat-purchase accuracy unchanged (mean ΔPR-AUC {h['gainC']:+.4f} for World Bank, {h['gainD']:+.4f} for Comtrade), raises customer-value error when World Bank features are added, and trade features only partly offset that; market-level differences are within noise (report 9). The engine therefore shows external indicators as labelled context and weights them at 10% of the market score.

Context that moves at the speed of ordering behaves differently (report 14). In a rolling-origin daily nowcast, holiday calendars and weather reduce UK order error from {ukC['mae']:.2f} to {ukW['mae']:.2f} orders per day ({ukW['diffVsCalendar']:+.2f}, 95% CI {ukW['diffCiLow']:+.2f} to {ukW['diffCiHigh']:+.2f}); exchange rates and consumer confidence add nothing on top. In US dollars, 2011 revenue grew {pct(fxBridge['growthUsd'])} but only {pct(fxBridge['growthConstantCurrency'])} at a constant exchange rate.

{figure('nowcast_feature_ablation', '../outputs/figures')}

## 14. Limitations
One B2B retailer over two years; country-level geography only; keyword product categories and approximate HS mapping; no margins; retrospective backtests at a single season; assumed uplift for value estimates (report 12).

## 15. Ethical considerations
Pseudonymous customer references and spend bands in every export; no re-identification; national indicators never attributed to individuals; low purchase probability never presented as churn; confidence and "unproven" labels prevent thin evidence from being over-read; models are for prioritizing helpful outreach, not for pricing or credit decisions (report 12).

## 16. Terrata application
The engine mirrors Terrata's data contracts (`{{data, meta}}` envelopes, `ConfidenceBreakdown`, evidence items, GeoJSON `[lng, lat]`, documented scoring weights as in `prioritization.ts`) and exposes `/api/opportunities`, `/api/markets`, `/api/customers/{{ref}}/insights`, `/api/products/{{id}}/opportunities`, and `/api/models/performance`. Terrata could add the markets as an `economic` map layer through a `DataCollector`, append market sections to location briefs, ground Ask Terrata answers in opportunity evidence, and raise subscription alerts when scores change (report 13, `docs/terrata_integration.md`).

## 17. Conclusion
Predictive models built on customer behaviour and product relationships produce measurably better targeting than RFM and bestseller lists, and a transparent combined score turns them into ranked, explainable opportunities. Geographic-economic context, at least at national resolution and annual frequency, does not improve these predictions; its value here is descriptive. The central result is that transactional data, modelled with leakage-safe temporal validation, can be converted into evidence-backed actions whose reasons, uncertainty, and limits are visible to the people who act on them.

## References
- Chen, D. (2019). Online Retail II [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D
- James, G., Witten, D., Hastie, T., & Tibshirani, R. (2023). *An Introduction to Statistical Learning* (2nd ed.). Springer.
- Wickham, H., & Grolemund, G. (2017). *R for Data Science*. O'Reilly.
- World Bank. World Development Indicators. https://api.worldbank.org/v2/ (CC BY 4.0).
- United Nations. UN Comtrade Database. https://comtradeplus.un.org/
- Natural Earth. 1:110m Cultural Vectors, Admin 0 Countries (public domain).
- Federal Reserve Bank of St. Louis. DEXUSUK, U.S. Dollars to U.K. Pound Sterling Spot Exchange Rate. FRED.
- European Central Bank. Euro foreign exchange reference rates.
- Nager.Date public holiday API. https://date.nager.at
- Zippenfenig, P. Open-Meteo historical weather API (ERA5). https://open-meteo.com (CC BY 4.0).
- OECD. Consumer confidence index (CCI). OECD Data Explorer.
- Agrawal, R., & Srikant, R. (1994). Fast algorithms for mining association rules. *VLDB*.
- Duan, N. (1983). Smearing estimate: a nonparametric retransformation method. *JASA*, 78(383).
- Cox, D. R. (1972). Regression models and life-tables. *JRSS B*, 34(2).
- Benjamini, Y., & Hochberg, Y. (1995). Controlling the false discovery rate. *JRSS B*, 57(1).
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2).
- Pedregosa, F., et al. (2011). Scikit-learn: Machine learning in Python. *JMLR*, 12.
- Davidson-Pilon, C. (2019). lifelines: survival analysis in Python. *JOSS*, 4(40).
- Servén, D., & Brummitt, C. (2018). pyGAM: Generalized additive models in Python.
"""
    write("final_report.md", text)


def presentation(data: dict) -> None:
    h = headline(data)
    k = h["test"]["k"]
    slides = [
        ("Title", "Terrata Business Intelligence Engine: from transactions to explainable business opportunities", [],
         "Introduce the question: can behaviour, product relationships, and context beat descriptive analytics? Name the data (Online Retail II, World Bank, UN Comtrade) and say every number shown comes from the reproducible pipeline."),
        ("The business problem", "A wholesaler with thousands of customers and limited account managers needs to know whom to call and what to offer.", ["rev_concentration_lorenz", "rev_monthly_trend"],
         f"Top 10% of customers produce {pct(data['edaRevenue']['concentration']['customerTop10Share'], 0)} of revenue; November is the peak. Descriptive charts show this but do not tell a manager what to do on Monday."),
        ("Data preparation", "Ten logged cleaning rules; raw data preserved; leakage-safe snapshots.", ["dq_cleaning_impact", "dq_missing_and_issues"],
         "Highlight the sheet overlap, cancellations kept as returns, matched order reversals, and keeping anonymous lines for revenue only. Mention automated validation."),
        ("Traditional analytics: RFM and segments", "RFM and K-Means describe who was valuable, and they largely agree.", ["seg_rfm_segments", "seg_pca_projection"],
         f"K-Means segments overlap with RFM (ARI {data['segmentation']['comparison'][0]['ariWithRfm']:.2f}); customers form a continuum. This is the baseline the engine must beat."),
        ("Who will buy again?", f"Gradient boosting: ROC-AUC {h['bestRepeat']['rocAuc']:.3f} vs {h['rfmRepeat']['rocAuc']:.3f} for the RFM rule.", ["pred_roc_pr_curves", "pred_calibration"],
         f"Precision among the top 100: {h['bestRepeat']['precisionAt100']:.2f} vs {h['rfmRepeat']['precisionAt100']:.2f}. Chronological splits, customer-clustered CIs. Low probability is not churn."),
        ("What should we offer?", f"Learned reranker hit rate@10 {pct(h['reranker']['hitRateAt10'], 0)} vs {pct(h['popularity']['hitRateAt10'], 0)} for bestsellers.", ["rec_model_comparison", "rec_top_rules"],
         "Evaluated on products new to each customer bought after the recommendation date. Rules give the 'because you bought' reason."),
        ("Where should we grow?", "Country demand is volatile; external data did not improve forecasts.", ["geo_choropleth_revenue", "geo_external_ablation"],
         "Show the map, then the ablation: be candid that World Bank and Comtrade context did not help, and explain why (UK dominance, annual national indicators)."),
        ("Experiments A-E", "Behaviour helps; national context does not; the combined ranking beats RFM.", ["exp_feature_ablation", "opp_backtest_rankings"],
         f"Experiment E: top-{k} revenue capture {pct(h['engine'][f'revenueCaptureAt{k}'])} vs {pct(h['rfm'][f'revenueCaptureAt{k}'])} for RFM ({h['test']['difference'] * 100:+.1f} points, CI {h['test']['ciLow'] * 100:+.1f} to {h['test']['ciHigh'] * 100:+.1f}). Mention the honest caveat at top-100."),
        ("The Opportunity Engine", "Each opportunity: score decomposition, predicted outcome, evidence, confidence, limitations, action.", ["opp_score_decomposition", "opp_sensitivity"],
         "Demo the dashboard Opportunity Explorer. Stress that scores are priority indices, not probabilities, and that rankings are stable to weight changes."),
        ("Terrata integration", "Versioned API mirroring Terrata's contracts; markets as an economic map layer.", ["opp_mix_and_markets"],
         "Show the Global Markets page (MapLibre) and the JSON for one opportunity. Explain the DataCollector integration path and privacy (pseudonyms, spend bands)."),
        ("Limitations and ethics", "One retailer, 2009-2011, country-level geography, retrospective backtests.", [],
         "Cover privacy, not using models for pricing/credit, and the null result on external data."),
        ("Conclusion", "Predictive, explainable opportunities beat descriptive segmentation; context is description, not prediction, here.", [],
         "Close on the research question and what Terrata gains: an API that turns data into evidence-backed actions."),
    ]
    lines = ["# Final presentation: outline, chart selection, and speaker notes", "",
             "*Audience: CSP 571 / DS 451 instructor and classmates. Target length 12-15 minutes plus a 3-minute dashboard demo. All figures are in `outputs/figures/`; numbers are generated from pipeline outputs.*", ""]
    for number, (title, message, figures, notes) in enumerate(slides, start=1):
        lines += [f"## Slide {number}: {title}", "", f"**Message:** {message}", ""]
        if figures:
            lines += ["**Charts:** " + ", ".join(f"`{name}.png`" for name in figures), ""]
            lines += [f"![{name}](../outputs/figures/{name}.png)" for name in figures] + [""]
        lines += [f"**Speaker notes:** {notes}", ""]
    lines += ["## Demo script (3 minutes)", "",
              "1. Start the API and dashboard (`README.md`, section *Dashboard*).",
              "2. Overview: KPIs and headline findings.",
              "3. Opportunity Explorer: filter to *customer retention*, open the top item, walk through the score decomposition, evidence, and limitations.",
              "4. Global Markets: switch the map metric to *Priority score*, click Germany, show forecast interval and context.",
              "5. Model Lab: Experiments A-D tab, then Research Findings for the hypothesis tests."]
    target = REPO_ROOT / "presentation" / "presentation_outline.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def updateReadme(data: dict) -> None:
    # Replace the README key-results block with numbers from this run.
    h = headline(data)
    k = h["test"]["k"]
    value = data["valueTable"].set_index("model")
    valueBest, valueBase = value.loc[data["customerValue"]["bestModel"]], value.loc["historicalBaseline"]
    geo = data["geoTable"]
    nowcast, fx = metrics("enrichmentNowcast"), metrics("enrichmentFx")
    ukRows = {row["key"]: row for row in nowcast["uk"]["evaluation"]["rows"]}
    ukCalendar, ukWeather = ukRows["calendar"], ukRows["weather"]
    bridge = fx["bridge"]
    steps = {step["key"]: step["value"] for step in bridge["steps"]}
    launched, discontinued = steps["launched"], steps["discontinued"]
    block = f"""## Key results (generated from the latest run)

| Question | Traditional baseline | Opportunity Engine component | Evidence |
|---|---|---|---|
| Who will order in the next 60 days? | RFM rule: ROC-AUC {h['rfmRepeat']['rocAuc']:.3f}, precision@100 {h['rfmRepeat']['precisionAt100']:.2f} | {h['bestRepeat']['label']}: ROC-AUC {h['bestRepeat']['rocAuc']:.3f}, precision@100 {h['bestRepeat']['precisionAt100']:.2f} | [report 5](reports/05_repeat_purchase.md) |
| Who will spend most next quarter? | Last-quarter spend: value-weighted MAE {usd(valueBase['valueWeightedMae'])}, top-decile capture {pct(valueBase['top10RevenueCapture'])} | {valueBest['label']}: {usd(valueBest['valueWeightedMae'])}, {pct(valueBest['top10RevenueCapture'])} | [report 6](reports/06_customer_value_survival.md) |
| What should we offer? | Bestsellers: hit rate@10 {pct(h['popularity']['hitRateAt10'])} | Learned reranker: {pct(h['reranker']['hitRateAt10'])} | [report 7](reports/07_product_intelligence.md) |
| Whom to contact first? (top {k}) | RFM score: {pct(h['rfm'][f'revenueCaptureAt{k}'])} of next-90-day revenue | Combined score: {pct(h['engine'][f'revenueCaptureAt{k}'])} ({h['test']['difference'] * 100:+.1f} pts, 95% CI {h['test']['ciLow'] * 100:+.1f} to {h['test']['ciHigh'] * 100:+.1f}) | [report 10](reports/10_opportunity_engine.md) |
| Does external context help? | Behaviour-only models | +World Bank ΔPR-AUC {h['gainC']:+.4f}; +Comtrade {h['gainD']:+.4f}; no reliable market-level gain (best: {geo.iloc[0]['label']}) | [report 9](reports/09_external_data_ablation.md) |
| Does high-frequency context help? (daily UK orders) | Calendar-only model: MAE {ukCalendar['mae']:.2f} orders/day | + holidays + weather: {ukWeather['mae']:.2f} ({ukWeather['diffVsCalendar']:+.2f}, 95% CI {ukWeather['diffCiLow']:+.2f} to {ukWeather['diffCiHigh']:+.2f}) | [report 14](reports/14_enrichment.md) |
| How much of 2011 growth was real? | Reported USD growth {pct(bridge['growthUsd'])} | Constant-currency growth {pct(bridge['growthConstantCurrency'])}; new products {usd(launched)} vs discontinued {usd(-discontinued)} | [report 14](reports/14_enrichment.md) |

Behaviour and product relationships beat descriptive baselines on every task; annual national context did not improve predictions and is shown as labelled context, while day-level holiday and weather context did. All money is in US dollars, converted at the invoice-day exchange rate. {len(data['opportunities'])} opportunities are exported. Full write-up: [final report](reports/final_report.md).
"""
    readme = REPO_ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    start, end = "<!-- KEY-RESULTS:START -->", "<!-- KEY-RESULTS:END -->"
    if start in text and end in text:
        text = text[: text.index(start) + len(start)] + "\n" + block + text[text.index(end):]
        readme.write_text(text, encoding="utf-8")


def run() -> None:
    data = collect()
    finalReport(data)
    presentation(data)
    updateReadme(data)
    print("Wrote reports/final_report.md, presentation/presentation_outline.md, and README key results")


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.reporting.finalReport").run()
