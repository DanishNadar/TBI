import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import * as d3 from 'd3'
import { R, fmt, titleCase } from '../data'
import { SlideHead, Sources, Stat, CountUp, Tag, Seg, HBars, Expander, useWidth, Tip, type TipState } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

const K = R.kpis

/* ------------------------------------------------------------------ 5 cleaning */
type CleanRow = { step: string; decision: string; rowsAffected: number; rowsRemaining: number; revenue: number | null }
const LOG: CleanRow[] = R.cleaning
const REMOVALS = LOG.filter((r, i) => i > 0 && r.rowsAffected > 0 && r.rowsRemaining < LOG[i - 1].rowsRemaining)
const INPLACE = LOG.filter((r, i) => i > 0 && r.rowsAffected > 0 && r.rowsRemaining === LOG[i - 1].rowsRemaining)
const LABEL: Record<string, string> = {
  sheet_overlap: 'Workbook sheet overlap', exact_duplicates: 'Exact duplicate lines', cancellations: 'Cancellations → returns table',
  bad_debt_adjustments: 'Bad-debt adjustments', non_products: 'Postage, fees, non-products', invalid_price: 'Zero / negative prices',
  reversed_orders: 'Order-entry reversals', canonical_description: 'Canonical descriptions', invoice_consistency: 'One date & country per invoice',
  missing_customer_flag: 'Anonymous lines flagged', currency_conversion: 'Prices restated in US$',
}
const WHY: Record<string, string> = {
  sheet_overlap: 'Both sheets contain 1–9 December 2010. Verified identical, then the second copy dropped. Keeping both would double-count nine days of peak-season orders.',
  exact_duplicates: 'Repeated scans inflate basket sizes and co-purchase counts, which would inflate association-rule support.',
  cancellations: 'Not discarded: moved to a returns table that feeds return-rate features. Left in sales, negative lines would distort revenue and customer value.',
  bad_debt_adjustments: 'Accounting entries, not purchases.',
  non_products: 'POSTAGE, AMAZONFEE, BANK CHARGES and manual codes would otherwise rank as “top products” and be recommended to customers.',
  invalid_price: 'Free items and write-offs have no price signal and no customer.',
  reversed_orders: 'Purchases exactly reversed within 30 days, removed in pairs (net revenue zero). Includes the 80,995- and 74,215-unit errors that would make a single customer look like a giant account.',
}
function S5({ step, n }: SlideProps) {
  const shown = Math.min(step, REMOVALS.length)
  const remaining = shown === 0 ? K.rawRows : REMOVALS[shown - 1].rowsRemaining
  const cur = shown > 0 ? REMOVALS[shown - 1] : null
  const maxRem = Math.max(...REMOVALS.map((r) => r.rowsAffected))
  const final = step > REMOVALS.length
  return (
    <>
      <SlideHead n={n} section="Data preparation" title="Cleaning: 1,067,371 raw lines → 998,920 valid sales"
        lede="Ten ordered, logged rules. Raw rows are never edited; every step writes new tables, so every downstream number can be audited." />
      <div className="body cols-73">
        <div className="card stack">
          <div className="row" style={{ alignItems: 'baseline', gap: 18 }}>
            <div className="stat accent"><div className="v"><CountUp key={remaining} to={remaining} format={fmt.int} duration={0.6} /></div><div className="l">lines remaining</div></div>
            <div className="small muted">{fmt.pct(remaining / K.rawRows)} of raw rows kept</div>
          </div>
          <div className="stack" style={{ gap: 6 }}>
            {REMOVALS.map((r, i) => {
              const on = i < shown
              return (
                <div key={r.step} style={{ display: 'grid', gridTemplateColumns: 'minmax(150px, 220px) 1fr 80px', gap: 10, alignItems: 'center', opacity: on ? 1 : 0.35, transition: 'opacity .3s' }}>
                  <span className="small" style={{ fontWeight: cur?.step === r.step ? 700 : 450 }}>{LABEL[r.step]}</span>
                  <div style={{ height: 14, background: 'var(--sunken)', borderRadius: 3, overflow: 'hidden' }}>
                    <motion.div initial={false} animate={{ width: on ? `${Math.max(1.2, (r.rowsAffected / maxRem) * 100)}%` : '0%' }} transition={{ duration: 0.6 }}
                      style={{ height: '100%', background: r.step === 'cancellations' ? 'var(--blue)' : 'var(--orange)', borderRadius: 3 }} />
                  </div>
                  <span className="num small" style={{ textAlign: 'right' }}>−{fmt.int(r.rowsAffected)}</span>
                </div>
              )
            })}
          </div>
          <p className="xsmall muted">Bar length = rows removed at that step. Blue = moved to the returns table rather than deleted. Advance to step through the log.</p>
          <div className="hr" />
          <div className="small"><b>Fixed in place, not removed:</b>{' '}
            {INPLACE.map((r, i) => <span key={r.step}>{i > 0 && ' · '}{LABEL[r.step]} ({fmt.int(r.rowsAffected)})</span>)}.
            {' '}{K.quantityOutlierLines} genuine bulk lines above 5,000 units are flagged, not deleted.</div>
        </div>
        <div className="stack">
          <AnimatePresence mode="wait">
            {!final ? (
              <motion.div key={cur?.step ?? 'raw'} className="card" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                {cur ? (<>
                  <div className="kicker">Step {shown} of {REMOVALS.length}</div>
                  <h3 style={{ fontSize: '1.2em', marginTop: 6 }}>{LABEL[cur.step]}</h3>
                  <p className="small muted" style={{ margin: '6px 0 10px' }}>{cur.decision}</p>
                  <div className="callout small"><b>Why it matters downstream.</b> {WHY[cur.step]}</div>
                  {cur.revenue !== null && <p className="xsmall muted" style={{ marginTop: 8 }}>Line revenue affected: {fmt.usd(cur.revenue)}</p>}
                </>) : (<>
                  <div className="kicker">Raw workbook</div>
                  <h3 style={{ fontSize: '1.2em', marginTop: 6 }}>{fmt.int(K.rawRows)} lines in two sheets</h3>
                  <p className="small" style={{ marginTop: 8 }}>{fmt.pct(K.rawCustomerMissingPct / 100)} of rows have no customer ID, {fmt.int(K.rawExactDuplicates)} rows are exact duplicates, and the two sheets overlap for nine days.</p>
                  <div className="callout neutral small" style={{ marginTop: 10 }}>Anonymous lines are <b>kept</b> for revenue, product, and country totals, and excluded only from customer models.</div>
                </>)}
              </motion.div>
            ) : (
              <motion.div key="valid" className="card" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}><h3>21 automated validation checks</h3><span className="num" style={{ color: 'var(--green)', fontWeight: 700 }}>21 / 21 pass</span></div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(190px, 1fr))', gap: '3px 10px', marginTop: 8 }}>
                  {(R.validation as { dataset: string; check: string; passed: boolean }[]).map((v, i) => (
                    <motion.div key={v.dataset + v.check} className="xsmall" initial={{ opacity: 0, x: -4 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.03 }}>
                      <span style={{ color: 'var(--green)', fontWeight: 700 }}>✓</span> <span className="mono">{v.check.replace(/_/g, ' ')}</span>
                    </motion.div>
                  ))}
                </div>
                <p className="xsmall muted" style={{ marginTop: 8 }}>Run by <code>data/validation.py</code> and again inside the pytest suite (43 tests).</p>
              </motion.div>
            )}
          </AnimatePresence>
          <div className="card sunk">
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10 }}>
              <Stat value={fmt.int(K.salesLines)} label="sales lines" />
              <Stat value={fmt.int(K.returnLines)} label="return lines" />
              <Stat value={fmt.int(K.orders)} label="customer orders" />
            </div>
          </div>
        </div>
      </div>
      <Sources files={['outputs/tables/cleaning_log.csv', 'outputs/metrics/dataValidation.json', 'reports/02_data_cleaning.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 6 EDA */
function MonthlyChart() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const data = R.monthly as { month: string; revenue: number; medianOrder: number; orders: number; partial: boolean }[]
  const h = 240, m = { l: 48, r: 12, t: 12, b: 26 }
  const x = d3.scalePoint(data.map((d) => d.month), [m.l, w - m.r])
  const y = d3.scaleLinear([0, d3.max(data, (d) => d.revenue)! * 1.08], [h - m.b, m.t]).nice()
  const line = d3.line<typeof data[0]>().x((d) => x(d.month)!).y((d) => y(d.revenue))
  const full = data.filter((d) => !d.partial)
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h}
        onMouseMove={(e) => {
          const b = e.currentTarget.getBoundingClientRect(); const px = e.clientX - b.left
          const i = Math.max(0, Math.min(data.length - 1, Math.round((px - m.l) / x.step())))
          const d = data[i]
          setTip({ x: x(d.month)!, y: y(d.revenue), html: <><b>{d.month}</b>{d.partial && ' (partial month)'}<br />Revenue {fmt.usdK(d.revenue)}<br />Median order ${d.medianOrder.toFixed(0)} · {fmt.int(d.orders)} invoices</> })
        }}>
        <g className="grid">{y.ticks(4).map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />)}</g>
        <g className="axis">
          {y.ticks(4).map((t) => <text key={t} x={m.l - 6} y={y(t) + 4} textAnchor="end">{t === 0 ? '0' : `$${t / 1e6}M`}</text>)}
          {data.filter((_, i) => i % 3 === 0).map((d) => <text key={d.month} x={x(d.month)} y={h - 8} textAnchor="middle">{d.month.replace('-', '·')}</text>)}
        </g>
        <motion.path d={line(full) ?? ''} fill="none" stroke="var(--blue)" strokeWidth={2} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.2 }} />
        <path d={line(data.slice(-2)) ?? ''} fill="none" stroke="var(--blue)" strokeWidth={2} strokeDasharray="3 3" />
        {['2010-11', '2011-11'].map((mm) => { const d = data.find((z) => z.month === mm)!; return (
          <g key={mm}><circle cx={x(mm)} cy={y(d.revenue)} r={4.5} fill="var(--orange)" stroke="#fff" strokeWidth={2} />
            <text x={x(mm)! - 6} y={y(d.revenue) - 9} textAnchor="end" fontSize={11} fill="var(--ink)">{mm === '2011-11' ? 'Peak: ' : ''}{fmt.usdK(d.revenue)}</text></g>) })}
        {tip && <line x1={tip.x} x2={tip.x} y1={m.t} y2={h - m.b} stroke="var(--rule-strong)" />}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function IntervalRuler() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const max = 160
  const x = (d: number) => 20 + (d / max) * (w - 40)
  const marks = [
    { d: K.medianIntervalDays, l: `median ${K.medianIntervalDays} days`, c: 'var(--orange)', y: 0 },
    { d: 60, l: '60-day prediction horizon', c: 'var(--blue)', y: 1 },
    { d: K.p75IntervalDays, l: `75th pct ${K.p75IntervalDays}`, c: 'var(--ink-muted)', y: 0 },
    { d: K.p90IntervalDays, l: `90th pct ${K.p90IntervalDays}`, c: 'var(--ink-muted)', y: 0 },
  ]
  return (
    <div ref={ref}>
      <svg width={w} height={104}>
        <motion.rect x={20} y={46} height={12} rx={3} fill="var(--blue-soft)" initial={{ width: 0 }} animate={{ width: x(60) - 20 }} transition={{ duration: 0.8 }} />
        <line x1={20} x2={w - 20} y1={52} y2={52} stroke="var(--rule-strong)" />
        {[0, 30, 60, 90, 120, 150].map((t) => <text key={t} x={x(t)} y={78} fontSize={10.5} textAnchor="middle" fill="var(--ink-muted)">{t}d</text>)}
        {marks.map((mk, i) => (
          <motion.g key={mk.l} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.4 + i * 0.15 }}>
            <line x1={x(mk.d)} x2={x(mk.d)} y1={mk.y ? 60 : 28} y2={mk.y ? 92 : 52} stroke={mk.c} strokeWidth={2} />
            <text x={x(mk.d) + (i === 3 ? -4 : 4)} y={mk.y ? 100 : 22} fontSize={11} textAnchor={i === 3 ? 'end' : 'start'} fill={mk.c === 'var(--ink-muted)' ? 'var(--ink-soft)' : mk.c} fontWeight={600}>{mk.l}</text>
          </motion.g>
        ))}
      </svg>
    </div>
  )
}
type EdaTab = 'customers' | 'rhythm' | 'season' | 'products' | 'countries'
function S6({ n }: SlideProps) {
  const [tab, setTab] = useState<EdaTab>('customers')
  const [exUk, setExUk] = useState(true)
  const c = K.concentration
  const countries = (R.countryRevenue as { country: string; revenue: number; share: number }[]).filter((d) => !exUk || d.country !== 'United Kingdom').slice(0, 10)
  const lesson: Record<EdaTab, string> = {
    customers: 'Losing a handful of large accounts would cut revenue sharply, so whom to keep is a ranking problem, not a broadcast campaign.',
    rhythm: 'Most customers come back, and when they do, it’s usually within two months. That is exactly the window a repeat-purchase model should predict.',
    season: 'Every year ramps from September to November. Median order value barely moves, so the peak comes from more orders, not bigger ones: reach customers before the wave.',
    products: 'A median basket holds 15 different products, so there is plenty of co-purchase signal to recommend from.',
    countries: `Export markets are small one by one but place larger orders (median ${fmt.usd(K.exportMedianOrderValue)} vs ${fmt.usd(K.ukMedianOrderValue)} for the UK): that is where geographic analysis can matter.`,
  }
  return (
    <>
      <SlideHead n={n} section="Exploratory analysis" title="What the data revealed: concentrated, rhythmic, seasonal"
        lede="Five facts from EDA that turn into the two business problems of this project: retention and cross-selling." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <Seg value={tab} onChange={setTab} label="EDA view" options={[
          { v: 'customers', l: 'Revenue concentration' }, { v: 'rhythm', l: 'Repeat rhythm' }, { v: 'season', l: 'Seasonality' },
          { v: 'products', l: 'Products' }, { v: 'countries', l: 'Countries' }]} />
        <div className="cols-73" style={{ display: 'grid', gap: 18, minHeight: 0 }}>
          <div className="card no-swipe">
            <AnimatePresence mode="wait">
              <motion.div key={tab} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.25 }}>
                {tab === 'customers' && (<>
                  <h3>Share of revenue held by the top of each list</h3>
                  <HBars domain={[0, 1]} format={(v) => fmt.pct(v, 0)} rows={[
                    { label: 'Top 10% of customers', value: c.customerTop10Share, tone: 'hl' },
                    { label: 'Top 20% of customers', value: c.customerTop20Share, tone: 'hl' },
                    { label: 'Top 10% of products', value: c.productTop10Share },
                    { label: 'Top 20% of products', value: c.productTop20Share },
                  ]} height={38} />
                  <p className="small muted">Gini coefficient: customers {c.customerGini.toFixed(2)}, products {c.productGini.toFixed(2)}. Customer shares use identified revenue ({fmt.pct(K.identifiedRevenueShare)} of the total).</p>
                </>)}
                {tab === 'rhythm' && (<>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 12 }}>
                    <Stat value={fmt.pct(K.repeatCustomerShare)} label="of customers ordered more than once" accent />
                    <Stat value={`${K.medianIntervalDays} days`} label="median gap between order days" />
                    <Stat value={fmt.pct(K.shareWithin60Days)} label="of repeat orders arrive within 60 days" />
                  </div>
                  <h3>Days between consecutive orders</h3>
                  <IntervalRuler />
                  <p className="small muted">Median spend per customer {fmt.usd(K.medianSpend)}, mean {fmt.usd(K.meanSpend)}: heavily right-skewed.</p>
                </>)}
                {tab === 'season' && (<>
                  <h3>Monthly net revenue, Dec 2009 – Dec 2011</h3>
                  <MonthlyChart />
                  <p className="xsmall muted">Hover for month detail. December 2011 is partial (data ends 9 Dec) and drawn dashed.</p>
                </>)}
                {tab === 'products' && (<>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 12 }}>
                    <Stat value={fmt.int(K.productsFor80Pct)} label={`of ${fmt.int(K.products)} products make 80% of revenue (${fmt.pct(K.shareProductsFor80Pct)})`} accent />
                    <Stat value={K.medianBasketItems} label="distinct products in the median invoice" />
                    <Stat value={`${Math.round(K.seasonalPeakIndex)}%`} label="Christmas goods in November vs their average month" />
                  </div>
                  <h3>Top products by revenue</h3>
                  <HBars domain={[0, R.topProducts[0].revenue * 1.15]} format={fmt.usdK} height={26}
                    rows={(R.topProducts as { description: string; revenue: number; customers: number }[]).slice(0, 7).map((p) => ({ label: titleCase(p.description).slice(0, 30), value: p.revenue, note: `${fmt.int(p.customers)} customers` }))} />
                </>)}
                {tab === 'countries' && (<>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <h3>Revenue by country</h3>
                    <Seg value={exUk ? 'ex' : 'all'} onChange={(v) => setExUk(v === 'ex')} options={[{ v: 'all', l: 'Include UK' }, { v: 'ex', l: 'Exports only' }]} />
                  </div>
                  <HBars domain={[0, Math.max(...countries.map((d) => d.revenue)) * 1.15]} format={fmt.usdK} height={25}
                    rows={countries.map((d) => ({ label: d.country, value: d.revenue, tone: d.country === 'United Kingdom' ? 'base' : undefined, note: `${fmt.pct(d.share)} of revenue` }))} />
                  <p className="small muted">UK: {fmt.pct(K.ukRevenueShare)} of revenue. Exports: {fmt.pct(K.exportRevenueShare)}.</p>
                </>)}
              </motion.div>
            </AnimatePresence>
          </div>
          <div className="stack">
            <motion.div key={tab} className="callout" initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }}>
              <b>So what?</b> {lesson[tab]}
            </motion.div>
            <Expander label="Statistical tests behind these patterns">
              <p>Six pre-specified tests with Holm and Benjamini–Hochberg corrections; effect sizes reported alongside p-values because a million lines make tiny effects “significant”.</p>
              {(R.tests as { id: string; question: string; effect: string; rejectAt05Holm: boolean }[]).slice(0, 4).map((x) => <p key={x.id}><b>{x.rejectAt05Holm ? '✓' : '✕'}</b> {x.question} <span className="muted">{x.effect.replace(/£/g, '$')}</span></p>)}
            </Expander>
          </div>
        </div>
      </div>
      <Sources files={['outputs/metrics/edaRevenue.json', 'edaCustomers.json', 'edaProducts.json', 'outputs/tables/eda_monthly_revenue.csv', 'reports/03_eda.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 7 segmentation */
const SEG_COLOR: Record<number, string> = { 0: 'var(--s1)', 1: 'var(--s2)', 3: 'var(--s3)', 2: 'var(--s4)' }
const SEG_SHAPE: Record<number, d3.SymbolType> = { 0: d3.symbolCircle, 1: d3.symbolSquare, 3: d3.symbolTriangle, 2: d3.symbolDiamond }
const SHORT: Record<number, string> = { 0: 'High-value active frequent', 1: 'Mid-value lapsed occasional', 3: 'Low-value active one-off', 2: 'Low-value lapsed one-off' }
type Profile = { cluster: number; name: string; customers: number; customerShare: number; revenueShare: number; medianSpend: number; medianOrders: number; medianRecencyDays: number; medianOrderValue: number; topCategories: string; topCountries: string; interpretation: string; strategy: string }
function PcaScatter({ sel, setSel }: { sel: number | null; setSel: (c: number | null) => void }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const pts = R.pcaSample as { pc1: number; pc2: number; cluster: number; rfm: string; monetary: number; frequency: number; recency: number; country: string }[]
  const h = Math.min(340, w * 0.62)
  const x = d3.scaleLinear(d3.extent(pts, (p) => p.pc1) as [number, number], [30, w - 10]).nice()
  const y = d3.scaleLinear(d3.extent(pts, (p) => p.pc2) as [number, number], [h - 26, 10]).nice()
  return (
    <div className="chartbox no-swipe" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h}>
        <g className="grid">{x.ticks(5).map((t) => <line key={t} x1={x(t)} x2={x(t)} y1={10} y2={h - 26} />)}{y.ticks(4).map((t) => <line key={t} x1={30} x2={w - 10} y1={y(t)} y2={y(t)} />)}</g>
        <text x={w - 10} y={h - 8} textAnchor="end" fontSize={11} fill="var(--ink-muted)">PC1 · engagement (26.2% of variance) →</text>
        <text x={34} y={20} fontSize={11} fill="var(--ink-muted)">↑ PC2 · tenure & recent trend (12.1%)</text>
        {pts.map((p, i) => {
          const dim = sel !== null && sel !== p.cluster
          return (
            <motion.path key={i} d={d3.symbol(SEG_SHAPE[p.cluster], 46)() ?? ''} fill={SEG_COLOR[p.cluster]} stroke="#fff" strokeWidth={0.8}
              initial={{ opacity: 0, x: x(0), y: y(0) }} animate={{ opacity: dim ? 0.1 : 0.85, x: x(p.pc1), y: y(p.pc2) }}
              transition={{ duration: 0.9, delay: (i % 60) * 0.008 }}
              style={{ cursor: 'pointer' }} onClick={() => setSel(sel === p.cluster ? null : p.cluster)}
              onMouseMove={(e) => { const b = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect(); setTip({ x: e.clientX - b.left, y: e.clientY - b.top, html: <><b>{SHORT[p.cluster]}</b><br />RFM: {p.rfm}<br />{fmt.usd(p.monetary)} spent · {p.frequency} orders · last order {Math.round(p.recency)} days ago<br />{p.country}</> }) }} />
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function S7({ step, n }: SlideProps) {
  const [sel, setSel] = useState<number | null>(null)
  const profiles = R.segProfiles as Profile[]
  const rfm = R.rfmSegments as { segment: string; customers: number; revenue: number }[]
  const rfmTot = rfm.reduce((a, b) => a + b.revenue, 0)
  const comp = R.segComparison[0]
  const p = profiles.find((q) => q.cluster === sel)
  const METHOD = [
    ['RFM', '3 numbers, scored 1–5 by quintile'],
    ['16 behavioural features', 'rhythm, basket, range, returns, mix'],
    ['PCA', 'PC1 = engagement · PC2 = tenure & trend'],
    ['K-Means & GMM', 'k = 4, the finest stable solution'],
  ]
  return (
    <>
      <SlideHead n={n} section="Customer segmentation" title="Segmentation describes customers well, and adds little beyond RFM"
        lede="We started with the traditional view, then let the data find its own groups. Click a segment to inspect it." />
      <div className="body cols-37">
        <div className="stack">
          {METHOD.map(([t, d], i) => (
            <motion.div key={t} className="card" initial={false} animate={{ opacity: step >= i ? 1 : 0.35, borderColor: step === i ? 'var(--orange)' : 'var(--rule)' }} style={{ padding: '10px 14px' }}>
              <div style={{ fontWeight: 650 }}><span className="num" style={{ color: 'var(--orange)', marginRight: 8 }}>{i + 1}</span>{t}</div>
              {step >= i && <div className="small muted" style={{ marginTop: 3 }}>{d}</div>}
            </motion.div>
          ))}
          {step >= 3 && (
            <motion.div className="callout" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <b>Verdict.</b> Silhouette {comp.silhouette.toFixed(2)}, ARI with RFM {comp.ariWithRfm.toFixed(2)}: a continuum, not clusters. Segments say who <i>was</i> valuable, not who <i>will</i> buy.
            </motion.div>
          )}
        </div>
        <div className="card stack">
          {step === 0 ? (<>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>RFM baseline segments: share of identified revenue</h3><Tag kind="historical" /></div>
            <HBars domain={[0, 0.8]} format={(v) => fmt.pct(v, 0)} height={30}
              rows={rfm.map((r) => ({ label: r.segment, value: r.revenue / rfmTot, tone: r.segment === 'Champions' ? 'hl' : undefined, note: `${fmt.int(r.customers)} customers` }))} />
            <p className="small muted">Champions are {fmt.pct(rfm.find((r) => r.segment === 'Champions')!.customers / rfm.reduce((a, b) => a + b.customers, 0), 0)} of customers but {fmt.pct(rfm.find((r) => r.segment === 'Champions')!.revenue / rfmTot, 0)} of revenue.</p>
          </>) : (<>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h3>K-Means segments in PCA space</h3>
              <span className="xsmall muted">300-customer random sample · as of 2011-12-10</span>
            </div>
            <div className="row" style={{ gap: 6 }}>
              {[0, 1, 3, 2].map((c) => (
                <button key={c} className={`chip ${sel === c ? 'on' : ''}`} onClick={() => setSel(sel === c ? null : c)}>
                  <svg width={12} height={12}><path transform="translate(6,6)" d={d3.symbol(SEG_SHAPE[c], 50)() ?? ''} fill={SEG_COLOR[c]} /></svg>{SHORT[c]}
                </button>
              ))}
            </div>
            <PcaScatter sel={sel} setSel={setSel} />
            <AnimatePresence mode="wait">
              {p ? (
                <motion.div key={p.cluster} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} className="card sunk" style={{ padding: 12 }}>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(100px, 1fr))', gap: 10 }}>
                    <Stat value={fmt.pct(p.revenueShare)} label="of revenue" accent />
                    <Stat value={fmt.int(p.customers)} label={`customers (${fmt.pct(p.customerShare, 0)})`} />
                    <Stat value={fmt.usd(p.medianSpend)} label="median spend" />
                    <Stat value={p.medianOrders} label="median orders" />
                    <Stat value={`${Math.round(p.medianRecencyDays)}d`} label="since last order" />
                  </div>
                  <p className="small" style={{ marginTop: 8 }}><b>{p.interpretation}</b> {p.strategy}</p>
                  <p className="xsmall muted">Top categories: {p.topCategories}</p>
                </motion.div>
              ) : <p className="small muted" key="hint">Select a segment to see its revenue share, behaviour, and suggested treatment. Shape and colour both encode segment.</p>}
            </AnimatePresence>
          </>)}
        </div>
      </div>
      <Sources files={['outputs/metrics/segmentation.json', 'data_samples/customer_segments_sample.csv', 'outputs/tables/seg_rfm_summary.csv', 'reports/04_customer_segmentation.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 8 repeat purchase */
function Timeline({ leak }: { leak: boolean }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const t0 = new Date('2010-01-01').getTime(), t1 = new Date('2011-12-10').getTime()
  const x = (d: string) => 20 + ((new Date(d).getTime() - t0) / (t1 - t0)) * (w - 40)
  const orders = ['2010-02-11', '2010-04-02', '2010-05-20', '2010-08-09', '2010-09-21', '2010-11-04', '2011-01-18', '2011-03-30', '2011-05-12', '2011-06-28', '2011-09-02', '2011-10-14', '2011-11-22']
  const cutoff = '2011-08-01', label = '2011-09-30'
  return (
    <div ref={ref} className="no-swipe">
      <svg width={w} height={134}>
        <motion.rect x={20} y={30} height={46} fill="var(--blue-soft)" initial={{ width: 0 }} animate={{ width: x(cutoff) - 20 }} transition={{ duration: 0.8 }} />
        <motion.rect x={x(cutoff)} y={30} height={46} fill="var(--orange-soft)" initial={{ width: 0 }} animate={{ width: x(label) - x(cutoff) }} transition={{ duration: 0.5, delay: 0.7 }} />
        <text x={24} y={24} fontSize={11} fill="var(--blue)" fontWeight={600}>FEATURES: only orders strictly before the cutoff</text>
        <text x={x(cutoff) + 4} y={92} fontSize={11} fill="var(--orange)" fontWeight={600}>TARGET: any order in next 60 days?</text>
        <line x1={20} x2={w - 20} y1={53} y2={53} stroke="var(--rule-strong)" />
        {orders.map((o, i) => (
          <motion.circle key={o} cx={x(o)} cy={53} r={6} fill={new Date(o) < new Date(cutoff) ? 'var(--blue)' : new Date(o) < new Date(label) ? 'var(--orange)' : 'var(--rule-strong)'} stroke="#fff" strokeWidth={2}
            initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 0.2 + i * 0.05 }} />
        ))}
        <line x1={x(cutoff)} x2={x(cutoff)} y1={14} y2={104} stroke="var(--ink)" strokeWidth={2} />
        <text x={x(cutoff)} y={114} textAnchor="middle" fontSize={11} fontWeight={600}>cutoff 2011-08-01</text>
        {leak && (
          <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <rect x={x('2011-06-01')} y={36} width={x('2011-09-10') - x('2011-06-01')} height={34} fill="none" stroke="var(--red)" strokeWidth={2} strokeDasharray="5 3" rx={4} />
            <text x={x('2011-06-01')} y={130} fontSize={11.5} fill="var(--red)" fontWeight={600}>✕ Leakage: a “last 90 days” window that crosses the cutoff sees the answer → inflated test scores</text>
          </motion.g>
        )}
        {!leak && ['2010', '2011'].map((yr) => <text key={yr} x={x(`${yr}-01-01`)} y={130} fontSize={10.5} fill="var(--ink-muted)">{yr}</text>)}
      </svg>
    </div>
  )
}
function S8({ step, n }: SlideProps) {
  const [leak, setLeak] = useState(false)
  const [metric, setMetric] = useState<'roc' | 'pr' | 'p100'>('pr')
  const rp = R.repeat
  type M = { model: string; label: string; rocAuc: number; rocAucCiLow: number; rocAucCiHigh: number; prAuc: number; prAucCiLow: number; prAucCiHigh: number; precisionAt100: number }
  const keep = ['rfmRule', 'logistic', 'randomForest', 'gradientBoosting', 'ridgeLogistic', 'lassoLogistic', 'svm', 'decisionTree']
  const models = (rp.models as M[]).filter((m) => keep.includes(m.model))
  const rows = models.map((m) => ({
    label: m.label, tone: (m.model === 'gradientBoosting' ? 'hl' : m.model === 'rfmRule' ? 'base' : undefined) as 'hl' | 'base' | undefined,
    value: metric === 'roc' ? m.rocAuc : metric === 'pr' ? m.prAuc : m.precisionAt100,
    lo: metric === 'roc' ? m.rocAucCiLow : metric === 'pr' ? m.prAucCiLow : undefined,
    hi: metric === 'roc' ? m.rocAucCiHigh : metric === 'pr' ? m.prAucCiHigh : undefined,
  })).sort((a, b) => b.value - a.value)
  const fi = rp.featureImportance as { feature: string; importance: number }[]
  const FNAME: Record<string, string> = { meanIntervalDays: 'Usual gap between orders', recencyDays: 'Days since last order', frequency: 'Number of orders', ordersLast90: 'Orders in last 90 days', revenueLast90: 'Spend in last 90 days', recencyToIntervalRatio: 'Recency ÷ usual gap', revenuePrev90: 'Spend in prior 90 days', cutoffMonthSin: 'Season (month)', intervalCv: 'Gap variability', monetary: 'Lifetime spend' }
  return (
    <>
      <SlideHead n={n} section="Predictive modelling · repeat purchase" title="Who will order in the next 60 days?"
        lede="Every customer is snapshotted at monthly cutoffs. Features look only backward; the label looks only forward. Models train on 2010, tune on spring 2011, and are scored once on Aug–Oct 2011." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div className="card" style={{ paddingBottom: 6 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>One customer’s timeline <span className="xsmall muted" style={{ fontWeight: 400 }}>(illustrative order dates)</span></h3>
            <Seg value={leak ? 'leak' : 'ok'} onChange={(v) => setLeak(v === 'leak')} options={[{ v: 'ok', l: 'Leakage-safe' }, { v: 'leak', l: 'Show leakage' }]} />
          </div>
          <Timeline leak={leak} />
          <p className="xsmall muted">Splits: train cutoffs 2010-06 → 2011-01 ({fmt.int(rp.splitSizes.train)} snapshots) · validation 2011-04 → 06 · test 2011-08 → 10 ({fmt.int(rp.splitSizes.test)}, {fmt.pct(rp.positiveRates.test)} positive). Tests in the repo assert that changing future rows changes no feature.</p>
        </div>
        <div className="cols-2" style={{ display: 'grid', gap: 18, opacity: step >= 1 ? 1 : 0.2, transition: 'opacity .4s' }}>
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h3>Test-period ranking quality <span className="xsmall muted" style={{ fontWeight: 400 }}>· dashed = chance</span></h3>
              <Seg value={metric} onChange={setMetric} options={[{ v: 'pr', l: 'PR-AUC' }, { v: 'roc', l: 'ROC-AUC' }, { v: 'p100', l: 'Precision@100' }]} />
            </div>
            {step >= 1 && <HBars key={metric} rows={rows} domain={metric === 'roc' ? [0.5, 0.85] : metric === 'pr' ? [0, 0.8] : [0, 1]} format={(v) => v.toFixed(metric === 'p100' ? 2 : 3)} height={26}
              refLine={metric === 'pr' ? rp.positiveRates.test : metric === 'roc' ? 0.5 : undefined} />}
            <Expander label="What do ROC-AUC and PR-AUC mean?">
              <p><b>ROC-AUC</b>: pick one customer who did order and one who didn’t. ROC-AUC is the chance the model ranks the buyer higher. 0.5 is a coin flip.</p>
              <p><b>PR-AUC</b> averages precision (how many flagged customers actually order) across all recall levels. Its chance level is the positive rate (32.5% here), so it is the stricter measure when buyers are the minority.</p>
              <p><b>Precision@100</b>: of the 100 highest-scored snapshots, how many ordered. That is what a call list experiences.</p>
            </Expander>
          </div>
          <div className="card" style={{ opacity: step >= 2 ? 1 : 0.25, transition: 'opacity .4s' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>What drives the prediction</h3><Tag kind="test" label="permutation importance, test set" /></div>
            {step >= 2 && <HBars rows={fi.slice(0, 7).map((f, i) => ({ label: FNAME[f.feature] ?? f.feature, value: f.importance, tone: i < 3 ? 'hl' : undefined }))} domain={[0, Math.max(...fi.map((f) => f.importance)) * 1.15]} format={(v) => v.toFixed(4)} height={24} />}
            <p className="small">Ordering <b>rhythm</b> beats lifetime spend. A low probability means “no order soon”, not churn.</p>
          </div>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (repeatPurchase)', 'outputs/tables/pred_feature_importance.csv', 'reports/05_repeat_purchase.md']} tags={['test']} />
    </>
  )
}

const RFM_ROWS = R.rfmSegments as { segment: string; customers: number; revenue: number }[]
const CHAMP = RFM_ROWS.find((r) => r.segment === 'Champions')!
const RFM_CUSTOMERS = RFM_ROWS.reduce((a, b) => a + b.customers, 0), RFM_REVENUE = RFM_ROWS.reduce((a, b) => a + b.revenue, 0)
const repeatModel = (m: string) => (R.repeat.models as { model: string; rocAuc: number; prAuc: number; precisionAt100: number }[]).find((x) => x.model === m)!
const GB = repeatModel('gradientBoosting'), RFMR = repeatModel('rfmRule'), LOGIT = repeatModel('logistic')

export const slides5to8: SlideDef[] = [
  {
    id: 'cleaning', title: 'Cleaning the dataset', section: 'Data', theme: 'light', steps: REMOVALS.length + 2, Component: S5,
    sources: ['outputs/tables/cleaning_log.csv', 'outputs/metrics/dataValidation.json', 'reports/02_data_cleaning.md'],
    notes: [
      'Cleaning is where most of the actual work went, and it matters more than any model choice. The raw workbook has 1,067,371 lines. I applied ten ordered rules, each one logged, and never edited the raw file.',
      'I\'ll step through the removals. First, the two sheets overlap for nine days of December 2010. I checked they were identical and dropped one copy; otherwise peak-season revenue gets counted twice. Then exact duplicates within a sheet.',
      'Cancellations are interesting: I didn\'t throw them away. They go into a separate returns table because return rate becomes a customer feature later.',
      'Postage, Amazon fees, and bank charges come out. If you leave POSTAGE in, it shows up as a top product and the recommender happily recommends postage to everyone.',
      'The most important one is reversed orders. There\'s an order for 80,995 units that was cancelled minutes later. If you only remove the cancellation, that customer looks like the biggest account in the company. I match purchases to their exact reversal one-to-one and remove both.',
      'We end at 998,920 sales lines, keeping 93.6% of the raw rows. (Final build) Then 21 automated checks run, like revenue equals quantity times price, one date per invoice, and every source row appears once. All 21 pass, and they also run inside the test suite.',
    ],
  },
  {
    id: 'eda', title: 'What EDA revealed', section: 'EDA', theme: 'light', steps: 1, Component: S6,
    sources: ['outputs/metrics/edaRevenue.json', 'outputs/metrics/edaCustomers.json', 'outputs/metrics/edaProducts.json', 'outputs/tables/eda_monthly_revenue.csv'],
    notes: [
      'This slide is interactive, so I\'ll click through the tabs.',
      `Concentration: the top 10% of customers bring ${fmt.pct(K.concentration.customerTop10Share, 0)} of identified revenue and the top 20% bring about ${fmt.pct(K.concentration.customerTop20Share, 0)}. Products are similar. That makes customer retention a ranking problem: you want to know which few accounts matter.`,
      `Repeat rhythm: ${fmt.pct(K.repeatCustomerShare)} of customers ordered more than once, and the median gap between orders is about ${K.medianIntervalDays} days. Around ${fmt.pct(K.shareWithin60Days, 0)} of repeat orders come within 60 days. That's why I picked 60 days as the prediction window; it wasn't arbitrary.`,
      'Seasonality: every year ramps up from September into November. The median order value barely changes, so the peak is more orders, not bigger ones. Practically, you want to reach customers in late summer, before the wave.',
      `Products: about a fifth of products make 80% of revenue, and a typical invoice has ${K.medianBasketItems} different items. That much basket variety is what makes cross-selling feasible. Countries: the UK is ${fmt.pct(K.ukRevenueShare, 0)} of revenue, but export customers place larger orders, which is where the geography part comes in.`,
    ],
  },
  {
    id: 'segmentation', title: 'Customer segmentation', section: 'Diagnostic', theme: 'light', steps: 4, Component: S7,
    sources: ['outputs/metrics/segmentation.json', 'data_samples/customer_segments_sample.csv', 'outputs/tables/seg_rfm_summary.csv', 'outputs/tables/seg_kmeans_selection.csv'],
    notes: [
      `Segmentation is the traditional answer to "who are my customers?" RFM is the textbook version: score recency, frequency, and money from 1 to 5 and apply rules. Champions are ${fmt.pct(CHAMP.customers / RFM_CUSTOMERS, 0)} of customers and about ${fmt.pct(CHAMP.revenue / RFM_REVENUE, 0)} of revenue.`,
      '(Advance) Then I gave the data more to work with: sixteen behavioural features, like order rhythm, basket size, product range, and return rate, log-transformed and standardized.',
      '(Advance) PCA compresses those. The first component is basically "how engaged is this customer": spend, range, and orders move together. The second is tenure and recent trend.',
      `(Advance) K-Means and Gaussian mixtures cluster in that space. I chose k equals 4 because it was the most detailed solution that stayed stable when I refit on subsamples. You can click a segment to see its share of customers and revenue.`,
      `The honest result: silhouette is ${R.segComparison[0].silhouette.toFixed(2)}, so the clusters overlap heavily and customers form a continuum. The adjusted Rand index with RFM is ${R.segComparison[0].ariWithRfm.toFixed(2)}. Clustering re-describes engagement tiers that RFM already captured. It tells us who was valuable, not who will buy, and that's the reason to move to prediction.`,
    ],
  },
  {
    id: 'repeat', title: 'Predicting the next purchase', section: 'Predictive', theme: 'light', steps: 3, Component: S8,
    sources: ['outputs/api/performance.json', 'outputs/tables/pred_model_comparison.csv', 'outputs/tables/pred_feature_importance.csv', 'reports/05_repeat_purchase.md'],
    notes: [
      'The first predictive question: will a customer order in the next 60 days? The setup matters more than the algorithm. At a cutoff date, features can only use orders before the cutoff, and the label is whether they order in the 60 days after.',
      'If I toggle "show leakage": imagine a feature like "orders in the last 90 days" accidentally computed through September. The model would literally see the answer and the test score would look amazing. Tests in the repo change future rows and check that no feature moves.',
      'Splits are chronological: train on 2010 cutoffs, tune on spring 2011, score once on August to October 2011, which includes the autumn peak.',
      `(Advance) Results. Gradient boosting reaches ROC-AUC ${GB.rocAuc.toFixed(3)} against ${RFMR.rocAuc.toFixed(3)} for the RFM rule. ROC-AUC is the chance a real buyer gets ranked above a non-buyer. PR-AUC is stricter here because only a third of snapshots are positive: ${GB.prAuc.toFixed(3)} versus ${RFMR.prAuc.toFixed(3)}. The biggest practical difference is at the top of the list: ${Math.round(GB.precisionAt100 * 100)} of the top 100 really ordered, versus ${Math.round(RFMR.precisionAt100 * 100)} for RFM.`,
      `Notice plain logistic regression is close behind (ROC-AUC ${LOGIT.rocAuc.toFixed(3)}). The signal is mostly a few monotone features, which is why I use the ridge logistic model for the plain-language explanations.`,
      '(Advance) Feature importance: the usual gap between orders, days since the last order, and frequency. It\'s rhythm, not lifetime value. One caveat: the probabilities are less well calibrated than the RFM rule\'s, so I use them for ranking first.',
    ],
  },
]
