# 7. Product intelligence and recommendations

## Methods
- **Affinity** (`R/recommendations.R`): a sparse invoice x product matrix (`Matrix`) gives exact pair counts; support = pair baskets / all baskets, confidence(A->B) = P(B | A), lift = confidence / P(B). Rules need at least 30 co-occurring baskets.
- **Recommenders** (`R/recommendations.R`), all on purchases before the cutoff and all masking products the customer already bought (the goal is cross-selling *new* products): popularity (distinct buyers in the last 90 days), association rules (highest confidence from any owned product), item-item collaborative filtering (cosine similarity of log-dampened purchase vectors), implicit matrix factorization (truncated SVD with `irlba`, 64 factors, of the TF-IDF-weighted customer x product matrix), rank fusion (reciprocal-rank sum, untrained), and a **learned reranker**: gradient boosting (`gbm`) over the union of each source's top 50 candidates with source scores and ranks, rule lift, customer activity, category affinity, price, and item trend.
- **Temporal protocol:** reranker trained on history before 2011-06-01 with labels from 2011-06-01 to 2011-09-01 (all positives plus 5 sampled negatives per positive, negatives drawn from the same customers); evaluated on history before 2011-09-01 against products new to each customer bought 2011-09-01 to 2011-12-10. Final recommendations refit the reranker on the latest window.
- **Metrics @10:** precision, recall, hit rate, NDCG, catalog coverage; 95% intervals from 500 bootstrap draws over customers.
- **Cold start:** customers first seen in the test window get the popularity list; products bought by fewer than 5 customers are excluded from the candidate catalog.

