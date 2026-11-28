08 · Daily context: currency, holidays, weather, and product meaning
================

- [Currency: reporting in dollars changes the growth
  story](#currency-reporting-in-dollars-changes-the-growth-story)
  - [Does a cheaper pound raise export
    demand?](#does-a-cheaper-pound-raise-export-demand)
- [Holidays: every market runs on its own
  calendar](#holidays-every-market-runs-on-its-own-calendar)
- [Weather reshuffles the basket](#weather-reshuffles-the-basket)
- [The test: does daily context improve a daily
  forecast?](#the-test-does-daily-context-improve-a-daily-forecast)
- [Product meaning from names](#product-meaning-from-names)

Report 07 showed that annual national indicators do not improve
forecasts. The hypothesis tested here is that context helps when it
moves at the same speed as ordering. `InvoiceDate` and `Country` make
that possible: exchange rates, public holidays, and weather all join on
country and day.

## Currency: reporting in dollars changes the growth story

All prices are restated in US dollars at the FRED rate on each invoice
date. The pound moved during 2010–2011, so part of the change in dollar
revenue is exchange-rate movement rather than business growth.

``` r
fxMonthly %>%
  filter(invoiceMonth < max(invoiceMonth)) %>%
  select(invoiceMonth, `US$ at each day's rate` = revenueUsd, `US$ at one fixed rate` = revenueConstantRate) %>%
  pivot_longer(-invoiceMonth) %>%
  ggplot(aes(invoiceMonth, value, colour = name)) +
  geom_line(linewidth = 1) +
  scale_colour_manual(values = c(colours[["orange"]], colours[["blue"]]), name = NULL) +
  scale_y_continuous(labels = label_dollar(scale = 1e-6, suffix = "M")) +
  labs(title = "Monthly revenue in dollars: actual rates versus a constant rate", subtitle = "The gap between the lines is currency movement, not demand", x = NULL, y = "Revenue")
```

<img src="08_daily_context_enrichment_files/figure-gfm/fx-bridge-1.png" alt="" style="display: block; margin: auto;" />

### Does a cheaper pound raise export demand?

A two-way fixed-effects regression relates each export market’s monthly
log revenue to the log of its currency per pound, removing everything
constant within a country and everything common to a month.

$$\log(\text{revenue}_{ct}) = \beta\,\log(\text{FX}_{ct}) + \alpha_c + \gamma_t + \varepsilon_{ct}$$

``` r
fxData <- fxPanel %>% filter(!is.na(logRevenue), is.finite(logRevenue), currency != "GBP")
fitElasticity <- function(frame, term = "logFx") coef(lm(reformulate(c(term, "factor(iso3)", "factor(invoiceMonth)"), "logRevenue"), data = frame))[[term]]
estimate <- fitElasticity(fxData)
naiveInterval <- confint(lm(logRevenue ~ logFx + factor(iso3) + factor(invoiceMonth), data = fxData))["logFx", ]
markets <- unique(fxData$iso3)
bootstrap <- replicate(300, {
  drawn <- sample(markets, replace = TRUE)
  frame <- bind_rows(lapply(seq_along(drawn), function(i) mutate(filter(fxData, iso3 == drawn[i]), iso3 = paste0(drawn[i], "_", i))))
  fitElasticity(frame)
})
clusterInterval <- quantile(bootstrap, c(0.025, 0.975), na.rm = TRUE)
placebo <- fitElasticity(filter(fxData, !is.na(`logFxLag-1`)) %>% rename(logFxLead = `logFxLag-1`), "logFxLead")
kable(tibble(measure = c("Elasticity (contemporaneous exchange rate)", "95% interval, ordinary standard errors", "95% interval, bootstrap over markets", "Placebo: next month's exchange rate"),
             value = c(sprintf("%.2f", estimate), sprintf("%.2f to %.2f", naiveInterval[1], naiveInterval[2]), sprintf("%.2f to %.2f", clusterInterval[1], clusterInterval[2]), sprintf("%.2f", placebo))),
      col.names = c(sprintf("%d country-months, %d markets", nrow(fxData), length(markets)), ""))
```

| 480 country-months, 20 markets             |                 |
|:-------------------------------------------|:----------------|
| Elasticity (contemporaneous exchange rate) | -10.68          |
| 95% interval, ordinary standard errors     | -18.49 to -2.87 |
| 95% interval, bootstrap over markets       | -22.39 to 0.24  |
| Placebo: next month’s exchange rate        | -12.01          |

The ordinary interval treats every country-month as independent, but
months within one market are strongly correlated, so it is far too
narrow. Resampling whole markets gives -22.39 to 0.24, which includes
zero. The placebo uses *next* month’s exchange rate, which cannot cause
this month’s orders, yet its coefficient (-12.01) is of similar size to
the real one. A future rate “predicting” demand is the signature of a
shared trend rather than a causal effect. With two years of data and
most currencies moving together against the pound, an exchange-rate
effect on demand cannot be identified, which matches the Python analysis
(distributed lags, clustered bootstrap, lead placebo). Currency is
reported as context, not as a demand driver.

``` r
fxData %>%
  group_by(iso3) %>% mutate(logFxWithin = logFx - mean(logFx), logRevenueWithin = logRevenue - mean(logRevenue)) %>% ungroup() %>%
  ggplot(aes(logFxWithin, logRevenueWithin)) +
  geom_point(alpha = 0.35, colour = colours["blue"]) +
  geom_smooth(method = "lm", formula = y ~ x, colour = colours["orange"], fill = colours["orange"], alpha = 0.15) +
  labs(title = "Within-country variation: exchange rate versus revenue", subtitle = "Each point is a country-month, centred on the country's own average", x = "log currency per £ (centred)", y = "log revenue (centred)")
```

<img src="08_daily_context_enrichment_files/figure-gfm/fx-scatter-1.png" alt="" style="display: block; margin: auto;" />

## Holidays: every market runs on its own calendar

1,570 public holidays for 35 markets are joined on country and day.
Orders on and around each holiday are compared with the same weekday in
the surrounding weeks.

``` r
bind_rows(as_tibble(calendar$ukEventStudy) %>% mutate(calendar = "UK bank holidays, UK orders"),
          as_tibble(calendar$exportEventStudy) %>% mutate(calendar = "Each export market's own holidays")) %>%
  ggplot(aes(offset, index, colour = calendar, fill = calendar)) +
  geom_hline(yintercept = 1, linetype = "dashed", colour = colours["grey"]) +
  geom_ribbon(aes(ymin = ciLow, ymax = ciHigh), alpha = 0.12, colour = NA) +
  geom_line(linewidth = 0.9) + geom_point(size = 1.6) +
  scale_colour_manual(values = c(colours[["orange"]], colours[["blue"]]), name = NULL) +
  scale_fill_manual(values = c(colours[["orange"]], colours[["blue"]]), name = NULL) +
  scale_x_continuous(breaks = -7:7) +
  labs(title = "Orders around a public holiday relative to normal", subtitle = "1 = the same weekday in nearby weeks; bands are 95% bootstrap intervals", x = "Days from the holiday", y = "Order index")
```

<img src="08_daily_context_enrichment_files/figure-gfm/event-study-1.png" alt="" style="display: block; margin: auto;" />

UK orders stop entirely on UK bank holidays. Export markets also order
far less on *their own* holidays, which the UK calendar knows nothing
about. A model that only knows UK dates mistimes every export market.

``` r
christmas %>%
  group_by(iso3) %>% slice_max(season, n = 1) %>% ungroup() %>%
  left_join(names, by = "iso3") %>%
  mutate(countryName = reorder(countryName, p50DaysBefore)) %>%
  ggplot(aes(y = countryName)) +
  geom_segment(aes(x = p25DaysBefore, xend = p75DaysBefore, yend = countryName, colour = iso3 == "GBR"), linewidth = 4, alpha = 0.4) +
  geom_point(aes(x = p50DaysBefore, colour = iso3 == "GBR"), size = 3) +
  scale_x_reverse() +
  scale_colour_manual(values = c(`TRUE` = colours[["grey"]], `FALSE` = colours[["orange"]]), guide = "none") +
  labs(title = "When each market buys its Christmas ranges", subtitle = "Latest season with enough orders · bar: 25-75% of seasonal-range revenue · point: half ordered",
       x = "Days before Christmas", y = NULL)
```

<img src="08_daily_context_enrichment_files/figure-gfm/christmas-1.png" alt="" style="display: block; margin: auto;" />

The earliest export markets have bought half their seasonal range weeks
before the UK reaches the same point, so a catalogue timed to the UK
calendar arrives late for them.

## Weather reshuffles the basket

Daily ERA5 temperature anomalies (observed temperature minus that date’s
normal) are joined by country and day. A regression of each category’s
revenue on the anomaly, with block-bootstrap intervals, asks which
categories gain in unusually warm or cold weeks.

``` r
weatherCategories %>%
  filter(category != "_total") %>%
  mutate(category = reorder(gsub("_", " ", category), pctPerDegree), significant = ciHigh < 0 | ciLow > 0) %>%
  ggplot(aes(pctPerDegree, category, colour = pctPerDegree > 0, alpha = significant)) +
  geom_vline(xintercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_errorbarh(aes(xmin = ciLow, xmax = ciHigh), height = 0.25) +
  geom_point(size = 2.6) +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), labels = c(`TRUE` = "Gains in warm weeks", `FALSE` = "Gains in cold weeks"), name = NULL) +
  scale_alpha_manual(values = c(`TRUE` = 1, `FALSE` = 0.4), guide = "none") +
  labs(title = "Change in category revenue per +1 °C temperature anomaly", subtitle = "Faded: 95% block-bootstrap interval includes zero", x = "% change in share per degree", y = NULL)
```

<img src="08_daily_context_enrichment_files/figure-gfm/weather-1.png" alt="" style="display: block; margin: auto;" />

Total revenue moves +1.1% per degree, with an interval from -1.1% to
+3.5% that includes zero. The category effects point in different
directions, with the largest estimate for garden outdoor (+3.5% per
degree), but most intervals are wide; only stationery party clearly
excludes zero. Weather is therefore weak as a driver of how much is
bought and is better treated as a hint about *what* is bought, which is
how the daily model below uses it.

## The test: does daily context improve a daily forecast?

A Poisson gradient-boosting model predicts daily order counts. For each
month of 2011 it is trained on all earlier days and predicts every day
of that month (rolling origin, 334 test days). Feature blocks are added
one at a time on top of a calendar-only model that already knows
weekdays and season.

``` r
modelColumns <- c(seasonalNaive = "Seasonal naive (same weekday last year)", calendar = "Calendar only", holidays = "+ Holiday calendars", weather = "+ Weather", markets = "+ FX and consumer confidence")
errorTable <- function(frame, scope) {
  tibble(scope = scope, model = unname(modelColumns), mae = sapply(names(modelColumns), function(m) mean(abs(frame[[m]] - frame$actual))))
}
errors <- bind_rows(errorTable(nowcastUk, "UK orders"), errorTable(nowcastExports, "Export orders")) %>%
  group_by(scope) %>% mutate(change = mae / mae[model == "Calendar only"] - 1) %>% ungroup()
kable(errors %>% mutate(mae = round(mae, 2), change = ifelse(model == "Calendar only", "", sprintf("%+.1f%%", 100 * change))),
      col.names = c("Series", "Model", "MAE (orders per day)", "Change vs calendar only"))
```

| Series | Model | MAE (orders per day) | Change vs calendar only |
|:---|:---|---:|:---|
| UK orders | Seasonal naive (same weekday last year) | 11.75 | +0.8% |
| UK orders | Calendar only | 11.66 |  |
| UK orders | \+ Holiday calendars | 10.03 | -14.0% |
| UK orders | \+ Weather | 9.70 | -16.8% |
| UK orders | \+ FX and consumer confidence | 9.92 | -14.9% |
| Export orders | Seasonal naive (same weekday last year) | 2.75 | +10.9% |
| Export orders | Calendar only | 2.48 |  |
| Export orders | \+ Holiday calendars | 2.38 | -4.1% |
| Export orders | \+ Weather | 2.31 | -7.1% |
| Export orders | \+ FX and consumer confidence | 2.33 | -6.2% |

``` r
nowcastUk %>%
  filter(date >= as.Date("2011-03-15"), date <= as.Date("2011-06-15")) %>%
  select(date, Actual = actual, `Calendar only` = calendar, `+ Holidays and weather` = weather) %>%
  pivot_longer(-date) %>%
  ggplot(aes(date, value, colour = name, linewidth = name)) +
  geom_line() +
  scale_colour_manual(values = c(Actual = "#9aa3b2", `Calendar only` = colours[["blue"]], `+ Holidays and weather` = colours[["orange"]]), name = NULL) +
  scale_linewidth_manual(values = c(Actual = 0.6, `Calendar only` = 0.8, `+ Holidays and weather` = 1), guide = "none") +
  labs(title = "Out-of-sample daily UK orders, spring 2011", subtitle = "UK bank holidays fall on days the calendar-only model cannot anticipate", x = NULL, y = "Orders per day")
```

<img src="08_daily_context_enrichment_files/figure-gfm/nowcast-plot-1.png" alt="" style="display: block; margin: auto;" />

Holiday calendars and weather cut the UK daily error from 11.7 to 9.7
orders per day (-17%). Exchange rates and consumer confidence, which
move monthly, add nothing on top. This is the same lesson as the annual
ablation seen from the other side: context helps when its time scale
matches the decision. The country-quarter and daily tasks have different
targets, so their errors are never compared directly.

## Product meaning from names

Product descriptions are embedded with TF-IDF (colours and sizes
removed) and combined with basket co-occurrence, then clustered into 14
product families.

``` r
topThemes <- themes %>% slice_max(revenue, n = 7)
productMap %>%
  mutate(family = ifelse(theme %in% topThemes$theme, themes$label[match(theme, themes$theme)], "smaller families")) %>%
  ggplot(aes(x, y, colour = family, size = revenue)) +
  geom_point(alpha = 0.65) +
  scale_colour_manual(values = c(setNames(categorical[1:7], topThemes$label), `smaller families` = "#c9c4b6"), name = NULL) +
  scale_size_area(max_size = 5, guide = "none") +
  guides(colour = guide_legend(override.aes = list(size = 3), ncol = 2)) +
  labs(title = "The top products laid out by name and basket similarity (t-SNE)", subtitle = "Point size = revenue; families are labelled by their most distinctive words", x = NULL, y = NULL) +
  theme(axis.text = element_blank(), legend.position = "right")
```

<img src="08_daily_context_enrichment_files/figure-gfm/product-map-1.png" alt="" style="display: block; margin: auto;" />

``` r
themes %>%
  filter(!is.na(growth)) %>%
  ggplot(aes(share, growth, size = products, label = label)) +
  geom_hline(yintercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_point(colour = colours["blue"], alpha = 0.7) +
  geom_text(size = 2.8, vjust = -1.2, colour = "#5b6273") +
  scale_x_continuous(labels = percent) + scale_y_continuous(labels = percent) +
  scale_size_area(max_size = 9, name = "Products") +
  labs(title = "Product families: share of revenue versus year-on-year growth", x = "Share of revenue", y = "Growth, 2011 vs 2010") +
  theme(legend.position = "right")
```

<img src="08_daily_context_enrichment_files/figure-gfm/momentum-1.png" alt="" style="display: block; margin: auto;" />

``` r
coldStart <- semantics$coldStart
kable(tibble(method = c("Products with the most similar names", "Random products", "Bestsellers"),
             precision = c(coldStart$names$precisionAtK, coldStart$random$precisionAtK, coldStart$popularity$precisionAtK)) %>%
        mutate(precision = fmtPct(precision)),
      col.names = c(sprintf("Partners suggested for %d brand-new products", coldStart$newProducts), "Precision@10"))
```

| Partners suggested for 480 brand-new products | <Precision@10> |
|:----------------------------------------------|:---------------|
| Products with the most similar names          | 2.4%           |
| Random products                               | 0.4%           |
| Bestsellers                                   | 0.1%           |

For products launched after March 2011, before any of their sales were
seen, the most similar names point to real basket partners 6 times as
often as random products. Names therefore solve the product cold-start
problem that purchase-based recommenders cannot.
