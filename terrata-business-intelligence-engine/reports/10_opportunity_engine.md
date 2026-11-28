# 10. Business Opportunity Engine

## Design
`models/opportunityRanking/opportunityEngine.py` combines validated outputs into three opportunity categories and eight types. Every score is a **0-100 priority index** = 100 x Σ weight x normalized component, with components normalized by percentile rank (robust to heavy tails) or, for calibrated probabilities, used directly. Scores rank within a type; they are **not probabilities**. Calibrated quantities appear separately as `predictedOutcome`.

| Type | Score definition | Validated inputs |
|---|---|---|
| customer_growth | 100 x (0.45 x pct(predicted 90-day spend) + 0.35 x P(order in 60 days) + 0.2 x pct(spend to date)) | repeat-purchase and value models |
| customer_retention | 100 x pct(value at risk), value at risk = 12-month spend x (1 - P(order in 60 days)); only top 20% spenders with P < 0.4 | repeat-purchase model |
| cross_sell | 100 x (0.5 pct(reranker score) + 0.5 pct(customer engine score)) | recommendation reranker |
| product_bundle | 100 x (0.5 pct(lift) + 0.5 pct(basket count)) among frequent pairs | association rules |
| segment_product_demand | 100 x (0.6 pct(buyer growth vs same season last year) + 0.4 pct(recent buyers)) | segmentation + observed sales |
| market_growth / market_investigate | 100 x weighted percentiles: forecastRevenue 0.35, growth 0.2, repeatRate 0.2, customerBase 0.15, marketContext 0.1; repeat rate shrunk toward 0.7 with 10 pseudo-customers | demand forecast, observed markets, World Bank context |
| market_category | demonstrated: revenue, growth, preference index; speculative: UK-import market size and existing customers | country-category screen |

Confidence follows Terrata's `ConfidenceBreakdown`: weighted factors (order history, recency, probability certainty; customer base and forecast precision for markets; buyer counts and HS-mapping quality for categories) -> 0-100 -> HIGH / MEDIUM / LOW / EMERGING. Each opportunity carries evidence items with sources, an explanation built only from that evidence, uncertainty, limitations, a suggested action, the model versions, and the analysis period. Customer references are pseudonyms.

**Value estimates** are illustrative and assumption-labelled: outreach uplift 5% of predicted spend (or of value at risk) x gross margin 35%. Predicted sales are not incremental sales or profit.

## Validation (Experiment E): ranking backtest at 2011-09-01
Models trained only on labels observed before the cutoff score 5,219 customers; outcomes are actual orders (60 days) and spend (90 days) afterwards.

| strategy | revenueCaptureAt100 | purchaseRateAt100 | revenueCaptureAt250 | purchaseRateAt250 | revenueCaptureAt500 | purchaseRateAt500 | revenueCaptureAt1000 | purchaseRateAt1000 | revenueNdcg |
|---|---|---|---|---|---|---|---|---|---|
| Opportunity engine (combined) | 0.364 | 1.000 | 0.475 | 0.908 | 0.584 | 0.848 | 0.718 | 0.731 | 0.765 |
| RFM score (R+F+M quintiles) | 0.375 | 0.940 | 0.467 | 0.880 | 0.559 | 0.804 | 0.698 | 0.712 | 0.920 |
| Historical spend | 0.364 | 0.840 | 0.474 | 0.768 | 0.588 | 0.760 | 0.704 | 0.666 | 0.919 |
| Recency (most recent first) | 0.082 | 0.660 | 0.216 | 0.656 | 0.390 | 0.646 | 0.617 | 0.618 | 0.501 |
| Purchase probability only | 0.335 | 0.980 | 0.441 | 0.912 | 0.563 | 0.866 | 0.694 | 0.741 | 0.627 |
| Predicted spend only | 0.382 | 0.930 | 0.487 | 0.864 | 0.588 | 0.788 | 0.715 | 0.704 | 0.898 |

Engine vs RFM revenue capture at top 500: +2.5 points (95% bootstrap CI +1.4 to +4.2; p 0.000).

**Retention flag backtest:** among 1,044 top-20% customers, 122 were flagged; 82.8% of them did not order in the next 60 days, versus 34.1% of all high-value customers and 77.5% of RFM's "at risk" rule (485 customers).

![Opportunity ranking vs traditional rankings (backtest)](../outputs/figures/opp_backtest_rankings.png)

*Figure: Opportunity ranking vs traditional rankings (backtest).* Contacting the engine's top 500 customers at 2011-09-01 would have reached 58.4% of all revenue in the next 90 days, versus 55.9% for the RFM ranking (difference +2.5 points, 95% CI +1.4 to +4.2). **Business relevance:** This is the core test of the research question: the combined predictive ranking finds more future revenue per contact than descriptive segmentation.


## Sensitivity
106 weight scenarios (each weight ±10% one at a time, plus 100 Dirichlet draws around the base): revenue captured at top 250 ranges 46.6%-48.1%; median top-100 Jaccard overlap with the base list 0.92.