## Results
2,222 of 5,218 customers bought at least one new product in the test window; catalog 3,937 products. The candidate pool recalls 20.8% of those future new purchases (the reranker's ceiling).

| label | precisionAt10 | recallAt10 | hitRateAt10 | hitRateAt10CiLow | hitRateAt10CiHigh | ndcgAt10 | catalogCoverage |
|---|---|---|---|---|---|---|---|
| Popularity | 0.050 | 0.023 | 0.306 | 0.287 | 0.324 | 0.053 | 0.018 |
| Association rules | 0.058 | 0.033 | 0.371 | 0.353 | 0.390 | 0.064 | 0.330 |
| Item-item CF | 0.060 | 0.034 | 0.353 | 0.335 | 0.373 | 0.069 | 0.197 |
| Matrix factorization (SVD) | 0.072 | 0.043 | 0.409 | 0.389 | 0.429 | 0.083 | 0.314 |
| Rank fusion (untrained hybrid) | 0.076 | 0.044 | 0.432 | 0.411 | 0.450 | 0.088 | 0.205 |
| Learned reranker (GBM) | 0.094 | 0.053 | 0.495 | 0.475 | 0.515 | 0.109 | 0.230 |

Cold start (624 new customers, popularity fallback): hit rate@10 0.411, NDCG@10 0.081.

![Recommendation accuracy on future purchases](../outputs/figures/rec_model_comparison.png)

*Figure: Recommendation accuracy on future purchases.* On Sep-Dec 2011 purchases of products new to each customer, Learned reranker (GBM) reaches hit rate@10 49.5% and NDCG@10 0.109, versus 30.6% and 0.053 for popularity. Bars show 95% bootstrap intervals over customers. **Business relevance:** Personalized cross-sell lists find products customers will actually add far more often than a generic bestseller list.


### Strongest association rules
| antecedentDescription | consequentDescription | pairCount | support | confidence | lift |
|---|---|---|---|---|---|
| BLUE KNITTED EGG COSY | PINK KNITTED EGG COSY | 32 | 0.0011 | 0.84 | 650.1 |
| PINK KNITTED EGG COSY | BLUE KNITTED EGG COSY | 32 | 0.0011 | 0.84 | 650.1 |
| SET/6 WOODLAND PAPER PLATES | SET/6 WOODLAND PAPER CUPS | 33 | 0.0011 | 0.97 | 508.4 |
| SET/6 WOODLAND PAPER CUPS | SET/6 WOODLAND PAPER PLATES | 33 | 0.0011 | 0.59 | 508.4 |
| REGENCY CAKE FORK | REGENCY TEA SPOON | 31 | 0.0011 | 0.70 | 492.1 |
| REGENCY TEA SPOON | REGENCY CAKE FORK | 31 | 0.0011 | 0.74 | 492.1 |
| SPACEBOY BEAKER | DOLLY GIRL BEAKER | 42 | 0.0014 | 0.84 | 483.2 |
| DOLLY GIRL BEAKER | SPACEBOY BEAKER | 42 | 0.0014 | 0.82 | 483.2 |
| CAMPHOR WOOD PORTOBELLO MUSHROOM | SMALL TALL CAMPHOR WOOD TOADSTOOL | 32 | 0.0011 | 0.73 | 426.7 |
| SMALL TALL CAMPHOR WOOD TOADSTOOL | CAMPHOR WOOD PORTOBELLO MUSHROOM | 32 | 0.0011 | 0.64 | 426.7 |
| DOLLY GIRL CHILDRENS CUP | DOLLY GIRL CHILDRENS BOWL | 52 | 0.0018 | 0.88 | 417.0 |
| DOLLY GIRL CHILDRENS BOWL | DOLLY GIRL CHILDRENS CUP | 52 | 0.0018 | 0.84 | 417.0 |
| GLASS APOTHECARY BOTTLE PERFUME | GLASS APOTHECARY BOTTLE ELIXIR | 44 | 0.0015 | 0.72 | 391.8 |
| GLASS APOTHECARY BOTTLE ELIXIR | GLASS APOTHECARY BOTTLE PERFUME | 44 | 0.0015 | 0.81 | 391.8 |
| WOODLAND STORAGE BOX SMALL | WOODLAND STORAGE BOX LARGE | 30 | 0.0010 | 0.71 | 388.0 |

![Top association rules by lift](../outputs/figures/rec_top_rules.png)

*Figure: Top association rules by lift.* The strongest rules have lift above 324: buying one item makes the paired item many times more likely in the same basket. Most are matching sets (same design in another colour or size). **Business relevance:** Rules give a human-readable reason for every cross-sell suggestion, which makes recommendations easy to trust and act on.

![Co-purchase lift heatmap](../outputs/figures/prod_copurchase_heatmap.png)

*Figure: Co-purchase lift heatmap.* The strongest pair is Lunch Bag Suki Design with Lunch Bag Spaceboy Design (lift 7.8): bought together 7.8x more often than if independent. Colour variants of the same design (for example jumbo bags, hanging hearts) cluster together. **Business relevance:** Same-design variants are the safest cross-sell: customers who buy one colour often add another.


### Reranker feature importance
| feature | importance | std |
|---|---|---|
| customerItemsOwned | 0.0130 | 0.0001 |
| matrixFactorizationScore | 0.0079 | 0.0002 |
| popularityScore | 0.0060 | 0.0005 |
| ruleLift | 0.0052 | 0.0004 |
| itemCustomers | 0.0037 | 0.0001 |
| itemTrend | 0.0036 | 0.0003 |
| popularityRank | 0.0021 | 0.0004 |
| categoryAffinity | 0.0007 | 0.0001 |
| associationRulesScore | 0.0005 | 0.0001 |
| matrixFactorizationRank | 0.0001 | 0.0001 |

![Reranker feature importance](../outputs/figures/rec_reranker_importance.png)

*Figure: Reranker feature importance.* The reranker leans most on customerItemsOwned, matrixFactorizationScore, popularityScore: it blends signals from several recommenders with customer and item context. **Business relevance:** Combining evidence sources is what lifts accuracy over any single method.


## Business outputs
`outputs/recommendations/cross_sell_recommendations.csv` lists five new products per customer with reranker score, the owned product and rule behind it (confidence, lift, basket count), the most similar owned product, and category affinity. Report 10 turns the strongest into cross-sell, bundle, and segment-demand opportunities.

## Interpretation
The learned reranker finds a future new purchase in the top 10 for 49.5% of customers versus 30.6% for a bestseller list, and NDCG improves from 0.053 to 0.109. Every single source beats popularity; combining them helps most.

| Aspect | Description |
|---|---|
| Purpose | Recommend products a customer has not bought but is likely to buy next. |
| Inputs | Invoice baskets and the customer x product purchase matrix before the cutoff. |
| Statistical concept | Association rules (support/confidence/lift), cosine similarity, low-rank matrix factorization (SVD), gradient-boosted classification on candidate pairs. |
| Methodology | Candidate generation from four sources, learned reranking, temporal holdout. |
| Training | 42,162 sampled candidate pairs (7,027 positives). |
| Evaluation | Precision/recall/hit rate/NDCG@10 and coverage on later purchases of new products, bootstrap CIs. |
| Results | Reranker hit rate@10 49.5%, NDCG@10 0.109. |
| Interpretation | Matching designs and similar-customer signals predict cross-sell. |
| Business implications | Personalized add-on suggestions on order confirmations and account calls. |
| Limitations | Co-purchase is not causal; margins and stock are not modelled; candidate recall caps accuracy. |
