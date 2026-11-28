01 · Raw data profile and cleaning
================

- [What the raw workbook contains](#what-the-raw-workbook-contains)
- [Missing values](#missing-values)
- [Where the raw lines come from](#where-the-raw-lines-come-from)
- [Ten logged cleaning rules](#ten-logged-cleaning-rules)
- [Validation checks](#validation-checks)
- [Result](#result)

## What the raw workbook contains

Online Retail II (UCI repository, CC BY 4.0) records every invoice line
of a UK-based online giftware wholesaler that sells mostly to business
customers. The workbook has two sheets, Year 2010-2011 and Year
2009-2010, with 1,067,371 lines in total, covering 2009-12-01 to
2011-12-09.

Each line has eight fields: `Invoice`, `StockCode`, `Description`,
`Quantity`, `InvoiceDate`, `Price`, `Customer ID`, and `Country`. Only
two of them describe *where* and *when*: `Country` and `InvoiceDate`.
Those two fields later become the join keys for every external data
source.

``` r
facts <- tibble(
  measure = c("Lines", "Invoices", "Cancellation lines (invoice starts with C)", "Exact duplicate rows", "Lines with price <= 0",
              "Lines with negative quantity", "Distinct customers", "Distinct stock codes", "Countries"),
  value = c(profile$rows, profile$invoices, profile$cancellationLines, profile$exactDuplicateRows, profile$nonPositivePriceLines,
            profile$negativeQuantityLines, profile$customers, profile$stockCodes, profile$countries)
)
kable(mutate(facts, value = fmtNum(value)), col.names = c("Raw workbook", "Count"), align = c("l", "r"))
```

| Raw workbook                               |     Count |
|:-------------------------------------------|----------:|
| Lines                                      | 1,067,371 |
| Invoices                                   |    53,628 |
| Cancellation lines (invoice starts with C) |    19,494 |
| Exact duplicate rows                       |    34,335 |
| Lines with price \<= 0                     |     6,207 |
| Lines with negative quantity               |    22,950 |
| Distinct customers                         |     5,942 |
| Distinct stock codes                       |     5,305 |
| Countries                                  |        43 |

## Missing values

``` r
missing <- tibble(column = names(profile$missingPct), pct = unlist(profile$missingPct) / 100) %>%
  mutate(column = reorder(column, pct))
ggplot(missing, aes(pct, column)) +
  geom_col(fill = colours["blue"], width = 0.6) +
  geom_text(aes(label = fmtPct(pct)), hjust = -0.15, size = 3.3) +
  scale_x_continuous(labels = percent, expand = expansion(mult = c(0, 0.15))) +
  labs(title = "Share of raw lines with a missing value, by field", x = "Share of lines", y = NULL)
```

<img src="01_data_profile_and_cleaning_files/figure-gfm/missing-1.png" alt="" style="display: block; margin: auto;" />

Almost all missingness sits in `Customer ID` (22.8% of lines). These
anonymous lines are real sales, so they are kept for revenue, product,
and country totals and excluded only from customer-level models.
Removing them would understate revenue by roughly a seventh.

## Where the raw lines come from

``` r
countries %>%
  slice_max(rows, n = 15) %>%
  mutate(country = reorder(country, rows)) %>%
  ggplot(aes(rows, country, fill = country == "United Kingdom")) +
  geom_col(width = 0.65) +
  scale_x_log10(labels = label_comma()) +
  scale_fill_manual(values = c(`TRUE` = colours[["orange"]], `FALSE` = colours[["blue"]]), guide = "none") +
  labs(title = "Raw lines by customer country (log scale)", subtitle = "The 15 largest of 43 country labels", x = "Lines", y = NULL)
```

<img src="01_data_profile_and_cleaning_files/figure-gfm/countries-1.png" alt="" style="display: block; margin: auto;" />

The UK dominates the line count, but the long tail of export countries
is what later makes geographic analysis possible. Country labels such as
“EIRE” and “RSA” are mapped to ISO-3 codes during cleaning so they can
join external data.

## Ten logged cleaning rules

Raw rows are never edited in place. Each rule writes a new table and
logs how many rows it touched, so every downstream number can be traced
back to this log.

``` r
kable(cleaning %>% transmute(step, rowsAffected = fmtNum(rowsAffected), rowsRemaining = fmtNum(rowsRemaining), decision),
      col.names = c("Step", "Rows affected", "Rows remaining", "Decision"), align = c("l", "r", "r", "l"))
```

| Step | Rows affected | Rows remaining | Decision |
|:---|---:|---:|:---|
| raw | 0 | 1,067,371 | Rows read from both workbook sheets. |
| currency_conversion | 1,067,371 | 1,067,371 | Restated every unit price from GBP to USD at the invoice-day FRED rate (original kept as priceGbp). |
| sheet_overlap | 22,523 | 1,044,848 | Removed rows repeated in both sheets (2010-12-01 to 2010-12-09 appears in each). |
| exact_duplicates | 11,812 | 1,033,036 | Removed exact repeated lines within a sheet (identical invoice, item, quantity, price, and timestamp). |
| cancellations | 19,104 | 1,013,932 | Moved cancellation invoices (prefix C) to a separate returns table. |
| bad_debt_adjustments | 6 | 1,013,926 | Removed accounting adjustments (prefix A, ‘Adjust bad debt’). |
| non_products | 4,626 | 1,009,300 | Removed postage, fees, manual entries, samples, and test codes (kept in a fees table). |
| invalid_price | 5,962 | 1,003,338 | Removed lines with zero or negative unit price (free items, write-offs). |
| negative_quantity_non_cancellation | 0 | 1,003,338 | Removed non-cancellation lines with quantity \<= 0 (stock adjustments; none carry a customer). |
| canonical_description | 58,119 | 1,003,338 | Replaced missing or variant descriptions with the stock code’s most frequent description. |
| missing_description | 0 | 1,003,338 | Removed lines whose stock code never has a description. |
| reversed_orders | 4,418 | 998,920 | Removed purchases fully reversed by a matching cancellation within 30 days, and those cancellations (net revenue zero; includes the 80,995- and 74,215-unit order errors). |
| invoice_consistency | 5,688 | 998,920 | Set each invoice’s timestamp to its first line and its country to the most common label. |
| missing_customer_flag | 226,761 | 998,920 | Kept lines without a customer ID for revenue, product, and country totals; excluded them from customer models. |

``` r
removals <- cleaning %>%
  mutate(previous = lag(rowsRemaining), removed = previous - rowsRemaining) %>%
  filter(!is.na(removed), removed > 0) %>%
  mutate(step = factor(step, levels = rev(step)))
ggplot(removals, aes(removed, step, fill = step == "cancellations")) +
  geom_col(width = 0.6) +
  geom_text(aes(label = fmtNum(removed)), hjust = -0.15, size = 3.3) +
  scale_x_continuous(labels = label_comma(), expand = expansion(mult = c(0, 0.15))) +
  scale_fill_manual(values = c(`TRUE` = colours[["blue"]], `FALSE` = colours[["orange"]]), labels = c(`TRUE` = "Moved to the returns table", `FALSE` = "Deleted"), name = NULL) +
  labs(title = "Rows removed from the sales table at each rule",
       subtitle = sprintf("%s raw lines become %s valid merchandise sales lines", fmtNum(profile$rows), fmtNum(summary$salesLines)),
       x = "Rows removed", y = NULL)
```

<img src="01_data_profile_and_cleaning_files/figure-gfm/waterfall-1.png" alt="" style="display: block; margin: auto;" />

The largest removals are the nine-day overlap between the two sheets
(verified identical before dropping), exact duplicate scans, and
cancellations. Cancellations are not discarded: they move to a returns
table of 13,496 lines that feeds return-rate features. Orders that were
entered and exactly reversed within 30 days are removed in pairs, which
eliminates bookkeeping errors such as an 80,995-unit order that would
otherwise make one customer look like the largest account in the data.

Some rules fix values rather than remove rows: one canonical description
per stock code, one date and country per invoice, a flag for anonymous
lines, and a currency restatement. Every price is converted to US
dollars at the FRED daily rate on the invoice date, and the original
sterling price is kept alongside it.

## Validation checks

``` r
kable(as_tibble(validation) %>% mutate(passed = ifelse(passed, "pass", "fail")), col.names = c("Table", "Check", "Result"))
```

| Table          | Check                                | Result |
|:---------------|:-------------------------------------|:-------|
| salesLines     | no_cancellations_in_sales            | pass   |
| salesLines     | positive_quantity                    | pass   |
| salesLines     | positive_price                       | pass   |
| salesLines     | revenue_matches_quantity_times_price | pass   |
| salesLines     | no_non_product_codes                 | pass   |
| salesLines     | no_missing_description               | pass   |
| salesLines     | each_source_row_once                 | pass   |
| salesLines     | near_zero_repeated_lines             | pass   |
| salesLines     | dates_within_study_period            | pass   |
| salesLines     | one_date_per_invoice                 | pass   |
| salesLines     | one_country_per_invoice              | pass   |
| salesLines     | iso3_present_for_named_countries     | pass   |
| salesLines     | one_description_per_stock_code       | pass   |
| salesLines     | categories_assigned                  | pass   |
| customerOrders | unique_invoice                       | pass   |
| customerOrders | all_orders_have_customer             | pass   |
| customerOrders | order_revenue_reconciles_with_lines  | pass   |
| customerOrders | positive_order_revenue               | pass   |
| returnLines    | only_cancellations                   | pass   |
| returnLines    | negative_quantity                    | pass   |
| returnLines    | positive_return_value                | pass   |

All 21 checks pass. The same checks run inside the Python test suite, so
a change to the cleaning rules that breaks an invariant fails the build.

## Result

``` r
kable(tibble(
  measure = c("Valid sales lines", "Return lines", "Customer orders", "Identified customers", "Products", "Countries", "Net sales revenue (US$)", "Revenue from identified customers"),
  value = c(fmtNum(summary$salesLines), fmtNum(summary$returnLines), fmtNum(summary$orders), fmtNum(summary$customers), fmtNum(summary$products),
            fmtNum(summary$countries), fmtUsd(summary$netSalesRevenue), fmtPct(summary$identifiedCustomerRevenueShare))
), col.names = c("Cleaned data", ""), align = c("l", "r"))
```

| Cleaned data                      |              |
|:----------------------------------|-------------:|
| Valid sales lines                 |      998,920 |
| Return lines                      |       13,496 |
| Customer orders                   |       36,369 |
| Identified customers              |        5,843 |
| Products                          |        4,716 |
| Countries                         |           40 |
| Net sales revenue (US\$)          | \$30,184,311 |
| Revenue from identified customers |        86.5% |
