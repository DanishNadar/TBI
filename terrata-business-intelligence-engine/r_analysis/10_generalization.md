10 · Generalization: unseen countries, other businesses, other
catalogues
================

- [The ambition](#the-ambition)
- [Which countries become markets](#which-countries-become-markets)
- [Leave one country out](#leave-one-country-out)
- [Countries outside the dataset](#countries-outside-the-dataset)
- [Customer models across countries](#customer-models-across-countries)
- [Other businesses](#other-businesses)
- [Gravity inside Brazil](#gravity-inside-brazil)
- [Product semantics across
  catalogues](#product-semantics-across-catalogues)
- [What generalizes](#what-generalizes)

## The ambition

Terrata’s goal is business intelligence for any business in any place.
Everything up to report 09 used one UK wholesaler. This report asks what
survives outside it: countries the retailer never sold to, two other
businesses, and another product catalogue. Each test holds out the thing
being generalized to.

## Which countries become markets

Every World Bank country with 2010 context (208, excluding the UK) is
labelled by whether the retailer ever sold there (38 did). Each theory
is a feature block; scores come from repeated 5-fold cross-validation.

``` r
presence %>%
  mutate(model = reorder(model, rocAuc)) %>%
  ggplot(aes(rocAuc, model)) +
  geom_col(fill = colours["blue"], width = 0.6) +
  geom_errorbarh(aes(xmin = rocAuc - rocAucSd, xmax = rocAuc + rocAucSd), height = 0.25, colour = "#3d4557") +
  geom_vline(xintercept = 0.5, linetype = "dashed", colour = colours["grey"]) +
  coord_cartesian(xlim = c(0.4, 1)) +
  labs(title = "Predicting which countries ever bought", subtitle = "ROC-AUC ± 1 sd over 50 held-out folds · dashed line = chance", x = "ROC-AUC", y = NULL)
```

<img src="10_generalization_files/figure-gfm/presence-1.png" alt="" style="display: block; margin: auto;" />

The same model refit in R with `glm`, on all countries:

``` r
presenceFit <- glm(present ~ logGdpPerCapita + logPopulation + logDistanceKm + incomeGapToUk, data = world, family = binomial)
kable(data.frame(term = names(coef(presenceFit)), estimate = round(coef(presenceFit), 3),
                               p = signif(summary(presenceFit)$coefficients[, 4], 2)), row.names = FALSE,
      col.names = c("Term", "Log-odds coefficient", "p-value"))
```

| Term            | Log-odds coefficient | p-value |
|:----------------|---------------------:|--------:|
| (Intercept)     |              -18.057 | 4.4e-02 |
| logGdpPerCapita |                1.068 | 9.3e-02 |
| logPopulation   |                0.798 | 1.3e-06 |
| logDistanceKm   |               -0.510 | 1.1e-01 |
| incomeGapToUk   |               -1.492 | 4.6e-02 |

Population and distance carry the gravity effect. The income-gap term
(the Linder hypothesis) has a log-odds coefficient of -1.49 (p = 0.046):
countries whose income is far from the UK’s are less likely to buy,
holding income level fixed.

## Leave one country out

Among countries that bought, each one is predicted only from the others.

``` r
best <- loco %>% filter(model != "naive mean") %>% group_by(target) %>% slice_min(mae, n = 1) %>% ungroup()
naive <- loco %>% filter(model == "naive mean") %>% select(target, naiveMae = mae)
best %>%
  left_join(naive, by = "target") %>%
  mutate(target = recode(target, logRevenue = "Revenue (log)", logCustomers = "Customers (log)", repeatRate = "Repeat rate",
                         logMedianOrderValue = "Median order value (log)"),
         target = paste0(target, "\n", model, " · ", theory)) %>%
  ggplot(aes(maeDiffVsNaive, reorder(target, maeDiffVsNaive))) +
  geom_vline(xintercept = 0, colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = diffCiLow, xmax = diffCiHigh), height = 0.2, colour = colours["blue"]) +
  geom_point(size = 3, colour = colours["orange"]) +
  labs(title = "Change in error versus predicting the average of other countries",
       subtitle = "Best model per target · 95% bootstrap interval · left of zero = better", x = "MAE difference", y = NULL)
```

<img src="10_generalization_files/figure-gfm/loco-1.png" alt="" style="display: block; margin: auto;" />

``` r
rev <- best %>% filter(target == "logRevenue")
locoPred %>%
  filter(model == rev$model, theory == rev$theory) %>%
  ggplot(aes(predicted, actual)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_point(colour = colours["blue"], size = 2) +
  geom_text(aes(label = iso3), size = 2.7, vjust = -0.8, colour = "#3d4557", check_overlap = TRUE) +
  labs(title = "Held-out country revenue: predicted from the other countries only",
       subtitle = sprintf("%s · %s · Spearman %.2f", rev$model, rev$theory, rev$spearman), x = "Predicted log revenue", y = "Actual log revenue")
```

<img src="10_generalization_files/figure-gfm/loco-scatter-1.png" alt="" style="display: block; margin: auto;" />

The same leave-one-out gravity regression written in R:

``` r
served <- world %>% filter(present == 1, !is.na(revenue))
servedRevenue <- log(served$revenue)
held <- sapply(seq_len(nrow(served)), function(i) {
  fit <- lm(log(revenue) ~ logGdpPerCapita + logPopulation + logDistanceKm + euMember + englishOfficial, data = served[-i, ])
  predict(fit, served[i, ])
})
naiveHeld <- sapply(seq_len(nrow(served)), function(i) mean(servedRevenue[-i]))
```

Leave-one-out MAE in R: 1.13 for the gravity regression against 1.77 for
the mean of the other countries. Market size transfers; repeat rate and
order value (the behaviour targets) do not beat the average.

## Countries outside the dataset

``` r
world %>%
  filter(present == 0) %>%
  slice_max(presenceProbability, n = 18) %>%
  mutate(name = reorder(name, presenceProbability), domain = ifelse(extrapolation, "outside training range", "within training range")) %>%
  ggplot(aes(presenceProbability, name, fill = domain)) +
  geom_col(width = 0.65) +
  scale_fill_manual(values = c("within training range" = colours[["blue"]], "outside training range" = colours[["grey"]]), name = NULL) +
  scale_x_continuous(labels = percent) +
  labs(title = "Countries the retailer never served, ranked by predicted chance of becoming a market",
       x = "Predicted probability", y = NULL)
```

<img src="10_generalization_files/figure-gfm/unseen-1.png" alt="" style="display: block; margin: auto;" />

``` r
check <- gen$world$exportCheck
world %>%
  filter(present == 0, !is.na(ukGiftExports), ukGiftExports > 0) %>%
  ggplot(aes(presenceProbability, ukGiftExports, colour = extrapolation)) +
  geom_point(alpha = 0.75) +
  scale_y_log10(labels = label_dollar(scale_cut = cut_short_scale())) +
  scale_colour_manual(values = c(`FALSE` = colours[["blue"]], `TRUE` = colours[["grey"]]), labels = c("within range", "extrapolation"), name = NULL) +
  labs(title = "Unseen countries: model score against real UK gift and homeware exports (2010)",
       subtitle = sprintf("Spearman %.2f across %d countries · distance alone %.2f", check$spearmanPresence, check$countries, check$spearmanDistanceOnly),
       x = "Predicted probability of becoming a market", y = "UK exports, HS 39/42/48/63/69/70/83/94/95")
```

<img src="10_generalization_files/figure-gfm/exports-check-1.png" alt="" style="display: block; margin: auto;" />

There is no ground truth for a market never served, so UK export flows
stand in. The model’s ranking of unseen countries agrees with where UK
gift goods actually go far better than distance does.

## Customer models across countries

``` r
customers %>%
  select(iso3, testRows, `UK-only model` = aucUkOnly, `Leave country out` = aucLeaveCountryOut, `RFM rule` = aucRfmRule) %>%
  pivot_longer(-c(iso3, testRows), names_to = "method", values_to = "auc") %>%
  ggplot(aes(auc, reorder(iso3, testRows), colour = method, shape = method)) +
  geom_point(size = 2.6) +
  scale_colour_manual(values = categorical[1:3], name = NULL) + scale_shape_manual(values = c(16, 17, 15), name = NULL) +
  labs(title = "Repeat-purchase ROC-AUC on each export country's held-out customers",
       subtitle = sprintf("Pooled exports: UK-only model %.3f · RFM %.3f · on UK customers %.3f",
                          gen$customerTransfer$aucUkOnlyOnExports, gen$customerTransfer$aucRfmOnExports, gen$customerTransfer$aucUkOnlyOnUk),
       x = "ROC-AUC", y = NULL)
```

<img src="10_generalization_files/figure-gfm/customers-1.png" alt="" style="display: block; margin: auto;" />

## Other businesses

``` r
repeatTransfer %>%
  mutate(method = ifelse(variant == "raw features", method, paste(method, "· percentiles"))) %>%
  ggplot(aes(rocAuc, reorder(method, rocAuc))) +
  geom_errorbarh(aes(xmin = ciLow, xmax = ciHigh), height = 0.25, colour = "#3d4557") +
  geom_point(aes(colour = grepl("UK-trained", method)), size = 2.6, show.legend = FALSE) +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]])) +
  facet_wrap(~business, ncol = 3) +
  labs(title = "Will a customer order in the next 60 days? Same features, three businesses",
       subtitle = "Orange = the UK model applied without retraining · 95% customer bootstrap", x = "ROC-AUC", y = NULL)
```

<img src="10_generalization_files/figure-gfm/businesses-1.png" alt="" style="display: block; margin: auto;" />

``` r
profiles <- bind_rows(lapply(names(gen$businessProfiles), function(n) data.frame(business = n, customers = gen$businessProfiles[[n]]$customers,
  repeatShare = gen$businessProfiles[[n]]$repeatCustomerShare)))
kable(profiles %>% mutate(customers = fmtNum(customers), repeatShare = fmtPct(repeatShare)), col.names = c("Business", "Customers", "Customers who ever repeat"))
```

| Business                   | Customers | Customers who ever repeat |
|:---------------------------|:----------|:--------------------------|
| UK gift wholesaler         | 5,843     | 72.3%                     |
| Olist marketplace (Brazil) | 94,989    | 3.0%                      |
| CDNOW music (US)           | 23,502    | 49.0%                     |

## Gravity inside Brazil

``` r
bg <- gen$brazilGravity
ggplot(states, aes(`pred_OLS gravity`, logRevenue)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_point(aes(size = population), colour = colours["green"], alpha = 0.8) +
  geom_text(aes(label = state), size = 2.7, vjust = -1, colour = "#3d4557") +
  scale_size_continuous(range = c(1.5, 6), guide = "none") +
  labs(title = "Olist revenue by Brazilian state, each predicted from the other 26",
       subtitle = sprintf("Gravity R² %.2f · leave-one-state-out MAE %.2f vs %.2f for the mean", bg$rSquared, bg$loso$`OLS gravity`$mae, bg$loso$`naive mean`$mae),
       x = "Predicted log revenue", y = "Actual log revenue")
```

<img src="10_generalization_files/figure-gfm/brazil-1.png" alt="" style="display: block; margin: auto;" />

``` r
bind_rows(as.data.frame(bg$coefficients) %>% mutate(fit = "Brazilian states (Olist)"),
          as.data.frame(bg$ukCoefficients) %>% mutate(fit = "Countries (UK wholesaler)")) %>%
  filter(term != "(Intercept)") %>%
  ggplot(aes(estimate, term, colour = fit)) +
  geom_vline(xintercept = 0, colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = ciLow, xmax = ciHigh), height = 0.2, position = position_dodge(width = 0.5)) +
  geom_point(size = 2.6, position = position_dodge(width = 0.5)) +
  scale_colour_manual(values = c(colours[["green"]], colours[["blue"]]), name = NULL) +
  labs(title = "Gravity elasticities in two businesses", subtitle = "OLS on log revenue · 95% intervals", x = "Elasticity", y = NULL)
```

<img src="10_generalization_files/figure-gfm/elasticities-1.png" alt="" style="display: block; margin: auto;" />

## Product semantics across catalogues

``` r
sem <- gen$semantics
tibble(method = rep(c("Keyword rules", "Description stems"), each = 2),
       measure = rep(c("Olist revenue mapped to a UK category", "Mappings judged correct (hand audit)"), 2),
       value = c(sem$mappedRevenueShare, sem$auditKeyword$mappedPrecision, sem$fuzzyMappedRevenueShare, sem$auditStem$mappedPrecision)) %>%
  ggplot(aes(value, method, fill = measure)) +
  geom_col(position = position_dodge(width = 0.7), width = 0.65) +
  geom_text(aes(label = fmtPct(value, 0)), position = position_dodge(width = 0.7), hjust = -0.2, size = 3.2) +
  scale_fill_manual(values = c(colours[["orange"]], colours[["blue"]]), name = NULL) +
  scale_x_continuous(labels = percent, limits = c(0, 1.1)) +
  labs(title = "UK vocabulary on another catalogue: coverage against correctness",
       subtitle = sprintf("UK taxonomy covers %s of the wholesaler's own revenue", fmtPct(sem$ukMappedRevenueShare, 0)), x = NULL, y = NULL)
```

<img src="10_generalization_files/figure-gfm/semantics-1.png" alt="" style="display: block; margin: auto;" />

Preference transfer across the 8 shared categories: Spearman -0.29. Only
0.8% of Olist orders contain two categories (UK: 86% of invoices), so
co-purchase rules have nothing to transfer to. Semantic transfer failed
with keyword and stem methods; it needs a shared ontology or
multilingual embeddings.

## What generalizes

Where demand is (presence and size from public statistics) and buying
rhythm (to other countries and to CDNOW) generalize; the gravity theory
holds inside Brazil too. How buyers in a new country behave, customer
models for a marketplace without repeat buying, and product semantics
across catalogues do not, yet. RFM is the most portable method tested.
