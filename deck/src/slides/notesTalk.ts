// Speaker script for the nine-slide final presentation. Only "Say" and "Transition" lines are spoken; numbers are read from research.json.
import { R, fmt } from '../data'

const K = R.kpis
const rp = (m: string) => (R.repeat.models as { model: string; rocAuc: number; prAuc: number; precisionAt100: number }[]).find((x) => x.model === m)!
const cv = (m: string) => (R.value.models as { model: string; mae: number; valueWeightedMae: number; top10RevenueCapture: number }[]).find((x) => x.model === m)!
const rec = (m: string) => (R.recs.models as { method: string; hitRateAt10: number }[]).find((x) => x.method === m)!
const nc = (key: string) => (R.nowcast.uk.rows as { key: string; mae: number; maeHolidayDays: number | null }[]).find((r) => r.key === key)!
const strat = (s: string) => (R.engine.rankingComparison as Record<string, number | string>[]).find((x) => String(x.strategy).startsWith(s))!
const oppTotal = Object.values(R.engine.opportunityCounts as Record<string, number>).reduce((a, b) => a + b, 0)
const recLift = rec('reranker').hitRateAt10 / rec('popularity').hitRateAt10 - 1
const cal = nc('calendar'), wx = nc('weather')
const seg = R.segComparison[0]
const pct1 = (v: number) => `${(v * 100).toFixed(1)}%`

