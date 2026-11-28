# 1. Dataset profile: Online Retail II

**Source:** UCI Machine Learning Repository #502 (CC BY 4.0), file `online_retail_II.xlsx` extracted from the supplied `online+retail+ii.zip`. Only this course dataset is used; World Bank and UN Comtrade data are supplemental (see `docs/data_sources.md`).

## Methods
`data/ingest.py` reads both workbook sheets with explicit string types for invoice, stock code, description, and country, keeps the sheet name and Excel row of every record, and stores an untouched copy (`data/interim/rawTransactions.pkl`). `data/profiling.py` computes the profile below from that copy.

## Results
| sheet | rows | first invoice | last invoice |
|---|---|---|---|
| Year 2009-2010 | 525,461 | 2009-12-01T07:45 | 2010-12-09T20:01 |
| Year 2010-2011 | 541,910 | 2010-12-01T08:26 | 2011-12-09T12:50 |

The two sheets overlap: both contain 1-9 December 2010. In total there are **1,067,371 rows**, 53,628 invoice numbers, 5,942 customer IDs, 5,305 stock codes, and 43 country labels, from 2009-12-01 to 2011-12-09.

| column | dtype | missing | missing % |
|---|---|---|---|
| invoice | str | 0 | 0.00 |
| stockCode | str | 0 | 0.00 |
| description | str | 4,382 | 0.41 |
| quantity | int64 | 0 | 0.00 |
| invoiceDate | datetime64[us] | 0 | 0.00 |
| price | float64 | 0 | 0.00 |
| customerId | float64 | 243,007 | 22.77 |
| country | str | 0 | 0.00 |

| Quality issue | Rows |
|---|---|
| Exact duplicate rows (all eight fields) | 34,335 |
| Cancellation lines (invoice prefix C) | 19,494 in 8,292 invoices |
| Bad-debt adjustments (prefix A) | 6 |
| Negative quantity | 22,950 |
| Price <= 0 | 6,207 |
| Non-standard stock codes (postage, fees, samples, gift vouchers, dog-collar sets `DCGS…`) | 6,093 |
| Quantity above 3x IQR fence (37 units) | 41,406 |

Line revenue (quantity x price) is heavily skewed: median $15.31, 99th percentile $290, maximum $263,520. Quantity quantiles: 0.1%: -113, 1.0%: -3, 50.0%: 3, 99.0%: 100, 99.9%: 500.

### Rows by country label (raw)
| country | rows | invoices | customers |
|---|---|---|---|
| United Kingdom | 981,330 | 49,108 | 5,410 |
| EIRE | 17,866 | 806 | 5 |
| Germany | 17,624 | 1,095 | 107 |
| France | 14,330 | 746 | 95 |
| Netherlands | 5,140 | 250 | 23 |
| Spain | 3,811 | 188 | 41 |
| Switzerland | 3,189 | 123 | 22 |
| Belgium | 3,123 | 183 | 29 |
| Portugal | 2,620 | 124 | 24 |
| Australia | 1,913 | 117 | 15 |
| Channel Islands | 1,664 | 79 | 14 |
| Italy | 1,534 | 92 | 17 |

![Missing values and quality issues in the raw workbook](../outputs/figures/dq_missing_and_issues.png)

*Figure: Missing values and quality issues in the raw workbook.* 22.8% of raw rows have no customer ID; 34,335 rows are exact duplicates (mostly the December 2010 overlap between sheets) and 19,494 lines are cancellations. **Business relevance:** Customer-level models can use only identified rows, so revenue attributed to customers is a subset of total sales.

![Return rate over time and quantity outliers](../outputs/figures/dq_returns_and_outliers.png)

*Figure: Return rate over time and quantity outliers.* Returns average 1.4% of monthly sales value (range 0.6%-5.6%). Quantities are heavy-tailed: the median line is a handful of units while a few wholesale lines exceed 5,000 units. **Business relevance:** Return behaviour is a customer-level signal, and extreme quantities mean revenue metrics should use medians or logs.


## Interpretation
The data describe a UK-based online wholesaler of giftware selling mostly to businesses (median order around $300, no Saturday trading). About a fifth of rows have no customer ID; they can count toward revenue and product analysis but not toward customer models. Country is the only location attribute.

## Limitations
One retailer, two years, no product hierarchy, no prices before discounts, no margins, and no customer attributes beyond country. Missing customer IDs are not random (they concentrate in some invoices), so customer-level totals understate revenue.
