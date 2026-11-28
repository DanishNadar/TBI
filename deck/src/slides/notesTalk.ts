// Speaker script for the nine-slide final presentation. Only "Say" and "Transition" lines are spoken; numbers are read from research.json.
import { R, fmt } from '../data'
import { GEN_HEAD } from './sGeneralize'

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
const gen = R.gen
const bg = gen.brazilGravity

export const TALK_NOTES: Record<string, string[]> = {
  exec: [
    'Time: 0:45 · finish by 0:45. The globe turns to the UK by itself; just start talking.',
    'Say: My project asks whether historical customer transactions can be turned into predictive, geographically informed intelligence that helps a business find its next opportunities. Honestly, my ambition was bigger: intelligence for any business, anywhere. That is what Terrata, my location-intelligence platform, is meant to become.',
    `Say: What I could validate in one term starts with one dataset, Online Retail II. Predicting repeat purchases reached ROC-AUC ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for RFM; recommendations hit ${pct1(rec('reranker').hitRateAt10)} against ${pct1(rec('popularity').hitRateAt10)}. Then I tested how far it reaches beyond that one business.`,
    'Transition: Here is how the project grew.',
  ],
  plan: [
    'Time: 0:45 · finish by 1:30.',
    'Say: This was an individual project. I followed the same loop for every experiment: start from what EDA showed, state a hypothesis, build features, and keep a model only if it beats a simple baseline.',
    'Point: the two orange extensions at the end of the timeline.',
    'Say: The plan changed when results said so. Annual economic data did not help, so I tested daily holidays and weather. And my global ambition outgrew one retailer, so near the end I tested it directly: on countries the retailer never sold to, and on two other businesses.',
    'Transition: It all starts with the raw data.',
  ],
  processing: [
    'Time: 1:00 · finish by 2:30. One of the most important slides for this course.',
    `Say: Online Retail II has ${fmt.int(K.rawRows)} raw lines and eight fields. The two workbook sheets overlap for nine days, so I removed that copy and exact duplicates. Cancellations went into a separate returns table. About ${Math.round(K.rawCustomerMissingPct)}% of lines have no customer ID; I kept them for revenue and country totals but not for customer models.`,
    `Say: I removed postage, fees, zero prices, and orders that were entered and reversed, normalised countries to ISO codes, and built revenue in US dollars. That leaves ${fmt.int(K.salesLines)} valid sales lines. A single reversed eighty-thousand-unit order would otherwise have made one customer look enormous.`,
    'Transition: With clean data, I could look for patterns.',
  ],
  eda: [
    'Time: 0:55 · finish by 3:25.',
    `Say: Three patterns stood out. Revenue is concentrated: the top 10% of customers produce ${fmt.pct(K.concentration.customerTop10Share, 0)} of it. Buying is rhythmic: the median gap is ${K.medianIntervalDays} days and ${fmt.pct(K.shareWithin60Days, 0)} of repeat orders arrive within 60 days, which is where my prediction window comes from.`,
    'Do: in panel C, show the map, then click “By market”.',
    `Say: And geography matters: ${fmt.pct(K.ukRevenueShare, 0)} of revenue is from the UK, export orders are larger, and each market buys Christmas stock at a different time. That last point is what first made me want to go global.`,
    'Transition: To model any of that, I first had to build features.',
  ],
  features: [
    'Time: 1:00 · finish by 4:25.',
    'Say: From the same eight columns I built customer features like recency, frequency, monetary value, and order intervals; product co-purchase features; and country features by quarter.',
    `Say: For segmentation I extended RFM to sixteen behavioural features, log-transformed and standardised them, and compressed them with PCA. (Advance) K-Means and Gaussian mixtures gave silhouette ${seg.silhouette.toFixed(2)} and agreement with RFM of only ${seg.ariWithRfm.toFixed(2)}. The lesson I keep: RFM is a strong baseline, and segments describe customers but do not predict them.`,
    'Transition: So I moved from describing customers to predicting them.',
  ],
  predict: [
    'Time: 1:05 · finish by 5:30.',
    'Say: The key design choice is time. Features only use orders before each cutoff; the target comes after it. I trained on 2010, tuned on spring 2011, and tested once on late 2011.',
    'Do: toggle “Show leakage”, then back.',
    `Say: (Advance) Will a customer order in the next 60 days? Gradient boosting reached ${rp('gradientBoosting').rocAuc.toFixed(3)} against ${rp('rfmRule').rocAuc.toFixed(3)} for RFM. (Advance) For 90-day spend, the naive baseline wins plain error because most customers spend nothing, but the model’s top 10% hold ${pct1(cv('gradientBoosting').top10RevenueCapture)} of next-quarter revenue versus ${pct1(cv('historicalBaseline').top10RevenueCapture)}.`,
    'Transition: All of this used one business. Next, the jump I was really after.',
  ],
  geo: [
    'Time: 2:00 · finish by 7:30. The central slide: slow down.',
    'Say: The dataset has only Country and InvoiceDate, so I built country-level market profiles. (Advance) Those two fields are join keys: World Bank and Comtrade by country and year, exchange rates by date, holidays and weather by country and date.',
    `Say: (Advance) Annual economic data did not reliably help country forecasts. Daily holidays plus weather cut UK forecast error from ${cal.mae.toFixed(1)} to ${wx.mae.toFixed(1)} orders a day. More data is not automatically better.`,
    `Say: (Advance) Then I tried to leave the dataset. Using World Bank data for ${GEN_HEAD.countries} countries, trade-theory models (gravity: market size, income, and distance) predict which countries ever bought from the retailer, at ROC-AUC ${GEN_HEAD.presenceAuc.toFixed(2)}, scored only on countries it never saw. Leaving one country out at a time, market size transfers, about ${Math.round(GEN_HEAD.revenueErrorCut * 100)}% less error, but repeat rate and order value do not. For the ${GEN_HEAD.unseen} countries the retailer never served, the scores agree with real UK gift exports at ${GEN_HEAD.exportRho.toFixed(2)}.`,
    `Say: (Advance) I also tested two other businesses. On CDNOW, a US music retailer, my UK model works without retraining: ${GEN_HEAD.cdnowZero.toFixed(2)} against ${GEN_HEAD.cdnowOwn.toFixed(2)} for its own model. On Olist, a Brazilian marketplace, only ${fmt.pct(GEN_HEAD.olistRepeat, 0)} of customers ever return, so nothing predicts well. Gravity holds across Brazilian states, R squared ${bg.rSquared.toFixed(2)}. And my product semantics failed: matching the UK vocabulary to Olist’s catalogue was right only ${fmt.pct(GEN_HEAD.stemPrecision, 0)} of the time. I got ambitious here, and the honest result is: theories travel, fitted numbers and product meaning do not yet.`,
    'Transition: Back to the decisions this supports for the business I did validate.',
  ],
  opps: [
    'Time: 0:50 · finish by 8:20.',
    `Say: For recommendations, a learned reranker reaches ${pct1(rec('reranker').hitRateAt10)} Hit Rate at 10 against ${pct1(rec('popularity').hitRateAt10)} for bestsellers, about ${Math.round(recLift * 100)}% better.`,
    `Say: (Advance) The Business Intelligence Engine combines these into ${oppTotal} ranked opportunities, each with evidence, confidence, an action, and uncertainty. (Advance) In a backtest, its top 500 held ${pct1(strat('Opportunity').revenueCaptureAt500 as number)} of next-quarter revenue against ${pct1(strat('RFM').revenueCaptureAt500 as number)} for RFM, but historical spend alone did slightly better.`,
    'Transition: To wrap up.',
  ],
  close: [
    'Time: 0:55 · finish by 9:15.',
    'Say: I set out to build intelligence for any business, anywhere. Reading the table: customer prediction, achieved. Global context, partly: daily yes, annual no. Unseen countries, partly: where demand is, yes; how buyers behave, no. Other businesses, partly. Shared product semantics, not yet.',
    'Say: What held me back was data and time: one retailer, a few dozen export markets, 2009 to 2011, and one term. What I take into Terrata is a better understanding of the fundamentals: RFM as the baseline to beat, time-based splits, holding out exactly what I claim to generalize to, and matching context to the decision. Next comes more businesses’ data through APIs and scraping, live local context, and real experiments.',
    'Say: (Advance) I started with raw retail transactions, built a reusable analytical foundation, and tested how far it reaches. There is much more to come. Thank you.',
  ],
}

