import { useMemo, useState, type ReactNode } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import * as d3 from 'd3'
import { R, fmt, titleCase } from '../data'
import { SlideHead, Sources, Tag, Seg } from '../components/ui'
import { Globe, type GlobeMarker } from '../components/Globe'
import type { SlideDef, SlideProps } from '../deck/types'

const K = R.kpis
const G = R.grains

/* ------------------------------------------------------------------ data lineage: 8 columns → features → analytical tables */
type LNode = { id: string; label: string; sub: string; col: 0 | 1 | 2; detail: string }
const COLUMNS: LNode[] = [
  { id: 'invoice', label: 'Invoice', sub: 'order id; "C" = cancellation', col: 0, detail: 'Groups lines into baskets and marks cancellations (prefix C) and accounting adjustments (prefix A).' },
  { id: 'stock', label: 'StockCode', sub: 'product id', col: 0, detail: 'Identifies the product. Normalized to upper case; postage, fee, and test codes are separated from merchandise.' },
  { id: 'desc', label: 'Description', sub: 'product name (text)', col: 0, detail: 'Free text. One canonical spelling per stock code; later the source of keyword categories and semantic product families.' },
  { id: 'qty', label: 'Quantity', sub: 'units per line', col: 0, detail: 'Units on the line. Negative on cancellations; lines above 5,000 units are flagged as genuine bulk orders, not deleted.' },
  { id: 'date', label: 'InvoiceDate', sub: 'timestamp', col: 0, detail: 'When the order was placed. Drives recency, intervals, seasonality, chronological splits, and every external join by date.' },
  { id: 'price', label: 'Price', sub: 'unit price in £', col: 0, detail: 'Unit price in sterling. Restated in US$ at the invoice-day FRED rate; the original is kept as priceGbp.' },
  { id: 'cust', label: 'Customer ID', sub: `${fmt.pct(K.rawCustomerMissingPct / 100)} missing`, col: 0, detail: 'Links orders to an account. Missing on a fifth of rows: those lines stay in revenue, product, and country totals but not in customer models.' },
  { id: 'country', label: 'Country', sub: 'customer country label', col: 0, detail: 'The only geography. Labels such as "EIRE" and "RSA" are normalized to ISO-3 codes so external data can join.' },
]
const FEATURES: (LNode & { from: string[]; to: string[] })[] = [
  { id: 'value', label: 'Line value (US$)', sub: 'Quantity × Price × FX', col: 1, from: ['qty', 'price', 'date'], to: ['lines'], detail: 'revenue = quantity × price_GBP × (US$ per £ on the invoice day). Every monetary feature builds on this.' },
  { id: 'returns', label: 'Returns & reversals', sub: 'cancellations matched 1:1', col: 1, from: ['invoice', 'qty', 'cust'], to: ['lines', 'snap'], detail: 'Cancellations move to a returns table; purchases exactly reversed within 30 days are removed in pairs. Return rate becomes a customer feature.' },
  { id: 'rfm', label: 'Recency · frequency · intervals', sub: 'days since, orders, gap mean & CV', col: 1, from: ['cust', 'date', 'invoice'], to: ['snap'], detail: 'Computed only from orders strictly before each monthly cutoff: recency, frequency, mean gap, gap variability, recency ÷ usual gap.' },
  { id: 'money', label: 'Monetary & trend', sub: 'lifetime, last 90 vs prior 90', col: 1, from: ['cust', 'value'], to: ['snap'], detail: 'Lifetime spend, average order value, spend in the last 90 days versus the 90 before (trend), tenure.' },
  { id: 'mix', label: 'Product mix & diversity', sub: 'category shares, distinct items', col: 1, from: ['cust', 'stock', 'desc'], to: ['snap'], detail: 'Share of a customer’s spend in each keyword category, distinct products per order, product diversity.' },
  { id: 'copairs', label: 'Co-purchase statistics', sub: 'support, confidence, lift', col: 1, from: ['invoice', 'stock'], to: ['pairs'], detail: 'From a sparse invoice × product matrix: how often two products share a basket, P(B | A), and lift = P(B | A) ÷ P(B).' },
  { id: 'sem', label: 'Semantic families', sub: 'TF-IDF + basket SVD', col: 1, from: ['desc', 'stock', 'invoice'], to: ['pairs'], detail: 'Product names (colours and sizes removed) embedded with TF-IDF, combined with basket co-occurrence, clustered into families.' },
  { id: 'geo', label: 'Country-quarter demand', sub: 'revenue, customers, repeat rate', col: 1, from: ['country', 'date', 'value', 'cust'], to: ['cq'], detail: 'Lines aggregated to one row per export country per quarter: revenue, orders, customers, repeat rate to date, same season last year.' },
  { id: 'ext', label: 'External join keys', sub: 'country × year / month / day', col: 1, from: ['country', 'date'], to: ['cq', 'cd'], detail: 'ISO-3 country plus invoice date lets annual (World Bank, Comtrade), monthly (OECD), and daily (FX, holidays, weather) data attach to markets, never to individual customers.' },
]
const TABLES: LNode[] = [
  { id: 'lines', label: 'Transaction lines', sub: `${fmt.int(G.salesLines)} rows · one per invoice line`, col: 2, detail: 'Cleaned merchandise lines in US$. Used for revenue, product, and country totals.' },
  { id: 'snap', label: 'Customer snapshots', sub: `${fmt.int(G.snapshotSplits.train + G.snapshotSplits.validation + G.snapshotSplits.test)} rows · customer × monthly cutoff`, col: 2, detail: `One row per customer per monthly cutoff: features from before, labels from after. Train ${fmt.int(G.snapshotSplits.train)}, validation ${fmt.int(G.snapshotSplits.validation)}, test ${fmt.int(G.snapshotSplits.test)}, plus ${fmt.int(G.snapshotSplits.scoring)} scored at the end of the data.` },
  { id: 'pairs', label: 'Product pairs', sub: `top ${G.rulePairs} rules · product × product`, col: 2, detail: 'One row per product pair with support, confidence, and lift; rules need at least 30 shared baskets.' },
  { id: 'cq', label: 'Country-quarter panel', sub: `${G.countryQuarters} rows · ${G.panelCountries} countries × ${G.panelPeriods} quarters`, col: 2, detail: 'One row per export country per quarter; the target is the next quarter’s revenue.' },
  { id: 'cd', label: 'Daily demand series', sub: `${G.nowcastDays} test days · one per day`, col: 2, detail: 'Orders per day (UK and exports) with holiday, weather, FX, and confidence features joined by date.' },
]
export function Lineage() {
  const [sel, setSel] = useState<string | null>(null)
  const W = 1000, rowH = (n: number) => 470 / n
  const pos = useMemo(() => {
    const p = new Map<string, { x: number; y: number }>()
    COLUMNS.forEach((c, i) => p.set(c.id, { x: 10, y: 20 + i * rowH(COLUMNS.length) }))
    FEATURES.forEach((c, i) => p.set(c.id, { x: 375, y: 20 + i * rowH(FEATURES.length) }))
    TABLES.forEach((c, i) => p.set(c.id, { x: 745, y: 30 + i * rowH(TABLES.length) }))
    return p
  }, [])
  const edges: [string, string][] = [
    ...FEATURES.flatMap((f) => f.from.map((s) => [s, f.id] as [string, string])),
    ...FEATURES.flatMap((f) => f.to.map((t) => [f.id, t] as [string, string])),
  ]
  const lit = useMemo(() => {
    if (!sel) return null
    const on = new Set([sel])
    let grew = true
    while (grew) {
      grew = false
      for (const [a, b] of edges) {
        const forward = COLUMNS.some((c) => c.id === sel) || FEATURES.some((f) => f.id === sel)
        if (on.has(a) && !on.has(b) && forward) { on.add(b); grew = true }
        if (on.has(b) && !on.has(a) && !COLUMNS.some((c) => c.id === sel)) { on.add(a); grew = true }
      }
    }
    return on
  }, [sel]) // eslint-disable-line react-hooks/exhaustive-deps
  const all = [...COLUMNS, ...FEATURES, ...TABLES]
  const cur = all.find((n) => n.id === sel)
  const boxW = (c: number) => (c === 1 ? 250 : c === 0 ? 215 : 245)
  const fill = (n: LNode) => (n.col === 0 ? '#04101c' : n.col === 1 ? 'var(--surface)' : 'var(--orange-soft)')
  return (
    <div className="stack">
      <svg viewBox={`0 0 ${W} 500`} style={{ width: '100%', height: 'auto', maxHeight: '56vh' }} className="no-swipe" role="img" aria-label="Eight original columns feed engineered features, which feed five analytical tables">
        {edges.map(([a, b], i) => {
          const s = pos.get(a)!, t = pos.get(b)!
          const sc = all.find((n) => n.id === a)!.col
          const x1 = s.x + boxW(sc), y1 = s.y + 20, x2 = t.x, y2 = t.y + 20
          const on = !lit || (lit.has(a) && lit.has(b))
          return <motion.path key={i} d={`M${x1} ${y1} C ${x1 + 70} ${y1}, ${x2 - 70} ${y2}, ${x2} ${y2}`} fill="none" stroke={on && lit ? 'var(--orange)' : 'var(--muted-mark)'}
            strokeWidth={on && lit ? 2 : 1.1} opacity={on ? 0.9 : 0.12} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.4 + (i % 20) * 0.03, duration: 0.6 }} />
        })}
        {all.map((n, i) => {
          const p = pos.get(n.id)!
          const on = !lit || lit.has(n.id)
          const dark = n.col === 0
          return (
            <motion.g key={n.id} style={{ cursor: 'pointer' }} onMouseEnter={() => setSel(n.id)} onClick={() => setSel(sel === n.id ? null : n.id)}
              initial={{ opacity: 0, x: -8 }} animate={{ opacity: on ? 1 : 0.25, x: 0 }} transition={{ delay: n.col * 0.35 + i * 0.02 }}>
              <rect x={p.x} y={p.y} width={boxW(n.col)} height={40} rx={8} fill={fill(n)} stroke={sel === n.id ? 'var(--orange)' : dark ? 'var(--ink)' : 'var(--rule-strong)'} strokeWidth={sel === n.id ? 2.4 : 1} />
              <text x={p.x + 10} y={p.y + 17} fontSize={13} fontWeight={650} fill={dark ? '#fff' : 'var(--ink)'} fontFamily={dark ? 'var(--font-mono)' : undefined}>{n.label}</text>
              <text x={p.x + 10} y={p.y + 32} fontSize={10.5} fill={dark ? '#c9cfdb' : 'var(--ink-muted)'}>{n.sub}</text>
            </motion.g>
          )
        })}
        {['8 original columns', 'Engineered features', 'Analytical tables (what one row means)'].map((t, i) => (
          <text key={t} x={[10, 375, 745][i]} y={12} fontSize={10.5} letterSpacing="0.1em" fill="var(--ink-muted)" fontFamily="var(--font-mono)">{t.toUpperCase()}</text>
        ))}
      </svg>
      <AnimatePresence mode="wait">
        <motion.div key={cur?.id ?? 'none'} className="callout neutral small" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          {cur ? <><b>{cur.label}.</b> {cur.detail}</> : <>Hover or tap any box to trace it: a column lights up everything built from it; a table lights up everything it depends on.</>}
        </motion.div>
      </AnimatePresence>
    </div>
  )
}
function SLineage({ n }: SlideProps) {
  const s = R.sampleLines[3] as { invoice: string; date: string; description: string; quantity: number; price: number; country: string }
  return (
    <>
      <SlideHead n={n} section="The original dataset" title="Eight columns, traced into every analytical table"
        lede={`Online Retail II (UCI #502): ${fmt.int(K.rawRows)} invoice lines from a UK giftware wholesaler, Dec 2009 – Dec 2011. Everything later in this talk is built from these fields.`} />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div className="row xsmall mono" style={{ gap: 6, background: 'var(--surface)', border: '1px solid var(--rule)', borderRadius: 10, padding: '6px 10px' }}>
          <span className="muted">one real line →</span>
          {[s.invoice, '(StockCode)', titleCase(s.description), String(s.quantity), s.date, `$${s.price.toFixed(2)}`, '(Customer ID)', s.country].map((v, i) => <span key={i} className="chip" style={{ padding: '2px 8px' }}>{v}</span>)}
        </div>
        <div className="card" style={{ padding: 10 }}><Lineage /></div>
      </div>
      <Sources files={['outputs/metrics/rawProfile.json', 'outputs/metrics/cleaningSummary.json', 'data/features/*.pkl (grain counts)', 'docs/architecture.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ feature engineering */
type Feat = { f: string; def: string; from: string }
const FEATURE_TABS: Record<string, { grain: string; count: string; note: string; rows: Feat[] }> = {
  customer: {
    grain: 'one customer at one monthly cutoff', count: `${fmt.int(G.snapshotSplits.train + G.snapshotSplits.validation + G.snapshotSplits.test)} labelled snapshots, ${G.customerFeatureColumns.length} columns`,
    note: 'Features see only orders strictly before the cutoff; labels (order in next 60 days, spend in next 90) see only orders after it.',
    rows: [
      { f: 'recencyDays', def: 'cutoff − last order date', from: 'Customer ID, InvoiceDate' },
      { f: 'frequency', def: 'distinct invoices before cutoff', from: 'Customer ID, Invoice' },
      { f: 'monetary', def: 'Σ line value (US$)', from: 'Quantity, Price, InvoiceDate' },
      { f: 'meanIntervalDays · intervalCv', def: 'mean and coefficient of variation of gaps between order days', from: 'Customer ID, InvoiceDate' },
      { f: 'recencyToIntervalRatio', def: 'recency ÷ usual gap ("is this customer late?")', from: 'derived' },
      { f: 'avgOrderValue · avgUnitsPerOrder', def: 'spend and units per invoice', from: 'Invoice, Quantity, Price' },
      { f: 'productDiversity · avgDistinctProducts', def: 'distinct products bought; per order', from: 'StockCode, Invoice' },
      { f: 'tenureDays', def: 'cutoff − first order date', from: 'InvoiceDate' },
      { f: 'revenueLast90 / revenuePrev90 · revenueTrend', def: 'spend in the last 90 days vs the 90 before', from: 'InvoiceDate, line value' },
      { f: 'share_<category> · returnRate', def: 'category spend shares; returned ÷ purchased value', from: 'Description, Invoice (C)' },
    ],
  },
  product: {
    grain: 'one product, or one pair of products', count: `${fmt.int(K.products)} products · ${fmt.int(R.semantics.products)} embedded · top ${G.rulePairs} rules`,
    note: 'Pair statistics are counted exactly from a sparse invoice × product matrix; embeddings use names and baskets only.',
    rows: [
      { f: 'support(A,B)', def: 'baskets with A and B ÷ all baskets', from: 'Invoice, StockCode' },
      { f: 'confidence(A→B)', def: 'P(B | A) = support(A,B) ÷ support(A)', from: 'Invoice, StockCode' },
      { f: 'lift(A,B)', def: 'confidence ÷ P(B); 1 = independent', from: 'Invoice, StockCode' },
      { f: 'item-item similarity', def: 'cosine similarity of customer purchase vectors', from: 'Customer ID, StockCode' },
      { f: 'SVD factors', def: '64 latent factors of the customer × product matrix', from: 'Customer ID, StockCode' },
      { f: 'name embedding', def: 'TF-IDF (1–2 grams, colours/sizes removed) → 48-d SVD', from: 'Description' },
      { f: 'basket embedding', def: '48-d SVD of the product × invoice matrix', from: 'Invoice, StockCode' },
      { f: 'product family', def: `K-Means (k = ${R.semantics.themes.length}) on name ×3 + basket vectors`, from: 'Description, Invoice' },
    ],
  },
  geographic: {
    grain: 'one export country in one quarter', count: `${G.countryQuarters} rows = ${G.panelCountries} countries × ${G.panelPeriods} quarters`,
    note: 'The target is next quarter’s log revenue. Countries with too few customers are not modelled; the UK is the reference market.',
    rows: [
      { f: 'revenue · orders · customers', def: 'quarterly totals per country', from: 'Country, InvoiceDate, line value' },
      { f: 'repeatRateToDate', def: 'share of the country’s customers with ≥ 2 orders so far', from: 'Customer ID' },
      { f: 'products · logAvgOrderValue', def: 'distinct products; mean order size', from: 'StockCode, Invoice' },
      { f: 'logRevenuePrev', def: 'last quarter’s revenue (persistence)', from: 'derived' },
      { f: 'sameSeasonLastYearLogRevenue', def: 'same quarter a year earlier (seasonal naive)', from: 'derived' },
      { f: 'category preference index', def: 'country’s category share ÷ overall share', from: 'Description, Country' },
    ],
  },
  external: {
    grain: 'a market (country) at a year, month, or day', count: '9 sources, joined by ISO-3 country and date',
    note: 'National indicators describe a market, never a customer: a shop in Lyon does not inherit France’s GDP per capita as a personal attribute.',
    rows: [
      { f: 'GDP, consumption, internet, population', def: 'World Bank WDI, lagged one year', from: 'Country × year' },
      { f: 'UK & world imports by HS chapter', def: 'UN Comtrade, mapped to categories, lagged one year', from: 'Country × year' },
      { f: 'consumer confidence', def: 'OECD CCI, lagged one month', from: 'Country × month' },
      { f: 'US$ per £; buyer currency per £', def: 'FRED daily; ECB cross rates', from: 'invoice day; Country × day' },
      { f: 'isHoliday · days to/since holiday', def: 'Nager.Date national public holidays', from: 'Country × day' },
      { f: 'temperature anomaly · rain · sun', def: 'ERA5 minus that date’s normal', from: 'Country × day' },
    ],
  },
}
function SFeatures({ n }: SlideProps) {
  const [tab, setTab] = useState<keyof typeof FEATURE_TABS>('customer')
  const t = FEATURE_TABS[tab]
  return (
    <>
      <SlideHead n={n} section="Feature engineering" title="From columns to a feature space, at four different grains"
        lede="The same eight columns produce very different tables. What one row means decides which questions a model can answer." />
      <div className="body cols-73">
        <div className="card stack">
          <Seg value={tab} onChange={setTab} options={[{ v: 'customer', l: 'Customer' }, { v: 'product', l: 'Product' }, { v: 'geographic', l: 'Geographic' }, { v: 'external', l: 'External' }]} />
          <AnimatePresence mode="wait">
            <motion.table key={tab} className="t" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <thead><tr><th>Feature</th><th>Definition</th><th>Built from</th></tr></thead>
              <tbody>{t.rows.map((r) => <tr key={r.f}><td className="mono xsmall">{r.f}</td><td>{r.def}</td><td className="muted xsmall">{r.from}</td></tr>)}</tbody>
            </motion.table>
          </AnimatePresence>
        </div>
        <div className="stack">
          <motion.div key={tab} className="card" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} style={{ borderTop: '4px solid var(--orange)' }}>
            <div className="kicker">One row =</div>
            <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.5em', margin: '4px 0 8px' }}>{t.grain}</div>
            <div className="small muted">{t.count}</div>
          </motion.div>
          <div className="callout small">{t.note}</div>
          <div className="card sunk small">
            <b>Preprocessing applied to customer features:</b> skewed counts and money are log1p-transformed, everything is standardized for linear models, PCA, and K-Means; trees use raw values.
          </div>
        </div>
      </div>
      <Sources files={['src/opportunityEngine/features/customerFeatures.py', 'features/marketFeatures.py', 'enrichment/productSemantics.py', 'data/features/repeatPurchase_train.pkl (columns)']} />
    </>
  )
}

/* ------------------------------------------------------------------ what didn't work */
const valm = (m: string) => (R.value.models as { model: string; mae: number; valueWeightedMae: number }[]).find((x) => x.model === m)!
const strat = (s: string) => (R.engine.rankingComparison as Record<string, number | string>[]).find((x) => String(x.strategy).startsWith(s))!
function SLessons({ n }: SlideProps) {
  const removed = K.rawRows - K.salesLines
  const reversals = (R.cleaning as { step: string; rowsAffected: number }[]).find((c) => c.step === 'reversed_orders')!.rowsAffected
  const custC = (R.customerAblation as { experiment: string; task: string; model: string; delta: number | null }[]).find((c) => c.experiment === 'C' && c.task === 'repeatPurchase' && c.model === 'gradientBoosting')!
  const rf = (R.marketAblation as { label: string; maeLog: number; diff: number | null; diffLow: number | null; diffHigh: number | null }[]).filter((a) => a.label.endsWith('· Random forest') && a.diff !== null)
  const rfBest = rf.reduce((a, b) => (a.maeLog < b.maeLog ? a : b))
  const lr = R.fx.elasticity.longRun
  const cards: { t: string; ev: ReactNode; then: string }[] = [
    { t: 'Dirty retail transactions', ev: <>{fmt.int(removed)} raw lines removed; {fmt.int(reversals)} order-entry reversals</>, then: 'Logged, ordered cleaning rules plus 21 automated checks before any model.' },
    { t: 'Leakage risk', ev: <>a “last 90 days” window crossing the cutoff would see the label</>, then: 'Monthly snapshots, strictly-before features, chronological train / validation / test, and tests that alter future rows.' },
    { t: 'Clusters re-describe RFM', ev: <>silhouette {R.segComparison[0].silhouette.toFixed(2)} · ARI with RFM {R.segComparison[0].ariWithRfm.toFixed(2)}</>, then: 'Moved from describing customers to predicting their next order.' },
    { t: 'A naive baseline wins plain MAE', ev: <>last-quarter spend {fmt.usd(valm('historicalBaseline').mae)} vs GBM {fmt.usd(valm('gradientBoosting').mae)}</>, then: 'Chose the model by value-weighted error, where GBM wins.' },
    { t: 'Annual context adds nothing', ev: <>+World Bank ΔPR-AUC {custC.delta?.toFixed(4)}; best market gain {rfBest.diff!.toFixed(3)} (CI {rfBest.diffLow!.toFixed(3)} to {rfBest.diffHigh!.toFixed(3)})</>, then: 'Asked whether context aligned to the day would behave differently.' },
    { t: 'Exchange-rate demand effect not detectable', ev: <>long-run elasticity {lr.estimate.toFixed(1)}, CI {lr.ciLow.toFixed(0)} to +{lr.ciHigh.toFixed(0)}; placebo as large</>, then: 'Used FX only for currency translation, and reported the null.' },
    { t: 'Weather moves the mix, not the total', ev: <>total {R.weather.totalDemand.pctPerDegree.toFixed(1)}%/°C, CI spans 0; {R.weather.productsSignificant} of {R.weather.productsTested} products respond</>, then: 'Treat weather as a merchandising signal, not a volume forecast.' },
    { t: 'Recommendation ceiling', ev: <>candidate pool holds {fmt.pct(R.recs.candidateRecall, 0)} of future new purchases</>, then: 'The reranker cannot recover what generators never propose; more generators is future work.' },
    { t: 'Combined ranking is not best everywhere', ev: <>top-500 capture: engine {fmt.pct(strat('Opportunity').revenueCaptureAt500 as number)} vs historical spend {fmt.pct(strat('Historical spend').revenueCaptureAt500 as number)}</>, then: 'Rankings are chosen by objective: revenue per call, order likelihood, or retention.' },
  ]
  return (
    <>
      <SlideHead n={n} section="Research honesty" title="What didn’t work, and what it taught us"
        lede="Each of these changed the direction of the project. All numbers come from the saved experiment outputs." />
      <div className="body" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))', gap: 10, alignContent: 'start' }}>
        {cards.map((c, i) => (
          <motion.div key={c.t} className="card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i }} style={{ padding: '10px 14px' }}>
            <div style={{ fontWeight: 650 }}><span className="num" style={{ color: 'var(--orange)', marginRight: 8 }}>{i + 1}</span>{c.t}</div>
            <div className="small num" style={{ margin: '4px 0', color: 'var(--ink-soft)' }}>{c.ev}</div>
            <div className="xsmall muted">→ {c.then}</div>
          </motion.div>
        ))}
      </div>
      <Sources files={['outputs/tables/cleaning_log.csv', 'outputs/metrics/segmentation.json', 'outputs/api/performance.json', 'outputs/tables/exp_customer_ablation.csv', 'outputs/metrics/enrichmentFx.json', 'outputs/metrics/enrichmentWeather.json', 'outputs/metrics/opportunityEngine.json']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ shared Earth markers: one validated business, conceptual others */
export const VALIDATED: GlobeMarker = { at: [-2, 53], r: 6, color: '#e2703a', pulse: true, label: 'Validated: UK wholesaler, 2009–2011' }
export const CONCEPT: GlobeMarker[] = [
  { at: [-87.63, 41.88], r: 5, hollow: true, label: 'Chicago (concept)' },
  { at: [-0.13, 51.5], r: 4, hollow: true },
  { at: [139.69, 35.69], r: 5, hollow: true, label: 'Tokyo (concept)' },
  { at: [9.99, 53.55], r: 5, hollow: true },
  { at: [-46.63, -23.55], r: 5, hollow: true, label: 'São Paulo (concept)' },
]

/* ------------------------------------------------------------------ global architecture */
const GENERIC = [
  { g: 'Transaction', ori: 'Invoice', ex: 'order or receipt id' },
  { g: 'Customer', ori: 'Customer ID', ex: 'account, loyalty id, or anonymous' },
  { g: 'Product', ori: 'StockCode + Description', ex: 'SKU and product name' },
  { g: 'Time', ori: 'InvoiceDate', ex: 'timestamp, any time zone' },
  { g: 'Money', ori: 'Quantity × Price', ex: 'any currency → common unit' },
  { g: 'Geography', ori: 'Country', ex: 'country, city, store lat/lng' },
]
function SGlobal({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="From research to architecture" title="From a historical dataset to a global intelligence architecture"
        lede="The pipeline depends on six generic data structures, not on the UK. What transfers is the method; what does not transfer is the trained model." />
      <div className="body cols-73">
        <div className="card stack">
          <h3>The six fields every stage needs</h3>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 1fr auto 1fr', gap: '6px 10px', alignItems: 'center' }}>
            <span className="xsmall muted">Generic structure</span><span /><span className="xsmall muted">In Online Retail II</span><span /><span className="xsmall muted">In another business</span>
            {GENERIC.map((g, i) => (
              <motion.div key={g.g} style={{ display: 'contents' }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.08 * i }}>
                <span className="chip on" style={{ justifySelf: 'start' }}>{g.g}</span><span style={{ color: 'var(--orange)' }}>←</span>
                <span className="mono small">{g.ori}</span><span style={{ color: 'var(--orange)' }}>→</span>
                <span className="small muted">{g.ex}</span>
              </motion.div>
            ))}
          </div>
          <div className="hr" />
          <div className="row" style={{ gap: 6 }}>
            {['clean & validate', 'convert currency', 'snapshot features', 'train vs baselines', 'join local context', 'rank with evidence'].map((s, i) => (
              <motion.span key={s} className="chip" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 + i * 0.1 }}>{i + 1}. {s}</motion.span>
            ))}
          </div>
          <p className="xsmall muted">Geographic precision follows the data: country here; a city or a store coordinate for a business that records one.</p>
        </div>
        <div className="stack">
          <div className="card" style={{ height: 230, padding: 0, overflow: 'hidden' }}>
            <Globe center={[-20, 35]} scale={1.05} spin={3} markers={[VALIDATED, ...(step >= 1 ? CONCEPT : [])]} highlight={['United Kingdom']} ariaLabel="One validated business in the UK; hollow markers are conceptual" />
          </div>
          <div className="card" style={{ borderLeft: '5px solid var(--green)' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Validated</h3><Tag kind="test" /></div>
            <p className="small">One UK giftware wholesaler, Dec 2009 – Dec 2011: chronological test periods, a 2011-09-01 backtest, ablations with bootstrap intervals.</p>
          </div>
          <div className="card" style={{ borderLeft: '5px solid var(--red)', opacity: step >= 1 ? 1 : 0.3, transition: 'opacity .4s' }}>
            <h3>Not validated</h3>
            <p className="small">Other countries, retail formats, or present-day demand. A model trained on 2009–2011 UK wholesale orders cannot be assumed to predict a 2026 US retailer.</p>
          </div>
          <div className="card sunk small" style={{ opacity: step >= 1 ? 1 : 0.3, transition: 'opacity .4s' }}>
            <b>What transfers:</b> cleaning rules, schemas, leakage-safe snapshots, baselines, evaluation design. <b>What must be redone per business:</b> training, calibration, backtests, and context ablations on that business’s own history.
          </div>
        </div>
      </div>
      <Sources files={['docs/architecture.md', 'reports/12_limitations_ethics.md', 'src/opportunityEngine/export/schemas.py']} tags={['concept']} />
    </>
  )
}

/* ------------------------------------------------------------------ Terrata: fit and integration status */
function STerrata({ n }: SlideProps) {
  const feat = R.geoFeatureCHE
  const lanes: { t: string; tag: ReactNode; items: string[] }[] = [
    { t: 'Built and tested in this project', tag: <Tag kind="test" label="built & tested" />, items: ['Python data pipeline and R models (seed 571, pytest and testthat suites)', 'FastAPI: /api/opportunities, /markets, /markets/geojson, /customers/{ref}/insights, /models/performance', `Schema 1.0.0 contracts; ${Object.values(R.engine.opportunityCounts as Record<string, number>).reduce((a, b) => a + b, 0)} exported opportunities`] },
    { t: 'Designed against Terrata’s code', tag: <Tag kind="historical" label="mirrors Terrata types" />, items: ['{data, meta} envelopes and coded errors', 'ConfidenceBreakdown: HIGH / MEDIUM / LOW / EMERGING', 'GeoJSON [lng, lat] for the “economic” map layer', 'DataCollector-style collect / normalize / healthCheck'] },
    { t: 'Proposed, not yet built in Terrata', tag: <Tag kind="concept" label="proposed" />, items: ['Collector that loads markets into LayerDock', 'Market section in location briefs', 'Ask Terrata citing opportunity evidence', 'Alerts when a watched score or playbook date changes'] },
  ]
  return (
    <>
      <SlideHead n={n} section="Terrata" title="Why the research fits Terrata, and exactly what is connected"
        lede="Terrata is a location-intelligence application: map layers, world events, area briefs, grounded answers. The engine adds the missing piece: what a business’s own sales say about a place. No Terrata file was modified." />
      <div className="body cols-73">
        <div className="stack">
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 10 }}>
            {lanes.map((l, i) => (
              <motion.div key={l.t} className="card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.12 }}
                style={{ borderStyle: i === 2 ? 'dashed' : 'solid', borderColor: i === 2 ? 'var(--orange-n)' : 'var(--night-rule)' }}>
                <div className="kicker" style={{ marginBottom: 4 }}>{String(i + 1).padStart(2, '0')}</div>
                <h3>{l.t}</h3>{l.tag}
                <ul className="small" style={{ margin: '8px 0 0', paddingLeft: 16, color: 'var(--night-soft)' }}>{l.items.map((x) => <li key={x} style={{ marginBottom: 4, overflowWrap: 'anywhere' }}>{x}</li>)}</ul>
              </motion.div>
            ))}
          </div>
          <div className="card small">
            <b>How a user would meet it:</b> upload transactions → see markets on the map → open an opportunity (score, evidence, confidence, action) → ask why, with answers limited to that opportunity’s evidence items.
          </div>
        </div>
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Real API output</h3><span className="xsmall muted mono">GET /api/markets/geojson</span></div>
          <pre className="mono" style={{ margin: '8px 0 0', fontSize: 11, lineHeight: 1.45, whiteSpace: 'pre-wrap', color: '#d7dbe4', background: '#0a111d', padding: 12, borderRadius: 8, maxHeight: '44vh', overflow: 'auto' }}>
{JSON.stringify(feat, null, 2)}
          </pre>
          <p className="xsmall muted" style={{ marginTop: 6 }}>1 of {R.geoFeatureCount} features. Privacy: salted pseudonyms, spend in bands, no customer ever on a map.</p>
        </div>
      </div>
      <Sources files={['docs/terrata_integration.md', 'reports/13_terrata_integration.md', 'outputs/api/marketsGeo.json', 'src/opportunityEngine/export/schemas.py']} />
    </>
  )
}

/* ------------------------------------------------------------------ event intelligence (proposed) */
const SIGNALS = ['Local news', 'Events & festivals', 'Transport disruption', 'Weather', 'Economic releases', 'Infrastructure works', 'Holidays', 'Market conditions']
const MATCH = [
  { k: 'Where', v: 'event point or boundary vs store lat/lng or service area → distance, overlap' },
  { k: 'When', v: 'event start / end vs order dates; publication timestamp so a model never uses news before it existed' },
  { k: 'What', v: 'event type × business category → relevance' },
]
const EVENT_FEATURES = ['event proximity (km)', 'event duration (days)', 'geographic exposure (% of service area)', 'event category', 'prior demand at that time', 'seasonal baseline', 'weather anomaly', 'affected product categories']
function SEvents({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Proposed next stage" title="The next research question: can real-world events predict business impact?"
        lede="Not a result of this project. The daily-context finding suggests the test: does event context improve a business’s own forecast against a baseline that already knows its seasonality?" />
      <div className="body" style={{ gridTemplateRows: 'auto auto' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.1fr 1fr 1fr', gap: 10, alignItems: 'stretch' }}>
          <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <div className="kicker">1 · Inputs</div>
            <div className="small" style={{ margin: '6px 0' }}><b>Business:</b> transactions, location (point or boundary), category</div>
            <div className="small"><b>Terrata signals:</b></div>
            <div className="row" style={{ gap: 4, marginTop: 4 }}>{SIGNALS.map((s) => <span key={s} className="chip xsmall" style={{ padding: '2px 8px' }}>{s}</span>)}</div>
          </motion.div>
          <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
            <div className="kicker">2 · Spatial-temporal matching</div>
            {MATCH.map((m) => <div key={m.k} className="small" style={{ marginTop: 6 }}><b>{m.k}:</b> <span className="muted">{m.v}</span></div>)}
            <div className="row" style={{ gap: 4, marginTop: 8 }}>{EVENT_FEATURES.map((f) => <span key={f} className="mono xsmall" style={{ background: 'var(--sunken)', borderRadius: 5, padding: '1px 6px' }}>{f}</span>)}</div>
          </motion.div>
          <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: step >= 2 ? 1 : 0.25 }}>
            <div className="kicker">3 · Two models, one question</div>
            <EventCompare />
          </motion.div>
          <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: step >= 3 ? 1 : 0.25 }}>
            <div className="kicker">4 · What a user would see</div>
            <ul className="small" style={{ margin: '6px 0 0', paddingLeft: 16 }}>
              <li>expected change in orders, revenue, or product mix</li>
              <li>an interval, not a point</li>
              <li>the events and sources that drove it</li>
              <li>whether the context model has beaten the baseline for this business before</li>
            </ul>
          </motion.div>
        </div>
        <div className="cols-2" style={{ display: 'grid', gap: 12 }}>
          <div className="callout blue small"><b>Predictive association</b> (testable with this project’s ablation design): adding event features lowers forecast error on held-out days, with a bootstrap interval below zero.</div>
          <div className="callout small"><b>Causal impact</b> (a different claim): needs a counterfactual, such as comparable unaffected locations (difference-in-differences), an event study with pre-trends, or synthetic controls. A better forecast is not proof an event caused the change.</div>
        </div>
      </div>
      <Sources files={['proposed design; no event data was used in the 2009–2011 research', 'outputs/metrics/enrichmentNowcast.json (the ablation design it would reuse)']} tags={['concept']} />
    </>
  )
}
function EventCompare() {
  const days = d3.range(28)
  const base = days.map((d) => 50 + 12 * Math.sin((2 * Math.PI * d) / 7))
  const ctx = base.map((v, d) => (d >= 15 && d <= 18 ? v * 1.35 : v))
  const x = d3.scaleLinear([0, 27], [4, 196]), y = d3.scaleLinear([20, 90], [96, 6])
  const line = (a: number[]) => d3.line<number>().x((_, i) => x(i)).y((v) => y(v))(a) ?? ''
  return (
    <div>
      <svg viewBox="0 0 200 104" style={{ width: '100%', marginTop: 6 }} role="img" aria-label="Schematic: baseline forecast versus a context-aware forecast that rises during an event window">
        <rect x={x(15)} y={4} width={x(18) - x(15)} height={92} fill="var(--amber-soft)" />
        <text x={x(16.5)} y={14} textAnchor="middle" fontSize={7} fill="var(--amber)">event window</text>
        <path d={d3.area<number>().x((_, i) => x(i)).y0((v) => y(v * 0.88)).y1((v) => y(v * 1.12))(ctx) ?? ''} fill="var(--orange)" opacity={0.12} />
        <path d={line(base)} fill="none" stroke="var(--baseline)" strokeDasharray="3 2" strokeWidth={1.4} />
        <path d={line(ctx)} fill="none" stroke="var(--orange)" strokeWidth={1.6} />
      </svg>
      <div className="legend"><span><i style={{ background: 'var(--baseline)' }} />baseline: history + season + calendar</span><span><i style={{ background: 'var(--orange)' }} />+ event context, with interval</span></div>
      <p className="xsmall muted">Schematic shape only; no values are estimated.</p>
    </div>
  )
}

