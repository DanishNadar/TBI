# Final presentation: outline, chart selection, and speaker notes

*Audience: CSP 571 / DS 451 instructor and classmates. Target length 12-15 minutes plus a 3-minute dashboard demo. All figures are in `outputs/figures/`; numbers are generated from pipeline outputs.*

## Slide 1: Title

**Message:** Terrata Business Intelligence Engine: from transactions to explainable business opportunities

**Speaker notes:** Introduce the question: can behaviour, product relationships, and context beat descriptive analytics? Name the data (Online Retail II, World Bank, UN Comtrade) and say every number shown comes from the reproducible pipeline.

## Slide 2: The business problem

**Message:** A wholesaler with thousands of customers and limited account managers needs to know whom to call and what to offer.

**Charts:** `rev_concentration_lorenz.png`, `rev_monthly_trend.png`

![rev_concentration_lorenz](../outputs/figures/rev_concentration_lorenz.png)
![rev_monthly_trend](../outputs/figures/rev_monthly_trend.png)

**Speaker notes:** Top 10% of customers produce 63% of revenue; November is the peak. Descriptive charts show this but do not tell a manager what to do on Monday.

## Slide 3: Data preparation

**Message:** Ten logged cleaning rules; raw data preserved; leakage-safe snapshots.

**Charts:** `dq_cleaning_impact.png`, `dq_missing_and_issues.png`

![dq_cleaning_impact](../outputs/figures/dq_cleaning_impact.png)
![dq_missing_and_issues](../outputs/figures/dq_missing_and_issues.png)

**Speaker notes:** Highlight the sheet overlap, cancellations kept as returns, matched order reversals, and keeping anonymous lines for revenue only. Mention automated validation.

## Slide 4: Traditional analytics: RFM and segments

**Message:** RFM and K-Means describe who was valuable, and they largely agree.

**Charts:** `seg_rfm_segments.png`, `seg_pca_projection.png`

![seg_rfm_segments](../outputs/figures/seg_rfm_segments.png)
![seg_pca_projection](../outputs/figures/seg_pca_projection.png)

**Speaker notes:** K-Means segments overlap with RFM (ARI 0.29); customers form a continuum. This is the baseline the engine must beat.

## Slide 5: Who will buy again?

**Message:** Gradient boosting: ROC-AUC 0.810 vs 0.784 for the RFM rule.

**Charts:** `pred_roc_pr_curves.png`, `pred_calibration.png`

![pred_roc_pr_curves](../outputs/figures/pred_roc_pr_curves.png)
![pred_calibration](../outputs/figures/pred_calibration.png)

**Speaker notes:** Precision among the top 100: 0.99 vs 0.77. Chronological splits, customer-clustered CIs. Low probability is not churn.

## Slide 6: What should we offer?

**Message:** Learned reranker hit rate@10 49% vs 31% for bestsellers.

**Charts:** `rec_model_comparison.png`, `rec_top_rules.png`

![rec_model_comparison](../outputs/figures/rec_model_comparison.png)
![rec_top_rules](../outputs/figures/rec_top_rules.png)

**Speaker notes:** Evaluated on products new to each customer bought after the recommendation date. Rules give the 'because you bought' reason.

## Slide 7: Where should we grow?

**Message:** Country demand is volatile; external data did not improve forecasts.

**Charts:** `geo_choropleth_revenue.png`, `geo_external_ablation.png`

![geo_choropleth_revenue](../outputs/figures/geo_choropleth_revenue.png)
![geo_external_ablation](../outputs/figures/geo_external_ablation.png)

**Speaker notes:** Show the map, then the ablation: be candid that World Bank and Comtrade context did not help, and explain why (UK dominance, annual national indicators).

## Slide 8: Experiments A-E

**Message:** Behaviour helps; national context does not; the combined ranking beats RFM.

**Charts:** `exp_feature_ablation.png`, `opp_backtest_rankings.png`

![exp_feature_ablation](../outputs/figures/exp_feature_ablation.png)
![opp_backtest_rankings](../outputs/figures/opp_backtest_rankings.png)

**Speaker notes:** Experiment E: top-500 revenue capture 58.4% vs 55.9% for RFM (+2.5 points, CI +1.4 to +4.2). Mention the honest caveat at top-100.

## Slide 9: The Opportunity Engine

**Message:** Each opportunity: score decomposition, predicted outcome, evidence, confidence, limitations, action.

**Charts:** `opp_score_decomposition.png`, `opp_sensitivity.png`

![opp_score_decomposition](../outputs/figures/opp_score_decomposition.png)
![opp_sensitivity](../outputs/figures/opp_sensitivity.png)

**Speaker notes:** Demo the dashboard Opportunity Explorer. Stress that scores are priority indices, not probabilities, and that rankings are stable to weight changes.

## Slide 10: Terrata integration

**Message:** Versioned API mirroring Terrata's contracts; markets as an economic map layer.

**Charts:** `opp_mix_and_markets.png`

![opp_mix_and_markets](../outputs/figures/opp_mix_and_markets.png)

**Speaker notes:** Show the Global Markets page (MapLibre) and the JSON for one opportunity. Explain the DataCollector integration path and privacy (pseudonyms, spend bands).

## Slide 11: Limitations and ethics

**Message:** One retailer, 2009-2011, country-level geography, retrospective backtests.

**Speaker notes:** Cover privacy, not using models for pricing/credit, and the null result on external data.

## Slide 12: Conclusion

**Message:** Predictive, explainable opportunities beat descriptive segmentation; context is description, not prediction, here.

**Speaker notes:** Close on the research question and what Terrata gains: an API that turns data into evidence-backed actions.

## Demo script (3 minutes)

1. Start the API and dashboard (`README.md`, section *Dashboard*).
2. Overview: KPIs and headline findings.
3. Opportunity Explorer: filter to *customer retention*, open the top item, walk through the score decomposition, evidence, and limitations.
4. Global Markets: switch the map metric to *Priority score*, click Germany, show forecast interval and context.
5. Model Lab: Experiments A-D tab, then Research Findings for the hypothesis tests.
