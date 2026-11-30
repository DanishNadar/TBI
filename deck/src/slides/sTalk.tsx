import { useEffect, useState, type ReactNode } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { R, fmt, titleCase } from '../data'
import { SlideHead, Sources, Tag, Seg, HBars } from '../components/ui'
import { Globe } from '../components/Globe'
import type { SlideDef, SlideProps } from '../deck/types'
import { DATASET_ARCS, Constellation, ResolutionTimeline } from './s01_04'
import { MonthlyChart, IntervalRuler, Timeline, PcaScatter, SEG_COLOR, SHORT } from './s05_08'
import { WorldMap, MarketPanel, type MapMetric } from './s09_12'
import { OPPS, CONF_COLOR, OPP_TOTAL, Finale } from './s13_18'
import { ResolutionZoom, NowcastLine, ChristmasClock } from './sEnrich'
import { CONCEPT, VALIDATED } from './sStory'
import { GenCountries, GenBusinesses, GEN_HEAD, AMBITIONS, LESSONS, TALLY } from './sGeneralize'

// The graded final presentation: nine slides, 9:15, built from the research deck's own components and saved results
const K = R.kpis
const G = R.grains
type RepeatModel = { model: string; label: string; rocAuc: number; rocAucCiLow: number; rocAucCiHigh: number; prAuc: number; precisionAt100: number }
type ValueModel = { model: string; label: string; mae: number; maeCiLow: number; maeCiHigh: number; valueWeightedMae: number; top10RevenueCapture: number }
type RecModel = { method: string; label: string; hitRateAt10: number; hitRateAt10CiLow: number; hitRateAt10CiHigh: number }
const repeatModel = (m: string) => (R.repeat.models as RepeatModel[]).find((x) => x.model === m)!
const valueModel = (m: string) => (R.value.models as ValueModel[]).find((x) => x.model === m)!
const recModel = (m: string) => (R.recs.models as RecModel[]).find((x) => x.method === m)!
const ncRow = (key: string) => (R.nowcast.uk.rows as { key: string; mae: number; maeHolidayDays: number | null }[]).find((r) => r.key === key)!
const ablation = R.marketAblation as { label: string; maeLog: number; ciLow: number; ciHigh: number; diff: number | null; diffLow: number | null; diffHigh: number | null }[]
const rfRow = (set: string) => ablation.find((a) => a.label === `${set} · Random forest`)!
const naiveRow = ablation.find((a) => a.label.startsWith('Historical baseline'))!
const cleanCount = (step: string) => (R.cleaning as { step: string; rowsAffected: number }[]).find((c) => c.step === step)!.rowsAffected
const strategy = (s: string) => (R.engine.rankingComparison as Record<string, number | string>[]).find((x) => String(x.strategy).startsWith(s))!
const GB = repeatModel('gradientBoosting'), RFM = repeatModel('rfmRule')
const POP = recModel('popularity'), RERANK = recModel('reranker')
const CAL = ncRow('calendar'), WX = ncRow('weather')
const COMTRADE = rfRow('+ UN Comtrade')

