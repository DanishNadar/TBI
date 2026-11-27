// Speaker script for the 10-minute talk, keyed by talk slide. Only "Say" and "Transition" lines are spoken; numbers are read from research.json.
import { R, fmt } from '../data'

const K = R.kpis
const rp = (m: string) => (R.repeat.models as { model: string; rocAuc: number; precisionAt100: number }[]).find((x) => x.model === m)!
const cv = (m: string) => (R.value.models as { model: string; valueWeightedMae: number; top10RevenueCapture: number }[]).find((x) => x.model === m)!
const rec = (m: string) => (R.recs.models as { method: string; hitRateAt10: number }[]).find((x) => x.method === m)!
const nc = (key: string) => (R.nowcast.uk.rows as { key: string; mae: number; maeHolidayDays: number | null }[]).find((r) => r.key === key)!
const rfm = R.rfmSegments as { segment: string; customers: number; revenue: number }[]
const champ = rfm.find((r) => r.segment === 'Champions')!
const champCustomers = champ.customers / rfm.reduce((a, b) => a + b.customers, 0)
const champRevenue = champ.revenue / rfm.reduce((a, b) => a + b.revenue, 0)
const oppTotal = Object.values(R.engine.opportunityCounts as Record<string, number>).reduce((a, b) => a + b, 0)
const recLift = rec('reranker').hitRateAt10 / rec('popularity').hitRateAt10 - 1
const cal = nc('calendar'), wx = nc('weather')
const cold = R.semantics.coldStart
const pct1 = (v: number) => `${(v * 100).toFixed(1)}%`

