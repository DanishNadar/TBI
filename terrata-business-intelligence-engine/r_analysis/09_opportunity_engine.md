09 · From predictions to ranked business opportunities
================

- [How separate models become one
  decision](#how-separate-models-become-one-decision)
- [Would the ranked list have found more
  revenue?](#would-the-ranked-list-have-found-more-revenue)
- [Retention flags](#retention-flags)
- [Is the ranking fragile to its
  weights?](#is-the-ranking-fragile-to-its-weights)
- [Market playbook](#market-playbook)
- [Limits](#limits)

## How separate models become one decision

Each model answers a different question: will this customer order soon,
how much will they spend, which new product fits them, which market is
growing. The Terrata Business Intelligence Engine converts each model
output to a percentile within its opportunity type and combines the
components with documented weights. For customer growth:

$$\text{score} = 100 \times \left(0.45 \cdot \text{pct}(\widehat{\text{spend}}) + 0.35 \cdot \widehat{P}(\text{order}) + 0.2 \cdot \text{pct}(\text{spend to date})\right)$$

The result is a 0–100 **priority index**, a relative ranking within its
type. A score of 90 means “ranks above most customers”, not a 90% chance
of success. Calibrated quantities, such as the predicted spend and its
interval, travel with every opportunity separately.

``` r
counts <- tibble(type = names(engine$opportunityCounts), opportunities = unlist(engine$opportunityCounts)) %>%
  mutate(type = reorder(gsub("_", " ", type), opportunities))
ggplot(counts, aes(opportunities, type)) +
  geom_col(fill = colours["blue"], width = 0.65) +
  geom_text(aes(label = opportunities), hjust = -0.25, size = 3.3) +
  scale_x_continuous(expand = expansion(mult = c(0, 0.12))) +
  labs(title = sprintf("%d opportunities generated, by type", sum(counts$opportunities)), x = "Opportunities", y = NULL)
```

<img src="09_opportunity_engine_files/figure-gfm/counts-1.png" alt="" style="display: block; margin: auto;" />

``` r
tibble(label = names(engine$confidenceCounts), n = unlist(engine$confidenceCounts)) %>%
  mutate(label = factor(label, levels = c("HIGH", "MEDIUM", "LOW", "EMERGING"))) %>%
  ggplot(aes(n, "Confidence", fill = label)) +
  geom_col(position = position_stack(reverse = TRUE), width = 0.5) +
  scale_fill_manual(values = c(HIGH = colours[["green"]], MEDIUM = colours[["amber"]], LOW = colours[["red"]], EMERGING = colours[["blue"]]), name = NULL) +
  labs(title = "Confidence labels across all opportunities", x = "Opportunities", y = NULL)
```

<img src="09_opportunity_engine_files/figure-gfm/confidence-1.png" alt="" style="display: block; margin: auto;" />

Every opportunity also carries an evidence type: 571 rest on model
predictions, 80 on demand already observed, and 23 are labelled
speculative so thin evidence is not over-read.

## Would the ranked list have found more revenue?

The backtest freezes everything at 2011-09-01: models trained only on
earlier outcomes rank 5,219 customers, and the ranking is then compared
with what those customers actually did next.

``` r
rankings %>%
  pivot_longer(-c(strategy, revenueNdcg), names_to = c("metric", "k"), names_pattern = "(revenueCapture|purchaseRate)At(\\d+)") %>%
  mutate(k = as.integer(k), metric = recode(metric, revenueCapture = "Share of next-quarter revenue captured", purchaseRate = "Share who ordered within 60 days"),
         strategy = sub("Opportunity engine", "Business Intelligence Engine", sub(" \\(.*\\)", "", strategy))) %>%
  ggplot(aes(k, value, colour = strategy)) +
  geom_line(linewidth = 0.9) + geom_point(size = 2) +
  facet_wrap(~metric) +
  scale_x_log10(breaks = c(100, 250, 500, 1000)) +
  scale_y_continuous(labels = percent) +
  scale_colour_manual(values = categorical, name = NULL) +
  guides(colour = guide_legend(nrow = 2)) +
  labs(title = "Ranking strategies compared on held-out outcomes", x = "Customers contacted (top k, log scale)", y = NULL)
```

<img src="09_opportunity_engine_files/figure-gfm/backtest-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(rankings %>% transmute(strategy = sub("Opportunity engine", "Business Intelligence Engine", strategy), capture500 = fmtPct(revenueCaptureAt500), purchase500 = fmtPct(purchaseRateAt500, 0), capture1000 = fmtPct(revenueCaptureAt1000)),
      col.names = c("Strategy", "Revenue captured, top 500", "Ordered within 60 days, top 500", "Revenue captured, top 1,000"))
```

| Strategy | Revenue captured, top 500 | Ordered within 60 days, top 500 | Revenue captured, top 1,000 |
|:---|:---|:---|:---|
| Business Intelligence Engine (combined) | 58.4% | 85% | 71.8% |
| RFM score (R+F+M quintiles) | 55.9% | 80% | 69.8% |
| Historical spend | 58.8% | 76% | 70.4% |
| Recency (most recent first) | 39.0% | 65% | 61.7% |
| Purchase probability only | 56.3% | 87% | 69.4% |
| Predicted spend only | 58.8% | 79% | 71.5% |

The combined ranking captures 58.4% of next-quarter revenue in its top
500, +2.5 points above RFM (95% interval +1.4 to +4.2), and its
top-ranked customers are more likely to order than RFM’s at every list
size. It is not best on every measure: ranking by historical spend alone
captures 58.8% at the same list size. The best ranking depends on the
objective. Revenue per call favours spend; fewer wasted calls favour the
engine.

## Retention flags

``` r
retention <- engine$retentionBacktest
tibble(group = c(sprintf("Engine retention flags (%d customers)", retention$flagged), sprintf("RFM 'at risk' rule (%d)", retention$rfmAtRiskCustomers), sprintf("All top-20%% spenders (%s)", fmtNum(retention$highValueCustomers))),
       rate = c(retention$flaggedNoOrderRate60d, retention$rfmAtRiskNoOrderRate60d, retention$highValueNoOrderRate60d)) %>%
  mutate(group = factor(group, levels = rev(group))) %>%
  ggplot(aes(rate, group)) +
  geom_col(fill = c(colours[["orange"]], colours[["grey"]], colours[["blue"]]), width = 0.6) +
  geom_text(aes(label = fmtPct(rate, 0)), hjust = -0.2, size = 3.3) +
  scale_x_continuous(labels = percent, limits = c(0, 1)) +
  labs(title = "Share with no order in the next 60 days", subtitle = "Higher means the flag found real risk", x = NULL, y = NULL)
```

<img src="09_opportunity_engine_files/figure-gfm/retention-1.png" alt="" style="display: block; margin: auto;" />

## Is the ranking fragile to its weights?

``` r
ggplot(sensitivity, aes(revenueCaptureAt250, top100Jaccard)) +
  geom_point(colour = colours["blue"], alpha = 0.6, size = 2) +
  geom_point(data = filter(sensitivity, scenario == "base"), colour = colours["orange"], size = 3.5) +
  scale_x_continuous(labels = percent) +
  labs(title = sprintf("%d alternative weightings of the customer score", nrow(sensitivity) - 1),
       subtitle = "Orange: the documented weights · y: overlap of the top-100 list with the base ranking",
       x = "Revenue captured by the top 250", y = "Top-100 Jaccard overlap")
```

<img src="09_opportunity_engine_files/figure-gfm/sensitivity-1.png" alt="" style="display: block; margin: auto;" />

Across the weight scenarios, top-250 revenue capture stays between 46.6%
and 48.1%, and the median top-100 overlap with the base ranking is 0.92.
The list a manager receives does not hinge on the exact weights.

## Market playbook

The same evidence produces a dated plan per export market, combining the
market score, its own Christmas timing, the pound’s movement in the
buyer’s currency, consumer-confidence momentum, and the product family
the market over-buys.

``` r
kable(playbook %>% slice_max(marketScore, n = 8) %>%
        transmute(countryName, score = round(marketScore, 1), contactBy, currency, pound = sprintf("%+.1f%%", poundChangePct), favouriteFamily, lift = sprintf("%.1fx", familyLift)),
      col.names = c("Market", "Score", "Start outreach by", "Currency", "£ change", "Over-bought family", "Lift"))
```

| Market | Score | Start outreach by | Currency | £ change | Over-bought family | Lift |
|:---|---:|:---|:---|:---|:---|:---|
| Switzerland | 82.2 | 09 Sep | CHF | -3.9% | retrospot · polkadot · egg | 1.6x |
| Germany | 82.0 | 02 Sep | EUR | -0.1% | box · trinket · tissue | 1.5x |
| Belgium | 74.3 | 26 Sep | EUR | -0.1% | box · trinket · tissue | 2.1x |
| France | 73.7 | 20 Sep | EUR | -0.1% | retrospot · polkadot · egg | 1.5x |
| Netherlands | 67.8 | 05 Aug | EUR | -0.1% | box · trinket · tissue | 1.8x |
| Australia | 67.6 |  | AUD | -1.4% | vintage · doily · font | 1.8x |
| Channel Islands | 62.6 |  | GBP | NA% |  | NAx |
| Denmark | 59.7 |  | DKK | -0.3% | paper · honeycomb · doilies | 1.8x |

## Limits

These are historical results for one UK wholesaler, 2009–2011. Priority
scores rank; they are not probabilities. Predicted revenue is not proven
incremental revenue: only a controlled outreach experiment could show
that acting on the list changes what customers buy.
