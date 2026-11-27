// Checks every headline number quoted in the deck against src/data/research.json
// (which scripts/extract.py builds from the project archive). Run: npm run validate
import { readFileSync } from 'node:fs'
const D = JSON.parse(readFileSync(new URL('../src/data/research.json', import.meta.url)))
const K = D.kpis
const rp = (m) => D.repeat.models.find((x) => x.model === m)
const cv = (m) => D.value.models.find((x) => x.model === m)
const rec = (m) => D.recs.models.find((x) => x.method === m)
const strat = (s) => D.engine.rankingComparison.find((x) => x.strategy.startsWith(s))
const abl = (l) => D.marketAblation.find((x) => x.label === l)
const r = (v, d) => Number(v.toFixed(d))
const checks = [
  ['Raw transaction lines', K.rawRows, 1067371],
  ['Cleaned sales lines', K.salesLines, 998920],
  ['Customers', K.customers, 5843],
  ['Products', K.products, 4716],
  ['Countries', K.countries, 40],
  ['Net revenue £M', r(K.netRevenue / 1e6, 2), 19.12],
  ['Top 10% customers share', r(K.concentration.customerTop10Share, 2), 0.63],
  ['Top 20% customers share', r(K.concentration.customerTop20Share, 2), 0.77],
  ['Median repeat interval (days)', K.medianIntervalDays, 32],
  ['Repeat customer share', r(K.repeatCustomerShare, 3), 0.723],
  ['Validation checks passing', D.validation.filter((v) => v.passed).length, 21],
  ['K-Means segments', D.segProfiles.length, 4],
  ['Silhouette', r(D.segComparison[0].silhouette, 3), 0.153],
  ['GB ROC-AUC', r(rp('gradientBoosting').rocAuc, 3), 0.810],
  ['RFM ROC-AUC', r(rp('rfmRule').rocAuc, 3), 0.784],
  ['GB PR-AUC', r(rp('gradientBoosting').prAuc, 3), 0.704],
  ['RFM PR-AUC', r(rp('rfmRule').prAuc, 3), 0.630],
  ['GB precision@100', rp('gradientBoosting').precisionAt100, 0.99],
  ['RFM precision@100', rp('rfmRule').precisionAt100, 0.77],
  ['GB top-decile capture', r(cv('gradientBoosting').top10RevenueCapture, 3), 0.850],
  ['Baseline top-decile capture', r(cv('historicalBaseline').top10RevenueCapture, 3), 0.806],
  ['Baseline MAE £', Math.round(cv('historicalBaseline').mae), 318],
  ['GB MAE £', Math.round(cv('gradientBoosting').mae), 378],
  ['Baseline value-weighted MAE £', Math.round(cv('historicalBaseline').valueWeightedMae), 8577],
  ['GB value-weighted MAE £', Math.round(cv('gradientBoosting').valueWeightedMae), 5833],
  ['Reranker Hit Rate@10', r(rec('reranker').hitRateAt10, 3), 0.490],
  ['Popularity Hit Rate@10', r(rec('popularity').hitRateAt10, 3), 0.306],
  ['Market MAE + Comtrade RF', r(abl('+ UN Comtrade · Random forest').maeLog, 3), 1.120],
  ['Market MAE transactions-only RF', r(abl('Transactions only · Random forest').maeLog, 3), 1.153],
  ['Comtrade diff CI includes 0', abl('+ UN Comtrade · Random forest').diffHigh > 0, true],
  ['Opportunities generated', Object.values(D.engine.opportunityCounts).reduce((a, b) => a + b, 0), 674],
  ['Engine top-500 capture', r(strat('Opportunity').revenueCaptureAt500, 3), 0.584],
  ['RFM top-500 capture', r(strat('RFM').revenueCaptureAt500, 3), 0.559],
  ['Historical spend top-500 capture', r(strat('Historical spend').revenueCaptureAt500, 3), 0.588],
  ['Switzerland market score', r(D.markets.find((m) => m.countryCode === 'CHE').marketScore, 1), 82.2],
  ['Switzerland forecast £', Math.round(D.markets.find((m) => m.countryCode === 'CHE').forecastNextQuarter), 16500],
]
let fail = 0
for (const [name, got, want] of checks) {
  const ok = got === want
  if (!ok) fail++
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}: ${got}${ok ? '' : ` (expected ${want})`}`)
}
console.log(`\n${checks.length - fail}/${checks.length} checks pass`)
process.exit(fail ? 1 : 0)
