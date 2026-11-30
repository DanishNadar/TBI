// Speaker script for every slide, keyed by slide id. Numbers are read from research.json so the script always matches the outputs.
import { R, fmt, markets } from '../data'

const K = R.kpis
const G = R.grains
const usdM = (v: number) => `$${(v / 1e6).toFixed(1)} million`
const rp = (m: string) => (R.repeat.models as { model: string; label: string; rocAuc: number; prAuc: number; precisionAt100: number }[]).find((x) => x.model === m)!
const cv = (m: string) => (R.value.models as { model: string; label: string; mae: number; valueWeightedMae: number; top10RevenueCapture: number; totalBias: number }[]).find((x) => x.model === m)!
const rec = (m: string) => (R.recs.models as { method: string; hitRateAt10: number; precisionAt10: number; ndcgAt10: number }[]).find((x) => x.method === m)!
const strat = (s: string) => (R.engine.rankingComparison as Record<string, number | string>[]).find((x) => String(x.strategy).startsWith(s))!
const mk = (c: string) => markets.find((m) => m.countryCode === c)!
const cleanStep = (s: string) => (R.cleaning as { step: string; rowsAffected: number }[]).find((c) => c.step === s)!.rowsAffected
const nc = (scope: 'uk' | 'exports', key: string) => (R.nowcast[scope].rows as { key: string; mae: number; diffVsCalendar: number; diffCiLow: number; diffCiHigh: number; maeHolidayDays: number | null }[]).find((r) => r.key === key)!
const ablB = (R.customerAblation as { experiment: string; task: string; model: string; delta: number | null; deltaLow: number | null; deltaHigh: number | null; mae: number | null }[])
const custAbl = (e: string, task: string) => ablB.find((c) => c.experiment === e && c.task === task && c.model === 'gradientBoosting')!
const rfAbl = (R.marketAblation as { label: string; maeLog: number; diff: number | null; diffLow: number | null; diffHigh: number | null; p: number | null }[]).filter((a) => a.label.endsWith('· Random forest'))
const rfBase = rfAbl.find((a) => a.label.startsWith('Transactions only'))!
const rfBest = rfAbl.reduce((a, b) => (a.maeLog < b.maeLog ? a : b))
const naive = (R.marketAblation as { label: string; maeLog: number }[]).find((a) => a.label.startsWith('Historical baseline'))!
const B = R.fx.bridge, EL = R.fx.elasticity, CAL = R.calendar, WX = R.weather, SEM = R.semantics
const champ = (R.rfmSegments as { segment: string; customers: number; revenue: number }[]).find((r) => r.segment === 'Champions')!
const rfmTot = (R.rfmSegments as { revenue: number; customers: number }[]).reduce((a, b) => ({ revenue: a.revenue + b.revenue, customers: a.customers + b.customers }), { revenue: 0, customers: 0 })
const oppTotal = Object.values(R.engine.opportunityCounts as Record<string, number>).reduce((a, b) => a + b, 0)
const ex = R.examples as { typeLabel: string; title: string; score: number; confidence: string }[]
const play = R.playbook as { countryName: string; action: string; contactBy: string | null }[]
const ex0 = (CAL.exportEventStudy as { offset: number; index: number; ciLow: number; ciHigh: number }[]).find((r) => r.offset === 0)!