![Sensitivity of the ranking to its weights](../outputs/figures/opp_sensitivity.png)

*Figure: Sensitivity of the ranking to its weights.* Across 100 random weightings, revenue captured at top 250 stays between 46.6% and 48.1%, and the top-100 list keeps a median Jaccard overlap of 0.92 with the base list. Conclusions do not hinge on the exact weights. **Business relevance:** Stable rankings mean account teams receive consistent lists even if business priorities shift the weights slightly.


## Output
674 opportunities (`outputs/recommendations/opportunities.json` and `.csv`, served by the API):

| type | evidenceType | count | medianScore |
|---|---|---|---|
| cross_sell | predicted | 100 | 94.3 |
| customer_growth | predicted | 300 | 92.4 |
| customer_retention | predicted | 150 | 78.2 |
| market_category | demonstrated | 40 | 72.7 |
| market_category | speculative | 20 | 89.2 |
| market_growth | predicted | 21 | 57.0 |
| market_investigate | speculative | 3 | 18.4 |
| product_bundle | demonstrated | 30 | 51.7 |
| segment_product_demand | demonstrated | 10 | 47.8 |

![Score decomposition of top customer opportunities](../outputs/figures/opp_score_decomposition.png)

*Figure: Score decomposition of top customer opportunities.* Each bar shows how much predicted spend, purchase probability, and historical value contribute to a customer's priority score; customer references are pseudonyms. **Business relevance:** Decomposed scores let an account manager see why a customer is on the list and challenge the ranking when local knowledge disagrees.

![Opportunity portfolio and market ranking](../outputs/figures/opp_mix_and_markets.png)

*Figure: Opportunity portfolio and market ranking.* The engine produced 674 opportunities across customers, products, and markets; confidence labels flag where evidence is thin (for example small markets). Switzerland leads the market ranking. **Business relevance:** A single ranked, evidence-backed list replaces separate descriptive reports, so teams can act on the strongest opportunities first.


### Example opportunities (verbatim from the output)
**customer_growth: Grow a high-value active frequent buyers account in United Kingdom** (score 98.0, HIGH confidence, predicted)

> Predicted to spend about $14,754 in the next 90 days with a 94% chance of ordering within 60 days. Main reasons: usually orders every 15 days (raises the likelihood); placed 9 orders in the last 90 days (raises the likelihood); has been a customer for 738 days (raises the likelihood).
>
> *Action:* Assign to account management: share new seasonal ranges early and attach the top cross-sell suggestions for this customer. *Uncertainty:* In the 2011-09-01 backtest, 80% of customers with similar predictions spent between $0 and $23,154 when scaled to this prediction; individual spend is far less certain than the ranking.

**customer_retention: Re-engage a high-value customer in United Kingdom who has gone quiet** (score 100.0, LOW confidence, predicted)

> In the top 20% of customers by spend ($44,534 to date) but only a 12% chance of ordering in the next 60 days. Main reasons: is 2.4x their usual gap since the last order (lowers the likelihood); has spent $44,534 to date (raises the likelihood); buys 3 different products per order on average (lowers the likelihood).
>
> *Action:* Personal check-in from the account manager with their previously bought ranges; ask about stock needs before the next season. *Uncertainty:* A low probability means an order is unlikely soon, not that the customer has left; seasonal buyers often return in autumn.

**cross_sell: Offer 3 Raffia Ribbons 50'S Christmas to a high-value active frequent buyers customer** (score 100.0, LOW confidence, predicted)

> New to this customer and ranked first among candidate products by the learned reranker. Customers who bought Wooden Heart Christmas Scandinavian (which this customer buys) also bought it in 4% of cases (lift 12.0).
>
> *Action:* Include in the customer's next order confirmation or account-manager call as a suggested add-on. *Uncertainty:* In the Sep-Dec 2011 backtest, 49% of customers bought at least one of their top-10 recommended new products; a single suggestion succeeds less often.

**market_growth: Expand in Switzerland** (score 82.2, MEDIUM confidence, predicted)

> Switzerland has 22 customers (86% ordered more than once) and is forecast at $27,706 next quarter (80% range $11,800-$102,364), against $12,173 in the same quarter last year. Market cluster: Developing nearby markets (4).
>
> *Action:* Prioritize account development and localized seasonal catalogues. *Uncertainty:* The 80% forecast interval spans a factor of 8.7; small markets swing with single accounts.


## Interpretation
The combined ranking beats RFM on purchase precision at every list size and on revenue captured from top-250 onward, with a significant gain at top 500. It does not beat RFM on revenue at the very top of the list (top 100), and ranking by predicted spend alone captures marginally more revenue at most list sizes: the engine deliberately trades a little revenue concentration for customers who are more likely to actually order. Retention flags identify customers far more likely to go quiet than high-value customers in general.

## Limitations
Weights are judgement-based (documented, tested for sensitivity, not optimized on the test data). The backtest is one cutoff in one season. Value estimates rest on assumed uplift and margin.
