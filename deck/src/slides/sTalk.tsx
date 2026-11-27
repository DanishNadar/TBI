import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { R, fmt, titleCase } from '../data'
import { SlideHead, Sources, Stat, CountUp, Tag, Seg, HBars } from '../components/ui'
import { Globe } from '../components/Globe'
import type { SlideDef, SlideProps } from '../deck/types'
import { DATASET_ARCS, EXPORTS, Constellation, ResolutionTimeline } from './s01_04'
import { REMOVALS, LABEL, MonthlyChart, IntervalRuler, Timeline } from './s05_08'
import { ProductNetwork, RecArchitecture, WorldMap, MarketPanel, type Edge, type MapMetric } from './s09_12'
import { OPPS, CONF_COLOR, OPP_TOTAL, Finale } from './s13_18'
import { ResolutionZoom, NowcastLine, ChristmasClock } from './sEnrich'
import { Lineage, SCENARIOS, VALIDATED } from './sStory'

// The 10-minute talk: twelve slides built from the research deck's own components and data
const K = R.kpis
const G = R.grains
const repeatModel = (m: string) => (R.repeat.models as { model: string; label: string; rocAuc: number; rocAucCiLow: number; rocAucCiHigh: number; precisionAt100: number }[]).find((x) => x.model === m)!
const valueModel = (m: string) => (R.value.models as { model: string; label: string; valueWeightedMae: number; top10RevenueCapture: number }[]).find((x) => x.model === m)!
const recModel = (m: string) => (R.recs.models as { method: string; label: string; hitRateAt10: number; hitRateAt10CiLow: number; hitRateAt10CiHigh: number }[]).find((x) => x.method === m)!
const ncRow = (key: string) => (R.nowcast.uk.rows as { key: string; mae: number; maeHolidayDays: number | null; diffCiLow: number; diffCiHigh: number }[]).find((r) => r.key === key)!
const rfAblation = (R.marketAblation as { label: string; maeLog: number; ciLow: number; ciHigh: number; diff: number | null; diffLow: number | null; diffHigh: number | null }[])
const rfRow = (set: string) => rfAblation.find((a) => a.label === `${set} · Random forest`)!
const naiveRow = rfAblation.find((a) => a.label.startsWith('Historical baseline'))!

