# 12. Limitations and ethics

## Data limitations
- **One retailer, one period.** A UK giftware wholesaler, December 2009 to December 2011. Customers are mostly small businesses, so results describe B2B wholesale behaviour.
- **Missing customers.** About a fifth of raw lines lack a customer ID; customer models see only identified buyers.
- **Coarse geography.** Country is the only location field; some labels are not countries (Unspecified, European Community, West Indies).
- **Product meaning.** No product hierarchy: categories come from keyword rules and HS-chapter links are approximate.
- **No costs or margins.** Value estimates use an assumed margin and an assumed campaign uplift.
- **Retrospective.** All "forecasts" are backtests on historical data; external indicators are current published series, not the vintages available in 2010-2011.

## Modelling limitations
- A low repeat-purchase probability means no order is expected within 60 days. It is not evidence of permanent churn, and seasonal buyers often return in autumn.
- Predicted spend over-states the test-period total; it is used to rank customers, not as a revenue forecast.
- Recommendations reflect co-purchase, not causation; some pairs are colour variants that may cannibalize each other.
- Country forecasts are volatile because a few importers dominate each market.
- Opportunity scores are relative priority indices with judgement-based weights (sensitivity-tested).

## Privacy
- Raw customer IDs are replaced by salted SHA-256 pseudonyms in every exported document; spend is reported in bands in customer insights; tests assert no raw IDs appear in exports.
- The source contains no names, contact details, or addresses. No attempt is made to re-identify customers or link them to external records.
- Country-level indicators are never attributed to individual customers.
- The pseudonym salt is a constant in the repository; a production deployment must use a secret salt so pseudonyms cannot be recomputed from customer numbers.

## Fairness and responsible use
- Models rank business customers by commercial likelihood; they should not be used to deny service, change credit terms, or set individual prices.
- Smaller export markets carry less data; confidence labels and "unproven" tags exist so that thin evidence is not mistaken for strong evidence.
- Retention outreach should be helpful (stock reminders, relevant ranges), not pressure tactics.
- Every opportunity shows its evidence, uncertainty, and limitations so that a person makes the final decision.

## Reproducibility and research integrity
All results come from `python -m opportunityEngine.pipeline` with fixed seeds (571) and saved configurations: Python prepares the data and R (`R/`) fits and evaluates every model. Null results (segmentation adds little to RFM; external data does not improve predictions) are reported as found. The R Markdown reports in `r_analysis/` walk through the analysis with charts.