export const TALK_NOTES: Record<string, string[]> = {
  exec: [
    'Time: 0:50 · finish by 0:50. The globe turns to the UK by itself; just start talking.',
    'Say: My project asks whether historical customer transactions can be turned into predictive, geographically informed intelligence that helps a business find its next opportunities. I started with one dataset, Online Retail II, from a UK online retailer.',
    'Point: the five-step progression, then the three result cards.',
    `Say: The path went from raw transactions to features, to models, to outside market context, and finally to evidence-backed opportunities. Three headline results: predicting repeat purchases reached ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for RFM. Personal recommendations hit ${pct1(rec('reranker').hitRateAt10)} against ${pct1(rec('popularity').hitRateAt10)} for a bestseller list. And outside data only helped at the right resolution: annual data didn’t, daily data did.`,
    'Transition: Here is how the project got there.',
  ],
  plan: [
    'Time: 0:45 · finish by 1:35.',
    'Say: This was an individual project, so I did every phase myself. The timeline follows my implementation log: inspection, cleaning and EDA, features, segmentation, predictive models, geographic data, evaluation, and the business intelligence engine. Every experiment followed the same loop: start from what EDA showed, state a hypothesis, build features, and keep a model only if it beats a simple baseline.',
    'Point: the orange extension at the end of the timeline, then the four change cards.',
    'Say: The plan changed when results said so. Annual economic data didn’t help, so I tested daily holidays and weather. Plain error favoured a naive baseline, so I chose a business-weighted metric. And a test caught overlapping validation dates, which I fixed.',
    'Transition: It all starts with the raw data.',
  ],
  processing: [
    'Time: 1:05 · finish by 2:40. One of the most important slides.',
    `Say: Online Retail II has ${fmt.int(K.rawRows)} raw lines and eight fields: invoice, stock code, description, quantity, invoice date, price, customer ID, and country.`,
    'Point: the pipeline cards, left to right, as they appear.',
    `Say: The two workbook sheets overlap for nine days, so I removed that copy and exact duplicates. Cancellations went into a separate returns table instead of being deleted. About ${Math.round(K.rawCustomerMissingPct)}% of lines have no customer ID; I kept them for revenue and country totals but not for customer models. I removed postage, fees, zero prices, and orders that were entered and reversed, normalised countries to ISO codes, and built revenue as quantity times unit price in US dollars. That leaves ${fmt.int(K.salesLines)} valid sales lines.`,
    'Point: the table, one raw line becoming a validated record.',
    'Say: This mattered for validity: duplicates inflate co-purchase counts, and a single reversed eighty-thousand-unit order would have made one customer look enormous.',
    'Transition: With clean data, I could look for patterns.',
  ],
  eda: [
    'Time: 1:05 · finish by 3:45.',
    `Say: Three patterns stood out. First, revenue is concentrated: the top 10% of identified customers produce ${fmt.pct(K.concentration.customerTop10Share, 0)} of it, so prioritising customers matters. Second, buying is rhythmic: the median gap between orders is ${K.medianIntervalDays} days, and ${fmt.pct(K.shareWithin60Days, 0)} of repeat orders arrive within 60 days, which is where my 60-day prediction window comes from. Customers are clearly not all alike, and they don’t all behave alike either.`,
    'Do: in panel C, show the map, then click “Monthly” and “By market”.',
    `Say: Third, geography and season. ${fmt.pct(K.ukRevenueShare, 0)} of revenue is from the UK, but export orders are larger. Every year peaks in November, and each market buys its Christmas range at a different time. These patterns motivated segmentation, repeat-purchase prediction, recommendations, and country-level demand models.`,
    'Transition: To model any of that, I first had to build features.',
  ],
  features: [
    'Time: 1:10 · finish by 4:55. Important for the course: methods and their limits.',
    'Say: From the same eight columns I built three families of features. Customer features like recency, frequency, monetary value, and order intervals. Product features like support, confidence, and lift for items bought together. And geographic features, aggregating each export country by quarter.',
    'Point: the unsupervised pipeline row.',
    `Say: For segmentation I started from RFM, extended it to sixteen behavioural features, log-transformed and standardised them, because K-Means uses distances and raw dollars would dominate. PCA compressed them into an engagement axis and a tenure axis. (Advance) Then I compared K-Means with Gaussian mixtures at four clusters.`,
    `Say: The honest result: silhouette ${seg.silhouette.toFixed(2)}, so the clusters overlap, and agreement with RFM is only ${seg.ariWithRfm.toFixed(2)}. More complex clustering mostly re-described what RFM already showed. Segments describe who was valuable, but they can’t say who will buy next.`,
    'Transition: So I moved from describing customers to predicting them.',
  ],
  predict: [
    'Time: 1:15 · finish by 6:10.',
    'Say: The key design choice is time. At each monthly cutoff, features only use earlier orders, and the target comes from orders after it. Toggle leakage to show how a window crossing the cutoff would contain the answer. I trained on 2010, tuned on spring 2011, and tested once on late 2011.',
    'Do: toggle “Show leakage”, then back.',
    `Say: (Advance) Task A: will a customer order in the next 60 days? Gradient boosting reached ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for the RFM rule, and ${Math.round(rp('gradientBoosting').precisionAt100 * 100)} of its top 100 really ordered. Logistic regression was close, which tells me the signal is a few strong features.`,
    `Say: (Advance) Task B: 90-day spend. Here the simple baseline actually wins plain error, because most customers spend nothing. But on the customers who matter, the model’s top 10% hold ${pct1(cv('gradientBoosting').top10RevenueCapture)} of next-quarter revenue versus ${pct1(cv('historicalBaseline').top10RevenueCapture)}. The most important features are the usual gap between orders and recency.`,
    'Transition: All of this used customers. Next, geography.',
  ],
  geo: [
    'Time: 1:20 · finish by 7:30. The central slide: slow down for the lesson.',
    'Say: The dataset has no addresses, only Country and InvoiceDate. I aggregated transactions into country-level market profiles: revenue, customers, repeat rates, and a quarterly demand history for each export market.',
    'Do: click a country on the map, then advance.',
    'Say: (Advance) Those two fields are also join keys. Country and year attach World Bank and UN Comtrade data. Dates attach exchange rates. Country and date attach public holidays and weather.',
    `Say: (Advance) Then I tested whether it helped. Annual economic features did not reliably improve the country forecasts: the best change has a confidence interval that includes zero. So I tried daily context for daily orders, and holidays plus weather cut UK forecast error from ${cal.mae.toFixed(1)} to ${wx.mae.toFixed(1)} orders a day, about ${Math.round((1 - wx.mae / cal.mae) * 100)}%. These are different targets, so I don’t compare the errors. The lesson: more data isn’t automatically better; it has to match the geography, time scale, and decision.`,
    'Transition: Now, turning predictions into decisions.',
  ],
  opps: [
    'Time: 1:05 · finish by 8:35.',
    `Say: For recommendations, Hit Rate at 10 asks whether at least one of ten suggested new products appeared in a customer’s real later purchases. Popularity gets ${pct1(rec('popularity').hitRateAt10)}. A learned reranker that weighs association rules, collaborative filtering, and SVD reaches ${pct1(rec('reranker').hitRateAt10)}, about ${Math.round(recLift * 100)}% better.`,
    `Say: (Advance) The Business Intelligence Engine combines customer predictions, recommendations, and market forecasts into ${oppTotal} ranked opportunities. Each one shows its model output, evidence, confidence, an action, and uncertainty. The score is a relative priority, not a probability of success.`,
    'Do: click one or two opportunity types.',
    `Say: (Advance) In a backtest, the engine’s top 500 held ${pct1(strat('Opportunity').revenueCaptureAt500 as number)} of next-quarter revenue against ${pct1(strat('RFM').revenueCaptureAt500 as number)} for RFM, but ranking by historical spend alone did slightly better, so it doesn’t beat every baseline.`,
    'Transition: To wrap up.',
  ],
  close: [
    'Time: 0:40 · finish by 9:15.',
    'Say: Four takeaways: transactions supported real predictions, preparation and features made that possible, baselines showed where advanced models helped and where they didn’t, and outside data has to be aligned carefully. The engine already runs as a separate service, so it could become part of Terrata, my location-intelligence platform, for businesses anywhere. But I’ve validated one UK retailer only. Next steps are new data, controlled experiments, and real-time context.',
    'Say: (Advance) We started with raw retail transactions and developed a reusable analytical foundation for globally informed business decisions. Thank you.',
  ],
}
