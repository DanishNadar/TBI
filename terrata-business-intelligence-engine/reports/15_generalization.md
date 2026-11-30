# 15 · Generalization: unseen countries, other businesses, other catalogues

## What was hoped for

The long-term aim is Terrata: business intelligence for any business, anywhere, built from its own sales plus public context. That needs models that work beyond the one UK wholesaler studied here: for countries it never sold to, for other businesses, and for other product catalogues. This report tests each of those directly. Every test is held out: a country, state, or business is scored only by a model that never saw it.

## 1. Which countries become markets at all

All 208 World Bank countries with complete 2010 context were labelled by whether the retailer ever sold there (38 did). Logistic models built on trade theories were scored with repeated stratified 5-fold cross-validation.

| Theory | ROC-AUC | PR-AUC |
|---|---|---|
| logistic · all theories | 0.949 (±0.036) | 0.853 |
| logistic · gravity + proximity | 0.948 (±0.038) | 0.845 |
| logistic · gravity + Linder | 0.946 (±0.038) | 0.866 |
| logistic · gravity + digital | 0.943 (±0.039) | 0.837 |
| logistic · gravity | 0.943 (±0.037) | 0.831 |
| random forest · all theories | 0.925 (±0.054) | 0.835 |
| logistic · distance | 0.719 (±0.116) | 0.505 |

Base rate: 18.3%. Distance alone reaches 0.719; adding market size and income (gravity) lifts it to about 0.95. Whether a country buys from a UK gift wholesaler is highly predictable from public statistics.

## 2. Leave-one-country-out: how much, and how they buy

Among countries that did buy, each was predicted from all the others (one fold per country), comparing five model families on six theory blocks against the mean of the other countries.

| Target | Countries | Best model | MAE | Naive MAE | Difference (95% CI) | Spearman |
|---|---|---|---|---|---|---|
| logRevenue | 36 | random forest · gravity | 1.070 | 1.772 | -0.702 (-1.037 to -0.358) | 0.73 |
| logCustomers | 36 | ridge · gravity | 0.686 | 1.214 | -0.528 (-0.770 to -0.290) | 0.75 |
| repeatRate | 20 | ridge · distance | 0.102 | 0.103 | -0.000 (-0.017 to +0.021) | 0.19 |
| logMedianOrderValue | 20 | random forest · gravity + digital | 0.271 | 0.278 | -0.007 (-0.058 to +0.047) | 0.07 |

Market **size** generalizes: log revenue error falls from 1.77 to 1.07, an interval that excludes zero. Customer **behaviour** does not: repeat rate and median order value in an unseen country are predicted no better than the average of other countries. Context says where demand is, not how buyers there behave.

Gravity OLS on the 36 markets: R² 0.61.

## 3. Countries outside the dataset

The best presence model (logistic · all theories) and size model (random forest · gravity) scored all 208 countries, 170 of which never appear in the transactions. 48 of those lie within the range of the training markets; the rest are flagged as extrapolation (nearest training market farther than the 95th percentile of training-market spacing).

There is no ground truth for a market the retailer never served, so the scores were checked against an independent signal: the UK's actual 2010 exports of gift and homeware goods (UN Comtrade, HS chapters 39, 42, 48, 63, 69, 70, 83, 94, 95) to each unseen country. Spearman correlation with predicted presence: 0.69; with expected revenue: 0.60 (155 countries); distance alone: 0.33. For markets the retailer did serve, its revenue and UK exports correlate at 0.63, so the proxy is reasonable.

Highest expected revenue among unseen countries (presence probability in brackets): Luxembourg (0.49, extrapolation), Isle of Man (0.33, extrapolation), New Zealand (0.72), Slovenia (0.66), Qatar (0.41, extrapolation), Kuwait (0.46), Monaco (0.10, extrapolation), Puerto Rico (US) (0.45).

