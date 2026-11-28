# 3. Exploratory data analysis

Each analysis has its own module in `src/opportunityEngine/analysis/` and writes its own figures, tables, and metrics JSON.

## Revenue (`edaRevenue.py`)
Net merchandise revenue is $30.18M ($14.33M in 2010; $14.56M in 2011 up to 9 December). The median customer order is $473 and the mean $718. The peak month is 2011-11. The UK supplies 85.3% of revenue. Revenue is concentrated: the top 10% of customers produce 63.2% of identified revenue (Gini 0.74) and the top 20% of products 77.8%.

![Monthly revenue and median order value](../outputs/figures/rev_monthly_trend.png)

*Figure: Monthly revenue and median order value.* Revenue peaks in November 2011 at $2.28M; every year ramps from September to November ahead of Christmas. Median order value stays in a narrow band ($405-$507), so the autumn peak comes from more orders rather than larger ones. **Business relevance:** Retention and cross-sell campaigns should be timed for late summer, before the autumn order wave.

![Seasonality: 2010 versus 2011 by calendar month](../outputs/figures/rev_seasonality_yoy.png)

*Figure: Seasonality: 2010 versus 2011 by calendar month.* Months Jan-Nov 2011 vs 2010: median year-over-year change +1.7% (range -14.7% to +30.4%). The seasonal shape repeats almost exactly, which makes calendar month a reliable feature. **Business relevance:** Demand forecasts must model seasonality explicitly; comparing November with June would mislead.

![Revenue concentration across customers and products](../outputs/figures/rev_concentration_lorenz.png)

*Figure: Revenue concentration across customers and products.* The top 10% of customers generate 63% of identified revenue and the top 20% generate 77%; the top 20% of products generate 78%. **Business relevance:** Losing a few high-value accounts would materially cut revenue, so retention efforts should be ranked by value at risk.

![Revenue by country](../outputs/figures/rev_country_contribution.png)

*Figure: Revenue by country.* The United Kingdom provides 85.3% of revenue. Among export markets, Ireland, Netherlands and Germany lead, together 8.0% of total revenue. **Business relevance:** Export markets are small individually but they are where geographic growth opportunities and country context can matter.

![Return rate by category](../outputs/figures/rev_returns_by_category.png)

*Figure: Return rate by category.* Return rates range from 0.5% (garden outdoor) to 2.6% (lighting candles). **Business relevance:** Recommendations should avoid pushing categories with high return rates unless margins justify it.


## Customers (`edaCustomers.py`)
5,843 identified customers; 72.3% ordered more than once. Median orders per customer 3, median spend $1,345 (mean $4,468). Median days since last order at the end of the data: 95. Median gap between order days 32 days; 70.8% of repeat orders arrive within 60 days. A median 20.3% of a monthly cohort orders again the next month.

![Recency, frequency, and monetary distributions](../outputs/figures/cust_rfm_distributions.png)

*Figure: Recency, frequency, and monetary distributions.* 28% of customers ordered only once; frequency and spend are right-skewed (median 3 orders, median spend $1.3k, mean $4.5k). **Business relevance:** Skewed distributions call for log transforms or rank scores (RFM quintiles) in models and segments.

![Cohort retention heatmap](../outputs/figures/cust_cohort_retention.png)

*Figure: Cohort retention heatmap.* A median 20% of a new cohort orders again in the following month; retention stays in the teens and rises again each November as earlier customers return for the holiday season. The December 2009 cohort is excluded because it mixes in long-standing customers. **Business relevance:** Repeat buying happens but is slow and seasonal, so a structured second-order programme timed before the autumn peak is a clear opportunity.

![Purchase intervals and observed lifetime](../outputs/figures/cust_purchase_intervals.png)