/* ------------------------------------------------------------------ 1: executive summary */
const PROGRESSION = ['Online Retail II', 'Behavioural & geographic features', 'Statistical & ML models', 'External market context', 'Evidence-backed opportunities']
function FExec({ n }: SlideProps) {
  const [zoom, setZoom] = useState(false)
  useEffect(() => { const timer = setTimeout(() => setZoom(true), 250); return () => clearTimeout(timer) }, [])
  const headlines: { k: string; v: ReactNode; d: string; tone: 'ok' | 'mid' }[] = [
    { k: 'Repeat purchase vs RFM', v: <>{GB.rocAuc.toFixed(3)} <span className="muted small">vs {RFM.rocAuc.toFixed(3)}</span></>, d: 'test ROC-AUC, gradient boosting vs the RFM rule', tone: 'ok' },
    { k: 'Recommendations vs popularity', v: <>{fmt.pct(RERANK.hitRateAt10)} <span className="muted small">vs {fmt.pct(POP.hitRateAt10)}</span></>, d: 'Hit Rate@10, learned reranker vs bestsellers', tone: 'ok' },
    { k: 'Adding external context', v: <>annual ✕ · daily {fmt.signedPct(WX.mae / CAL.mae - 1, 0)}</>, d: 'annual World Bank / Comtrade: no reliable gain; daily holidays + weather cut order error', tone: 'mid' },
  ]
  return (
    <>
      <div className="cine" style={{ zIndex: 0, pointerEvents: 'none' }}>
        <div style={{ position: 'absolute', inset: 0, left: '52%' }}>
          <Globe center={zoom ? [8, 44] : [-40, 15]} scale={zoom ? 1.05 : 0.5} spin={zoom ? 1.2 : 0} arcs={DATASET_ARCS} highlight={['United Kingdom']}
            layers={{ arcs: zoom ? 1 : 0, particles: zoom ? 1 : 0, markers: 1 }} markers={[{ at: [-2, 53], r: 6, color: '#e2703a', pulse: true, label: 'UK retailer' }]}
            ariaLabel="Earth turning to the UK retailer and the countries that ordered from it" />
        </div>
      </div>
      <div style={{ position: 'relative', zIndex: 1, maxWidth: '56%' }} className="stack">
        <SlideHead n={n} section="Executive summary" title="From Transactions to Global Business Intelligence" lede="Terrata Business Intelligence Engine | CSP 571 Research Project" />
        <div className="card" style={{ borderLeft: '3px solid var(--orange)', padding: '10px 14px' }}>
          <div className="kicker" style={{ fontSize: 11 }}>Research question</div>
          <div style={{ fontSize: '1.05em', marginTop: 4 }}>Can historical customer transactions be transformed into predictive and geographically informed intelligence that helps businesses identify future opportunities?</div>
        </div>
        <div className="row" style={{ gap: 6, flexWrap: 'nowrap' }}>
          {PROGRESSION.map((p, i) => (
            <motion.div key={p} className="row" style={{ gap: 6, flexWrap: 'nowrap', flex: 1 }} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.5 + i * 0.2 }}>
              <div className="card" style={{ padding: '8px 10px', flex: 1, alignSelf: 'stretch', borderColor: i === 0 ? 'var(--orange)' : undefined }}>
                <div className="num xsmall" style={{ color: 'var(--orange)' }}>{i + 1}</div>
                <div className="xsmall" style={{ fontWeight: 600, lineHeight: 1.25 }}>{p}</div>
              </div>
              {i < PROGRESSION.length - 1 && <span style={{ color: 'var(--orange)' }}>→</span>}
            </motion.div>
          ))}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10 }}>
          {headlines.map((h, i) => (
            <motion.div key={h.k} className="card" style={{ padding: '10px 12px' }} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.6 + i * 0.2 }}>
              <div className="xsmall muted">{h.k}</div>
              <div className="stat sm" style={{ marginTop: 4 }}><div className="v" style={{ color: 'var(--orange)' }}>{h.v}</div></div>
              <div className="xsmall muted" style={{ marginTop: 4 }}>{h.d}</div>
              <span className={`pill ${h.tone}`} style={{ marginTop: 6 }}>{h.tone === 'ok' ? 'beats baseline' : 'depends on resolution'}</span>
            </motion.div>
          ))}
        </div>
        <div className="small muted"><b style={{ color: 'var(--ink-soft)' }}>Ambition:</b> intelligence for any business, anywhere. <b style={{ color: 'var(--ink-soft)' }}>Delivered:</b> one UK retailer in depth, then tested beyond it on {GEN_HEAD.countries} countries, a Brazilian marketplace, and a US music retailer: market presence predicted at ROC-AUC {GEN_HEAD.presenceAuc.toFixed(2)}; customer behaviour and product meaning did not transfer.</div>
      </div>
      <Sources files={['reports/final_report.md (abstract, §3)', 'outputs/api/performance.json', 'outputs/metrics/enrichmentNowcast.json']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ 2: plan, team, timeline, methodology */
const PHASES: { t: string; d: string; ext?: boolean }[] = [
  { t: 'Dataset selection & inspection', d: '2 sheets, 1,067,371 rows profiled' },
  { t: 'Cleaning & EDA', d: '10 logged rules · 21 checks · 6 tests' },
  { t: 'Feature engineering', d: 'leakage-safe monthly snapshots' },
  { t: 'Customer segmentation', d: 'RFM, PCA, K-Means, GMM' },
  { t: 'Predictive models', d: 'repeat purchase, value, recommendations' },
  { t: 'Geographic & external data', d: 'country-quarter panel + World Bank, Comtrade' },
  { t: 'Experimental evaluation', d: 'hypotheses A–E, ablations, backtest' },
  { t: 'Business Intelligence Engine & API', d: '674 opportunities, Terrata contracts' },
  { t: 'Extension: daily context', d: 'US$, holidays, weather, FX, product names', ext: true },
  { t: 'Extension: generalization', d: '208 countries, Olist (Brazil), CDNOW (US)', ext: true },
]
const CHANGES = [
  { what: 'Annual World Bank / Comtrade features did not help (hypotheses C and D not supported)', then: 'tested daily holidays and weather instead' },
  { what: 'Plain MAE favoured the “same as last quarter” baseline', then: 'chose the value model by value-weighted error' },
  { what: 'Validation labels overlapped the first test cutoff (caught by a unit test)', then: 'moved validation cutoffs earlier' },
  { what: 'The global ambition outgrew one retailer’s data and one term', then: 'tested it directly on unseen countries and two other businesses' },
]
const METHOD = ['EDA', 'Hypothesis', 'Features', 'Model', 'Baseline', 'Evaluate', 'Revise']
function FPlan({ n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Project plan" title="Research plan: how the project evolved"
        lede="Individual project: one person carried out every phase, from data engineering to the engine and this presentation. Phases follow the project’s implementation log." />
      <div className="body" style={{ gridTemplateRows: 'auto auto 1fr' }}>
        <div className="card" style={{ padding: '12px 14px' }}>
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 8 }}>
            <h3>Research phases, in order</h3>
            <span className="legend"><span><i style={{ background: 'var(--blue)' }} />original plan (status report, 10 Nov 2026)</span><span><i style={{ background: 'var(--orange)' }} />extensions (26–28 Nov 2026)</span></span>
          </div>
          <div style={{ position: 'relative', display: 'grid', gridTemplateColumns: `repeat(${PHASES.length}, minmax(0, 1fr))`, gap: 6 }}>
            <motion.div style={{ position: 'absolute', left: 0, top: 9, height: 2, background: 'linear-gradient(90deg, var(--blue) 85%, var(--orange))' }} initial={{ width: 0 }} animate={{ width: '100%' }} transition={{ duration: 1.4 }} />
            {PHASES.map((p, i) => (
              <motion.div key={p.t} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15 * i }} style={{ position: 'relative', paddingTop: 22 }}>
                <span style={{ position: 'absolute', top: 3, left: 0, width: 14, height: 14, borderRadius: 7, background: p.ext ? 'var(--orange)' : 'var(--blue)', border: '2px solid var(--gap)' }} />
                <div className="xsmall" style={{ fontWeight: 650, lineHeight: 1.25 }}>{p.t}</div>
                <div className="xsmall muted" style={{ lineHeight: 1.3, marginTop: 2 }}>{p.d}</div>
              </motion.div>
            ))}
          </div>
        </div>
        <div className="card" style={{ padding: '10px 14px' }}>
          <div className="row" style={{ gap: 6 }}>
            <span className="kicker" style={{ fontSize: 11, marginRight: 6 }}>Method for every experiment</span>
            {METHOD.map((m, i) => (
              <motion.span key={m} className="row" style={{ gap: 6 }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.2 + i * 0.1 }}>
                <span className={`chip ${m === 'Baseline' ? 'on' : ''}`}>{m}</span>{i < METHOD.length - 1 && <span style={{ color: 'var(--orange)' }}>→</span>}
              </motion.span>
            ))}
            <span className="xsmall muted">↺ revise when a result does not beat its baseline</span>
          </div>
        </div>
        <div>
          <div className="kicker" style={{ fontSize: 11, marginBottom: 6 }}>What changed, and why</div>
          <div className="cols-2" style={{ display: 'grid', gap: 10 }}>
            {CHANGES.map((c, i) => (
              <motion.div key={c.what} className="card" style={{ padding: '10px 14px', display: 'grid', gridTemplateColumns: '1fr auto 0.8fr', gap: 10, alignItems: 'center' }}
                initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.6 + i * 0.12 }}>
                <span className="small">{c.what}</span><span style={{ color: 'var(--orange)' }}>→</span><span className="small" style={{ fontWeight: 600 }}>{c.then}</span>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
      <Sources files={['ROADMAP.md (what is built, problems fixed, next steps)', 'reports/final_report.md §3 (hypotheses A–E)', 'git history (enrichment commit)']} />
    </>
  )
}

