04 · Predicting repeat purchase within 60 days
================

- [The prediction task](#the-prediction-task)
- [Models compared in the pipeline
  (R/repeatPurchase.R)](#models-compared-in-the-pipeline-rrepeatpurchaser)
- [Logistic regression, ridge, and lasso in
  R](#logistic-regression-ridge-and-lasso-in-r)
- [What drives the prediction](#what-drives-the-prediction)
- [Where the model is weaker](#where-the-model-is-weaker)

## The prediction task

**Question.** Will a customer place an order in the next 60 days? The
window comes from the EDA: the median gap between orders is 32 days and
most repeat orders arrive within 60.

**Leakage-safe design.** Every customer is snapshotted at monthly cutoff
dates. Features use only orders strictly *before* the cutoff; the label
uses only orders in the 60 days *after* it. The split is chronological,
so no model ever sees the future it is evaluated on.

``` r
splitSummary <- bind_rows(
  train %>% summarise(split = "Train", cutoffs = paste(min(cutoff), "to", max(cutoff)), snapshots = n(), positiveRate = mean(purchased)),
  validation %>% summarise(split = "Validation", cutoffs = paste(min(cutoff), "to", max(cutoff)), snapshots = n(), positiveRate = mean(purchased)),
  test %>% summarise(split = "Test", cutoffs = paste(min(cutoff), "to", max(cutoff)), snapshots = n(), positiveRate = mean(purchased))
)
kable(splitSummary %>% mutate(snapshots = fmtNum(snapshots), positiveRate = fmtPct(positiveRate)),
      col.names = c("Split", "Cutoff dates", "Snapshots", "Ordered within 60 days"))
```

| Split      | Cutoff dates             | Snapshots | Ordered within 60 days |
|:-----------|:-------------------------|:----------|:-----------------------|
| Train      | 2010-06-01 to 2011-01-01 | 28,025    | 37.4%                  |
| Validation | 2011-04-01 to 2011-06-01 | 14,374    | 28.2%                  |
| Test       | 2011-08-01 to 2011-10-01 | 15,735    | 32.5%                  |

``` r
splitSummary %>%
  mutate(start = as.Date(sub(" to .*", "", cutoffs)), end = as.Date(sub(".* to ", "", cutoffs)) + 60, split = factor(split, levels = c("Train", "Validation", "Test"))) %>%
  ggplot(aes(y = split)) +
  geom_segment(aes(x = start, xend = end, yend = split, colour = split), linewidth = 6) +
  scale_colour_manual(values = c(Train = colours[["blue"]], Validation = colours[["amber"]], Test = colours[["orange"]]), guide = "none") +
  scale_x_date(date_breaks = "3 months", date_labels = "%b %Y") +
  labs(title = "Chronological splits: cutoff dates plus the 60-day label window", x = NULL, y = NULL)
```

<img src="04_repeat_purchase_files/figure-gfm/timeline-1.png" alt="" style="display: block; margin: auto;" />

The test period begins after the validation window ends, so
hyperparameters chosen on validation are never tuned against test
outcomes.

## Models compared in the pipeline (R/repeatPurchase.R)

``` r
pipelineModels %>%
  mutate(label = reorder(label, rocAuc), highlight = case_when(model == bestName ~ "Selected", model == "rfmRule" ~ "RFM baseline", TRUE ~ "Other")) %>%
  ggplot(aes(rocAuc, label, colour = highlight)) +
  geom_errorbarh(aes(xmin = rocAucCiLow, xmax = rocAucCiHigh), height = 0.25) +
  geom_point(size = 2.8) +
  scale_colour_manual(values = c(Selected = colours[["orange"]], `RFM baseline` = colours[["grey"]], Other = colours[["blue"]]), name = NULL) +
  labs(title = "Test ROC-AUC with 95% bootstrap intervals", subtitle = "ROC-AUC: chance that a random buyer is ranked above a random non-buyer (0.5 = coin flip)", x = "ROC-AUC", y = NULL)
```

<img src="04_repeat_purchase_files/figure-gfm/model-comparison-1.png" alt="" style="display: block; margin: auto;" />

``` r
kable(pipelineModels %>% arrange(desc(prAuc)) %>% transmute(label, rocAuc = round(rocAuc, 3), prAuc = round(prAuc, 3), precisionAt100 = round(precisionAt100, 2), f1 = round(f1, 3), brier = round(brier, 3)),
      col.names = c("Model", "ROC-AUC", "PR-AUC", "Precision@100", "F1", "Brier"))
```

| Model               | ROC-AUC | PR-AUC | <Precision@100> |    F1 | Brier |
|:--------------------|--------:|-------:|----------------:|------:|------:|
| Lasso logistic (L1) |   0.798 |  0.695 |            0.99 | 0.620 | 0.169 |
| Logistic regression |   0.798 |  0.695 |            0.99 | 0.621 | 0.169 |
| Ridge logistic (L2) |   0.798 |  0.695 |            0.99 | 0.618 | 0.168 |
| Gradient boosting   |   0.792 |  0.694 |            0.99 | 0.611 | 0.167 |
| Random forest       |   0.781 |  0.686 |            0.95 | 0.612 | 0.178 |
| SVM (RBF)           |   0.776 |  0.666 |            0.97 | 0.608 | 0.172 |
| RFM rule baseline   |   0.784 |  0.630 |            0.77 | 0.591 | 0.170 |
| Decision tree       |   0.752 |  0.608 |            0.87 | 0.565 | 0.175 |

Gradient boosting is selected, because it had the best PR-AUC on the
validation window (the test period is never used to choose). On test it
reaches ROC-AUC 0.792 against 0.784 for the RFM rule, and PR-AUC 0.694
against 0.630. PR-AUC is the stricter metric here because only about a
third of snapshots are positive; its chance level is the positive rate.
Of the 100 highest-scored snapshots, 99 really ordered, which is what a
sales call list experiences.

## Logistic regression, ridge, and lasso in R

The same snapshots are refit in R with the same log transforms and
standardisation. Ridge and lasso tune λ by 10-fold cross-validation with
folds grouped by cutoff month, so snapshots from one month never sit on
both sides of a fold.

$$P(\text{order}) = \sigma(\beta_0 + \beta^\top x), \qquad \text{ridge: } +\lambda \sum_j \beta_j^2, \qquad \text{lasso: } +\lambda \sum_j |\beta_j|$$

``` r
featureColumns <- setdiff(names(train), c("customerId", "cutoff", "purchased", "futureRevenue"))
fitData <- bind_rows(train, validation)
designFit <- prepareDesign(fitData, featureColumns)
designTest <- prepareDesign(test, featureColumns, designFit$reference)

logistic <- glm(purchased ~ ., data = data.frame(designFit$matrix, purchased = fitData$purchased), family = binomial())
foldIds <- as.integer(factor(fitData$cutoff)) %% 10 + 1
ridge <- cv.glmnet(designFit$matrix, fitData$purchased, family = "binomial", alpha = 0, foldid = foldIds, type.measure = "auc")
lasso <- cv.glmnet(designFit$matrix, fitData$purchased, family = "binomial", alpha = 1, foldid = foldIds, type.measure = "auc")

scores <- list(
  `Logistic regression` = predict(logistic, newdata = data.frame(designTest$matrix), type = "response"),
  `Ridge logistic` = as.numeric(predict(ridge, designTest$matrix, s = "lambda.1se", type = "response")),
  `Lasso logistic` = as.numeric(predict(lasso, designTest$matrix, s = "lambda.1se", type = "response")),
  `RFM-style recency only` = -test$recencyDays
)
rResults <- tibble(model = names(scores), rocAuc = sapply(scores, function(s) aucScore(test$purchased, s)))
kable(rResults %>% mutate(rocAuc = round(rocAuc, 3)), col.names = c("R model (test snapshots)", "ROC-AUC"))
```

| R model (test snapshots) | ROC-AUC |
|:-------------------------|--------:|
| Logistic regression      |   0.798 |
| Ridge logistic           |   0.795 |
| Lasso logistic           |   0.789 |
| RFM-style recency only   |   0.758 |

``` r
bind_rows(lapply(names(scores), function(name) rocCurve(test$purchased, scores[[name]], name))) %>%
  ggplot(aes(fpr, tpr, colour = model)) +
  geom_abline(linetype = "dashed", colour = colours["grey"]) +
  geom_line(linewidth = 0.9) +
  scale_colour_manual(values = categorical, name = NULL) +
  guides(colour = guide_legend(nrow = 2)) +
  coord_equal() +
  labs(title = "ROC curves on the test snapshots (R fits)", x = "False positive rate", y = "True positive rate")
```

<img src="04_repeat_purchase_files/figure-gfm/roc-1.png" alt="" style="display: block; margin: auto;" />

``` r
tibble(logLambda = log(lasso$lambda), auc = lasso$cvm, low = lasso$cvlo, high = lasso$cvup) %>%
  ggplot(aes(logLambda, auc)) +
  geom_ribbon(aes(ymin = low, ymax = high), fill = colours["blue"], alpha = 0.15) +
  geom_line(colour = colours["blue"]) +
  geom_vline(xintercept = log(c(lasso$lambda.min, lasso$lambda.1se)), linetype = c("dashed", "solid"), colour = colours["orange"]) +
  labs(title = "Lasso: cross-validated AUC across the regularisation path", subtitle = "Dashed: λ with the best AUC · solid: largest λ within one standard error (used)", x = "log(λ)", y = "Cross-validated AUC")
```

<img src="04_repeat_purchase_files/figure-gfm/lasso-cv-1.png" alt="" style="display: block; margin: auto;" />

``` r
coefficients <- as.matrix(coef(lasso, s = "lambda.1se"))
tibble(feature = rownames(coefficients), coefficient = coefficients[, 1]) %>%
  filter(feature != "(Intercept)", coefficient != 0) %>%
  mutate(feature = reorder(feature, abs(coefficient))) %>%
  ggplot(aes(coefficient, feature, fill = coefficient > 0)) +
  geom_col(width = 0.65) +
  scale_fill_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), labels = c(`TRUE` = "Raises the probability", `FALSE` = "Lowers the probability"), name = NULL) +
  labs(title = "Features kept by the lasso (standardised coefficients)", x = "Coefficient on the log-odds scale", y = NULL)
```

<img src="04_repeat_purchase_files/figure-gfm/lasso-coefficients-1.png" alt="" style="display: block; margin: auto;" />

The lasso keeps a small set of features and shrinks the rest to zero.
The plain logistic regression lands within about 0.01 AUC of gradient
boosting, which says the signal sits in a few strong, mostly monotone
features rather than in complex interactions.

## What drives the prediction

``` r
importance %>%
  slice_max(importance, n = 10) %>%
  mutate(feature = reorder(feature, importance)) %>%
  ggplot(aes(importance, feature)) +
  geom_errorbarh(aes(xmin = importance - std, xmax = importance + std), height = 0.25, colour = colours["grey"]) +
  geom_point(colour = colours["orange"], size = 2.6) +
  labs(title = paste("Permutation importance of the selected model:", gb$label), subtitle = "Drop in test score when a feature is shuffled; bars are ± one standard deviation", x = "Importance", y = NULL)
```

<img src="04_repeat_purchase_files/figure-gfm/importance-1.png" alt="" style="display: block; margin: auto;" />

Ordering *rhythm* matters more than lifetime spend: the usual gap
between orders, days since the last order, and order frequency lead. A
customer who is “late” relative to their own rhythm is the clearest
signal.

## Where the model is weaker

``` r
errors %>%
  mutate(group = paste(dimension, level, sep = ": "), group = reorder(group, rocAuc)) %>%
  ggplot(aes(rocAuc, group)) +
  geom_point(aes(size = snapshots), colour = colours["blue"]) +
  geom_vline(xintercept = gb$rocAuc, linetype = "dashed", colour = colours["orange"]) +
  scale_size_area(max_size = 6, labels = label_comma(), name = "Snapshots") +
  labs(title = "Test ROC-AUC by customer group", subtitle = "Dashed line: overall ROC-AUC", x = "ROC-AUC", y = NULL)
```

<img src="04_repeat_purchase_files/figure-gfm/error-analysis-1.png" alt="" style="display: block; margin: auto;" />

New customers with little history are hardest to rank, which is
expected: recency and interval features need several past orders to be
informative. A low predicted probability means “no order soon”, not
churn.