*Figure: Purchase intervals and observed lifetime.* Half of repeat orders arrive within 32 days of the previous one and 90% within 148 days. Lifetimes are cut off by the two-year window, so they are observed (censored) lifetimes, not true customer lifetimes. **Business relevance:** 71% of repeat orders arrive within 60 days, so a 60-day window matches the typical repurchase cycle; it is the repeat-purchase target horizon.


## Products (`edaProducts.py`)
4,716 products; 1,041 (22.1%) generate 80% of revenue. The median invoice contains 15 distinct products. The strongest frequent pair is Lunch Bag Suki Design with Lunch Bag Spaceboy Design (lift 7.8).

![Top products by revenue and by reach](../outputs/figures/prod_top_products.png)

*Figure: Top products by revenue and by reach.* Regency Cakestand 3 Tier leads revenue; only 7 of the top-15 revenue products are also top-15 by customer reach, so a few items earn through large wholesale orders while others are bought by many customers in small amounts. **Business relevance:** Wide-reach products are natural entry points for cross-selling; high-revenue niche items suit targeted offers to the accounts that buy them.

![Basket size and category mix](../outputs/figures/prod_basket_composition.png)

*Figure: Basket size and category mix.* The median invoice holds 15 distinct products (mean 25.1); kitchen/dining and home decor are the largest categories (24% and 23% of revenue). **Business relevance:** Large mixed baskets mean co-purchase patterns are rich enough to support association-rule and collaborative-filtering recommendations.

![Co-purchase lift heatmap](../outputs/figures/prod_copurchase_heatmap.png)

*Figure: Co-purchase lift heatmap.* The strongest pair is Lunch Bag Suki Design with Lunch Bag Spaceboy Design (lift 7.8): bought together 7.8x more often than if independent. Colour variants of the same design (for example jumbo bags, hanging hearts) cluster together. **Business relevance:** Same-design variants are the safest cross-sell: customers who buy one colour often add another.

![Seasonality by product category](../outputs/figures/prod_category_seasonality.png)

*Figure: Seasonality by product category.* Seasonal (Christmas) goods peak in month 11 at 437% of their average month; lighting, textiles (hot-water bottles) and toys also rise in autumn, while garden items peak in spring and summer. **Business relevance:** Recommendations and stock planning should be season-aware: suggest Christmas lines from August, garden lines in spring.


## Geography (`edaGeography.py`)
40 countries, 18 with 10+ customers. Export markets provide 14.6% of revenue; their median order ($663) is larger than the UK's ($463), while repeat rates are similar (70.1% vs 72.5%). Largest export markets: Ireland, Netherlands, Germany, France, Australia.

![World map of export revenue](../outputs/figures/geo_choropleth_revenue.png)

*Figure: World map of export revenue.* Export revenue is concentrated in Western Europe, led by Ireland and Netherlands; outside Europe, Australia, Japan, and the United States are the only sizeable markets. Small markets (Channel Islands, Singapore, Hong Kong, Malta) are drawn as dots. **Business relevance:** Geographic expansion analysis should focus on European markets where the retailer already has customers to learn from.

![Country comparison: value and repeat buying](../outputs/figures/geo_country_comparison.png)

*Figure: Country comparison: value and repeat buying.* Several export markets out-spend the UK per customer (UK $4,834); intervals for repeat rates are wide because most countries have under 30 customers. **Business relevance:** Small-sample countries need interval-aware scoring: a 100% repeat rate from 5 customers is weaker evidence than 80% from 90.

![Country category preferences](../outputs/figures/geo_category_index.png)

*Figure: Country category preferences.* The strongest over-index is toys games in Sweden (394). Across export markets the median country over-indexes on toys games, kitchen dining and under-indexes on jewellery, textiles, seasonal. **Business relevance:** Country-category indices identify which ranges to lead with in each market and feed the geographic opportunity scores.


## Time (`edaTime.py`)
604 trading days with a median of 61 invoices per day; the busiest slot is Wed at 12:00 and there are only 30 Saturday orders. 8 weeks are flagged as anomalies (robust z > 3 against a rolling median).