/* ------------------------------------------------------------------ 3: dataset and processing pipeline */
function FProcessing({ n }: SlideProps) {
  const s = R.sampleLines[3] as { invoice: string; date: string; description: string; quantity: number; price: number; country: string }
  const stages: { t: string; d: string; delta?: number }[] = [
    { t: 'Raw workbook', d: `${fmt.int(K.rawRows)} lines · 2 sheets` },
    { t: 'Schema validation', d: '8 typed columns; 21 automated checks' },
    { t: 'Duplicate removal', d: '9-day sheet overlap + exact duplicates', delta: cleanCount('sheet_overlap') + cleanCount('exact_duplicates') },
    { t: 'Cancellations & returns', d: `“C” invoices moved to a returns table`, delta: cleanCount('cancellations') },
    { t: 'Missing values', d: `${fmt.pct(K.rawCustomerMissingPct / 100)} lack a customer ID: kept, flagged` },
    { t: 'Products & countries', d: 'fees, postage, bad debt, zero prices out; ISO-3', delta: cleanCount('non_products') + cleanCount('invalid_price') + cleanCount('bad_debt_adjustments') },
    { t: 'Revenue construction', d: 'reversed orders removed in pairs; US$ per line', delta: cleanCount('reversed_orders') },
    { t: 'Cleaned data', d: `${fmt.int(K.salesLines)} sales lines` },
  ]
  const record: [string, string, string][] = [
    ['Invoice', s.invoice, 'not a cancellation; one date and country per invoice'],
    ['StockCode', 'product code', 'upper-cased; fee and postage codes separated'],
    ['Description', titleCase(s.description), 'one canonical spelling per StockCode'],
    ['Quantity', String(s.quantity), 'positive and not part of a reversed pair'],
    ['InvoiceDate', s.date, 'datetime; key for every time-based join'],
    ['Price', 'unit price in £', `US$ ${s.price.toFixed(2)} at that day’s FRED rate (£ kept)`],
    ['Customer ID', 'present or blank', 'blank → in totals, excluded from customer models'],
    ['Country', s.country, 'GBR (ISO-3) for external joins'],
  ]
  return (
    <>
      <SlideHead n={n} section="Data processing" title="What we started with: 1.067 million raw transactions"
        lede="Online Retail II: every invoice line of a UK-based online giftware wholesaler and its international customers, December 2009 to December 2011." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${stages.length}, minmax(0, 1fr))`, gap: 8 }}>
          {stages.map((st, i) => (
            <motion.div key={st.t} className="card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.16 }}
              style={{ padding: '9px 10px', position: 'relative', borderColor: i === 0 || i === stages.length - 1 ? 'var(--orange)' : undefined }}>
              <div className="num xsmall" style={{ color: 'var(--orange)' }}>{String(i + 1).padStart(2, '0')}</div>
              <div style={{ fontWeight: 650, fontSize: '0.86em', lineHeight: 1.2 }}>{st.t}</div>
              {st.delta !== undefined && <div className="num small" style={{ color: 'var(--orange)', marginTop: 2 }}>−{fmt.int(st.delta)}</div>}
              <div className="xsmall muted" style={{ lineHeight: 1.3, marginTop: 2 }}>{st.d}</div>
              {i < stages.length - 1 && <span style={{ position: 'absolute', right: -9, top: '40%', color: 'var(--orange)', zIndex: 2 }}>›</span>}
            </motion.div>
          ))}
        </div>
        <div className="cols-73" style={{ display: 'grid', gap: 14, alignItems: 'start' }}>
          <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.5 }}>
            <h3>The eight original fields: one raw line becomes a validated record</h3>
            <table className="t" style={{ marginTop: 6 }}>
              <thead><tr><th>Field</th><th>Raw</th><th>After processing</th></tr></thead>
              <tbody>{record.map(([f, a, b]) => <tr key={f}><td className="mono xsmall">{f}</td><td className="xsmall muted">{a}</td><td className="xsmall">{b}</td></tr>)}</tbody>
            </table>
          </motion.div>
          <div className="stack">
            <motion.div className="card" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.8 }}>
              <div className="kicker" style={{ fontSize: 11 }}>Revenue construction</div>
              <div className="eq" style={{ fontSize: '1em', marginTop: 6 }}>Revenue = Quantity × Unit Price</div>
              <div className="num" style={{ marginTop: 6 }}>{s.quantity} × ${s.price.toFixed(2)} = <b style={{ color: 'var(--orange)' }}>${(s.quantity * s.price).toFixed(2)}</b></div>
              <div className="xsmall muted" style={{ marginTop: 4 }}>{fmt.int(K.rawRows)} → {fmt.int(K.salesLines)} lines ({fmt.pct(K.salesLines / K.rawRows)} kept) · {fmt.int(K.returnLines)} return lines</div>
            </motion.div>
            <motion.div className="callout small" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.1 }}>
              <b>Why it mattered for model validity:</b> duplicates inflate co-purchase support, cancellations distort customer value, and one reversed 80,995-unit order would have made a single customer look like a giant account.
            </motion.div>
          </div>
        </div>
      </div>
      <Sources files={['outputs/tables/cleaning_log.csv', 'outputs/metrics/rawSchema.json', 'outputs/metrics/dataValidation.json', 'reports/02_data_cleaning.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 4: EDA */
function FEda({ n }: SlideProps) {
  const c = K.concentration
  const [view, setView] = useState<'map' | 'season' | 'market'>('map')
  const [sel, setSel] = useState('CHE')
  return (
    <>
      <SlideHead n={n} section="Exploratory analysis" title="What the original transactions revealed"
        lede="Each pattern suggested a question for the modelling stage." />
      <div className="body" style={{ gridTemplateColumns: '1fr 1fr 1.35fr', alignItems: 'start' }}>
        <div className="card stack">
          <div className="kicker">A · Concentrated</div>
          <div className="bignum" style={{ color: 'var(--orange)' }}>{fmt.pct(c.customerTop10Share, 0)}</div>
          <div className="small">of identified-customer revenue from the top 10% of customers (Gini {c.customerGini.toFixed(2)})</div>
          <HBars domain={[0, 1]} format={(v) => fmt.pct(v, 0)} height={26} rows={[
            { label: 'Top 10% customers', value: c.customerTop10Share, tone: 'hl' },
            { label: 'Top 20% customers', value: c.customerTop20Share, tone: 'hl' },
            { label: 'Top 20% products', value: c.productTop20Share },
          ]} />
          <div className="callout blue xsmall"><b>Suggests:</b> segment customers, then predict who is worth prioritising</div>
        </div>
        <div className="card stack">
          <div className="kicker">B · Rhythmic</div>
          <div className="bignum">{K.medianIntervalDays} days</div>
          <div className="small">median gap between orders · {fmt.pct(K.repeatCustomerShare, 0)} of customers return · {fmt.pct(K.shareWithin60Days, 0)} of repeats within 60 days</div>
          <IntervalRuler />
          <div className="callout blue xsmall"><b>Suggests:</b> predict a purchase within 60 days</div>
        </div>
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <div className="kicker">C · Geographic & seasonal</div>
            <Seg value={view} onChange={setView} options={[{ v: 'map', l: 'Map' }, { v: 'season', l: 'Monthly' }, { v: 'market', l: 'By market' }]} />
          </div>
          {view === 'map' && (<>
            <div className="small">Revenue by country (US$, log colour scale); export orders are larger: median {fmt.usd(K.exportMedianOrderValue)} vs {fmt.usd(K.ukMedianOrderValue)} in the UK.</div>
            <WorldMap metric="revenue" sel={sel} setSel={setSel} scope="europe" />
          </>)}
          {view === 'season' && (<><div className="small">Monthly net revenue: every year climbs to a November peak.</div><MonthlyChart /></>)}
          {view === 'market' && (<><div className="small">When each market buys its Christmas ranges (days before Christmas).</div><ChristmasClock /></>)}
          <div className="callout blue xsmall"><b>Suggests:</b> recommendations, and country-level demand models with market-specific timing</div>
        </div>
      </div>
      <Sources files={['outputs/metrics/edaRevenue.json', 'outputs/metrics/edaCustomers.json', 'outputs/api/markets.json', 'reports/03_eda.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 5: features and unsupervised learning */
const FEATURE_GROUPS: { g: string; items: string[]; eq: string }[] = [
  { g: 'Customer', items: ['recency', 'frequency', 'monetary', 'order intervals (mean, CV)', 'average order value', 'tenure', 'basket diversity', 'product variety'], eq: 'recency = cutoff − last order date' },
  { g: 'Product', items: ['co-purchase count', 'support', 'confidence', 'lift', 'item similarity'], eq: 'lift(A,B) = P(B | A) ÷ P(B)' },
  { g: 'Geographic', items: ['country revenue', 'unique customers', 'orders per quarter', 'repeat rate', 'product mix', 'growth vs last year'], eq: `${G.countryQuarters} rows = ${G.panelCountries} countries × ${G.panelPeriods} quarters` },
]
function FFeatures({ step, n }: SlideProps) {
  const [sel, setSel] = useState<number | null>(null)
  const km = R.segComparison[0], gmm = R.segComparison[1]
  const profiles = R.segProfiles as { cluster: number; customerShare: number; revenueShare: number }[]
  const pipe = ['RFM baseline', '16 behavioural features', 'log1p + standardize', `PCA (PC1 ${fmt.pct(R.pcaVariance[0], 1)}, PC2 ${fmt.pct(R.pcaVariance[1], 1)})`, 'K-Means vs GMM, k = 4', '4 segments']
  return (
    <>
      <SlideHead n={n} section="Features & unsupervised learning" title="Creating intelligence from eight original columns"
        lede="The same eight fields become customer, product, and geographic features; the customer features then go through scaling, PCA, and clustering." />
      <div className="body" style={{ gridTemplateColumns: '1fr 1.15fr', alignItems: 'start' }}>
        <div className="stack">
          {FEATURE_GROUPS.map((f, i) => (
            <motion.div key={f.g} className="card" style={{ padding: '10px 14px' }} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.15 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><b>{f.g} features</b><span className="mono xsmall muted">{f.eq}</span></div>
              <div className="row" style={{ gap: 4, marginTop: 6 }}>{f.items.map((x) => <span key={x} className="chip xsmall" style={{ padding: '2px 8px' }}>{x}</span>)}</div>
            </motion.div>
          ))}
          <div className="card" style={{ padding: '10px 14px' }}>
            <b>Unsupervised pipeline (customers)</b>
            <div className="row" style={{ gap: 4, marginTop: 6 }}>
              {pipe.map((p, i) => (
                <motion.span key={p} className="row" style={{ gap: 4 }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 + i * 0.12 }}>
                  <span className={`chip xsmall ${i === pipe.length - 1 ? 'on' : ''}`} style={{ padding: '2px 8px' }}>{p}</span>{i < pipe.length - 1 && <span style={{ color: 'var(--orange)' }}>→</span>}
                </motion.span>
              ))}
            </div>
            <p className="xsmall muted" style={{ marginTop: 6 }}><b>Why scale:</b> K-Means uses Euclidean distance, so raw dollars would swamp order counts. <b>PCA</b> compresses 16 correlated features into an engagement axis and a tenure axis. <b>K-Means vs GMM:</b> hard, spherical clusters vs soft, elliptical ones.</p>
          </div>
        </div>
        <motion.div className="card stack" style={{ gap: 6 }} animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Customers in PCA space, by K-Means segment</h3><Tag kind="historical" /></div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 4 }}>
            {profiles.map((p) => (
              <button key={p.cluster} className={`chip xsmall ${sel === p.cluster ? 'on' : ''}`} style={{ padding: '2px 8px' }} onClick={() => setSel(sel === p.cluster ? null : p.cluster)}>
                <i style={{ width: 8, height: 8, borderRadius: 4, background: SEG_COLOR[p.cluster], display: 'inline-block' }} />{SHORT[p.cluster]} · {fmt.pct(p.customerShare, 0)} of customers, {fmt.pct(p.revenueShare, 0)} of revenue
              </button>
            ))}
          </div>
          {step >= 1 && <PcaScatter sel={sel} setSel={setSel} maxH={250} />}
          <table className="t">
            <thead><tr><th>k = 4</th><th className="r">Silhouette ↑</th><th className="r">Davies–Bouldin ↓</th><th className="r">Agreement with RFM (ARI)</th></tr></thead>
            <tbody>{[km, gmm].map((m) => <tr key={m.method}><td>{m.method.replace(' (k=4)', '')}</td><td className="r num">{m.silhouette.toFixed(3)}</td><td className="r num">{m.daviesBouldin.toFixed(2)}</td><td className="r num">{m.ariWithRfm.toFixed(2)}</td></tr>)}</tbody>
          </table>
          <div className="callout small"><b>Limitation:</b> silhouette {km.silhouette.toFixed(2)} means overlapping groups, a continuum of engagement. More complex clustering mostly re-described RFM, so the next step was prediction.</div>
        </motion.div>
      </div>
      <Sources files={['outputs/metrics/segmentation.json', 'outputs/tables/seg_kmeans_selection.csv', 'src/opportunityEngine/features/customerFeatures.py', 'reports/04_customer_segmentation.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 6: supervised modelling */
const FEATURE_NAME: Record<string, string> = { meanIntervalDays: 'Usual gap between orders', recencyDays: 'Days since last order', frequency: 'Number of orders', ordersLast90: 'Orders, last 90 days', revenueLast90: 'Spend, last 90 days', recencyToIntervalRatio: 'Recency ÷ usual gap' }
function FPredict({ step, n }: SlideProps) {
  const [leak, setLeak] = useState(false)
  const cls = ['gradientBoosting', 'randomForest', 'logistic', 'svm', 'decisionTree', 'rfmRule'].map(repeatModel)
  const vBase = valueModel('historicalBaseline'), vGb = valueModel(R.value.bestModel as string)
  const fi = (R.repeat.featureImportance as { feature: string; importance: number }[]).slice(0, 5)
  return (
    <>
      <SlideHead n={n} section="Supervised modelling" title="Can we predict future customer behaviour?"
        lede="Features are computed at a cutoff date from earlier orders only; the target comes from orders after it. Train on 2010 cutoffs, tune on spring 2011, test once on late 2011." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div className="card" style={{ padding: '8px 14px 2px' }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Chronological split, one customer <span className="xsmall muted" style={{ fontWeight: 400 }}>(illustrative dates)</span></h3>
            <Seg value={leak ? 'leak' : 'ok'} onChange={(v) => setLeak(v === 'leak')} options={[{ v: 'ok', l: 'Leakage-safe' }, { v: 'leak', l: 'Show leakage' }]} />
          </div>
          <Timeline leak={leak} />
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '1.15fr 1.1fr 0.85fr', gap: 12 }}>
          <motion.div className="card stack" style={{ gap: 6 }} animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>A · Order within 60 days?</h3><Tag kind="test" /></div>
            <div className="xsmall muted">Test ROC-AUC with 95% bootstrap interval (0.5 = coin flip)</div>
            <HBars domain={[0.5, 0.85]} format={(v) => v.toFixed(3)} height={22} rows={cls.map((m) => ({
              label: m.label, value: m.rocAuc, lo: m.rocAucCiLow, hi: m.rocAucCiHigh, tone: (m === GB ? 'hl' : m === RFM ? 'base' : undefined) as 'hl' | 'base' | undefined }))} />
            <div className="xsmall">Gradient boosting: PR-AUC <b>{GB.prAuc.toFixed(3)}</b> vs {RFM.prAuc.toFixed(3)} for RFM (chance {fmt.pct(R.repeat.positiveRates.test, 0)}) · precision@100 <b>{GB.precisionAt100.toFixed(2)}</b> vs {RFM.precisionAt100.toFixed(2)}</div>
          </motion.div>
          <motion.div className="card stack" style={{ gap: 6 }} animate={{ opacity: step >= 2 ? 1 : 0.25 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>B · Spend in the next 90 days</h3><Tag kind="test" /></div>
            <div className="xsmall muted">Plain MAE, US$ per customer (lower is better)</div>
            <HBars domain={[0, 480]} format={fmt.usd} height={22} rows={[
              { label: 'Last quarter’s spend', value: vBase.mae, lo: vBase.maeCiLow, hi: vBase.maeCiHigh, tone: 'base' },
              { label: vGb.label, value: vGb.mae, lo: vGb.maeCiLow, hi: vGb.maeCiHigh, tone: 'hl' },
            ]} />
            <div className="xsmall muted">Share of next-quarter revenue held by the predicted top 10% (higher is better)</div>
            <HBars domain={[0.7, 0.9]} format={(v) => fmt.pct(v)} height={22} rows={[
              { label: 'Last quarter’s spend', value: vBase.top10RevenueCapture, tone: 'base' },
              { label: vGb.label, value: vGb.top10RevenueCapture, tone: 'hl' },
            ]} />
            <div className="xsmall">The baseline wins plain MAE because most customers spend $0. The model’s edge is ranking: its top 10% hold <b>{fmt.pct(vGb.top10RevenueCapture)}</b> of next-quarter revenue.</div>
          </motion.div>
          <motion.div className="card stack" style={{ gap: 6 }} animate={{ opacity: step >= 2 ? 1 : 0.25 }}>
            <h3>What drives model A</h3>
            <div className="xsmall muted">Permutation importance (drop in test score)</div>
            <HBars domain={[0, fi[0].importance * 1.2]} format={(v) => v.toFixed(3)} height={22} rows={fi.map((f, i) => ({ label: FEATURE_NAME[f.feature] ?? f.feature, value: f.importance, tone: i < 2 ? 'hl' : undefined }))} />
            <div className="xsmall">Rhythm beats lifetime spend. Plain logistic regression scores {repeatModel('logistic').rocAuc.toFixed(3)} on test, so the gain over a linear model is small; the single decision tree is worst.</div>
          </motion.div>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (repeatPurchase, customerValue)', 'outputs/tables/pred_feature_importance.csv', 'reports/05_repeat_purchase.md', 'reports/06_customer_value_survival.md']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ 7: the geographic intelligence jump */
const JOIN_KEYS = [['Country + Year', 'World Bank WDI, UN Comtrade (lagged one year)'], ['Country + Month', 'OECD consumer confidence'], ['Date', 'FRED US$ per £'], ['Currency + Date', 'ECB buyer-currency rates'], ['Country + Date', 'public holidays, ERA5 weather'], ['Product → category', 'Comtrade HS chapters; product names']]
function FGeo({ step, n }: SlideProps) {
  const [hover, setHover] = useState<string | null>(null)
  const [sel, setSel] = useState('CHE')
  const [metric, setMetric] = useState<MapMetric>('revenue')
  const sets = ['Transactions only', '+ World Bank', '+ UN Comtrade', 'Combined'].map(rfRow)
  return (
    <>
      <SlideHead n={n} section="Geographic intelligence" title="From UK transactions to global market intelligence"
        lede="Two original fields, Country and InvoiceDate, turned transactions into country-level market profiles and made outside data joinable." />
      <div className="row" style={{ gap: 6, marginBottom: 10 }}>
        {['1 · Aggregate by Country + InvoiceDate', '2 · Join external data', '3 · Test whether it helps', '4 · Countries never served', '5 · Other businesses'].map((s, i) => <span key={s} className={`chip ${step === i ? 'on' : ''}`}>{s}</span>)}
      </div>
      <AnimatePresence mode="wait">
        {step === 0 && (
          <motion.div key="profiles" className="body cols-73" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="card stack" style={{ padding: 12 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <Seg value={metric} onChange={setMetric} options={[{ v: 'revenue', l: 'Revenue' }, { v: 'customers', l: 'Customers' }, { v: 'repeatRate', l: 'Repeat rate' }, { v: 'forecastNextQuarter', l: 'Forecast' }]} />
                <span className="xsmall muted">{G.countryQuarters} country-quarters · {G.panelCountries} export countries</span>
              </div>
              <WorldMap metric={metric} sel={sel} setSel={setSel} scope="europe" />
            </div>
            <div className="stack"><MarketPanel sel={sel} setSel={setSel} /></div>
          </motion.div>
        )}
        {step === 1 && (
          <motion.div key="joins" className="body" style={{ gridTemplateColumns: '1fr 1.1fr', alignItems: 'start' }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <div className="card no-swipe" style={{ padding: 8 }}><Constellation hover={hover} setHover={setHover} /></div>
            <div className="stack">
              <div className="card" style={{ padding: 8 }}><ResolutionTimeline setHover={setHover} /></div>
              <div className="card" style={{ padding: '8px 12px' }}>
                <table className="t"><thead><tr><th>Join key</th><th>Sources</th></tr></thead>
                  <tbody>{JOIN_KEYS.map(([k, v]) => <tr key={k}><td className="mono xsmall" style={{ color: 'var(--orange)' }}>{k}</td><td className="xsmall">{v}</td></tr>)}</tbody></table>
              </div>
            </div>
          </motion.div>
        )}
        {step === 2 && (
          <motion.div key="tests" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <ResolutionZoom />
            <div className="cols-2" style={{ display: 'grid', gap: 14 }}>
              <div className="card stack" style={{ gap: 6 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}><h3>Annual context → next-quarter country revenue</h3><Tag kind="test" /></div>
                <HBars domain={[0, 1.6]} format={(v) => v.toFixed(3)} height={24} refLine={naiveRow.maeLog} refLabel={`seasonal naive ${naiveRow.maeLog.toFixed(3)}`}
                  rows={sets.map((r) => ({ label: r.label.split(' · ')[0], value: r.maeLog, lo: r.ciLow, hi: r.ciHigh, tone: r === COMTRADE ? 'hl' : r === sets[0] ? 'base' : undefined }))} />
                <div className="xsmall">Random forest, MAE of log revenue. Best change {COMTRADE.diff!.toFixed(3)}, 95% CI {COMTRADE.diffLow!.toFixed(3)} to {COMTRADE.diffHigh!.toFixed(3)}: <b>includes zero.</b></div>
              </div>
              <div className="card stack" style={{ gap: 6 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}><h3>Daily holidays + weather → daily UK orders</h3><Tag kind="test" /></div>
                <NowcastLine scope="uk" />
                <div className="xsmall">Error {CAL.mae.toFixed(1)} → <b>{WX.mae.toFixed(1)}</b> orders/day ({fmt.signedPct(WX.mae / CAL.mae - 1, 0)}) vs a calendar-only model over {R.nowcast.uk.testDays} test days; holiday days {CAL.maeHolidayDays!.toFixed(1)} → {WX.maeHolidayDays!.toFixed(1)}.</div>
              </div>
            </div>
            <div className="callout" style={{ marginTop: 10, fontSize: '1.05em' }}><b>More data is not inherently better. The right data must match the geography, time scale, and decision.</b> <span className="small muted">Different targets, so the two errors are never compared directly.</span></div>
          </motion.div>
        )}
        {step === 3 && (
          <motion.div key="unseen" className="stack" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <GenCountries />
            <div className="callout" style={{ fontSize: '1.0em' }}><b>The jump I aimed for: intelligence for places the data never reached.</b> <span className="small muted">Public statistics predict where a UK wholesaler finds buyers; they cannot yet say how those buyers will behave.</span></div>
          </motion.div>
        )}
        {step === 4 && (
          <motion.div key="business" className="stack" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <GenBusinesses />
            <div className="callout" style={{ fontSize: '1.0em' }}><b>Theories and buying rhythm travel; fitted numbers and product meaning do not, yet.</b> <span className="small muted">Two public datasets from other businesses and regions, tested without retraining where possible.</span></div>
          </motion.div>
        )}
      </AnimatePresence>
      <Sources files={step >= 3 ? ['reports/15_generalization.md', 'outputs/metrics/generalization.json', 'outputs/tables/gen_world_scores.csv', 'r_analysis/10_generalization.md'] : ['docs/data_sources.md', 'outputs/api/markets.json', 'outputs/tables/geo_external_ablation.csv', 'outputs/metrics/enrichmentNowcast.json', 'reports/09_external_data_ablation.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 8: recommendations and opportunities */
const REC_ORDER = ['popularity', 'associationRules', 'itemCF', 'matrixFactorization', 'rankFusion', 'reranker']
function FOpportunities({ step, n }: SlideProps) {
  const [sel, setSel] = useState(OPPS[OPPS.length - 1].id)
  const o = OPPS.find((x) => x.id === sel)!
  const lift = RERANK.hitRateAt10 / POP.hitRateAt10 - 1
  const eng = strategy('Opportunity'), rfm = strategy('RFM'), hist = strategy('Historical spend')
  const ev = R.engine.engineVsRfm
  return (
    <>
      <SlideHead n={n} section="Business intelligence" title="From predictions to actionable opportunities"
        lede="Hit Rate@10 = share of customers for whom at least one of ten recommended new products appeared in their real purchases after 1 Sep 2011." />
      <div className="body" style={{ gridTemplateColumns: '1fr 1.15fr', alignItems: 'start' }}>
        <div className="stack">
          <div className="card stack" style={{ gap: 6 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Recommendation Hit Rate@10</h3><Tag kind="test" /></div>
            <HBars rows={REC_ORDER.map(recModel).map((m) => ({ label: m.label.replace(' (untrained hybrid)', '').replace('Matrix factorization (SVD)', 'SVD').replace('Learned reranker (GBM)', 'Learned reranker'),
              value: m.hitRateAt10, lo: m.hitRateAt10CiLow, hi: m.hitRateAt10CiHigh, tone: (m === RERANK ? 'hl' : m === POP ? 'base' : undefined) as 'hl' | 'base' | undefined }))} domain={[0, 0.55]} format={(v) => fmt.pct(v)} height={24} />
            <div className="small"><b style={{ color: 'var(--orange)' }}>{fmt.pct(RERANK.hitRateAt10)}</b> vs {fmt.pct(POP.hitRateAt10)} for popularity: <b>+{Math.round(lift * 100)}%</b> relative. The reranker learns how to weigh rules, collaborative filtering, and SVD for each customer.</div>
          </div>
          <motion.div className="card stack" style={{ gap: 6 }} animate={{ opacity: step >= 2 ? 1 : 0.25 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Backtest: next-quarter revenue held by the top 500</h3><Tag kind="test" /></div>
            <HBars domain={[0.4, 0.65]} format={(v) => fmt.pct(v)} height={22} rows={[
              { label: 'Business Intelligence Engine', value: eng.revenueCaptureAt500 as number, tone: 'hl' },
              { label: 'RFM score', value: rfm.revenueCaptureAt500 as number, tone: 'base' },
              { label: 'Historical spend', value: hist.revenueCaptureAt500 as number },
            ]} />
            <div className="xsmall">Beats RFM by {fmt.signedPct(ev.difference)} (95% CI {fmt.signedPct(ev.ciLow)} to {fmt.signedPct(ev.ciHigh)}), but ranking by historical spend alone captures slightly more: it does not beat every baseline.</div>
          </motion.div>
        </div>
        <motion.div className="stack" animate={{ opacity: step >= 1 ? 1 : 0.25 }}>
          <div className="card" style={{ padding: '10px 14px' }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr auto 0.8fr auto 0.9fr', gap: 8, alignItems: 'center' }}>
              <div className="stack" style={{ gap: 4 }}>{['Customer predictions', 'Product recommendations', 'Geographic demand forecasts'].map((c) => <span key={c} className="chip xsmall" style={{ padding: '3px 8px' }}>{c}</span>)}</div>
              <span style={{ color: 'var(--orange)' }}>→</span>
              <div className="card" style={{ padding: '8px 10px', borderColor: 'var(--orange)' }}><b className="small">Opportunity ranking</b><div className="xsmall muted">0–100 priority index per type</div></div>
              <span style={{ color: 'var(--orange)' }}>→</span>
              <div className="card" style={{ padding: '8px 10px' }}><b className="small">{OPP_TOTAL} explainable opportunities</b><div className="xsmall muted">evidence, confidence, action, limits</div></div>
            </div>
          </div>
          <div className="row" style={{ gap: 4 }}>{OPPS.map((x) => <button key={x.id} className={`chip xsmall ${sel === x.id ? 'on' : ''}`} onClick={() => setSel(x.id)}>{x.typeLabel}</button>)}</div>
          <AnimatePresence mode="wait">
            <motion.div key={sel} className="card stack" style={{ gap: 6 }} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <h3 style={{ maxWidth: '34ch' }}>{o.title}</h3>
                <div style={{ textAlign: 'right' }}><div className="num" style={{ fontSize: '1.6em', fontWeight: 700, color: 'var(--orange)', lineHeight: 1 }}>{o.score.toFixed(1)}</div><div className="xsmall muted">relative priority, not a probability</div></div>
              </div>
              <div className="row xsmall"><span style={{ color: CONF_COLOR[o.confidence], fontWeight: 700 }}>● {o.confidence} confidence</span><span className="muted">model output: {o.rawModel.map((r) => `${r.k} ${r.v}`).join(' · ')}</span></div>
              <p className="xsmall">{o.explanation}</p>
              <div className="callout xsmall"><b>Action.</b> {o.action}</div>
              <div className="xsmall muted"><b>Uncertainty.</b> {o.uncertainty}</div>
            </motion.div>
          </AnimatePresence>
        </motion.div>
      </div>
      <Sources files={['outputs/api/performance.json (recommendations)', 'outputs/api/opportunities.json', 'outputs/metrics/opportunityEngine.json', 'reports/07_product_intelligence.md', 'reports/10_opportunity_engine.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 9: conclusions, Terrata, future work */
const STATUS_LABEL = { ok: 'achieved', mid: 'partly', no: 'not yet' } as const
function FConclusion({ step, n }: SlideProps) {
  const markers = [{ ...VALIDATED, label: 'UK (validated)' }, ...CONCEPT.filter((c) => c.label?.startsWith('Chicago') || c.label?.startsWith('Tokyo'))]
  return (
    <>
      <SlideHead n={n} section="Conclusions & future work" title="I aimed for the world; I validated a strong foundation" />
      <div className="body" style={{ gridTemplateColumns: '1.35fr 1fr', alignItems: 'start' }}>
        <div className="stack">
          <div className="card" style={{ padding: '8px 12px' }}>
            <table className="t"><thead><tr><th>What I set out to do</th><th>What the evidence shows</th><th /><th>Next, in Terrata</th></tr></thead>
              <tbody>{AMBITIONS.map((a, i) => (
                <motion.tr key={a.aim} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.1 + i * 0.1 }}>
                  <td className="small" style={{ fontWeight: 600 }}>{a.aim}</td><td className="xsmall">{a.got}</td>
                  <td><span className={`pill ${a.status}`}>{STATUS_LABEL[a.status]}</span></td><td className="xsmall muted">{a.next}</td>
                </motion.tr>
              ))}</tbody></table>
          </div>
          <div className="card" style={{ padding: '8px 12px' }}>
            <div className="kicker" style={{ fontSize: 11, marginBottom: 4 }}>Lessons I carry into Terrata</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '4px 14px' }}>{LESSONS.map((l, i) => <div key={l} className="xsmall"><b style={{ color: 'var(--orange)' }}>{i + 1}</b> {l}</div>)}</div>
          </div>
          <div className="card" style={{ padding: '8px 12px' }}>
            <div className="kicker" style={{ fontSize: 11, marginBottom: 6 }}>What one term produced</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, 1fr)', gap: 8 }}>
              {TALLY.map(([v, l], i) => (
                <motion.div key={l} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.6 + i * 0.08 }}>
                  <div className="bignum" style={{ fontSize: 22, color: 'var(--orange)' }}>{v}</div><div className="xsmall muted">{l}</div>
                </motion.div>
              ))}
            </div>
          </div>
        </div>
        <div className="card stack" style={{ padding: 8 }}>
          <div style={{ height: 'min(32vh, 280px)' }}>
            <Globe center={[-50, 38]} scale={1.05} spin={1.5} arcs={DATASET_ARCS} layers={{ arcs: 0.7, particles: 0.7 }} markers={markers} highlight={['United Kingdom']}
              ariaLabel="The validated UK retailer and conceptual Terrata markets" />
          </div>
          <div className="row" style={{ justifyContent: 'space-between', padding: '0 8px' }}><b>Terrata: where this goes</b><Tag kind="concept" label="proposed" /></div>
          <div className="xsmall muted" style={{ padding: '0 8px' }}>The engine already runs as a separate service with an API. With more time and data, Terrata would pull each business’s own sales and live local context (weather, holidays, events, prices) through APIs and scraping, retrain per business, and test new markets with controlled experiments.</div>
          <div className="xsmall" style={{ padding: '0 8px 6px' }}><b>Limits that held me back:</b> one retailer, {R.kpis.countries - 1} export countries, 2009–2011 data, and one term. Worldwide accuracy is not validated.</div>
        </div>
      </div>
      <AnimatePresence>{step >= 1 && <Finale title="From one dataset to a world of business intelligence, one tested step at a time." body="I started with raw retail transactions, built a reusable analytical foundation, and tested how far it reaches beyond one business. The rest is Terrata." />}</AnimatePresence>
      <Sources files={['reports/final_report.md', 'reports/15_generalization.md', 'reports/12_limitations_ethics.md', 'docs/terrata_integration.md']} />
    </>
  )
}

export const finalSlides: SlideDef[] = [
  { id: 'f-exec', title: 'Executive summary', section: 'Summary', theme: 'dark', steps: 1, Component: FExec, notes: [], sources: ['reports/final_report.md'], budget: 45 },
  { id: 'f-plan', title: 'Research plan, team, and methodology', section: 'Plan', theme: 'dark', steps: 1, Component: FPlan, notes: [], sources: ['ROADMAP.md'], budget: 45 },
  { id: 'f-processing', title: 'Original dataset and data processing', section: 'Data', theme: 'dark', steps: 1, Component: FProcessing, notes: [], sources: ['outputs/tables/cleaning_log.csv'], budget: 60 },
  { id: 'f-eda', title: 'EDA: what the data revealed', section: 'EDA', theme: 'dark', steps: 1, Component: FEda, notes: [], sources: ['outputs/metrics/edaRevenue.json'], budget: 55 },
  { id: 'f-features', title: 'Feature engineering and unsupervised learning', section: 'Features', theme: 'dark', steps: 2, Component: FFeatures, notes: [], sources: ['outputs/metrics/segmentation.json'], budget: 60 },
  { id: 'f-predict', title: 'Supervised modelling and baselines', section: 'Models', theme: 'dark', steps: 3, Component: FPredict, notes: [], sources: ['outputs/api/performance.json'], budget: 65 },
  { id: 'f-geo', title: 'The geographic intelligence jump', section: 'Geography', theme: 'dark', steps: 5, Component: FGeo, notes: [], sources: ['outputs/tables/geo_external_ablation.csv', 'reports/15_generalization.md'], budget: 120 },
  { id: 'f-opps', title: 'Recommendations and opportunities', section: 'Decisions', theme: 'dark', steps: 3, Component: FOpportunities, notes: [], sources: ['outputs/api/opportunities.json'], budget: 50 },
  { id: 'f-close', title: 'Conclusions, Terrata, and future work', section: 'Close', theme: 'dark', steps: 2, Component: FConclusion, notes: [], sources: ['reports/final_report.md', 'reports/15_generalization.md'], budget: 55 },
]