/* ------------------------------------------------------------------ could it help a business anywhere (conceptual) */
type Scenario = { id: string; city: string; lnglat: [number, number]; who: string; data: string; precision: string; signals: string[]; question: string; caveat: string }
export const SCENARIOS: Scenario[] = [
  { id: 'chi', city: 'Chicago', lnglat: [-87.63, 41.88], who: 'A downtown retailer', data: 'POS transactions by store and hour, loyalty IDs', precision: 'store coordinates → a walking-distance radius',
    signals: ['a major convention nearby', 'a transit line disruption', 'lake-effect weather'], question: 'Does a convention week raise foot-traffic categories, and does a transit outage lower them?', caveat: 'Needs several comparable events in the store’s own history before any estimate is credible.' },
  { id: 'tok', city: 'Tokyo', lnglat: [139.69, 35.69], who: 'A neighbourhood restaurant', data: 'daily covers and dishes sold', precision: 'a single point; events matter within a few blocks',
    signals: ['a local festival (matsuri)', 'unusual heat or a typhoon warning', 'national holidays'], question: 'Do nearby festival days shift covers and the dish mix, beyond the normal weekly pattern?', caveat: 'Small daily counts mean wide intervals; the baseline must already capture day-of-week and season.' },
  { id: 'lon', city: 'London', lnglat: [-0.13, 51.5], who: 'An independent gift shop', data: 'till receipts and a small online store', precision: 'shop coordinates; online orders by postcode district',
    signals: ['a nearby street festival', 'rail strikes', 'school holidays'], question: 'Do disruption days move in-store sales online, or lose them?', caveat: 'Same country as the original retailer, but retail rather than wholesale: nothing trained here carries over automatically.' },
  { id: 'ger', city: 'Hamburg', lnglat: [9.99, 53.55], who: 'A B2B supplier in Germany', data: 'invoices to retailers across Europe, like Online Retail II', precision: 'customer country or region, not a point',
    signals: ['buyer-currency moves', 'consumer confidence', 'national holiday calendars'], question: 'Which customer markets should be contacted, and when, given their calendars and conditions?', caveat: 'This is the closest analogue to the validated research, and still needs its own backtest.' },
]
function SAnywhere({ n }: SlideProps) {
  const [sel, setSel] = useState('chi')
  const s = SCENARIOS.find((x) => x.id === sel)!
  return (
    <>
      <SlideHead n={n} section="Conceptual applications" title="Could the same system help a business anywhere?"
        lede="Four illustrative businesses run through the same framework. These are conceptual scenarios, not observed results: no revenue changes or accuracies are claimed." />
      <div className="body cols-73">
        <div className="card no-swipe" style={{ padding: 8 }}>
          <div style={{ height: 'min(52vh, 420px)' }}>
            <Globe center={[s.lnglat[0], Math.max(-10, Math.min(45, s.lnglat[1]))]} scale={1.15} markers={[VALIDATED, ...SCENARIOS.map((x) => ({ at: x.lnglat, r: x.id === sel ? 7 : 5, hollow: x.id !== sel, color: x.id === sel ? '#e2703a' : undefined, pulse: x.id === sel, label: x.id === sel ? `${x.city} (concept)` : undefined }))]}
              highlight={['United Kingdom']} ariaLabel="Globe turning to the selected conceptual business" />
          </div>
          <div className="row" style={{ gap: 6, marginTop: 8 }}>{SCENARIOS.map((x) => <button key={x.id} className={`chip ${sel === x.id ? 'on' : ''}`} onClick={() => setSel(x.id)}>{x.city}: {x.who}</button>)}</div>
        </div>
        <AnimatePresence mode="wait">
          <motion.div key={s.id} className="card stack" initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3 style={{ fontSize: '1.2em' }}>{s.who}, {s.city}</h3><Tag kind="concept" label="conceptual" /></div>
            <div className="small"><b>Its data:</b> <span className="muted">{s.data}</span></div>
            <div className="small"><b>Geographic precision:</b> <span className="muted">{s.precision}</span></div>
            <div className="small"><b>Local context Terrata would match:</b></div>
            <div className="row" style={{ gap: 4 }}>{s.signals.map((x) => <span key={x} className="chip xsmall">{x}</span>)}</div>
            <div className="callout blue small"><b>Question it would test:</b> {s.question}</div>
            <div className="small"><b>Same steps:</b> <span className="muted">clean → baseline from its own history → add context → keep it only if held-out error falls.</span></div>
            <div className="xsmall muted">Caveat: {s.caveat}</div>
          </motion.div>
        </AnimatePresence>
      </div>
      <Sources files={['illustrative scenarios; no data from these businesses exists in this project']} tags={['concept']} />
    </>
  )
}