export const TALK_NOTES: Record<string, string[]> = {
  opening: [
    'Time: 0:30 · finish by 0:30. The intro runs about two seconds; advance whenever you are ready.',
    `Say: This is the Terrata Opportunity Engine, my CSP 571 project. It starts with the dataset from class, Online Retail II: about a million invoice lines from a UK online retailer. The arcs are the real countries its customers ordered from. My research question: can historical transactions, plus geographic context, reveal business opportunities someone could actually act on?`,
    'Transition: First, what is actually in the data.',
  ],
  dataset: [
    'Time: 0:45 · finish by 1:15.',
    `Say: Online Retail II runs from December 2009 to December 2011: ${fmt.int(K.rawRows)} transaction lines and just eight variables, from invoice and stock code to customer ID and country. About ${fmt.pct(K.ukRevenueShare, 0)} of revenue is from the UK, but customers ordered from ${K.countries} countries, which is what the globe shows. It is a real business with thousands of wholesale customers, so it is messy in realistic ways. And these are raw lines: nothing here says who will order next, what to recommend, or which market to look at. Two columns, Country and InvoiceDate, will matter a lot later.`,
    'Concepts: original data only; prices shown in US$ at the invoice-day rate (the source is sterling).',
    'Transition: Before anything else, the data had to be trustworthy.',
  ],
  transform: [
    'Time: 1:00 · finish by 2:15. One of the two most important slides; do not rush it.',
    `Say: Cleaning was ten ordered, logged rules. The two workbook sheets overlap for nine days, so I dropped the duplicated copy, then exact duplicates. Cancellations weren’t deleted; they went to a separate returns table. I also removed postage and fee codes, zero prices, and orders entered and then reversed. That leaves ${fmt.int(K.salesLines)} valid sales lines. About ${Math.round(K.rawCustomerMissingPct)}% of lines have no customer ID, so I kept them for revenue and country totals and only left them out of customer models.`,
    'Say: (Advance) Then feature engineering. Quantity times price becomes revenue. Customer and date become recency, frequency, and purchase intervals. Invoices and stock codes become product associations. And country plus date become market profiles and demand histories.',
    'Concepts: raw rows never edited; every rule logged with rows affected; 21 validation checks; features computed only from data before each cutoff.',
    'Transition: With clean tables, I could ask what the data looked like.',
  ],
  eda: [
    'Time: 0:55 · finish by 3:10.',
    `Say: Three things stood out. First, concentration: the top 10% of identified customers produced ${fmt.pct(K.concentration.customerTop10Share, 0)} of revenue, so whom you prioritise matters. Second, rhythm: the median gap between a customer’s orders is ${K.medianIntervalDays} days, and ${fmt.pct(K.shareWithin60Days, 0)} of repeat orders come within 60 days. That is where my 60-day prediction window comes from. Third, seasonality: every year climbs to a November peak, and (click “By market”) each country buys its Christmas range at a different time. Together that told me prediction was worth trying: there is a rhythm to learn, a small group worth getting right, and timing that differs by country.`,
    'Numbers: top 20% of customers hold 77%; 75th-percentile gap 71 days.',
    'Transition: The first question was whether customers fall into natural groups.',
  ],
  segmentation: [
    'Time: 0:45 · finish by 3:55. Four builds: advance through them while speaking.',
    `Say: The traditional answer is RFM: recency, frequency, and money, each scored one to five. Champions are ${fmt.pct(champCustomers, 0)} of customers but ${fmt.pct(champRevenue, 0)} of revenue. (Advance) Then I gave clustering more to work with: sixteen behavioural features, compressed with PCA, and clustered with K-Means and Gaussian mixtures into four segments. Honestly, it didn’t add much: silhouette ${R.segComparison[0].silhouette.toFixed(2)}, so the groups overlap and mostly re-describe RFM. Segments describe who was valuable, not who will buy: useful for describing the base, not for a call list.`,
    `Numbers: ARI with RFM ${R.segComparison[0].ariWithRfm.toFixed(2)}; k = 4 was the finest solution stable across bootstrap refits.`,
    'Transition: So I moved from describing customers to predicting them.',
  ],
  predict: [
    'Time: 1:00 · finish by 4:55.',
    'Say: Here the setup matters more than the algorithm. Each customer is snapshotted at monthly cutoffs: features use only orders before the cutoff, and the label is whether they order in the next 60 days. Toggle leakage and you can see how a window crossing the cutoff would contain the answer. I trained on 2010, tuned on spring 2011, and tested once on late 2011.',
    `Say: (Advance) Gradient boosting reached ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)}, against ${rp('rfmRule').rocAuc.toFixed(3)} for an RFM rule, and ${Math.round(rp('gradientBoosting').precisionAt100 * 100)} of its top 100 really ordered. (Advance) For spending in the next 90 days, the model’s top 10% of customers held ${pct1(cv('gradientBoosting').top10RevenueCapture)} of next-quarter revenue, versus ${pct1(cv('historicalBaseline').top10RevenueCapture)} using last quarter’s spend. For a sales team, that is a better call list.`,
    'Concepts: ROC-AUC = chance a buyer ranks above a non-buyer; Poisson loss suits zero-heavy spend; plain MAE favours the baseline, value-weighted MAE favours the model.',
    'Transition: Knowing who will buy is half of it. The other half is what to offer.',
  ],
  recs: [
    'Time: 1:00 · finish by 5:55. The strongest result: slow down here.',
    `Say: This is the result I’m proudest of. The task: recommend ten products each customer has never bought, using history before September 2011, then check against what they actually bought afterwards. Hit Rate at 10 asks whether at least one of the ten showed up. A bestseller list gets ${pct1(rec('popularity').hitRateAt10)}. (Advance) Association rules from the product network, collaborative filtering, and SVD each do better. Together they build a pool of candidates. (Advance) Then a gradient-boosted reranker learns how to weigh all those signals for each customer: ${pct1(rec('reranker').hitRateAt10)}. That is about ${Math.round(recLift * 100)}% better than popularity.`,
    `Numbers: association rules ${pct1(rec('associationRules').hitRateAt10)} · SVD ${pct1(rec('matrixFactorization').hitRateAt10)} · rank fusion ${pct1(rec('rankFusion').hitRateAt10)}; 95% bootstrap intervals shown as whiskers.`,
    'Transition: So far it is customers and products. Next, where they are.',
  ],
  global: [
    'Time: 1:00 · finish by 6:55.',
    'Say: The dataset has no addresses, but two columns make geography possible: Country and InvoiceDate. They are join keys, so I could attach World Bank indicators and UN Comtrade trade data by country and year, and exchange rates, public holidays, and weather by country and day. The timeline shows each source at its real resolution: annual blocks against daily lines.',
    'Say: (Advance) The sales themselves became country-level market profiles and quarterly demand histories. On the map, every number is labelled: observed history, model forecast, outside data, or opportunity score. Everything is country-level; there is no city data in the original records.',
    'Concepts: annual sources lagged one year (what a planner would have known); national data describes a market, never a customer.',
    'Transition: My hypothesis was that more outside data would improve the forecasts.',
  ],
  external: [
    'Time: 1:00 · finish by 7:55. The most interesting finding: let it land.',
    'Say: I expected annual economic data to help. It didn’t, reliably: adding World Bank or Comtrade features changed the country forecast error by amounts whose confidence intervals include zero. One value per country per year barely moves.',
    `Say: (Advance) So I tried context at the speed of ordering: a daily order forecast with holiday calendars and weather. Daily UK error fell from ${cal.mae.toFixed(1)} to ${wx.mae.toFixed(1)} orders a day, about ${Math.round((1 - wx.mae / cal.mae) * 100)}% lower, and on holidays it nearly halved. (Advance) These are different tasks, so I don’t compare their errors. The finding is the pattern: more data isn’t automatically better; relevance and resolution matter. Product names helped too: they found partners for brand-new products about ${Math.round(cold.names.precisionAtK / cold.random.precisionAtK)} times better than chance.`,
    `Numbers: daily test = ${R.nowcast.uk.testDays} days, rolling origin over 2011; holiday-day error ${cal.maeHolidayDays!.toFixed(1)} → ${wx.maeHolidayDays!.toFixed(1)}.`,
    'Transition: Next, turning these predictions into decisions.',
  ],
  engine: [
    'Time: 0:55 · finish by 8:50.',
    `Say: Each model answers a separate question. The Opportunity Engine chains them: transactions become features, features feed the models, and their predictions are ranked into ${oppTotal} opportunities. (Advance) Each has a type, such as customer growth, retention, cross-sell, or a market to investigate, and carries its evidence, a confidence label, a suggested action, and its uncertainty. One important detail: the score is a relative priority within its type. A 98 means “ranks above almost everyone”, not a 98% chance of success. And because the evidence travels with it, anyone can check why a customer or market is on the list.`,
    'Concepts: percentile-normalized components × documented weights; validated by a 2011-09-01 backtest (see appendix).',
    'Transition: Which brings me to where this goes next.',
  ],
  terrata: [
    'Time: 0:45 · finish by 9:35.',
    'Say: Terrata is a location-intelligence application I had already been building: maps, world events, and area briefs. The engine runs as a separate Python service with an API that returns opportunities and market map data, which Terrata could show as a layer. That connection is proposed, not built yet. (Advance) The longer-term idea: a business anywhere, say a retailer in Chicago, a gift shop in London, or a restaurant in Tokyo, brings its own sales and gets local context: economy, weather, holidays, eventually news and events. These are concepts; I have validated one UK business.',
    'Transition: So, to wrap up.',
  ],
  conclusion: [
    'Time: 0:25 · finish by 10:00.',
    'Say: Three findings. The original transactions held real predictive information. Personalized models beat the traditional baselines. And geographic context helps when its resolution matches the decision. I learned as much from what didn’t work as from what did. (Advance) From one historical dataset to a world of business intelligence. Thank you.',
    'Concepts: limitations on screen: one UK wholesaler, 2009–2011; country-level geography; scores rank, they are not probabilities.',
  ],
}