![Weekly revenue and anomalies](../outputs/figures/time_weekly_anomalies.png)

*Figure: Weekly revenue and anomalies.* 8 weeks deviate strongly from the rolling baseline: 5 unusually low (mostly the Christmas-New Year shutdown) and 3 unusually high (short spikes driven by large wholesale orders). None marks a lasting change in demand. **Business relevance:** Anomaly flags separate one-off spikes from trend changes, the same idea as Terrata's change detection applied to sales.

![Weekday and hour patterns](../outputs/figures/time_weekday_hour.png)

*Figure: Weekday and hour patterns.* Orders cluster on weekdays between 10:00 and 15:00 (busiest: Wed 12:00). Saturday has only 30 orders in two years, consistent with a business-to-business wholesaler that is effectively closed on Saturdays. **Business relevance:** Outreach timed for weekday late mornings reaches buyers when they are already ordering.


## Inferential statistics (`statisticalTests.py`)
Six pre-specified tests, adjusted for multiple comparisons (Holm for the family-wise error rate, Benjamini-Hochberg for the false discovery rate). The unit of analysis is stated for each; the country-level test uses one row per country.

| id | question | test | unit | n | pValue | pHolm | pBH | effect |
|---|---|---|---|---|---|---|---|---|
| H1 | Do export and UK order values differ? | Mann-Whitney U (two-sided) | order | 3178 export / 33171 UK | 6.75e-141 | 3.38e-140 | 2.03e-140 | rank-biserial r = 0.271; medians $664 vs $463 |
| H2 | Does order value differ by weekday? | Kruskal-Wallis | order | 36339 | 3.53e-09 | 1.41e-08 | 7.06e-09 | epsilon^2 = 0.0012 |
| H3 | Does the repeat-customer rate differ by region? | Chi-square test of independence | customer | 5843 | 6.04e-03 | 1.21e-02 | 7.25e-03 | Cramer's V = 0.042; repeat rates {'Outside Europe': 0.547, 'Rest of Europe': 0.733, 'UK': 0.725} |
| H4 | Is country GDP per capita associated with median order value? | Spearman rank correlation | country | 25 | 8.06e-02 | 8.06e-02 | 8.06e-02 | rho = 0.356 |
| H5 | Did order value change from 2010 to 2011 (Jan-Nov)? | Welch t-test on log order value | order | 16583 / 16136 | 2.74e-04 | 8.22e-04 | 4.11e-04 | Cohen's d = 0.040; geometric means $410 vs $427 |
| H6 | Does the category mix differ between UK and export buyers? | Chi-square test of independence | sales line | 998061 | 0.00e+00 | 0.00e+00 | 0.00e+00 | Cramer's V = 0.074 |

![Hypothesis test results (Holm-adjusted)](../outputs/figures/stats_hypothesis_tests.png)

*Figure: Hypothesis test results (Holm-adjusted).* 5 of 6 null hypotheses are rejected after Holm correction. With hundreds of thousands of lines, tiny effects become significant, so the effect sizes in the table matter more than the p-values. **Business relevance:** Statistical significance is reported alongside effect size so that business decisions rest on differences large enough to matter.

![GDP per capita against median order value](../outputs/figures/geo_gdp_vs_order_value.png)

*Figure: GDP per capita against median order value.* Across 25 countries with 3+ customers the Spearman correlation is 0.36. Order size is driven by the type of business buying (small shops vs large importers) more than by national income. **Business relevance:** National wealth alone is a weak guide to which markets will place large orders; customer behaviour matters more.


## Business implications
Demand is seasonal and concentrated in a minority of customers and products, so prioritization matters more than broad campaigns. Export customers place larger orders. Repeat buying is common over two years but slow month to month, which motivates predicting *who* will order next and *what* to offer.

## Limitations
Descriptive patterns are associations. December 2011 is partial. Significance tests on hundreds of thousands of lines detect trivially small effects; effect sizes are reported for that reason.