/* ------------------------------------------------------------------ 2: the original dataset */
const COLUMN_NAMES = ['Invoice', 'StockCode', 'Description', 'Quantity', 'InvoiceDate', 'Price', 'Customer ID', 'Country']
function TDataset({ n }: SlideProps) {
  const s = R.sampleLines[3] as { invoice: string; date: string; description: string; quantity: number; price: number; country: string }
  const values = [s.invoice, '…', titleCase(s.description), String(s.quantity), s.date, `$${s.price.toFixed(2)}`, '…', s.country]
  const facts: [string, string][] = [
    [fmt.int(K.rawRows), 'raw transaction lines'], ['Dec 2009 – Dec 2011', 'two years, two workbook sheets'], ['8', 'original variables'],
    [String(K.countries), 'customer countries'], [fmt.int(K.customers), 'identified customers'], [fmt.int(K.products), 'products'],
  ]
  return (
    <>
      <SlideHead n={n} section="The original dataset" title="Online Retail II: one UK retailer, a million lines, forty countries"
        lede="The dataset from the course: every invoice line of a UK-based online giftware wholesaler that sells mostly to business customers." />
      <div className="body cols-2" style={{ alignItems: 'stretch' }}>
        <div className="stack">
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>What is in it</h3><Tag kind="historical" label="original data" /></div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginTop: 8 }}>
              {facts.map(([v, l], i) => (
                <motion.div key={l} className="stat sm" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.08 }}>
                  <div className="v" style={{ color: i === 0 ? 'var(--orange)' : undefined }}>{v}</div><div className="l">{l}</div>
                </motion.div>
              ))}
            </div>
          </div>
          <div className="card">
            <h3>The eight variables, with one real line</h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 6, marginTop: 8 }}>
              {COLUMN_NAMES.map((c, i) => (
                <motion.div key={c} initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 0.4 + i * 0.05 }}
                  style={{ border: '1px solid var(--rule)', borderRadius: 8, padding: '6px 8px', background: c === 'Country' || c === 'InvoiceDate' ? 'var(--orange-soft)' : 'transparent' }}>
                  <div className="mono xsmall" style={{ color: c === 'Country' || c === 'InvoiceDate' ? 'var(--orange)' : 'var(--blue)' }}>{c}</div>
                  <div className="xsmall" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{values[i]}</div>
                </motion.div>
              ))}
            </div>
            <p className="xsmall muted" style={{ marginTop: 6 }}>Price shown in US$ at that day’s rate (the original is sterling). Country and InvoiceDate are highlighted: they become the bridge to outside data.</p>
          </div>
          <div className="callout"><b>Raw transactions, not business intelligence.</b> Nothing in these lines says who will order next, what to recommend, or which market to pursue. That is what the project builds.</div>
        </div>
        <div className="card" style={{ padding: 0, overflow: 'hidden', position: 'relative', minHeight: 320 }}>
          <Globe center={[10, 40]} scale={1.05} spin={1.5} arcs={DATASET_ARCS} highlight={['United Kingdom']} layers={{ arcs: 1, particles: 1 }}
            markers={[{ at: [-2, 53], r: 6, color: '#e2703a', pulse: true, label: 'UK retailer' }]} ariaLabel="Arcs from the UK to every country that ordered" />
          <div className="xsmall" style={{ position: 'absolute', left: 14, bottom: 10, color: 'var(--night-soft)' }}>
            UK origin → the {EXPORTS.length} other countries that actually ordered · arc width = historical revenue · UK = {fmt.pct(K.ukRevenueShare, 0)} of revenue
          </div>
        </div>
      </div>
      <Sources files={['outputs/metrics/rawProfile.json', 'outputs/metrics/cleaningSummary.json', 'outputs/api/markets.json']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 3: cleaning and feature engineering */
function CleaningFunnel() {
  const maxRem = Math.max(...REMOVALS.map((r) => r.rowsAffected))
  return (
    <div className="card stack" style={{ gap: 8 }}>
      <div className="row" style={{ alignItems: 'baseline', gap: 10 }}>
        <span className="num muted">{fmt.int(K.rawRows)} →</span>
        <div className="stat accent"><div className="v"><CountUp to={K.salesLines} format={fmt.int} duration={1.6} delay={0.2} /></div></div>
      </div>
      <div className="xsmall muted">valid merchandise sales lines, plus {fmt.int(K.returnLines)} return lines kept in their own table</div>
      <div className="stack" style={{ gap: 4 }}>
        {REMOVALS.map((r, i) => (
          <div key={r.step} style={{ display: 'grid', gridTemplateColumns: 'minmax(120px, 170px) 1fr 62px', gap: 8, alignItems: 'center' }}>
            <span className="xsmall">{LABEL[r.step]}</span>
            <div style={{ height: 10, background: 'var(--sunken)', borderRadius: 3, overflow: 'hidden' }}>
              <motion.div initial={{ width: 0 }} animate={{ width: `${Math.max(1.5, (r.rowsAffected / maxRem) * 100)}%` }} transition={{ delay: 0.25 + i * 0.12, duration: 0.5 }}
                style={{ height: '100%', background: r.step === 'cancellations' ? 'var(--blue)' : 'var(--orange)', borderRadius: 3 }} />
            </div>
            <span className="num xsmall" style={{ textAlign: 'right' }}>−{fmt.int(r.rowsAffected)}</span>
          </div>
        ))}
      </div>
      <div className="callout neutral xsmall">
        <b>{fmt.pct(K.rawCustomerMissingPct / 100)} of lines have no customer ID.</b> They stay in revenue, product, and country totals and are left out only of customer models. Cancellations (blue) move to a returns table rather than being deleted.
      </div>
    </div>
  )
}
function TTransform({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Data transformation" title="From raw lines to analytical tables"
        lede="First make the data trustworthy with ten logged cleaning rules, then turn eight columns into the features every model uses." />
      <div className="body" style={{ gridTemplateColumns: 'minmax(300px, 1fr) 1.9fr', alignItems: 'start' }}>
        <div className="stack">
          <div className="kicker">1 · Cleaning</div>
          <CleaningFunnel />
        </div>
        <div className="stack">
          <div className="kicker">2 · Feature engineering</div>
          {step >= 1 ? (
            <div className="card" style={{ padding: 10 }}><Lineage /></div>
          ) : (
            <div className="card" style={{ minHeight: 320, display: 'grid', placeItems: 'center' }}>
              <div className="muted small" style={{ textAlign: 'center', maxWidth: '40ch' }}>
                Advance to trace the eight original columns into revenue, RFM, purchase intervals, product associations, country-level market profiles, and demand histories.
              </div>
            </div>
          )}
        </div>
      </div>
      <Sources files={['outputs/tables/cleaning_log.csv', 'outputs/metrics/dataValidation.json', 'data/features/*.pkl (grain counts)', 'reports/02_data_cleaning.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 4: EDA */
function TEda({ n }: SlideProps) {
  const c = K.concentration
  const [season, setSeason] = useState<'all' | 'market'>('all')
  return (
    <>
      <SlideHead n={n} section="Exploratory analysis" title="What the data revealed, and what each pattern led to"
        lede="Three findings from the cleaned data. Each one set up a specific model later in the project." />
      <div className="body cols-3" style={{ alignItems: 'start' }}>
        <div className="card stack">
          <div className="kicker">Concentrated</div>
          <div className="bignum" style={{ color: 'var(--orange)' }}>{fmt.pct(c.customerTop10Share, 0)}</div>
          <div className="small">of identified revenue comes from the top 10% of customers</div>
          <HBars domain={[0, 1]} format={(v) => fmt.pct(v, 0)} height={28} rows={[
            { label: 'Top 10% customers', value: c.customerTop10Share, tone: 'hl' },
            { label: 'Top 20% customers', value: c.customerTop20Share, tone: 'hl' },
            { label: 'Top 20% products', value: c.productTop20Share },
          ]} />
          <div className="callout blue xsmall"><b>Led to:</b> ranking customers by predicted value</div>
        </div>
        <div className="card stack">
          <div className="kicker">Rhythmic</div>
          <div className="bignum">{K.medianIntervalDays} days</div>
          <div className="small">median gap between a customer’s orders; {fmt.pct(K.shareWithin60Days, 0)} of repeat orders arrive within 60 days</div>
          <IntervalRuler />
          <div className="callout blue xsmall"><b>Led to:</b> a 60-day repeat-purchase model</div>
        </div>
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <div className="kicker">Seasonal, by market</div>
            <Seg value={season} onChange={setSeason} options={[{ v: 'all', l: 'Monthly' }, { v: 'market', l: 'By market' }]} />
          </div>
          {season === 'all' ? (<>
            <div className="small">Every year ramps from September to a November peak.</div>
            <MonthlyChart />
          </>) : (<>
            <div className="small">When each market buys its Christmas ranges (latest season).</div>
            <ChristmasClock />
          </>)}
          <div className="callout blue xsmall"><b>Led to:</b> seasonal features, recommendations, and market-specific timing</div>
        </div>
      </div>
      <Sources files={['outputs/metrics/edaRevenue.json', 'outputs/metrics/edaCustomers.json', 'outputs/metrics/enrichmentCalendar.json', 'reports/03_eda.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 6: predicting customer behaviour */
function TPredict({ step, n }: SlideProps) {
  const [leak, setLeak] = useState(false)
  const gb = repeatModel('gradientBoosting'), rfm = repeatModel('rfmRule'), lr = repeatModel('logistic'), rf = repeatModel('randomForest')
  const vBase = valueModel('historicalBaseline'), vGb = valueModel('gradientBoosting')
  return (
    <>
      <SlideHead n={n} section="Predictive modelling" title="Predicting who will buy next, and how much"
        lede="Every customer is snapshotted at monthly cutoffs: features look only backward, the outcome only forward. Train on 2010, tune on spring 2011, test once on late 2011." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div className="card" style={{ paddingBottom: 4 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Chronological validation, one customer <span className="xsmall muted" style={{ fontWeight: 400 }}>(illustrative order dates)</span></h3>
            <Seg value={leak ? 'leak' : 'ok'} onChange={(v) => setLeak(v === 'leak')} options={[{ v: 'ok', l: 'Leakage-safe' }, { v: 'leak', l: 'Show leakage' }]} />
          </div>
          <Timeline leak={leak} />
        </div>
        <div className="cols-2" style={{ display: 'grid', gap: 16 }}>
          <motion.div className="card stack" animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Will they order in the next 60 days?</h3><Tag kind="test" /></div>
            <HBars domain={[0.5, 0.85]} format={(v) => v.toFixed(3)} height={26} refLine={0.5} rows={[gb, rf, lr, rfm].map((m) => ({
              label: m.label, value: m.rocAuc, lo: m.rocAucCiLow, hi: m.rocAucCiHigh, tone: (m === gb ? 'hl' : m === rfm ? 'base' : undefined) as 'hl' | 'base' | undefined }))} />
            <div className="small">ROC-AUC <b style={{ color: 'var(--orange)' }}>{gb.rocAuc.toFixed(3)}</b> vs {rfm.rocAuc.toFixed(3)} for the RFM rule. Of the 100 highest-scored, {Math.round(gb.precisionAt100 * 100)} really ordered.</div>
          </motion.div>
          <motion.div className="card stack" animate={{ opacity: step >= 2 ? 1 : 0.25 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>How much will they spend in 90 days?</h3><Tag kind="test" /></div>
            <div className="small" style={{ fontWeight: 600 }}>Share of next-quarter revenue held by the predicted top 10%</div>
            <HBars domain={[0.7, 0.9]} format={(v) => fmt.pct(v)} height={30} rows={[
              { label: 'Poisson gradient boosting', value: vGb.top10RevenueCapture, tone: 'hl' },
              { label: 'Last quarter’s spend', value: vBase.top10RevenueCapture, tone: 'base' },
            ]} />
            <div className="small">Errors weighted by real spend fall from {fmt.usdK(vBase.valueWeightedMae)} to <b style={{ color: 'var(--orange)' }}>{fmt.usdK(vGb.valueWeightedMae)}</b> per customer: better exactly where the money is.</div>
          </motion.div>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (repeatPurchase, customerValue)', 'reports/05_repeat_purchase.md', 'reports/06_customer_value_survival.md']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ 7: recommendations, the jump */
const REC_ORDER = ['popularity', 'associationRules', 'itemCF', 'matrixFactorization', 'rankFusion', 'reranker']
const REC_REVEAL = [1, 4, 6]
function TRecs({ step, n }: SlideProps) {
  const [selEdge, setSelEdge] = useState<Edge>(() => (R.network.edges as Edge[]).find((e) => e.aName.includes('EGG COSY')) ?? R.network.edges[0])
  const pop = recModel('popularity'), rr = recModel('reranker')
  const lift = rr.hitRateAt10 / pop.hitRateAt10 - 1
  const rows = REC_ORDER.map((k) => recModel(k)).map((m) => ({
    label: m.label.replace(' (untrained hybrid)', '').replace('Matrix factorization (SVD)', 'SVD (matrix factorization)').replace('Learned reranker (GBM)', 'Learned reranker'),
    value: m.hitRateAt10, lo: m.hitRateAt10CiLow, hi: m.hitRateAt10CiHigh, tone: (m.method === 'reranker' ? 'hl' : m.method === 'popularity' ? 'base' : undefined) as 'hl' | 'base' | undefined }))
  return (
    <>
      <SlideHead n={n} section="Recommendations" title="The jump: personal recommendations beat the bestseller list"
        lede="Recommend 10 products each customer has never bought, using history before 1 Sep 2011, and check them against what they actually bought from September to December." />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Hit Rate@10 on future new-product purchases</h3><Tag kind="test" /></div>
          <HBars rows={rows} reveal={REC_REVEAL[Math.min(step, 2)]} domain={[0, 0.55]} format={(v) => fmt.pct(v)} height={32} />
          <div className="row" style={{ alignItems: 'flex-end', gap: 22 }}>
            <div className="stat"><div className="v" style={{ color: 'var(--baseline)' }}>{fmt.pct(pop.hitRateAt10)}</div><div className="l">popularity</div></div>
            <div style={{ fontSize: 28, color: 'var(--orange)' }}>→</div>
            <motion.div className="stat accent" animate={{ opacity: step >= 2 ? 1 : 0.2 }}><div className="v">{fmt.pct(rr.hitRateAt10)}</div><div className="l">learned reranker</div></motion.div>
            <motion.div className="stat" animate={{ opacity: step >= 2 ? 1 : 0.2 }}><div className="v" style={{ color: 'var(--orange)' }}>+{Math.round(lift * 100)}%</div><div className="l">relative improvement</div></motion.div>
          </div>
          <div className="callout blue small"><b>Hit Rate@10</b> = share of customers for whom at least one of the ten suggested new products appeared among their later purchases.</div>
        </div>
        <div className="stack">
          <div className="card" style={{ padding: 8 }}>
            <div className="row" style={{ justifyContent: 'space-between', padding: '2px 6px' }}><h3>Products bought together</h3><span className="xsmall muted">line width = lift · click a line</span></div>
            <ProductNetwork selEdge={selEdge} setSelEdge={setSelEdge} maxH={200} vh={0.22} />
            <div className="xsmall muted" style={{ padding: '0 6px' }}>{titleCase(selEdge.aName)} → {titleCase(selEdge.bName)}: confidence {fmt.pct(selEdge.confidence, 0)}, lift {selEdge.lift.toFixed(0)}×</div>
          </div>
          <div className="card" style={{ padding: '10px 14px' }}>
            <h3>Candidate generators, then a learned reranker</h3>
            <RecArchitecture step={step >= 2 ? 6 : step >= 1 ? 4 : 0} />
          </div>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (recommendations)', 'outputs/tables/rec_model_comparison.csv', 'outputs/tables/rec_association_rules_top500.csv', 'reports/07_product_intelligence.md']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ 8: geography and external joins */
function TGlobal({ step, n }: SlideProps) {
  const [hover, setHover] = useState<string | null>(null)
  const [sel, setSel] = useState('CHE')
  const [metric, setMetric] = useState<MapMetric>('revenue')
  return (
    <>
      <SlideHead n={n} section="Geographic intelligence" title="From UK transactions to global market intelligence"
        lede="The dataset has no addresses, only Country and InvoiceDate. Those two columns let me aggregate sales into country-level market profiles and join outside data at each source’s own resolution." />
      <AnimatePresence mode="wait">
        {step === 0 ? (
          <motion.div key="joins" className="body cols-2" style={{ alignItems: 'center' }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="card no-swipe" style={{ padding: 8 }}><Constellation hover={hover} setHover={setHover} /></div>
            <div className="stack">
              <h3 style={{ fontSize: '1.05em' }}>Joined by country and date, each at its own resolution</h3>
              <div className="card" style={{ padding: 8 }}><ResolutionTimeline setHover={setHover} /></div>
              <div className="callout blue small">World Bank and Comtrade are lagged a year, to what a planner would have known. National data describes a market, never an individual customer.</div>
            </div>
          </motion.div>
        ) : (
          <motion.div key="map" className="body cols-73" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="card stack" style={{ padding: 12 }}>
              <Seg value={metric} onChange={setMetric} options={[{ v: 'revenue', l: 'Revenue' }, { v: 'repeatRate', l: 'Repeat rate' }, { v: 'forecastNextQuarter', l: 'Forecast' }, { v: 'gdp', l: 'GDP (ext.)' }, { v: 'marketScore', l: 'Opportunity score' }]} />
              <WorldMap metric={metric} sel={sel} setSel={setSel} scope="europe" />
            </div>
            <div className="stack"><MarketPanel sel={sel} setSel={setSel} /></div>
          </motion.div>
        )}
      </AnimatePresence>
      <Sources files={['docs/data_sources.md', 'config/datasets.yaml', 'outputs/api/markets.json', 'reports/08_geographic_market_analysis.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 9: what external data taught us */
function TExternal({ step, n }: SlideProps) {
  const sets = ['Transactions only', '+ World Bank', '+ UN Comtrade', 'Combined'].map(rfRow)
  const best = sets.reduce((a, b) => (a.maeLog < b.maeLog ? a : b))
  const cal = ncRow('calendar'), wx = ncRow('weather')
  const cs = R.semantics.coldStart
  return (
    <>
      <SlideHead n={n} section="External data experiments" title="More data isn’t automatically better: resolution matters"
        lede="Two experiments, same rule: add one block of outside data, hold everything else fixed, and keep it only if held-out error falls by more than noise." />
      <ResolutionZoom />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>1 · Annual economics → next-quarter country revenue</h3><Tag kind="test" /></div>
          <HBars domain={[0, 1.6]} format={(v) => v.toFixed(3)} height={28} refLine={naiveRow.maeLog} refLabel={`seasonal naive ${naiveRow.maeLog.toFixed(3)}`}
            rows={sets.map((r) => ({ label: r.label.split(' · ')[0], value: r.maeLog, lo: r.ciLow, hi: r.ciHigh, tone: r === best ? 'hl' : r === sets[0] ? 'base' : undefined }))} />
          <div className="small">Random forest, log-revenue error (lower is better). Best: {best.label.split(' · ')[0]}, {best.diff!.toFixed(3)} vs transactions only, 95% CI {best.diffLow!.toFixed(3)} to {best.diffHigh!.toFixed(3)}: <b>includes zero, inconclusive.</b></div>
          <AnimatePresence>{step >= 2 && (
            <motion.div className="stack" style={{ gap: 8 }} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <div className="callout"><b>The finding:</b> annual values barely move, so they cannot explain quarterly swings; daily signals match the speed of ordering. The tasks differ, so their errors are never compared directly.</div>
              <div className="xsmall muted"><b>Product semantics helped too:</b> for {cs.newProducts} products launched after March 2011, similar names found real basket partners {fmt.pct(cs.names.precisionAtK, 1)} of the time vs {fmt.pct(cs.random.precisionAtK, 1)} at random.</div>
            </motion.div>
          )}</AnimatePresence>
        </div>
        <motion.div className="card stack" animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>2 · Daily holidays + weather → daily UK orders</h3><Tag kind="test" /></div>
          {step >= 1 && <NowcastLine scope="uk" />}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <Stat sm accent value={`${cal.mae.toFixed(1)} → ${wx.mae.toFixed(1)}`} label={`orders/day error vs calendar-only (${fmt.signedPct(wx.mae / cal.mae - 1, 0)}), ${R.nowcast.uk.testDays} test days`} />
            <Stat sm value={`${cal.maeHolidayDays!.toFixed(1)} → ${wx.maeHolidayDays!.toFixed(1)}`} label="error on holiday days" />
          </div>
        </motion.div>
      </div>
      <Sources files={['outputs/tables/geo_external_ablation.csv', 'outputs/metrics/enrichmentNowcast.json', 'outputs/metrics/enrichmentSemantics.json', 'reports/09_external_data_ablation.md', 'reports/14_enrichment.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 10: opportunity engine */
function TEngine({ step, n }: SlideProps) {
  const [sel, setSel] = useState(OPPS[0].id)
  const o = OPPS.find((x) => x.id === sel)!
  const snapshots = G.snapshotSplits.train + G.snapshotSplits.validation + G.snapshotSplits.test
  const chain = [
    { t: 'Raw transactions', d: `${fmt.int(K.rawRows)} lines` },
    { t: 'Features', d: `${fmt.int(snapshots)} customer snapshots · ${G.countryQuarters} country-quarters` },
    { t: 'Models', d: 'purchase · value · reranker · market demand' },
    { t: 'Predictions', d: `${fmt.int(R.repeat.splitSizes.scoring)} customers scored at the data’s end` },
    { t: 'Opportunity ranking', d: '0–100 priority index per type' },
    { t: 'Business actions', d: `${OPP_TOTAL} opportunities with evidence` },
  ]
  return (
    <>
      <SlideHead n={n} section="Opportunity Engine" title="The Opportunity Engine: from predictions to business decisions"
        lede="The models answer separate questions. The engine combines them into ranked opportunities, each with its evidence, confidence, an action, and its limitations." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(0, 1fr))', gap: 8 }}>
          {chain.map((c, i) => (
            <motion.div key={c.t} className="card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.14 }}
              style={{ padding: '10px 12px', position: 'relative', borderColor: i === chain.length - 1 ? 'var(--orange)' : undefined }}>
              <div className="num xsmall" style={{ color: 'var(--orange)' }}>{String(i + 1).padStart(2, '0')}</div>
              <div style={{ fontWeight: 650, fontSize: '0.92em' }}>{c.t}</div>
              <div className="xsmall muted">{c.d}</div>
              {i < chain.length - 1 && <span style={{ position: 'absolute', right: -9, top: '42%', color: 'var(--orange)', zIndex: 2 }}>›</span>}
            </motion.div>
          ))}
        </div>
        <motion.div className="cols-37" style={{ display: 'grid', gap: 16, alignItems: 'start' }} animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
          <div className="stack" style={{ gap: 8 }}>
            {OPPS.map((x) => (
              <button key={x.id} onClick={() => setSel(x.id)} className="card" style={{ textAlign: 'left', padding: '8px 12px', borderColor: sel === x.id ? 'var(--orange)' : undefined }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <span className="mono xsmall" style={{ color: 'var(--orange)', textTransform: 'uppercase' }}>{x.typeLabel}</span>
                  <span className="num" style={{ fontWeight: 700 }}>{x.score.toFixed(1)}</span>
                </div>
                <div style={{ fontWeight: 600, fontSize: '0.88em' }}>{x.title}</div>
              </button>
            ))}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={sel} className="card stack" style={{ gap: 8 }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <h3 style={{ fontSize: '1.1em', maxWidth: '40ch' }}>{o.title}</h3>
                <div style={{ textAlign: 'right' }}>
                  <div className="num" style={{ fontSize: '1.7em', fontWeight: 700, color: 'var(--orange)', lineHeight: 1 }}>{o.score.toFixed(1)}</div>
                  <div className="xsmall muted">relative priority, not a probability</div>
                </div>
              </div>
              <div className="row xsmall"><span style={{ color: CONF_COLOR[o.confidence], fontWeight: 700 }}>● {o.confidence} confidence</span><Tag kind="prediction" label="engine output · as of 2011-12-10" /></div>
              <p className="small">{o.explanation}</p>
              <div className="callout small"><b>Suggested action.</b> {o.action}</div>
              <div className="xsmall muted"><b>Uncertainty.</b> {o.uncertainty}</div>
            </motion.div>
          </AnimatePresence>
        </motion.div>
      </div>
      <Sources files={['outputs/api/opportunities.json', 'outputs/metrics/opportunityEngine.json', 'reports/10_opportunity_engine.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 11: Terrata */
const TALK_SCENARIOS = SCENARIOS.filter((s) => ['chi', 'lon', 'tok'].includes(s.id))
function TTerrata({ step, n }: SlideProps) {
  const [sel, setSel] = useState('chi')
  const s = TALK_SCENARIOS.find((x) => x.id === sel)!
  const flow: { t: string; d: string; tag: 'test' | 'historical' | 'concept'; label: string }[] = [
    { t: 'Opportunity Engine research', d: 'Online Retail II pipeline, models, and backtests', tag: 'test', label: 'validated' },
    { t: 'Python analytics service', d: 'FastAPI: /api/opportunities, /markets/geojson, versioned JSON', tag: 'historical', label: 'built' },
    { t: 'Terrata map layers and briefs', d: 'markets on Terrata’s map, opportunities in location briefs', tag: 'concept', label: 'proposed' },
  ]
  return (
    <>
      <SlideHead n={n} section="Terrata" title="Terrata: taking the research global"
        lede="Terrata is my existing location-intelligence application: map layers, world events, area briefs. The engine would connect to it as a separate Python service through an API." />
      <div className="body cols-37">
        <div className="card no-swipe" style={{ padding: 8 }}>
          <div style={{ height: 'min(50vh, 430px)' }}>
            <Globe center={step >= 1 ? [s.lnglat[0] * 0.6, Math.min(45, s.lnglat[1])] : [-2, 48]} scale={step >= 1 ? 1.0 : 1.3} spin={step >= 1 ? 0 : 1.5}
              markers={[{ ...VALIDATED, label: step >= 1 ? 'UK (validated)' : VALIDATED.label }, ...(step >= 1 ? TALK_SCENARIOS.map((x) => ({ at: x.lnglat, r: x.id === sel ? 7 : 5, hollow: x.id !== sel, color: x.id === sel ? '#e2703a' : undefined, pulse: x.id === sel, label: x.id === sel ? `${x.city} (concept)` : undefined })) : [])]}
              highlight={['United Kingdom']} ariaLabel="The validated UK business, then conceptual businesses elsewhere" />
          </div>
          <div className="xsmall muted" style={{ padding: '4px 8px' }}>● solid: the one business analysed and validated · ○ hollow: conceptual, no data or accuracy claimed</div>
        </div>
        <div className="stack">
          {flow.map((f, i) => (
            <motion.div key={f.t} className="card" initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.15 }}
              style={{ padding: '10px 14px', borderStyle: f.tag === 'concept' ? 'dashed' : 'solid' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><b>{i + 1}. {f.t}</b><Tag kind={f.tag} label={f.label} /></div>
              <div className="small muted">{f.d}</div>
            </motion.div>
          ))}
          <AnimatePresence>{step >= 1 && (
            <motion.div className="card stack" style={{ gap: 6 }} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><h3>Future vision: any business, its own local context</h3><Tag kind="concept" label="conceptual" /></div>
              <div className="small muted">A business uploads its own sales; Terrata adds local economic conditions, weather, holidays, and eventually news and real-world events. Each signal is kept only if it lowers that business’s own held-out error.</div>
              <div className="row" style={{ gap: 6 }}>{TALK_SCENARIOS.map((x) => <button key={x.id} className={`chip ${sel === x.id ? 'on' : ''}`} onClick={() => setSel(x.id)}>{x.city}</button>)}</div>
              <div className="callout blue small"><b>{s.who}, {s.city}:</b> {s.question}</div>
            </motion.div>
          )}</AnimatePresence>
        </div>
      </div>
      <Sources files={['docs/terrata_integration.md', 'reports/13_terrata_integration.md', 'illustrative scenarios; no data from these businesses exists in this project']} tags={['concept']} />
    </>
  )
}

/* ------------------------------------------------------------------ 12: conclusion */
function TConclusion({ step, n }: SlideProps) {
  const gb = repeatModel('gradientBoosting'), rfm = repeatModel('rfmRule')
  const pop = recModel('popularity'), rr = recModel('reranker')
  const cal = ncRow('calendar'), wx = ncRow('weather')
  const findings = [
    { t: 'The original transactions held substantial predictive information.', e: `60-day purchase ROC-AUC ${gb.rocAuc.toFixed(3)}; top-decile value capture ${fmt.pct(valueModel('gradientBoosting').top10RevenueCapture)}` },
    { t: 'Personalized models beat the traditional baselines.', e: `ROC-AUC ${gb.rocAuc.toFixed(3)} vs ${rfm.rocAuc.toFixed(3)} (RFM) · Hit Rate@10 ${fmt.pct(rr.hitRateAt10)} vs ${fmt.pct(pop.hitRateAt10)} (popularity)` },
    { t: 'Geographic context helps when its resolution matches the decision.', e: `Annual: inconclusive · daily UK order error ${cal.mae.toFixed(1)} → ${wx.mae.toFixed(1)} (${fmt.signedPct(wx.mae / cal.mae - 1, 0)})` },
  ]
  return (
    <>
      <SlideHead n={n} section="Conclusion" title="What I found" />
      <div className="body cols-73">
        <div className="stack">
          {findings.map((f, i) => (
            <motion.div key={f.t} className="card" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.15 }}
              style={{ display: 'grid', gridTemplateColumns: '40px 1fr', gap: 12, alignItems: 'center' }}>
              <span className="bignum" style={{ fontSize: 34, color: 'var(--orange)' }}>{i + 1}</span>
              <div><div style={{ fontWeight: 650, fontSize: '1.08em' }}>{f.t}</div><div className="small muted num">{f.e}</div></div>
            </motion.div>
          ))}
        </div>
        <div className="card">
          <h3>Limitations</h3>
          <ul className="small" style={{ margin: '6px 0 0', paddingLeft: 18, color: 'var(--night-soft)' }}>
            <li>One UK wholesaler, 2009–2011; country-level geography only</li>
            <li>Priority scores rank; they are not probabilities</li>
            <li>Predicted revenue is not proven incremental revenue</li>
            <li>Local event effects on modern businesses are a proposal, not a result</li>
          </ul>
        </div>
      </div>
      <AnimatePresence>{step >= 1 && <Finale title="From one historical dataset to a world of business intelligence." body="Online Retail II became predictive customer, product, and geographic intelligence, an honest record of which outside data helped, and the foundation for Terrata’s opportunity engine." />}</AnimatePresence>
      <Sources files={['reports/final_report.md', 'reports/12_limitations_ethics.md']} />
    </>
  )
}

export const talkSlides: Record<string, SlideDef> = {
  dataset: { id: 't-dataset', title: 'The original dataset', section: 'Data', theme: 'dark', steps: 1, Component: TDataset, notes: [], sources: ['outputs/metrics/rawProfile.json', 'outputs/api/markets.json'] },
  transform: { id: 't-transform', title: 'Cleaning and feature engineering', section: 'Data', theme: 'dark', steps: 2, Component: TTransform, notes: [], sources: ['outputs/tables/cleaning_log.csv', 'data/features/*.pkl'] },
  eda: { id: 't-eda', title: 'EDA: what the data revealed', section: 'EDA', theme: 'dark', steps: 1, Component: TEda, notes: [], sources: ['outputs/metrics/edaRevenue.json', 'outputs/metrics/edaCustomers.json'] },
  predict: { id: 't-predict', title: 'Predicting future customer behaviour', section: 'Predictive', theme: 'dark', steps: 3, Component: TPredict, notes: [], sources: ['outputs/api/performance.json'] },
  recs: { id: 't-recs', title: 'Product recommendations: the jump', section: 'Products', theme: 'dark', steps: 3, Component: TRecs, notes: [], sources: ['outputs/tables/rec_model_comparison.csv'] },
  global: { id: 't-global', title: 'From UK transactions to global market intelligence', section: 'Geography', theme: 'dark', steps: 2, Component: TGlobal, notes: [], sources: ['docs/data_sources.md', 'outputs/api/markets.json'] },
  external: { id: 't-external', title: 'What external data actually taught us', section: 'External data', theme: 'dark', steps: 3, Component: TExternal, notes: [], sources: ['outputs/tables/geo_external_ablation.csv', 'outputs/metrics/enrichmentNowcast.json'] },
  engine: { id: 't-engine', title: 'The Opportunity Engine', section: 'Decisions', theme: 'dark', steps: 2, Component: TEngine, notes: [], sources: ['outputs/api/opportunities.json'] },
  terrata: { id: 't-terrata', title: 'Terrata: taking the research global', section: 'Terrata', theme: 'dark', steps: 2, Component: TTerrata, notes: [], sources: ['docs/terrata_integration.md'] },
  conclusion: { id: 't-conclusion', title: 'Conclusion', section: 'Close', theme: 'dark', steps: 2, Component: TConclusion, notes: [], sources: ['reports/final_report.md'] },
}