export const storySlides: Record<string, SlideDef> = {
  lineage: { id: 'lineage', title: 'Eight columns, traced', section: 'Data', theme: 'light', steps: 1, Component: SLineage, notes: [], sources: ['outputs/metrics/rawProfile.json', 'data/features/*.pkl'] },
  features: { id: 'features', title: 'Feature engineering', section: 'Features', theme: 'light', steps: 1, Component: SFeatures, notes: [], sources: ['src/opportunityEngine/features/', 'data/features/repeatPurchase_train.pkl'] },
  lessons: { id: 'lessons', title: 'What didn’t work, and what it taught us', section: 'Honesty', theme: 'light', steps: 1, Component: SLessons, notes: [], sources: ['outputs/metrics/*.json', 'outputs/tables/*.csv'] },
  global: { id: 'global', title: 'From a historical dataset to a global architecture', section: 'Architecture', theme: 'dark', steps: 2, Component: SGlobal, notes: [], sources: ['docs/architecture.md', 'reports/12_limitations_ethics.md'] },
  terrata: { id: 'terrata', title: 'Terrata: fit and integration status', section: 'Terrata', theme: 'dark', steps: 1, Component: STerrata, notes: [], sources: ['docs/terrata_integration.md', 'outputs/api/marketsGeo.json'] },
  events: { id: 'events', title: 'Can real-world events predict business impact?', section: 'Proposed', theme: 'light', steps: 4, Component: SEvents, notes: [], sources: ['proposed design'] },
  anywhere: { id: 'anywhere', title: 'Could the same system help a business anywhere?', section: 'Concept', theme: 'dark', steps: 1, Component: SAnywhere, notes: [], sources: ['illustrative scenarios'] },
}
