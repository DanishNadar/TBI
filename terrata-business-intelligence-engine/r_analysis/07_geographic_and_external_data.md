07 · Geographic markets and annual external data
================

- [From transactions to market
  profiles](#from-transactions-to-market-profiles)
- [A gravity-style regression of market
  size](#a-gravity-style-regression-of-market-size)
- [Market clusters](#market-clusters)
- [Next-quarter forecasts](#next-quarter-forecasts)
- [Does annual external data improve the
  forecasts?](#does-annual-external-data-improve-the-forecasts)

## From transactions to market profiles

Online Retail II has no addresses. The only geography is `Country`, and
the only time stamp is `InvoiceDate`. Aggregating invoice lines by
country and quarter turns transactions into a panel of market profiles:
one row per export country per quarter, with revenue, orders, customers,
repeat rate to date, and the same quarter a year earlier. The panel has
192 rows for 24 export countries.

``` r
topMarkets <- panel %>% group_by(iso3) %>% summarise(revenue = sum(revenue), .groups = "drop") %>% slice_max(revenue, n = 6) %>% pull(iso3)
panel %>%
  filter(iso3 %in% topMarkets) %>%
  left_join(names, by = "iso3") %>%
  ggplot(aes(as.Date(periodStart), revenue, colour = countryName)) +
  geom_line(linewidth = 0.9) + geom_point(size = 1.6) +
  scale_colour_manual(values = categorical, name = NULL) +
  scale_y_continuous(labels = label_dollar(scale = 1e-3, suffix = "k")) +
  scale_x_date(date_breaks = "6 months", date_labels = "%b %Y") +
  labs(title = "Quarterly revenue of the six largest export markets", x = "Quarter starting", y = "Revenue (US$)")
```

<img src="07_geographic_and_external_data_files/figure-gfm/panel-1.png" alt="" style="display: block; margin: auto;" />

Even the largest export markets swing by a factor of two or more between
quarters, because each depends on a handful of importing businesses. Any
forecast at this level needs wide intervals.

## A gravity-style regression of market size

Before any forecasting, a cross-sectional regression asks whether
national characteristics explain *how much* each country bought in 2011.
Distance comes from the country’s centroid; GDP per capita, population,
and internet use come from the World Bank (2010).

$$\log(\text{revenue}_{2011}) = \beta_0 + \beta_1 \log \text{GDPpc} + \beta_2 \log \text{population} + \beta_3 \log \text{distance} + \beta_4\,\text{internet\%} + \varepsilon$$

``` r
gravity <- lm(logRevenue2011 ~ logGdpPerCapita + logPopulation + logDistanceKm + internetUsersPct, data = crossSection)
withTrade <- lm(logRevenue2011 ~ logGdpPerCapita + logPopulation + logDistanceKm + internetUsersPct + logUkImportsMappedPc, data = crossSection)
predictors <- c("logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct")
vif <- sapply(predictors, function(p) 1 / (1 - summary(lm(reformulate(setdiff(predictors, p), p), data = crossSection))$r.squared))
looMse <- mean((residuals(gravity) / (1 - hatvalues(gravity)))^2)
tradeTest <- anova(gravity, withTrade)

coefficients <- as_tibble(coef(summary(gravity)), rownames = "term") %>%
  bind_cols(as_tibble(confint(gravity))) %>%
  rename(estimate = Estimate, stdError = `Std. Error`, pValue = `Pr(>|t|)`, low = `2.5 %`, high = `97.5 %`) %>%
  mutate(vif = vif[term], pipeline = pipelineGravity$estimate[match(term, pipelineGravity$term)])
kable(coefficients %>% transmute(term, estimate = round(estimate, 3), low = round(low, 3), high = round(high, 3), pValue = format(pValue, digits = 2), vif = round(vif, 2), pipeline = round(pipeline, 3)),
      col.names = c("Term", "Estimate", "95% low", "95% high", "p-value", "VIF", "Pipeline estimate"))
```

| Term             | Estimate | 95% low | 95% high | p-value |  VIF | Pipeline estimate |
|:-----------------|---------:|--------:|---------:|:--------|-----:|------------------:|
| (Intercept)      |   -1.127 | -15.901 |   13.647 | 0.877   |      |            -1.127 |
| logGdpPerCapita  |    1.017 |  -0.565 |    2.600 | 0.198   | 3.28 |             1.017 |
| logPopulation    |    0.275 |  -0.056 |    0.605 | 0.100   | 1.05 |             0.275 |
| logDistanceKm    |   -0.730 |  -1.303 |   -0.156 | 0.014   | 1.24 |            -0.730 |
| internetUsersPct |    0.020 |  -0.037 |    0.077 | 0.470   | 3.65 |             0.020 |

``` r
coefficients %>%
  filter(term != "(Intercept)") %>%
  ggplot(aes(estimate, term)) +
  geom_vline(xintercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = low, xmax = high), height = 0.25, colour = colours["blue"]) +
  geom_point(colour = colours["orange"], size = 2.8) +
  labs(title = "Gravity regression coefficients with 95% intervals", x = "Effect on log 2011 revenue", y = NULL)
```

<img src="07_geographic_and_external_data_files/figure-gfm/gravity-plot-1.png" alt="" style="display: block; margin: auto;" />

``` r
tibble(fitted = fitted(gravity), residual = residuals(gravity), iso3 = crossSection$iso3[as.integer(names(fitted(gravity)))]) %>%
  ggplot(aes(fitted, residual, label = iso3)) +
  geom_hline(yintercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_point(colour = colours["blue"], size = 2.4) +
  geom_text(nudge_y = 0.3, size = 3, colour = "#5b6273") +
  labs(title = "Residuals against fitted values", subtitle = sprintf("Shapiro-Wilk p = %.2f · leave-one-out MSE %.2f", shapiro.test(residuals(gravity))$p.value, looMse),
       x = "Fitted log revenue", y = "Residual")
```

<img src="07_geographic_and_external_data_files/figure-gfm/residuals-1.png" alt="" style="display: block; margin: auto;" />

With 33 countries, the model explains 51% of the variance (adjusted R²
0.44). The most clearly estimated term is logDistanceKm (estimate -0.73,
p = 0.014); the VIF column shows how much collinearity between the
national indicators inflates each standard error. Adding UK import
volumes as a trade measure does not improve the fit significantly
(nested F-test p = 0.25). The R and Python estimates are identical,
since both fit ordinary least squares on the same table.

## Market clusters

``` r
clusters %>%
  left_join(names, by = "iso3") %>%
  left_join(clusterProfiles %>% select(cluster, label), by = "cluster") %>%
  ggplot(aes(pc1, pc2, colour = label, label = iso3)) +
  geom_point(size = 3) +
  geom_text(nudge_y = 0.18, size = 2.9, show.legend = FALSE) +
  scale_colour_manual(values = categorical, name = NULL) +
  guides(colour = guide_legend(nrow = 2)) +
  labs(title = "Export markets in the space of their first two principal components", subtitle = "K-Means on revenue, customers, order value, repeat rate, growth, GDP, internet use, distance", x = "PC1", y = "PC2")
```

<img src="07_geographic_and_external_data_files/figure-gfm/market-clusters-1.png" alt="" style="display: block; margin: auto;" />

## Next-quarter forecasts

``` r
forecasts %>%
  left_join(names, by = "iso3") %>%
  mutate(countryName = reorder(countryName, forecastRevenue)) %>%
  ggplot(aes(y = countryName)) +
  geom_errorbarh(aes(xmin = forecastLow80, xmax = forecastHigh80), height = 0.3, colour = colours["grey"]) +
  geom_point(aes(x = forecastRevenue, colour = "Forecast"), size = 2.6) +
  geom_point(aes(x = sameSeasonLastYearRevenue, colour = "Same quarter last year"), size = 2, shape = 4, stroke = 1.2) +
  scale_x_log10(labels = label_dollar()) +
  scale_colour_manual(values = c(Forecast = colours[["orange"]], `Same quarter last year` = colours[["blue"]]), name = NULL) +
  labs(title = "Forecast revenue, December 2011 to February 2012", subtitle = "Random forest on the country-quarter panel; bars are 80% intervals from test residuals", x = "Revenue (US$, log scale)", y = NULL)
```

<img src="07_geographic_and_external_data_files/figure-gfm/forecasts-1.png" alt="" style="display: block; margin: auto;" />

## Does annual external data improve the forecasts?

The external-data ablation holds the data, the split, and the model
families fixed and changes only the feature set: transactions only, plus
World Bank indicators, plus UN Comtrade trade flows, or both. The test
set is the last two quarters (48 country-quarters), and every difference
comes with a bootstrap interval.

``` r
ablation %>%
  filter(featureSet != "transactionOnly", !is.na(diffVsTransactionOnly)) %>%
  mutate(featureSet = recode(featureSet, transactionWorldBank = "+ World Bank", transactionComtrade = "+ UN Comtrade", combined = "Combined"),
         family = sub("^.* · ", "", label),
         significant = diffCiHigh < 0 | diffCiLow > 0) %>%
  ggplot(aes(diffVsTransactionOnly, featureSet, colour = significant)) +
  geom_vline(xintercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = diffCiLow, xmax = diffCiHigh), height = 0.25) +
  geom_point(size = 2.6) +
  facet_wrap(~family, ncol = 3) +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), labels = c(`TRUE` = "Interval excludes zero", `FALSE` = "Interval includes zero"), name = NULL) +
  labs(title = "Change in test error versus transactions only, by model family", subtitle = "Mean absolute error of log revenue; left of zero = better", x = "Difference in MAE (log revenue)", y = NULL)
```

<img src="07_geographic_and_external_data_files/figure-gfm/ablation-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(customerAblation %>% filter(task == "repeatPurchase", model == "gradientBoosting") %>%
        transmute(experiment, adds = c("RFM only", "+ behaviour", "+ World Bank", "+ UN Comtrade")[match(experiment, c("A", "B", "C", "D"))],
                  prAuc = round(prAuc, 3), delta = round(deltaPrimary, 4), interval = ifelse(is.na(deltaCiLow), "", sprintf("%.4f to %.4f", deltaCiLow, deltaCiHigh))),
      col.names = c("Experiment", "Adds", "PR-AUC", "Change vs previous", "95% interval"))
```

| Experiment | Adds           | PR-AUC | Change vs previous | 95% interval       |
|:-----------|:---------------|-------:|-------------------:|:-------------------|
| A          | RFM only       |  0.679 |                    |                    |
| B          | \+ behaviour   |  0.694 |             0.0147 | 0.0098 to 0.0191   |
| C          | \+ World Bank  |  0.693 |            -0.0011 | -0.0018 to -0.0002 |
| D          | \+ UN Comtrade |  0.693 |             0.0001 | -0.0004 to 0.0007  |

At the customer level, behavioural features improve on RFM with an
interval that excludes zero. Adding country economics and trade flows
changes PR-AUC by amounts indistinguishable from noise. At the market
level, no external feature set produces a reliable improvement for any
model family.

The reason is resolution. An annual indicator has one value per country
per year, so within the two years of data it is nearly constant and
cannot explain quarter-to-quarter swings driven by individual importers.
Most revenue is from the UK, where the indicator is a single constant
for almost every customer. This negative result motivated the
daily-context experiments in report 08.