These are hypotheses, not forecasts: a high score can mean an untapped market or a reason the retailer stayed out (regulation, shipping, language) that the features cannot see.

## 4. Do customer models travel between countries?

A repeat-purchase model trained only on UK customers scored 1346 export customer snapshots in 38 countries: ROC-AUC 0.769, against 0.781 on UK customers, 0.767 for a model that also saw export customers, and 0.774 for the RFM rule. Buying rhythm transfers across countries almost unchanged, but on foreign customers no learned model beats RFM.

## 5. A second and third business

The same eight portable features (recency, frequency, monetary, tenure, average order value, mean interval, recent orders, recent spend) were built for Olist, a Brazilian marketplace, and CDNOW, a US music retailer, with time-split train and test cutoffs and the same 60-day target.

| Business | Customers | Repeat customers | Test base rate | UK model, zero-shot | UK model, percentile features | Own model | RFM rule |
|---|---|---|---|---|---|---|---|
| Olist marketplace (Brazil) | 94,989 | 3.0% | 0.46% | 0.578 | 0.582 | 0.609 | 0.582 |
| CDNOW music (US) | 23,502 | 49.0% | 11.87% | 0.807 | 0.809 | 0.813 | 0.815 |

CDNOW: the UK model works on a different business, country, decade, and product type, and expressing features as within-business percentiles closes most of the gap to a model trained on CDNOW itself. Olist: almost nobody buys twice (3% of customers ever repeat), so there is little behaviour to predict and every method is weak. RFM is the most portable method of all.

## 6. Gravity inside Brazil

Olist revenue by the 27 Brazilian states, against 2017 IBGE population and GDP per capita and distance from SP (where 64% of seller revenue originates): R² 0.95; leave-one-state-out MAE 0.27 against 1.24 for the mean. Distance decays demand here too. Applying the UK wholesaler's country elasticities unchanged ranks the states at Spearman 0.81, but population alone reaches 0.86: the theory transfers, the fitted numbers do not add anything.

## 7. Product semantics across businesses

The UK keyword taxonomy describes 90% of the wholesaler's own revenue but only 11 of 72 Olist categories (11% of revenue). A looser stem match over UK description words maps 55 categories (76% of revenue), but most of those matches are wrong: against a hand audit of Olist's 25 largest categories, keyword mappings are right 100% of the time they map anything, stem mappings only 28% (bed_bath_table becomes toys, health_beauty becomes stationery). Coverage and correctness trade off; neither method understands the products. Category preferences do not carry over (Spearman -0.29 across 8 shared categories), and co-purchase patterns cannot be compared: 0.8% of Olist orders span two categories against 86% of UK invoices. Unmapped Olist categories include health_beauty, watches_gifts, bed_bath_table, sports_leisure, computers_accessories, furniture_decor.

Semantic transfer failed with keyword and stem methods. It needs a shared product ontology or multilingual text embeddings, and catalogues that overlap; that is future work for Terrata.

## What generalizes, and what does not

| Generalizes | Does not (yet) |
|---|---|
| Where demand is: country presence and size from public statistics | How buyers in a new country behave (repeat rate, order value) |
| Buying-rhythm models across countries and to another repeat-purchase business | Customer models for a marketplace where almost nobody repeats |
| The gravity theory, from countries to Brazilian states | The fitted coefficients themselves |
| RFM as a universal baseline | Product vocabulary, preferences, and co-purchase rules across catalogues |

## Limits

Thirty-six export markets is a small sample, and most are European. Unseen-country scores cannot be validated without selling there; UK export flows are a proxy, not ground truth. Olist and CDNOW differ from the wholesaler in era, currency, and business model, so a failure to transfer can come from any of those differences. Sources: World Bank WDI (CC BY 4.0), UN Comtrade public preview, mledoze/countries (ODbL), Olist public dataset (CC BY-NC-SA 4.0), CDNOW sample (Fader and Hardie), IBGE SIDRA tables 6579 and 5938.
