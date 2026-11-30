// Checks the claims the deck makes against src/data/research.json (built by scripts/extract.py from the engine outputs). Run: npm run validate
import { readFileSync } from 'node:fs'
const text = readFileSync(new URL('../src/data/research.json', import.meta.url), 'utf8')
const D = JSON.parse(text)
const K = D.kpis
const rp = (m) => D.repeat.models.find((x) => x.model === m)
const cv = (m) => D.value.models.find((x) => x.model === m)
const rec = (m) => D.recs.models.find((x) => x.method === m)
const strat = (s) => D.engine.rankingComparison.find((x) => x.strategy.startsWith(s))
const nc = (scope, key) => D.nowcast[scope].rows.find((r) => r.key === key)
const steps = D.fx.bridge.steps
// Pre-conversion net revenue in GBP, used to check the USD restatement sits inside the period's exchange-rate range
const GBP_NET_REVENUE = 19118859.68
const checks = [
  ['Raw transaction lines', K.rawRows === 1067371],
  ['Cleaned sales lines', K.salesLines === 998920],
  ['Customers', K.customers === 5843],
  ['Products', K.products === 4716],
  ['Countries', K.countries === 40],
  ['All 21 validation checks pass', D.validation.filter((v) => v.passed).length === 21],
  ['Net revenue is in USD (1.36-2.04 x the GBP total)', K.netRevenue / GBP_NET_REVENUE > 1.36 && K.netRevenue / GBP_NET_REVENUE < 2.04],
  ['No pound signs left in deck data', !text.includes('£')],
  ['Currency conversion is logged as a cleaning step', D.cleaning.some((c) => c.step === 'currency_conversion')],
  ['Repeat purchase: GBM ROC-AUC beats RFM rule', rp('gradientBoosting').rocAuc > rp('rfmRule').rocAuc],
  ['Customer value: chosen model captures more top-decile revenue than the baseline', cv(D.value.bestModel).top10RevenueCapture > cv('historicalBaseline').top10RevenueCapture],
  ['Recommendations: reranker beats popularity', rec('reranker').hitRateAt10 > rec('popularity').hitRateAt10],
  ['Engine top-500 capture beats RFM, CI above 0', strat('Opportunity').revenueCaptureAt500 > strat('RFM').revenueCaptureAt500 && D.engine.engineVsRfm.ciLow > 0],
  ['Four example opportunities quoted', D.examples.length === 4],
  ['FX bridge reconciles to within $1', Math.abs(steps.slice(0, -1).reduce((a, s) => a + s.value, 0) - steps.at(-1).value) < 1],
  ['Constant-currency growth below reported USD growth', D.fx.bridge.growthConstantCurrency < D.fx.bridge.growthUsd],
  ['FX elasticity interval spans zero (reported as not detectable)', D.fx.elasticity.longRun.ciLow < 0 && D.fx.elasticity.longRun.ciHigh > 0],
  ['UK: holidays + weather beat calendar-only (CI below 0)', nc('uk', 'weather').diffCiHigh < 0],
  ['UK: holiday block alone beats calendar-only (CI below 0)', nc('uk', 'holidays').diffCiHigh < 0],
  ['UK: FX & confidence add no further gain', nc('uk', 'markets').mae >= nc('uk', 'weather').mae],
  ['Holiday orders fall on export holidays (index < 1)', D.calendar.exportEventStudy.find((r) => r.offset === 0).ciHigh < 1],
  ['Cold start: names beat random picks (intervals separate)', D.semantics.coldStart.names.ciLow > D.semantics.coldStart.random.ciHigh],
  ['Co-bought pairs have more similar names than random pairs', D.semantics.coherence.differenceCiLow > 0],
  ['Playbook has dated outreach for at least 5 markets', D.playbook.filter((p) => p.contactBy).length >= 5],
]
let fail = 0
for (const [name, ok] of checks) {
  if (!ok) fail++
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`)
}
console.log(`\n${checks.length - fail}/${checks.length} checks pass`)
process.exit(fail ? 1 : 0)