export const NOTES: Record<string, string[]> = {
  opening: [
    'Delivery: The opening plays a short Earth sequence (about four seconds); press Skip intro or simply advance if you need to move on.',
    'Say: My project is the Terrata Business Intelligence Engine. I started with the CSP 571 / DS 451 dataset, Online Retail II, about 1.067 million invoice lines from a UK giftware wholesaler, and asked how far I could take it: from raw lines to a ranked list of things the business should actually do next.',
    `Technical: The globe is drawn from the data. The orange point is the retailer in the UK, and every arc goes to one of the ${R.markets.filter((m: { countryCode: string; geometry: unknown }) => m.geometry && m.countryCode !== 'GBR').length} other markets that actually placed orders, with width set by that market’s historical revenue. Nothing here is live; it is 2009 to 2011.`,
    'Why it matters: Most retail analytics stops at “what happened”. The research question is whether behaviour, product relationships, and external context can tell a business what to investigate next, better than descriptive reports.',
    'Limitation: Everything here is historical, one company, 2009 to 2011. I’ll keep separating what was validated from what is proposed.',
    'Transition: The talk has six acts. Act one is simply understanding what this dataset contains.',
  ],
  problem: [
    `Say: The business is a wholesaler selling to small shops. After cleaning there are ${fmt.int(K.orders)} orders from ${fmt.int(K.customers)} identified customers in ${K.countries} countries, about ${usdM(K.netRevenue)} in revenue once converted to dollars.`,
    `Technical: The left panel is what a standard BI report shows. The top 10% of customers bring ${fmt.pct(K.concentration.customerTop10Share, 0)} of identified revenue. That is true, and it still doesn’t tell an account manager whom to call on Monday.`,
    'Why it matters: (Advance) These are the five decisions that reports can’t answer: who buys next, what to recommend, who needs attention, which countries to look at, and when to approach each market. (Advance) Each one becomes a model, and the slide numbers show where.',
    'Limitation: The dataset has no margins, costs, or marketing actions, so “opportunity” here means predicted demand, never proven profit.',
    'Transition: Before any model, I had to understand what the eight columns can and can’t support.',
  ],
  lineage: [
    'Say: This is the whole project in one picture. Eight columns on the left. Everything in the middle is something I engineered from them, and on the right are the five tables the models actually use. Hover a column and you see everything built from it.',
    `Technical: Quantity times Price, converted at the day’s FRED rate, gives line value. Customer ID plus InvoiceDate gives recency, frequency, and purchase intervals. Invoice plus StockCode gives baskets and co-purchase statistics. Description gives categories and, later, semantic product families. Country plus InvoiceDate gives country-quarter demand and is the only way external data can attach.`,
    `Why it matters: The key idea is grain. A transaction line, a customer snapshot, and a country-quarter are different things. There are ${fmt.int(G.salesLines)} cleaned lines, ${fmt.int(G.snapshotSplits.train + G.snapshotSplits.validation + G.snapshotSplits.test)} labelled customer snapshots, but only ${G.countryQuarters} country-quarter rows. That difference explains a lot of the results later, especially why the geographic models are noisy.`,
    `Limitation: Customer ID is missing on ${fmt.pct(K.rawCustomerMissingPct / 100)} of raw rows, and Country is the only geography: there are no addresses.`,
    'Transition: Before engineering anything, the raw lines had to be made trustworthy.',
  ],
  cleaning: [
    `Say: Cleaning is where a lot of the real work went. ${fmt.int(K.rawRows)} raw lines, ten ordered rules, each logged, and the raw file is never edited.`,
    `Technical: Step through the removals. The two workbook sheets overlap for nine days of December 2010, ${fmt.int(cleanStep('sheet_overlap'))} rows, verified identical and dropped once. ${fmt.int(cleanStep('exact_duplicates'))} exact duplicates. Cancellations move to a returns table because return rate becomes a feature. Postage and fees come out, or POSTAGE becomes a top product. ${fmt.int(cleanStep('reversed_orders'))} purchases exactly reversed within 30 days are removed in pairs, including an 80,995-unit order error. Then prices are converted to dollars, stock codes upper-cased, and country labels mapped to ISO codes.`,
    `Why it matters: Every downstream statistic depends on this. Without the reversal matching, one customer looks like the biggest account in the company. We end at ${fmt.int(K.salesLines)} sales lines, and 21 automated checks pass, like revenue equals quantity times price and one date per invoice.`,
    'Limitation: Anonymous lines are kept for revenue, product, and country totals but excluded from customer models, so customer-level results describe identified customers only.',
    'Transition: With clean data, the next step was simply asking it questions.',
  ],
  eda: [
    'Say: I asked five questions of the cleaned data. Each tab is a question, and the blue card says which model it led to.',
    `Technical: Are customers equally valuable? No: the top 10% hold ${fmt.pct(K.concentration.customerTop10Share, 0)}, Gini ${K.concentration.customerGini.toFixed(2)}. Do they buy regularly? ${fmt.pct(K.repeatCustomerShare, 0)} order more than once, median gap ${K.medianIntervalDays} days, and ${fmt.pct(K.shareWithin60Days, 0)} of repeat orders land within 60 days, which is where the 60-day prediction window comes from. Seasonality: September to November ramps every year. Products: a median basket has ${K.medianBasketItems} different items. Countries: export orders are larger, median ${fmt.usd(K.exportMedianOrderValue)} versus ${fmt.usd(K.ukMedianOrderValue)}.`,
    'Why it matters: These aren’t decorative facts. Concentration made prioritization worth modelling, the rhythm set the target window, basket variety made recommendations feasible, and country differences motivated geographic models.',
    'Limitation: With a million lines, almost everything is “significant”, so the expander reports effect sizes next to Holm-corrected p-values.',
    'Transition: Next, the features those findings called for.',
  ],
  features: [
    `Say: This is the feature-engineering layer. The tabs are four grains. Customer features live on customer snapshots: one row per customer per monthly cutoff, ${G.customerFeatureColumns.length} columns.`,
    'Technical: Recency, frequency, and monetary value are the classic three. I added rhythm, the mean and variability of gaps between orders, and recency divided by the usual gap, which says whether a customer is late. Product features are pair statistics and embeddings. Geographic features are quarterly country totals. External features join by country and date.',
    'Why it matters: The external tab says it explicitly: national indicators describe a market, never a person. A shop in Lyon doesn’t have France’s GDP per capita.',
    'Limitation: Skewed features are log-transformed and standardized for linear models, PCA, and K-Means; trees use raw values. Every customer feature uses only orders strictly before its cutoff.',
    'Transition: That ends Act one. The data are concentrated, rhythmic, seasonal, and basket-rich. Act two asks whether behaviour predicts customers.',
  ],
  segmentation: [
    `Say: The traditional answer to “who are my customers” is RFM: score recency, frequency, and money from 1 to 5 and apply rules. Champions are ${fmt.pct(champ.customers / rfmTot.customers, 0)} of customers and ${fmt.pct(champ.revenue / rfmTot.revenue, 0)} of revenue. It’s the right baseline because a business can do it in a spreadsheet.`,
    '(Advance) Technical: Then I gave clustering more to work with: sixteen behavioural features, standardized, compressed with PCA. PC1 is engagement; PC2 is tenure and recent trend. K-Means and Gaussian mixtures cluster in that space, and k = 4 was the finest solution that stayed stable when refit on bootstrap samples. The technical panel has the objectives.',
    `Why it matters: (Advance) The result surprised me a bit: silhouette ${R.segComparison[0].silhouette.toFixed(2)}, so the clusters overlap and customers form a continuum. Agreement with RFM is ARI ${R.segComparison[0].ariWithRfm.toFixed(2)}. Richer features didn’t produce better decisions; they re-described engagement tiers RFM already had.`,
    'Limitation: Segments say who was valuable, not who will buy. Useful for messaging tone, not for a call list.',
    'Transition: So the next step was prediction.',
  ],
  repeat: [
    'Say: First predictive question: will a customer order in the next 60 days? The setup matters more than the algorithm.',
    `Technical: At each monthly cutoff, features use only earlier orders and the label looks only forward. Toggle “show leakage”: a 90-day window that crosses the cutoff would literally contain the answer. Splits are chronological: train on 2010 cutoffs (${fmt.int(R.repeat.splitSizes.train)} snapshots), tune on spring 2011, and score once on August to October 2011 (${fmt.int(R.repeat.splitSizes.test)}). Repo tests change future rows and assert no feature moves.`,
    `Why it matters: (Advance) Gradient boosting reaches ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for the RFM rule, PR-AUC ${rp('gradientBoosting').prAuc.toFixed(3)} versus ${rp('rfmRule').prAuc.toFixed(3)}, and ${Math.round(rp('gradientBoosting').precisionAt100 * 100)} of its top 100 really ordered versus ${Math.round(rp('rfmRule').precisionAt100 * 100)}. ROC-AUC is the chance a buyer ranks above a non-buyer; PR-AUC is stricter because only about a third of snapshots are positive. (Advance) The drivers are rhythm: usual gap, recency, frequency.`,
    `Limitation: Plain logistic regression is close behind (${rp('logistic').rocAuc.toFixed(3)}), so the signal is a few monotone features. Probabilities are less well calibrated than RFM’s, so I use them to rank first.`,
    'Transition: Knowing who orders is half of it; the other half is how much.',
  ],
  value: [
    'Say: Customer value means dollars spent in the next 90 days, and zero if they don’t order. That is a different problem from purchase probability: the target is zero-inflated and heavy-tailed.',
    `Technical: The two cards are real customers. One has ${R.customers.active.frequency} orders and ordered ${Math.round(R.customers.active.recency)} days ago, predicted ${fmt.usd(R.customers.active.predictedSpend)}. The other has ${R.customers.quiet.frequency} orders but went quiet ${Math.round(R.customers.quiet.recency)} days ago, predicted ${fmt.usd(R.customers.quiet.predictedSpend)}. Lifetime value alone wouldn’t separate them.`,
    `Why it matters: (Advance) On plain MAE the naive baseline, last quarter’s spend, scores ${fmt.usd(cv('historicalBaseline').mae)} against ${fmt.usd(cv(R.value.bestModel).mae)} for the selected ${cv(R.value.bestModel).label.toLowerCase()}, because predicting zero is right for most people. On value-weighted error the baseline also wins (${fmt.usd(cv('historicalBaseline').valueWeightedMae)} against ${fmt.usd(cv(R.value.bestModel).valueWeightedMae)}), because the models over-predict levels. Where the model wins is ranking: its top decile captures ${fmt.pct(cv(R.value.bestModel).top10RevenueCapture, 0)} of oracle revenue versus ${fmt.pct(cv('historicalBaseline').top10RevenueCapture, 0)}, and finding the valuable customers is the business decision.`,
    `Limitation: (Advance) The chosen model over-predicts the test total by ${fmt.pct(cv(R.value.bestModel).totalBias, 0)}, so it ranks customers; it isn’t a revenue forecast. Survival analysis treats customers without a second order as censored, not lost: ${fmt.pct(R.survival.within90, 0)} reorder within 90 days, and Cox concordance on holdout is only ${R.survival.holdoutConcordance.toFixed(2)}.`,
    'Transition: Act two’s finding: behaviour predicts customers well. Act three asks what they buy together, and where they are.',
  ],
  network: [
    'Say: Products next. The EDA showed baskets of about fifteen items, so the natural question was which products travel together. Each dot is a product; each line is a pair from the top association rules.',
    'Technical: Support is how common a pair is. Confidence is P(B given A). Lift is confidence divided by P(B), and the two bars on the right show exactly that ratio for whichever rule you click. Rules need at least 30 shared baskets.',
    'Why it matters: The clusters are mostly the same design in different colours and sizes: herb markers, children’s tableware, storage boxes. People buy sets. That observation comes back later when product names become features.',
    'Limitation: Association isn’t causation, and colour variants may even cannibalize each other. So recommendations have to be tested on future purchases.',
    'Transition: Which is the next slide.',
  ],
  recommendation: [
    'Say: The test: for each customer, recommend ten products they have never bought, using only history before September 2011, then check what they actually added from September to December.',
    `Technical: The bestseller list gets a ${fmt.pct(rec('popularity').hitRateAt10)} hit rate. (Advance through the bars) Association rules, item-item collaborative filtering, SVD with 64 latent factors, and simple rank fusion each improve on it. (Advance) The learned reranker, a gradient-boosted classifier over candidates from all four generators, reaches ${fmt.pct(rec('reranker').hitRateAt10)}; NDCG roughly doubles.`,
    `Why it matters: Hit rate at 10 means at least one of ten suggestions was among their later new purchases. It is not a conversion rate: precision at 10 is about ${fmt.pct(rec('reranker').precisionAt10, 0)}.`,
    `Limitation: (Advance) The candidate pool only contains ${fmt.pct(R.recs.candidateRecall, 0)} of future new purchases, so that’s the ceiling for any reranker.`,
    'Transition: Customers and products covered; now geography.',
  ],
  markets: [
    `Say: The data only records a customer’s country. To model demand I aggregated lines into country-quarters: ${G.countryQuarters} rows, ${G.panelCountries} export countries times ${G.panelPeriods} quarters. The target is next quarter’s log revenue.`,
    `Technical: Months were too sparse for small markets, so quarters. Models: OLS, ridge, lasso, GAM, and random forest against seasonal naive, with the last two quarters held out. Market score combines forecast, growth, shrunk repeat rate, customer base, and context with documented weights.`,
    `Why it matters: Switzerland scores ${mk('CHE').marketScore?.toFixed(1)}: ${mk('CHE').customers} customers, ${fmt.pct(mk('CHE').repeatRate, 0)} repeat, forecast ${fmt.usd(mk('CHE').forecastNextQuarter ?? 0)} against ${fmt.usd(mk('CHE').sameSeasonLastYear ?? 0)} last year. The card also shows how the pound moved in francs, from the enrichment layer.`,
    `Limitation: The 80% range runs from ${fmt.usdK(mk('CHE').forecastInterval?.[0] ?? 0)} to ${fmt.usdK(mk('CHE').forecastInterval?.[1] ?? 0)}. Small markets swing with single accounts, so the message is “investigate”, not a revenue promise.`,
    'Transition: Act three’s finding: Country and InvoiceDate are the dataset’s only links to the outside world. Act four asks whether outside context adds signal.',
  ],
  data: [
    'Say: Online Retail II has no addresses, but Country and InvoiceDate are enough to attach outside data. The hypothesis: broader market conditions might improve predictions beyond purchasing behaviour.',
    'Technical: Each source joins at its own resolution. World Bank and Comtrade: country and year, lagged one year, because that’s what a planner would have had. OECD confidence: country and month, lagged a month. Exchange rates, holidays, weather: country and day. Product names: stock code. Country labels like EIRE and RSA were normalized to ISO-3 first.',
    'Why it matters: The right panel is important. These sources test different mechanisms: market size, sentiment, currency, business closures, product preference. They are not all the same kind of influence, so they shouldn’t be expected to behave the same.',
    'Limitation: National indicators are never treated as customer attributes, and every external feature attaches to a market, not a person.',
    'Transition: The first test used the annual sources from the original brief.',
  ],
  ablation: [
    'Say: This is the central scientific slide, and the result went against my original hypothesis. The design is an ablation: same task, same split, same models, add one block of features at a time.',
    `Technical: Country level: for the random forest, the lowest observed error is ${rfBest.label.split(' · ')[0]} at ${rfBest.maeLog.toFixed(3)} log MAE versus ${rfBase.maeLog.toFixed(3)} for transactions only, and seasonal naive is ${naive.maeLog.toFixed(3)}. The forest plot shows the difference with a bootstrap interval${rfBest.diffHigh !== null && rfBest.diffHigh > 0 ? ' that crosses zero' : ''}${rfBest.p !== null ? `, Wilcoxon p = ${rfBest.p.toFixed(2)}` : ''}. Not conclusive. (Advance) Customer level: behaviour adds ${custAbl('B', 'repeatPurchase').delta?.toFixed(3)} PR-AUC; World Bank changes it by ${custAbl('C', 'repeatPurchase').delta?.toFixed(4)}, and raises value error from ${fmt.usd(custAbl('B', 'customerValue').mae ?? 0)} to ${fmt.usd(custAbl('C', 'customerValue').mae ?? 0)}.`,
    `Why it matters: (Advance) Why? ${fmt.pct(K.ukRevenueShare, 0)} of revenue is UK, so the features are one constant for most customers; one value per country per year barely moves; and there are few export markets to learn from. This is a finding, not a failure to hide.`,
    'Limitation: Two years and a small panel mean small true effects would be hard to detect.',
    'Transition: That led to a sharper question: if broad annual indicators don’t help, would information that changes closer to when an order happens be more useful?',
  ],
  currency: [
    'Say: The first higher-frequency source is currency. Invoices are in pounds. I restated every line in dollars at that day’s Federal Reserve rate. The sales were still British; dollars are just the reporting unit.',
    `Technical: That makes it possible to separate what the business did from what the pound did. The bridge goes from Jan–Nov 2010 to Jan–Nov 2011: products that stopped selling, products new in 2011, volume and mix on continuing products, realised unit price, and exchange-rate translation. It reconciles exactly. FRED and ECB-derived rates agree within ${fmt.pct(R.fx.crossCheck.meanAbsRelativeGap, 2)}.`,
    `Why it matters: (Advance) Reported dollar growth was ${fmt.pct(B.growthUsd)}; at a constant rate it was ${fmt.pct(B.growthConstantCurrency)}. About ${fmt.pct((B.growthUsd - B.growthConstantCurrency) / B.growthUsd, 0)} of the headline was the pound. And ${fmt.int(B.productsLaunched)} new products added ${fmt.usdK(B.steps[2].value)} while continuing products sold less: a range-renewal business.`,
    'Limitation: “Price” here is realised revenue per unit, which mixes list-price changes with quantity discounts.',
    'Transition: Currency also changes what foreign buyers pay. Did that move demand?',
  ],
  fx: [
    'Say: A weaker pound makes UK goods cheaper for a Swiss or Swedish shop. ECB daily rates give each buyer’s own price of a one-pound item.',
    `Technical: (Advance) The panel is ${EL.marketMonths} market-months across ${EL.markets.length} export markets: log monthly revenue on the log value of the pound in the buyer’s currency at lags 0 to 2, with country and month fixed effects. Intervals come from a bootstrap that resamples whole countries. The placebo uses next month’s rate, which can’t cause this month’s orders.`,
    `Why it matters: The long-run estimate is ${EL.longRun.estimate.toFixed(1)}, the expected sign, but the interval runs from ${EL.longRun.ciLow.toFixed(0)} to plus ${EL.longRun.ciHigh.toFixed(0)}, and the placebo is just as large. So the honest conclusion is “not detectable”, and I don’t claim a demand response.`,
    'Limitation: Most markets share the euro, so after month effects only a few currencies identify anything; two years of lumpy importer orders is not enough.',
    'Transition: Currency is a slow-moving price signal. Holidays are a direct, mechanical one.',
  ],
  calendars: [
    `Say: Public holiday calendars for ${CAL.holidayMarkets} markets, joined on country and day. That join is analytically different from country-year: it lines up with the day an order is or isn’t placed.`,
    `Technical: Left: orders around a holiday, relative to the same weekday in the surrounding four weeks. The UK does no trading on bank holidays. Across ${CAL.exportEvents} export holiday events, a market orders ${ex0.index.toFixed(2)} times its normal amount on its own holiday, interval ${ex0.ciLow.toFixed(2)} to ${ex0.ciHigh.toFixed(2)}. Christmas and New Year are excluded because they’re the seasonal peak, not ordinary holidays.`,
    'Why it matters: Right: the Christmas clock, from 25% to 75% of each market’s seasonal-range revenue in its latest season. Markets differ by weeks, so a catalogue sent on the UK’s schedule is late for the earliest ones.',
    'Limitation: Some markets aren’t covered by the holiday API, and small markets have only a few seasonal orders per year.',
    'Transition: Holidays explain closures. Could weather explain what people want?',
  ],
  weather: [
    'Say: Daily ERA5 weather for every market. I used temperature anomalies: today’s temperature minus the normal for that date. Otherwise it would just rediscover that it’s cold at Christmas, which is seasonality, not weather.',
    `Technical: Each bar is the change in a category’s share of weekly UK revenue per degree warmer than normal, with month fixed effects and a 4-week block bootstrap. Total weekly demand changes ${WX.totalDemand.pctPerDegree.toFixed(1)}% per degree, interval ${WX.totalDemand.ciLow.toFixed(1)} to ${WX.totalDemand.ciHigh.toFixed(1)}: no reliable effect.`,
    `Why it matters: But the mix moves. Some categories gain share in warm weeks, others in cold ones, and ${WX.productsSignificant} of ${WX.productsTested} best-sellers respond at the 1% level against about ${(WX.productsTested * 0.01).toFixed(0)} expected by chance. Weather is a merchandising signal more than a volume signal.`,
    'Limitation: Wholesale buyers stock ahead, which dilutes same-week effects, and there’s one weather point per country.',
    'Transition: Now the real test: do these daily sources improve a daily forecast?',
  ],
  nowcast: [
    'Say: Same ablation logic as the World Bank experiment, at the daily level. For each month of 2011, a Poisson gradient-boosting model trained on all earlier days predicts every day of that month.',
    `Technical: The baseline is a calendar-only model that already knows weekdays, season, and days to Christmas. UK error is ${nc('uk', 'calendar').mae.toFixed(2)} orders per day. Adding holiday calendars brings it to ${nc('uk', 'holidays').mae.toFixed(2)}, adding weather to ${nc('uk', 'weather').mae.toFixed(2)}; the paired bootstrap interval is ${nc('uk', 'weather').diffCiLow.toFixed(2)} to ${nc('uk', 'weather').diffCiHigh.toFixed(2)}, clearly below zero. FX and confidence give ${nc('uk', 'markets').mae.toFixed(2)}: no further gain. Exports also improve with weather.`,
    'Why it matters: The line chart shows the mechanism: the calendar-only model predicts a normal day on bank holidays; the enriched model knows the business is closed. (Advance) So external data was never useless. It has to be relevant to the target and aligned with it in time and place.',
    'Limitation: Weather here is the observed weather, so this is a nowcast; a forward forecast would use weather forecasts. And this daily-orders MAE can’t be compared with the country-quarter revenue MAE: different target, different unit.',
    'Transition: Act four’s finding: annual context didn’t help; daily context did. Act five turns models into recommendations, starting with what products mean.',
  ],
  semantics: [
    'Say: Description was an original column I had only used through keyword categories. The co-purchase network showed sets of the same design, which suggested names carry real information.',
    `Technical: Each of ${fmt.int(SEM.products)} products is embedded twice: by name, TF-IDF with colours and sizes removed, and by basket, an SVD of the product-by-invoice matrix. K-Means on both gives ${SEM.themes.length} families, labelled by their most over-represented words.`,
    `Why it matters: Strongly co-bought pairs have name similarity ${SEM.coherence.meanSimilarityStrong.toFixed(3)} against ${SEM.coherence.meanSimilarityRandom.toFixed(3)} for random pairs. The cold-start test: for ${SEM.coldStart.newProducts} products launched after March 2011, I took the existing products with the most similar names, before any sales, and checked them against the new product’s eventual top-10 basket partners. Precision ${fmt.pct(SEM.coldStart.names.precisionAtK, 1)} versus ${fmt.pct(SEM.coldStart.random.precisionAtK, 1)} random, and bestsellers almost never.`,
    'Limitation: Absolute precision is low; it’s a starting point for a new product, not a finished recommender.',
    'Transition: Families also make market preferences readable.',
  ],
  taste: [
    'Say: Each cell is how much more or less of its revenue a market spends on a family than the business overall. Orange means it over-buys.',
    'Technical: Preference index = family share in the market ÷ family share overall. Momentum compares Jan–Nov 2011 with 2010. The discount ladder normalizes every line to its product’s small-order price and groups by units per line.',
    'Why it matters: Markets have distinct taste profiles that the UK-dominated totals hide, which is what a localized catalogue would use. Momentum matches the currency bridge: some families grew sharply while others faded. And prices stay at list up to 47 units per line, then step down.',
    'Limitation: Small markets’ profiles rest on few customers, so extreme indexes should be read with their revenue in mind.',
    'Transition: Now everything has to come together into decisions.',
  ],
  architecture: [
    'Say: This is where the pieces become one system: raw transactions, validation, features, models, geographic enrichment, ranking, recommendations, and finally Terrata. Click any stage.',
    `Technical: For customer growth the score is 0.45 × predicted-spend percentile + 0.35 × purchase probability + 0.20 × historical-spend percentile. Percentiles because spend is extremely heavy-tailed. The panel recomputes the score live for real customers from saved components and matches the pipeline.`,
    'Why it matters: The 0-to-100 score is a ranking index, not a probability. A 90 doesn’t mean a 90% chance of anything. Probability and spend are shown separately as predicted outcomes.',
    'Limitation: Weights are documented choices, checked by sensitivity analysis rather than learned.',
    'Transition: What the output actually looks like.',
  ],
  explorer: [
    `Say: These are real opportunities, quoted verbatim from the API output: the top-ranked one of each type. In total the engine produced ${oppTotal}.`,
    `Technical: Toggle “ML prediction” and you get a few numbers. The business view adds a title, a score with components, evidence, a confidence label, an action, uncertainty, and limitations. For example: ${ex[0].title}, score ${ex[0].score.toFixed(1)}, ${ex[0].confidence} confidence.`,
    'Why it matters: Forecasting revenue, predicting a purchase, ranking an opportunity, and estimating value are four different claims. The retention example says outright that a low probability is not churn.',
    'Limitation: None of these show incremental impact; that would need an outreach experiment with a control group.',
    'Transition: So is the combined list actually better?',
  ],
  backtest: [
    'Say: Experiment E: pretend it’s 1 September 2011, rank customers using only what was known then, and see what they did.',
    `Technical: At the top 500, the engine holds ${fmt.pct(strat('Opportunity').revenueCaptureAt500 as number)} of next-quarter revenue against ${fmt.pct(strat('RFM').revenueCaptureAt500 as number)} for RFM, a bootstrap interval of ${fmt.signedPct(R.engine.engineVsRfm.ciLow)} to ${fmt.signedPct(R.engine.engineVsRfm.ciHigh)}.`,
    `Why it matters: But ranking by historical spend gets ${fmt.pct(strat('Historical spend').revenueCaptureAt500 as number)}, so I don’t claim the engine wins everything. (Advance) Retention flags: ${fmt.pct(R.engine.retentionBacktest.flaggedNoOrderRate60d, 0)} of flagged customers didn’t order in 60 days versus ${fmt.pct(R.engine.retentionBacktest.highValueNoOrderRate60d, 0)} of high spenders overall, and rankings are stable across ${R.engine.sensitivityScenarios} weight scenarios. (Advance) The best ranking depends on the objective.`,
    'Limitation: One backtest cutoff; future work should add more.',
    'Transition: The last output combines the enrichment findings into dates.',
  ],
  playbook: [
    'Say: One row per export market: the engine score, an outreach window from that market’s own Christmas clock, the pound’s move in its currency, OECD confidence momentum, and the family it over-buys.',
    `Technical: The outreach window starts three weeks before a quarter of that market’s seasonal-range revenue usually arrives. For example, ${play[0].countryName}: ${play[0].action}`,
    'Why it matters: Each sentence is generated from the evidence in its row; nothing is typed by hand. That’s the step from a score to a dated, specific instruction.',
    'Limitation: The currency line is descriptive, since the elasticity wasn’t detectable; markets without enough seasonal orders get no date.',
    'Transition: Before moving on, what didn’t work.',
  ],
  lessons: [
    'Say: These are the results that changed the direction of the project. I think they’re among the most useful findings.',
    'Technical: Dirty data forced logged rules and checks. Leakage risk forced snapshot design. Clusters re-described RFM, so I moved to prediction. The naive baseline won plain MAE, so I chose a business metric. Annual context added nothing, which led to daily context. Exchange rates were inconclusive, weather moved mix not totals, the recommender has a recall ceiling, and the combined ranking isn’t best on every metric.',
    'Why it matters: Each card pairs the evidence with the decision it caused. That’s the research process, not a list of excuses.',
    'Limitation: I only list results that were actually run and saved; nothing here is hypothetical.',
    'Transition: Act five’s finding: ranked, evidence-backed opportunities, with an honest record of limits. Act six asks whether this could serve other businesses.',
  ],
  global: [
    'Say: Nothing in the pipeline is specific to the UK. It needs six things: a transaction id, a customer, a product, a time, a money value, and a geography.',
    'Technical: Online Retail II maps onto those exactly. A retailer in the US, Japan, Germany, or Brazil records the same structures, often with finer geography like store coordinates, which would allow finer context joins.',
    '(Advance) Why it matters: The distinction that matters is what transfers. The cleaning, schemas, leakage-safe snapshots, baselines, and evaluation design transfer. The trained model doesn’t: a model fit on 2009–2011 UK wholesale orders can’t be assumed to predict a present-day US retailer.',
    'Limitation: Every new business needs its own training, backtests, and context ablations.',
    'Transition: That generality is what connects the research to Terrata.',
  ],
  terrata: [
    'Say: Terrata is my existing location-intelligence application: map layers, world events, area briefs, and grounded answers. This research adds what a business’s own sales say about a place.',
    `Technical: Three levels of status. Built and tested here: the pipeline, a FastAPI service, versioned contracts, and ${oppTotal} exported opportunities. Designed against Terrata’s code: the response envelopes, ConfidenceBreakdown labels, GeoJSON for the economic map layer, and the collector interface. Proposed: actually loading markets into Terrata, briefs, Ask Terrata citations, and alerts.`,
    'Why it matters: The JSON on the right is real API output: Switzerland as a point with its score and forecast, the shape Terrata’s layers already consume.',
    'Limitation: No Terrata file was modified, so integration is designed and contract-tested on the engine side only.',
    'Transition: The daily-context result suggests a bigger next question.',
  ],
  events: [
    'Say: This is a proposed next stage, not a result. If daily holidays and weather helped here, could local events help a business elsewhere?',
    '(Advance) Technical: A business contributes transactions and its location, as a point or a boundary. Terrata contributes signals: news, events, transport disruptions, weather, economic releases, infrastructure, holidays. Matching uses distance or boundary overlap, the event window against order dates, and the publication timestamp, so a model never uses news before it existed. Features include proximity, duration, exposure, category, prior demand, and the seasonal baseline.',
    '(Advance) Why it matters: The test reuses this project’s design: a baseline that knows history and season against a context-aware model, kept only if held-out error falls. (Advance) The output is an expected change in orders, revenue, or mix, with an interval and its sources.',
    'Limitation: A better forecast is a predictive association. Claiming an event caused a change needs a counterfactual: unaffected comparison locations, event studies with pre-trends, or synthetic controls.',
    'Transition: What would that look like for real businesses?',
  ],
  anywhere: [
    'Say: Three illustrative businesses. These are concepts, not results; no numbers are estimated.',
    'Technical: A Chicago retailer has store coordinates, so a convention or a transit outage can be matched within walking distance. A Tokyo restaurant is a single point with small daily counts, so intervals would be wide. A German B2B supplier looks like Online Retail II: its geography is customer countries, so the relevant context is their calendars and conditions.',
    'Why it matters: The same steps run each time; what changes is geographic precision and which local data exist.',
    'Limitation: Each would need enough comparable past events in its own history before any estimate is credible.',
    'Transition: To wrap up.',
  ],
  conclusions: [
    `Say: Behaviour predicts repeat purchase: ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for RFM. Personal recommendations beat the bestseller list, ${fmt.pct(rec('reranker').hitRateAt10, 0)} versus ${fmt.pct(rec('popularity').hitRateAt10, 0)}.`,
    `Technical: Annual macro data didn’t help; daily holidays and weather cut daily UK error from ${nc('uk', 'calendar').mae.toFixed(2)} to ${nc('uk', 'weather').mae.toFixed(2)}. Reported growth overstated the business, ${fmt.pct(B.growthUsd)} versus ${fmt.pct(B.growthConstantCurrency)}. Product names help with cold start. The combined ranking is explainable, not universally better. The pills show hypotheses A through H.`,
    'Why it matters: (Advance) Next steps: more backtest cutoffs, calibration, real outreach experiments to measure uplift, weather forecasts instead of observed weather, and the event-context test.',
    'Limitation: One retailer, 2009 to 2011, country-level geography, and rankings rather than probabilities.',
    'Transition: (Advance) Back to the Earth we started with. The solid orange point is the one business actually analysed and validated, the UK wholesaler. The hollow markers that appear are conceptual: places the same architecture could serve, with no accuracy claimed. From one dataset to a world of business intelligence. Thank you; happy to take questions or jump to any slide.',
  ],
}
