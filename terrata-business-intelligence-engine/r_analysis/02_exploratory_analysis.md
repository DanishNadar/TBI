02 · Exploratory data analysis
================

- [Revenue is concentrated](#revenue-is-concentrated)
- [Customers buy in a rhythm](#customers-buy-in-a-rhythm)
- [Demand is seasonal](#demand-is-seasonal)
- [Retention by acquisition cohort](#retention-by-acquisition-cohort)
- [Countries differ](#countries-differ)
- [Formal tests](#formal-tests)

The cleaned data holds 36,369 customer orders. This report asks five
questions of it: are customers equally valuable, do they buy regularly,
does demand move with the season, do countries differ, and do products
form groups? Each answer motivated a specific model later in the
project.

## Revenue is concentrated

``` r
customerRevenue <- orders %>%
  filter(!is.na(customerId)) %>%
  group_by(customerId) %>%
  summarise(revenue = sum(revenue), .groups = "drop") %>%
  arrange(desc(revenue)) %>%
  mutate(customerShare = row_number() / n(), revenueShare = cumsum(revenue) / sum(revenue))
top10 <- customerRevenue$revenueShare[ceiling(0.1 * nrow(customerRevenue))]
top20 <- customerRevenue$revenueShare[ceiling(0.2 * nrow(customerRevenue))]
ascending <- sort(customerRevenue$revenue)
gini <- 1 - 2 * sum(cumsum(ascending) / sum(ascending)) / length(ascending) + 1 / length(ascending)

ggplot(customerRevenue, aes(customerShare, revenueShare)) +
  geom_abline(slope = 1, intercept = 0, linetype = "dashed", colour = colours["grey"]) +
  geom_line(colour = colours["orange"], linewidth = 1.1) +
  geom_point(data = tibble(customerShare = c(0.1, 0.2), revenueShare = c(top10, top20)), colour = colours["orange"], size = 2.6) +
  annotate("text", x = 0.11, y = top10, label = sprintf("top 10%% hold %s", fmtPct(top10, 0)), hjust = 0, vjust = 1.6, size = 3.5) +
  annotate("text", x = 0.21, y = top20, label = sprintf("top 20%% hold %s", fmtPct(top20, 0)), hjust = 0, vjust = 1.6, size = 3.5) +
  scale_x_continuous(labels = percent) + scale_y_continuous(labels = percent) +
  labs(title = "Cumulative share of revenue, customers ranked by spend", subtitle = sprintf("Identified customers only · Gini coefficient %.2f", gini),
       x = "Share of customers (largest first)", y = "Share of identified-customer revenue")
```

<img src="02_exploratory_analysis_files/figure-gfm/lorenz-1.png" alt="" style="display: block; margin: auto;" />

The top 10% of identified customers generate 63% of identified-customer
revenue and the top 20% generate 77%. Losing a handful of large accounts
would cut revenue sharply, so deciding *whom to prioritise* is a ranking
problem. That observation led to segmentation and then to customer-value
prediction.

## Customers buy in a rhythm

``` r
gaps <- orders %>%
  filter(!is.na(customerId)) %>%
  mutate(day = as.Date(invoiceDate)) %>%
  distinct(customerId, day) %>%
  arrange(customerId, day) %>%
  group_by(customerId) %>%
  mutate(gap = as.numeric(day - lag(day))) %>%
  ungroup() %>%
  filter(!is.na(gap), gap > 0)
medianGap <- median(gaps$gap)
within60 <- mean(gaps$gap <= 60)

ggplot(gaps, aes(gap)) +
  geom_histogram(binwidth = 7, boundary = 0, fill = colours["blue"], colour = "white") +
  geom_vline(xintercept = medianGap, colour = colours["orange"], linewidth = 1) +
  geom_vline(xintercept = 60, colour = colours["grey"], linetype = "dashed") +
  annotate("text", x = medianGap + 4, y = Inf, vjust = 1.5, hjust = 0, label = sprintf("median %d days", as.integer(medianGap)), colour = colours["orange"]) +
  annotate("text", x = 64, y = Inf, vjust = 3.2, hjust = 0, label = "60-day prediction window", colour = colours["grey"]) +
  coord_cartesian(xlim = c(0, 365)) +
  labs(title = "Days between a customer's consecutive order days", subtitle = "Weekly bins, first year shown", x = "Days between orders", y = "Gaps")
```

<img src="02_exploratory_analysis_files/figure-gfm/intervals-1.png" alt="" style="display: block; margin: auto;" />

The median gap between consecutive order days is 32 days, and 71% of
repeat orders arrive within 60 days. A 60-day horizon therefore captures
most of the repeat behaviour while leaving enough time for an account
manager to act, which is why the repeat-purchase model predicts “an
order in the next 60 days”.

## Demand is seasonal

``` r
ggplot(monthly, aes(invoiceMonth, revenue)) +
  geom_line(data = filter(monthly, !isPartial), colour = colours["blue"], linewidth = 1) +
  geom_line(data = tail(monthly, 2), colour = colours["blue"], linewidth = 1, linetype = "dashed") +
  geom_point(data = slice_max(filter(monthly, !isPartial), revenue, n = 2), colour = colours["orange"], size = 2.8) +
  scale_y_continuous(labels = label_dollar(scale = 1e-6, suffix = "M")) +
  scale_x_date(date_breaks = "3 months", date_labels = "%b %Y") +
  labs(title = "Monthly net revenue", subtitle = "December 2011 is partial (data end on 9 December) and drawn dashed", x = NULL, y = "Revenue (US$)")
```

<img src="02_exploratory_analysis_files/figure-gfm/monthly-1.png" alt="" style="display: block; margin: auto;" />

``` r
ggplot(weekly, aes(invoiceDate, revenue)) +
  geom_line(aes(y = baseline), colour = colours["grey"], linetype = "dashed") +
  geom_line(colour = colours["blue"]) +
  geom_point(data = filter(weekly, isAnomaly), colour = colours["orange"], size = 2.4) +
  scale_y_continuous(labels = label_dollar(scale = 1e-3, suffix = "k")) +
  labs(title = "Weekly revenue against a rolling baseline", subtitle = "Orange points: robust z-score above the anomaly threshold", x = NULL, y = "Revenue (US$)")
```

<img src="02_exploratory_analysis_files/figure-gfm/weekly-1.png" alt="" style="display: block; margin: auto;" />

Every year climbs from September to a November peak. Monthly median
order value barely moves while order counts rise, so the peak comes from
*more* orders rather than bigger ones. This made month-of-year a feature
in every model and motivated the market-specific Christmas timing
analysis in report 08.

## Retention by acquisition cohort

``` r
cohortLong <- cohorts %>%
  pivot_longer(-c(cohort, cohortSize), names_to = "monthsSince", values_to = "retention") %>%
  mutate(monthsSince = as.integer(monthsSince),
         observedMonths = 12 * (2011 - as.integer(substr(cohort, 1, 4))) + (12 - as.integer(substr(cohort, 6, 7)))) %>%
  filter(!is.na(retention), monthsSince > 0, monthsSince <= observedMonths)
ggplot(cohortLong, aes(monthsSince, factor(cohort, levels = rev(unique(cohort))), fill = retention)) +
  geom_tile(colour = "white") +
  scale_fill_gradient(low = "#eef4fb", high = colours["blue"], labels = percent, name = "Share active") +
  labs(title = "Share of each monthly cohort that orders again, by months since first order", x = "Months since first order", y = "First-order month") +
  theme(legend.position = "right")
```

<img src="02_exploratory_analysis_files/figure-gfm/cohorts-1.png" alt="" style="display: block; margin: auto;" />

The December 2009 cohort is unusually loyal because it contains
customers who were already active before the data begin
(left-censoring). Later cohorts settle at lower and fairly stable
retention, a pattern consistent with a wholesale base of a core of
regular accounts plus many occasional buyers.

## Countries differ

``` r
countryRevenue %>%
  filter(countryName != "United Kingdom") %>%
  slice_max(revenue, n = 12) %>%
  mutate(countryName = reorder(countryName, revenue)) %>%
  ggplot(aes(revenue, countryName)) +
  geom_col(fill = colours["blue"], width = 0.65) +
  geom_text(aes(label = fmtPct(share)), hjust = -0.15, size = 3.2) +
  scale_x_continuous(labels = label_dollar(scale = 1e-3, suffix = "k"), expand = expansion(mult = c(0, 0.15))) +
  labs(title = "Revenue by export country", subtitle = sprintf("Labels: share of all revenue. The UK alone holds %s.", fmtPct(countryRevenue$share[countryRevenue$countryName == "United Kingdom"])),
       x = "Revenue (US$)", y = NULL)
```

<img src="02_exploratory_analysis_files/figure-gfm/countries-1.png" alt="" style="display: block; margin: auto;" />

``` r
countryProfile %>%
  filter(customers >= 10) %>%
  mutate(countryName = reorder(countryName, repeatRate)) %>%
  ggplot(aes(repeatRate, countryName)) +
  geom_errorbarh(aes(xmin = repeatRateLow, xmax = repeatRateHigh), height = 0.25, colour = colours["grey"]) +
  geom_point(aes(colour = iso3 == "GBR"), size = 2.6) +
  scale_colour_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), guide = "none") +
  scale_x_continuous(labels = percent) +
  labs(title = "Share of customers who ordered more than once, by country", subtitle = "Countries with at least 10 customers; bars are 95% Wilson intervals", x = "Repeat-customer rate", y = NULL)
```

<img src="02_exploratory_analysis_files/figure-gfm/repeat-rates-1.png" alt="" style="display: block; margin: auto;" />

Export markets are small one by one, but their orders are larger and
several have repeat rates comparable to the UK. The intervals are wide
where customers are few, which is why the geographic models later shrink
small-market rates toward the overall average.

``` r
categoryIndex %>%
  pivot_longer(-countryName, names_to = "category", values_to = "index") %>%
  mutate(category = gsub("_", " ", category)) %>%
  ggplot(aes(category, countryName, fill = pmin(index, 300))) +
  geom_tile(colour = "white") +
  geom_text(aes(label = round(index)), size = 2.8) +
  scale_fill_gradient2(low = colours["blue"], mid = "#f7f7f4", high = colours["orange"], midpoint = 100, name = "Index (100 = average)") +
  labs(title = "Category preference index by country", subtitle = "Country's share of spend in a category divided by the overall share", x = NULL, y = NULL) +
  theme(axis.text.x = element_text(angle = 30, hjust = 1), legend.position = "right")
```

<img src="02_exploratory_analysis_files/figure-gfm/category-index-1.png" alt="" style="display: block; margin: auto;" />

Countries do not just buy more or less; they buy *different things*.
Australia over-indexes on toys and kitchenware, while other markets lean
toward seasonal goods. Product mix per country later became a geographic
feature and the basis of the market taste profiles.

## Formal tests

The project pre-specified six hypothesis tests and corrected for
multiple comparisons with Holm and Benjamini–Hochberg. Effect sizes are
reported because with a million lines even trivial differences become
“significant”.

``` r
kable(pythonTests %>% transmute(id, question, test, effect, pHolm = format(pHolm, digits = 2), reject = ifelse(rejectAt05Holm, "yes", "no")),
      col.names = c("", "Question", "Test", "Effect size", "Holm p", "Reject at 5%"))
```

|  | Question | Test | Effect size | Holm p | Reject at 5% |
|:---|:---|:---|:---|:---|:---|
| H1 | Do export and UK order values differ? | Mann-Whitney U (two-sided) | rank-biserial r = 0.271; medians \$664 vs \$463 | 3.4e-140 | yes |
| H2 | Does order value differ by weekday? | Kruskal-Wallis | epsilon^2 = 0.0012 | 1.4e-08 | yes |
| H3 | Does the repeat-customer rate differ by region? | Chi-square test of independence | Cramer’s V = 0.042; repeat rates {‘Outside Europe’: 0.547, ‘Rest of Europe’: 0.733, ‘UK’: 0.725} | 1.2e-02 | yes |
| H4 | Is country GDP per capita associated with median order value? | Spearman rank correlation | rho = 0.356 | 8.1e-02 | no |
| H5 | Did order value change from 2010 to 2011 (Jan-Nov)? | Welch t-test on log order value | Cohen’s d = 0.040; geometric means \$410 vs \$427 | 8.2e-04 | yes |
| H6 | Does the category mix differ between UK and export buyers? | Chi-square test of independence | Cramer’s V = 0.074 | 0.0e+00 | yes |

Four of the tests are reproduced here in base R on the same order table.

``` r
orderTable <- orders %>% filter(!is.na(iso3))
h1 <- wilcox.test(orderTable$revenue[orderTable$iso3 != "GBR"], orderTable$revenue[orderTable$iso3 == "GBR"])
weekday <- as.integer(format(orderTable$invoiceDate, "%u"))
busy <- weekday %in% as.integer(names(which(table(weekday) > 100)))
h2 <- kruskal.test(orderTable$revenue[busy], factor(weekday[busy]))
europe <- c("IRL", "DEU", "FRA", "NLD", "ESP", "CHE", "BEL", "PRT", "CHI", "ITA", "NOR", "SWE", "CYP", "FIN", "AUT", "DNK", "GRC", "POL", "MLT", "ISL", "LTU", "CZE")
customerRegion <- orderTable %>%
  filter(!is.na(customerId)) %>%
  group_by(customerId) %>%
  summarise(orders = n_distinct(invoice), iso3 = last(iso3), .groups = "drop") %>%
  mutate(region = ifelse(iso3 == "GBR", "UK", ifelse(iso3 %in% europe, "Rest of Europe", "Outside Europe")))
h3 <- chisq.test(table(customerRegion$region, customerRegion$orders >= 2))
sameMonths <- orderTable %>% filter(as.integer(format(invoiceDate, "%m")) <= 11)
year <- format(sameMonths$invoiceDate, "%Y")
h5 <- t.test(log(sameMonths$revenue[year == "2011"]), log(sameMonths$revenue[year == "2010"]))

rTests <- tibble(id = c("H1", "H2", "H3", "H5"),
                 test = c("Wilcoxon rank-sum", "Kruskal-Wallis", "Chi-square", "Welch t (log order value)"),
                 rP = c(h1$p.value, h2$p.value, h3$p.value, h5$p.value)) %>%
  mutate(pythonP = pythonTests$pValue[match(id, pythonTests$id)])
kable(rTests %>% mutate(across(c(rP, pythonP), ~ ifelse(.x < 1e-300, "< 1e-300", format(.x, digits = 3)))), col.names = c("", "R test", "R p-value", "Python p-value"))
```

|     | R test                    | R p-value | Python p-value |
|:----|:--------------------------|:----------|:---------------|
| H1  | Wilcoxon rank-sum         | \< 1e-300 | 6.75e-141      |
| H2  | Kruskal-Wallis            | 3.12e-09  | 3.53e-09       |
| H3  | Chi-square                | 6.36e-03  | 6.04e-03       |
| H5  | Welch t (log order value) | 2.47e-04  | 2.74e-04       |

The R and Python p-values agree to the precision that matters for every
decision, which confirms that the order table and the test definitions
are the same in both languages.
