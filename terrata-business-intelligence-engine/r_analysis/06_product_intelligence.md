06 · Product associations and recommendations
================

- [Which products are bought
  together?](#which-products-are-bought-together)
- [From a bestseller list to personal
  recommendations](#from-a-bestseller-list-to-personal-recommendations)
- [Cold start](#cold-start)
- [Catalogue concentration](#catalogue-concentration)

## Which products are bought together?

Association rules are counted from a sparse invoice × product matrix.
For a rule A → B:

$$\text{support}(A,B) = P(A \cap B) \qquad \text{confidence}(A \to B) = P(B \mid A) \qquad \text{lift}(A,B) = \frac{P(B \mid A)}{P(B)}$$

A lift of 1 means the two products are independent; a lift of 50 means a
basket containing A is fifty times more likely than average to contain
B. Rules need at least 30 shared invoices, and the 500 rules with the
highest lift are kept.

``` r
ggplot(rules, aes(support, lift, colour = confidence)) +
  geom_point(alpha = 0.7, size = 1.8) +
  scale_x_log10(labels = label_percent(accuracy = 0.01)) +
  scale_y_log10() +
  scale_colour_gradient(low = "#bcd6f2", high = colours["orange"], labels = percent, name = "Confidence") +
  labs(title = "The 500 strongest product rules", subtitle = "Rare pairs (low support) can still be very tightly linked (high lift)", x = "Support (share of invoices, log scale)", y = "Lift (log scale)") +
  theme(legend.position = "right")
```

<img src="06_product_intelligence_files/figure-gfm/rules-scatter-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(rules %>% slice_max(lift, n = 10) %>%
        transmute(rule = paste(tools::toTitleCase(tolower(antecedentDescription)), "->", tools::toTitleCase(tolower(consequentDescription))),
                  invoices = pairCount, confidence = fmtPct(confidence, 0), lift = round(lift)),
      col.names = c("Rule", "Shared invoices", "Confidence", "Lift"))
```

| Rule | Shared invoices | Confidence | Lift |
|:---|---:|:---|---:|
| Pink Knitted Egg Cosy -\> Blue Knitted Egg Cosy | 32 | 84% | 650 |
| Blue Knitted Egg Cosy -\> Pink Knitted Egg Cosy | 32 | 84% | 650 |
| Set/6 Woodland Paper Cups -\> Set/6 Woodland Paper Plates | 33 | 59% | 508 |
| Set/6 Woodland Paper Plates -\> Set/6 Woodland Paper Cups | 33 | 97% | 508 |
| Regency Tea Spoon -\> Regency Cake Fork | 31 | 74% | 492 |
| Regency Cake Fork -\> Regency Tea Spoon | 31 | 70% | 492 |
| Spaceboy Beaker -\> Dolly Girl Beaker | 42 | 84% | 483 |
| Dolly Girl Beaker -\> Spaceboy Beaker | 42 | 82% | 483 |
| Camphor Wood Portobello Mushroom -\> Small Tall Camphor Wood Toadstool | 32 | 73% | 427 |
| Small Tall Camphor Wood Toadstool -\> Camphor Wood Portobello Mushroom | 32 | 64% | 427 |

The strongest rules link the same design in different colours or sizes:
knitted egg cosies, herb markers, children’s tableware. That is real
co-purchase structure, but it is association, not causation, and colour
variants may cannibalise each other. The rules are therefore one input
to recommendation rather than the recommendation itself.

## From a bestseller list to personal recommendations

**Task.** Recommend ten products each customer has never bought, using
purchases before 2011-09-01, and check them against what the customer
actually bought for the first time between 2011-09-01 and 2011-12-10.
2,222 customers made at least one new-product purchase in that window.

**Metric.** Hit <Rate@10> is the share of customers with at least one of
the ten suggestions among those later purchases. <NDCG@10> additionally
rewards hits near the top of the list.

``` r
popularity <- filter(recModels, method == "popularity")
reranker <- filter(recModels, method == "reranker")
recModels %>%
  mutate(label = reorder(label, hitRateAt10), highlight = case_when(method == "reranker" ~ "Learned reranker", method == "popularity" ~ "Popularity baseline", TRUE ~ "Other")) %>%
  ggplot(aes(hitRateAt10, label, colour = highlight)) +
  geom_errorbarh(aes(xmin = hitRateAt10CiLow, xmax = hitRateAt10CiHigh), height = 0.25) +
  geom_point(size = 3) +
  scale_colour_manual(values = c(`Learned reranker` = colours[["orange"]], `Popularity baseline` = colours[["grey"]], Other = colours[["blue"]]), name = NULL) +
  scale_x_continuous(labels = percent) +
  labs(title = "Hit Rate@10 on future new-product purchases", subtitle = "95% bootstrap intervals over customers", x = "Hit Rate@10", y = NULL)
```

<img src="06_product_intelligence_files/figure-gfm/rec-comparison-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(recModels %>% arrange(desc(hitRateAt10)) %>%
        transmute(label, hitRate = fmtPct(hitRateAt10), ndcg = round(ndcgAt10, 3), precision = fmtPct(precisionAt10), coverage = fmtPct(catalogCoverage)),
      col.names = c("Method", "Hit Rate@10", "NDCG@10", "Precision@10", "Catalogue coverage"))
```

| Method | Hit <Rate@10> | <NDCG@10> | <Precision@10> | Catalogue coverage |
|:---|:---|---:|:---|:---|
| Learned reranker (GBM) | 48.5% | 0.108 | 9.3% | 25.2% |
| Rank fusion (untrained hybrid) | 43.2% | 0.087 | 7.6% | 20.4% |
| Matrix factorization (SVD) | 40.8% | 0.082 | 7.1% | 31.4% |
| Association rules | 37.2% | 0.065 | 5.8% | 33.1% |
| Item-item CF | 35.3% | 0.069 | 6.0% | 19.7% |
| Popularity | 30.6% | 0.053 | 5.0% | 1.8% |

Popularity recommends the same bestsellers to everyone and reaches
30.6%. Association rules, item-item collaborative filtering (cosine
similarity of purchase vectors), and SVD (64 latent factors of the
customer × product matrix) each do better; simply averaging their ranks
does better still. A gradient-boosted reranker trained on June–September
outcomes learns *how to weigh* these signals for each customer and
reaches 48.5%, a 59% relative improvement over popularity with
non-overlapping intervals. It also covers far more of the catalogue, so
customers see more than the same top sellers.

The candidate pool from the four generators contains 20.7% of the
products customers actually went on to buy, which is the ceiling for any
reranker built on it.

``` r
rerankerImportance %>%
  slice_max(importance, n = 10) %>%
  mutate(feature = reorder(feature, importance)) %>%
  ggplot(aes(importance, feature)) +
  geom_col(fill = colours["blue"], width = 0.65) +
  labs(title = "What the reranker relies on", subtitle = "Permutation importance on held-out customer-product pairs", x = "Importance", y = NULL)
```

<img src="06_product_intelligence_files/figure-gfm/reranker-importance-1.png" alt="" style="display: block; margin: auto;" />

## Cold start

Brand-new customers have no history, so they receive the popularity
list; their hit rate is 41.1%. New *products* have no purchases either;
report 08 shows how product names fill that gap.

## Catalogue concentration

``` r
topProducts %>%
  arrange(desc(revenue)) %>%
  mutate(rank = row_number(), category = gsub("_", " ", category)) %>%
  slice_head(n = 60) %>%
  ggplot(aes(rank, revenue, fill = category)) +
  geom_col(width = 0.9) +
  scale_fill_manual(values = c(categorical, colours[["grey"]], "#5b6273", "#b9a6ee"), name = NULL) +
  scale_y_continuous(labels = label_dollar(scale = 1e-3, suffix = "k")) +
  labs(title = "Revenue of the 60 best-selling products, by keyword category", x = "Product rank", y = "Revenue (US$)") +
  theme(legend.position = "right")
```

<img src="06_product_intelligence_files/figure-gfm/catalogue-1.png" alt="" style="display: block; margin: auto;" />
