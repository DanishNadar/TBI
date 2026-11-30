05 · Customer value and time to a second order
================

- [Customer value: how much will a customer spend in the next 90
  days?](#customer-value-how-much-will-a-customer-spend-in-the-next-90-days)
- [Survival analysis: time from first to second
  order](#survival-analysis-time-from-first-to-second-order)
- [Cox proportional hazards](#cox-proportional-hazards)

## Customer value: how much will a customer spend in the next 90 days?

Purchase probability answers *will they order*; value answers *how much,
including zero*. The target is zero for most customers in any quarter
and heavily right-skewed for the rest, which changes which error metric
is fair.

$$\text{MAE} = \frac{1}{n}\sum_i |\hat y_i - y_i| \qquad \text{value-weighted MAE} = \sum_i w_i\,|\hat y_i - y_i|,\quad w_i = \frac{y_i}{\sum_j y_j}$$

``` r
baseline <- filter(valueModels, model == "historicalBaseline")
selected <- filter(valueModels, model == readMetric("customerValue.json")$bestModel)
valueModels %>%
  select(label, mae, valueWeightedMae, top10RevenueCapture) %>%
  pivot_longer(-label) %>%
  mutate(name = recode(name, mae = "Plain MAE, US$ (lower is better)", valueWeightedMae = "Value-weighted MAE, US$ (lower is better)", top10RevenueCapture = "Top-decile revenue capture (higher is better)"),
         highlight = case_when(label == selected$label ~ "Selected", label == baseline$label ~ "Baseline", TRUE ~ "Other")) %>%
  ggplot(aes(value, reorder(label, value), fill = highlight)) +
  geom_col(width = 0.65) +
  facet_wrap(~name, scales = "free_x", labeller = label_wrap_gen(28)) +
  scale_x_continuous(n.breaks = 4, labels = label_number(big.mark = ",")) +
  scale_fill_manual(values = c(Selected = colours[["orange"]], Baseline = colours[["grey"]], Other = colours[["blue"]]), name = NULL) +
  labs(title = "Test-period comparison of customer-value models", x = NULL, y = NULL)
```

<img src="05_customer_value_and_survival_files/figure-gfm/value-metrics-1.png" alt="" style="display: block; margin: auto;" />

The metrics disagree, and the disagreement is the finding. On plain MAE
the baseline (last quarter’s spend) wins, \$318 against \$469, because
predicting zero is right for most customers. Weighted by what customers
actually spent, the selected model (Random forest) is far better
(\$8,577 down to \$9,193), and its predicted top 10% of customers hold
84.3% of next-quarter revenue against 80.6%. The business question is
“who are the valuable customers”, so the model is selected on
value-weighted error in the validation window and the choice is
documented.

The linear models were fit on log spend and then back-transformed. They
rank reasonably, but on a target full of zeros the back-transformation
inflates totals, which is why their errors are large.

``` r
lassoPath %>%
  slice_max(entryAlpha, n = 12) %>%
  mutate(feature = reorder(feature, entryAlpha)) %>%
  ggplot(aes(entryAlpha, feature, colour = coefficientAtSmallestAlpha > 0)) +
  geom_point(size = 2.8) +
  scale_x_log10() +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), labels = c(`TRUE` = "Positive", `FALSE` = "Negative"), name = "Final sign") +
  labs(title = "Lasso path for log spend: the order in which features enter", subtitle = "Features entering at larger penalties carry the most signal", x = "Penalty at which the feature enters (log scale)", y = NULL)
```

<img src="05_customer_value_and_survival_files/figure-gfm/lasso-path-1.png" alt="" style="display: block; margin: auto;" />

``` r
spendDeciles %>%
  mutate(decile = decile + 1) %>%
  pivot_longer(c(meanActual, meanPredicted), names_to = "series", values_to = "spend") %>%
  ggplot(aes(factor(decile), spend, fill = series)) +
  geom_col(position = position_dodge(width = 0.8), width = 0.75) +
  scale_y_log10(labels = label_dollar()) +
  scale_fill_manual(values = c(meanActual = colours[["blue"]], meanPredicted = colours[["orange"]]), labels = c("Actual", "Predicted"), name = NULL) +
  labs(title = "Mean actual versus predicted 90-day spend, by predicted decile", subtitle = "Backtest at 2011-09-01 (log scale)", x = "Predicted-spend decile (10 = highest)", y = "Mean spend (US$)")
```

<img src="05_customer_value_and_survival_files/figure-gfm/calibration-1.png" alt="" style="display: block; margin: auto;" />

Predictions rise with actual spend across deciles, so the model ranks
well, but it over-predicts the total. Predicted spend is used to *order*
customers, not as a revenue forecast.

## Survival analysis: time from first to second order

Customers whose second order has not happened by the end of the data are
*censored*, not lost: they may still come back. Kaplan–Meier estimation
handles this correctly. Of 4,150 customers with a first order, 2,665
placed a second; the median time to a second order is 140 days, and 40%
reorder within 90 days.

``` r
km <- survfit(Surv(durationDays, event) ~ valueTercile, data = survivalTable)
logRank <- survdiff(Surv(durationDays, event) ~ valueTercile, data = survivalTable)
logRankP <- pchisq(logRank$chisq, length(logRank$n) - 1, lower.tail = FALSE)
kmFrame <- tibble(time = km$time, surv = km$surv, lower = km$lower, upper = km$upper,
                  group = rep(sub("valueTercile=", "", names(km$strata)), km$strata))
ggplot(kmFrame, aes(time, surv, colour = group, fill = group)) +
  geom_ribbon(aes(ymin = lower, ymax = upper), alpha = 0.12, colour = NA) +
  geom_step(linewidth = 0.9) +
  scale_colour_manual(values = categorical, name = NULL) + scale_fill_manual(values = categorical, name = NULL) +
  scale_y_continuous(labels = percent) +
  coord_cartesian(xlim = c(0, 600)) +
  labs(title = "Share of customers still without a second order", subtitle = sprintf("Kaplan-Meier by first-order value tercile · log-rank p = %.1e", logRankP),
       x = "Days since first order", y = "Without a second order")
```

<img src="05_customer_value_and_survival_files/figure-gfm/kaplan-meier-1.png" alt="" style="display: block; margin: auto;" />

Customers whose first order is large come back faster, and the log-rank
test rejects equal survival curves decisively. A big first basket is a
sign of a business buyer who is stocking a shop, not a one-off gift
purchase.

## Cox proportional hazards

Covariates are standardised, the model is fit on customers acquired
before 2011, and it is evaluated on customers acquired in 2011.

``` r
covariates <- c("logFirstOrderValue", "logFirstOrderItems", "isUk", "acquiredInAutumn", "firstOrderSeasonalShare", "firstOrderAvgUnitPrice")
fitRows <- survivalTable %>% filter(as.Date(firstOrderDay) < as.Date("2011-01-01"))
holdoutRows <- survivalTable %>% filter(as.Date(firstOrderDay) >= as.Date("2011-01-01"))
centers <- sapply(fitRows[covariates], mean)
spreads <- sapply(fitRows[covariates], sd)
standardise <- function(frame) { frame[covariates] <- Map(function(x, m, s) (x - m) / s, frame[covariates], centers, spreads); frame }
cox <- coxph(reformulate(covariates, "Surv(durationDays, event)"), data = standardise(fitRows))
proportionalHazards <- cox.zph(cox)
holdoutConcordance <- concordance(cox, newdata = standardise(holdoutRows))$concordance

coxTable <- as_tibble(summary(cox)$conf.int, rownames = "covariate") %>%
  transmute(covariate, hazardRatio = `exp(coef)`, low = `lower .95`, high = `upper .95`) %>%
  mutate(pValue = summary(cox)$coefficients[, "Pr(>|z|)"], phTest = proportionalHazards$table[covariates, "p"],
         pipelineHazardRatio = pipelineCox$hazardRatio[match(covariate, pipelineCox$covariate)])
```

``` r
ggplot(coxTable, aes(hazardRatio, reorder(covariate, hazardRatio))) +
  geom_vline(xintercept = 1, linetype = "dashed", colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = low, xmax = high), height = 0.25, colour = colours["blue"]) +
  geom_point(size = 2.8, colour = colours["orange"]) +
  labs(title = "Hazard ratios for a second order, per standard deviation", subtitle = "Above 1: comes back sooner · bars: 95% intervals", x = "Hazard ratio", y = NULL)
```

<img src="05_customer_value_and_survival_files/figure-gfm/cox-plot-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(coxTable %>% mutate(across(c(hazardRatio, low, high, pipelineHazardRatio), ~ round(.x, 3)), across(c(pValue, phTest), ~ format(.x, digits = 2))),
      col.names = c("Covariate", "Hazard ratio (R)", "95% low", "95% high", "p-value", "Schoenfeld PH test p", "Hazard ratio (pipeline)"))
```

| Covariate | Hazard ratio (R) | 95% low | 95% high | p-value | Schoenfeld PH test p | Hazard ratio (pipeline) |
|:---|---:|---:|---:|:---|:---|---:|
| logFirstOrderValue | 1.200 | 1.135 | 1.268 | 1.4e-10 | 2.9e-01 | 1.200 |
| logFirstOrderItems | 1.091 | 1.032 | 1.153 | 2.0e-03 | 5.2e-01 | 1.091 |
| isUk | 1.052 | 1.004 | 1.102 | 3.3e-02 | 1.5e-01 | 1.052 |
| acquiredInAutumn | 0.876 | 0.832 | 0.921 | 3.0e-07 | 1.2e-06 | 0.876 |
| firstOrderSeasonalShare | 0.978 | 0.927 | 1.032 | 4.2e-01 | 4.2e-02 | 0.978 |
| firstOrderAvgUnitPrice | 1.017 | 0.972 | 1.065 | 4.6e-01 | 7.8e-02 | 1.017 |

The pipeline model in `R/survival.R` is the same `coxph` fit, so the two
hazard-ratio columns should agree; small differences would point to a
change in the input table. The Schoenfeld residual tests check the
proportional-hazards assumption covariate by covariate. Holdout
concordance is 0.53: the first order says something about how soon a
customer returns, but not much. That is why the repeat-purchase model,
which uses the whole order history, is the main tool for timing
outreach.
