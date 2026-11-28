# 2. Data cleaning

## Methods
`data/cleaning.py` applies ordered, logged rules; each step records the rows it touched, so this report is generated from the run itself. Raw rows are never edited: cleaned tables are new files in `data/processed/`.

1. **Text standardization:** trim invoices, upper-case stock codes, collapse whitespace in descriptions and country labels.
2. **Sheet overlap:** both sheets hold 1-9 December 2010. The rows are verified to be identical as a multiset, then the second copy is dropped.
3. **Exact duplicates within a sheet** (same invoice, item, quantity, price, timestamp, customer, country) are dropped.
4. **Cancellations** (prefix C) move to a separate returns table used for return-behaviour features; **bad-debt adjustments** (prefix A) are dropped.
5. **Non-product codes** (POST, DOT, M, m, D, C2, C3, BANK CHARGES, AMAZONFEE, PADS, B, S, …) move to a fees table.
6. **Invalid values:** unit price <= 0 and non-cancellation quantity <= 0 (stock write-offs, none with a customer) are dropped.
7. **Descriptions:** each stock code receives its most frequent description (fixes missing and variant spellings).
8. **Reversed orders:** a purchase exactly reversed by a cancellation from the same customer, for the same item and quantity, within 30 days is removed together with its cancellation (one-to-one matching). This removes order-entry errors such as the 80,995-unit line, whose net revenue is zero.
9. **Invoice consistency:** each invoice gets one timestamp (its first line) and one country label.
10. **Enrichment:** revenue, ISO-3166 country codes (`EIRE` -> IRL, `RSA` -> ZAF, `Channel Islands` -> CHI as published by the World Bank; `Unspecified`, `European Community`, `West Indies` stay unmapped), keyword product category, and day/month keys.

Lines without a customer ID are **kept** in the sales table (flag `hasCustomer`) and excluded only from customer-level models.

## Results
| step | rowsAffected | rowsRemaining | lineRevenueAffected |
|---|---|---|---|
| raw | 0 | 1,067,371 | — |
| currency_conversion | 1,067,371 | 1,067,371 | — |
| sheet_overlap | 22,523 | 1,044,848 | — |
| exact_duplicates | 11,812 | 1,033,036 | 85,353 |
| cancellations | 19,104 | 1,013,932 | -2,302,057 |
| bad_debt_adjustments | 6 | 1,013,926 | — |
| non_products | 4,626 | 1,009,300 | 1,292,362 |
| invalid_price | 5,962 | 1,003,338 | — |
| negative_quantity_non_cancellation | 0 | 1,003,338 | — |
| canonical_description | 58,119 | 1,003,338 | — |
| missing_description | 0 | 1,003,338 | — |
| reversed_orders | 4,418 | 998,920 | 827,512 |
| invoice_consistency | 5,688 | 998,920 | — |
| missing_customer_flag | 226,761 | 998,920 | — |

Outputs: **998,920 sales lines**, 13,496 return lines, 36,369 customer orders, 5,843 customers, 4,716 products, 40 ISO countries; net merchandise revenue $30.18M, of which 86.5% is attributable to identified customers. 27 lines above 5,000 units remain, flagged (`isQuantityOutlier`) rather than removed, because they are genuine wholesale orders.

Processed datasets: `salesLines` (transaction analysis), `customerOrders` (invoice-level, customer analysis), `returnLines`, `feeLines`; customer, product, and market tables are derived in the feature modules.

**Automated validation** (`data/validation.py`, also run in `tests/`): 21 of 21 checks passed — no cancellations or non-products in sales, positive prices and quantities, revenue = quantity x price, one date and one country per invoice, every named country has an ISO code, order revenue reconciles with lines, and every source row appears once.

![Rows removed at each cleaning step](../outputs/figures/dq_cleaning_impact.png)

*Figure: Rows removed at each cleaning step.* Cleaning keeps 93.6% of raw rows as merchandise sales; the sheet overlap and cancellations are the largest removals. Cancellations are not discarded: they form the returns table used for return-behaviour features. **Business relevance:** Every downstream metric is computed on documented, reproducible rules, so revenue and model results can be audited.


## Interpretation
Cleaning removes about 6.4% of raw rows. The most consequential decisions are keeping anonymous lines for revenue analysis and matching reversals, which prevents a few cancelled bulk orders from distorting customer value.

## Limitations
Reversal matching only catches exact quantity matches; partial returns stay in the returns table. Within-sheet exact duplicates could occasionally be genuine repeated scans; removing them is the conservative choice. Category labels come from keyword rules (see report 7) and leave about 10% of revenue as "other".
