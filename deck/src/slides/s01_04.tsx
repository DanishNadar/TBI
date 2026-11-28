import { useEffect, useState, type ReactNode } from 'react'
import * as d3 from 'd3'
import { motion, useReducedMotion } from 'framer-motion'
import { R, fmt, markets, titleCase } from '../data'
import { Globe, type GlobeArc, type LngLat } from '../components/Globe'
import { SlideHead, Sources, Tag, useWidth } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

const K = R.kpis

/* ------------------------------------------------------------------ 1: cinematic opening */
// Arcs only to markets that actually ordered in Online Retail II, width by their historical revenue
const UK: LngLat = [-2, 53]
export const EXPORTS = markets.filter((m) => m.geometry && m.countryCode !== 'GBR')
const MAX_REV = Math.max(...EXPORTS.map((m) => m.revenue))
export const DATASET_ARCS: GlobeArc[] = EXPORTS.map((m) => ({ from: UK, to: m.geometry as LngLat, weight: Math.sqrt(m.revenue / MAX_REV) }))
// Short enough for a timed talk: the Earth, the UK, then the real export arcs, title at about 2.3 s
const PHASES = [
  { at: 0, layers: { graticule: 0, land: 0.35, borders: 0, arcs: 0, particles: 0, markers: 0 }, center: [-30, 20] as LngLat, scale: 0.55 },
  { at: 350, layers: { graticule: 1, land: 0.6, borders: 0, arcs: 0, particles: 0, markers: 0 }, center: [-15, 35] as LngLat, scale: 0.8 },
  { at: 800, layers: { graticule: 1, land: 1, borders: 1, arcs: 0, particles: 0, markers: 1 }, center: [5, 42] as LngLat, scale: 1.08 },
  { at: 1300, layers: { graticule: 1, land: 1, borders: 1, arcs: 1, particles: 0, markers: 1 }, center: [12, 38] as LngLat, scale: 1.05 },
  { at: 1900, layers: { graticule: 1, land: 1, borders: 1, arcs: 1, particles: 1, markers: 1 }, center: [12, 38] as LngLat, scale: 1.05 },
]
const TITLE_AT = 2300
function S1() {
  const reduce = useReducedMotion()
  const [t, setT] = useState(reduce ? 99999 : 0)
  useEffect(() => {
    if (t >= TITLE_AT) return
    const timers = [...PHASES.map((p) => p.at), TITLE_AT].filter((a) => a > t).map((a) => setTimeout(() => setT((cur) => Math.max(cur, a)), a - t))
    return () => timers.forEach(clearTimeout)
  }, [t])
  const phase = [...PHASES].reverse().find((p) => p.at <= t) ?? PHASES[0]
  const done = t >= TITLE_AT
  return (
    <div className="cine">
      <div style={{ position: 'absolute', inset: 0, left: '28%' }}>
        <Globe center={phase.center} scale={phase.scale} spin={done ? 1.5 : 0} layers={phase.layers} arcs={DATASET_ARCS} highlight={['United Kingdom']}
          markers={[{ at: UK, r: 6, color: '#e2703a', pulse: true, label: 'UK wholesaler' }]} ariaLabel="Earth with arcs from the UK to the countries that ordered from the retailer" />
      </div>
      {!done && <button className="skip" onClick={(e) => { e.stopPropagation(); setT(99999) }}>Skip intro</button>}
      <motion.div initial={false} animate={{ opacity: done ? 1 : 0, y: done ? 0 : 14 }} transition={{ duration: 0.8, ease: [0.2, 0.7, 0.2, 1] }}
        style={{ position: 'absolute', left: 'var(--pad-x)', top: '11%', maxWidth: 'min(640px, 52vw)', display: 'grid', gap: 16 }}>
        <div className="kicker">CSP 571 / DS 451 · Data Preparation &amp; Analysis · Illinois Tech</div>
        <div className="title-xl" style={{ fontSize: 'clamp(34px, 3.6vw + 6px, 74px)' }}>Terrata<br />Business Intelligence<br />Engine</div>
        <div className="sub-xl">From Transactions to Global Business Intelligence</div>
        <div style={{ borderLeft: '2px solid var(--orange-n)', paddingLeft: 12, maxWidth: '48ch' }}>
          <div className="kicker" style={{ fontSize: 11 }}>Research question</div>
          <div style={{ color: 'var(--night-ink)', fontSize: '1.05em', marginTop: 4 }}>Can historical customer transactions and geographic context reveal actionable business opportunities?</div>
        </div>
        <div className="small" style={{ color: 'var(--night-muted)', maxWidth: '46ch' }}>
          {fmt.int(K.rawRows)} invoice lines from one UK wholesaler, Dec 2009 – Dec 2011. Arcs: the {EXPORTS.length} other markets that actually ordered, width by historical revenue. Historical, not live.
        </div>
      </motion.div>
    </div>
  )
}

/* ------------------------------------------------------------------ 2: from one record to the world */
function AggregationLadder() {
  const s = R.sampleLines[3] as { invoice: string; date: string; description: string; quantity: number; price: number; country: string }
  const rows: { k: string; v: ReactNode; s: string }[] = [
    { k: 'Transaction line', v: <span className="mono">{s.invoice} · {titleCase(s.description)} · {s.date}</span>, s: 'one of 998,920 cleaned lines' },
    { k: 'Revenue', v: <span className="mono">{s.quantity} × ${s.price.toFixed(2)} = ${(s.quantity * s.price).toFixed(2)}</span>, s: 'quantity × price at that day’s US$ rate' },
    { k: 'Customers', v: <><b>{fmt.int(K.customers)}</b> accounts · median spend {fmt.usd(K.medianSpend)}</>, s: `top 10% hold ${fmt.pct(K.concentration.customerTop10Share, 0)} of identified revenue` },
    { k: 'Products', v: <><b>{fmt.int(K.products)}</b> products · {fmt.int(K.productsFor80Pct)} make 80% of revenue</>, s: `median basket ${K.medianBasketItems} items` },
    { k: 'Countries', v: <><b>{K.countries}</b> countries · exports {fmt.pct(K.exportRevenueShare, 0)} of revenue</>, s: `${fmt.int(K.orders)} orders, ${fmt.usdK(K.netRevenue)} in total` },
  ]
  return (
    <div className="stack" style={{ gap: 6 }}>
      {rows.map((r, i) => (
        <motion.div key={r.k} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.14 }}
          style={{ display: 'grid', gridTemplateColumns: '108px 1fr', gap: 10, alignItems: 'center', padding: '6px 0', borderTop: i ? '1px solid var(--rule)' : 0 }}>
          <span className="xsmall" style={{ fontFamily: 'var(--font-mono)', textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--blue)' }}>{'↓ '.repeat(i ? 1 : 0)}{r.k}</span>
          <div><div className="small">{r.v}</div><div className="xsmall muted">{r.s}</div></div>
        </motion.div>
      ))}
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9 }} style={{ height: 150, borderRadius: 10, overflow: 'hidden', background: 'var(--night)', position: 'relative' }}>
        <Globe center={[8, 44]} scale={1.5} arcs={DATASET_ARCS} highlight={['United Kingdom']} markers={[{ at: [-2, 53], r: 4, color: '#e2703a' }]} ariaLabel="The retailer's export markets" />
        <span className="xsmall" style={{ position: 'absolute', left: 10, bottom: 6, color: 'var(--night-soft)' }}>↓ World: UK origin → {EXPORTS.length} ordering markets (historical)</span>
      </motion.div>
    </div>
  )
}

/* ------------------------------------------------------------------ 2 */
const QUESTIONS = [
  { q: 'Who will buy next?', model: 'Repeat-purchase model', a: 'Ranks customers by their chance of ordering in the next 60 days', slide: 8 },
  { q: 'What should we recommend?', model: 'Recommendation reranker', a: 'Suggests products new to each customer, with a reason', slide: 11 },
  { q: 'Which customers need attention?', model: 'Value at risk', a: 'Flags high spenders whose next order looks unlikely', slide: 23 },
  { q: 'Which countries merit investigation?', model: 'Market demand model', a: 'Forecasts next-quarter demand with an 80% range', slide: 12 },
  { q: 'When, and with what, should we approach each market?', model: 'Market playbook', a: 'Dates outreach by each market’s own calendar and currency', slide: 25 },
]
function S2({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="The business problem" title="The company knows what sold. It doesn’t know what to do next."
        lede="A UK giftware wholesaler with thousands of business customers and a small account team. Reporting answers what happened; decisions need what happens next." />
      <div className="body cols-2">
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Reporting: what happened</h3><Tag kind="historical" /></div>
          <p className="sub" style={{ marginBottom: 8 }}>From one record to the world: Dec 2009 – Dec 2011, after cleaning</p>
          <AggregationLadder />
          <div className="callout neutral" style={{ marginTop: 10 }}>
            Every number here is true and none of them tells an account manager whom to call on Monday.
          </div>
        </div>
        <div className="card" style={{ borderColor: step >= 1 ? 'var(--orange)' : undefined, transition: 'border-color .4s' }}>
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Decision intelligence: what next</h3>{step >= 2 && <Tag kind="prediction" label="answered by models" />}</div>
          <p className="sub" style={{ marginBottom: 14 }}>The five questions the business can’t answer from reports</p>
          <div className="stack">
            {QUESTIONS.map((x, i) => (
              <motion.div key={x.q} initial={false} animate={{ opacity: step >= 1 ? 1 : 0.25 }} transition={{ delay: step >= 1 ? i * 0.12 : 0 }}
                style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: 12, alignItems: 'start', padding: '10px 0', borderTop: i ? '1px solid var(--rule)' : 0 }}>
                <span className="num" style={{ width: 28, height: 28, borderRadius: 8, display: 'grid', placeItems: 'center', background: step >= 2 ? 'var(--orange)' : 'var(--sunken)', color: step >= 2 ? '#fff' : 'var(--ink-muted)', fontSize: 13, transition: 'all .4s' }}>{step >= 2 ? '✓' : '?'}</span>
                <div>
                  <div style={{ fontWeight: 600, fontSize: '1.05em' }}>{x.q}</div>
                  {step >= 2 && (
                    <motion.div initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.1 }} className="small muted">
                      <b style={{ color: 'var(--orange)' }}>{x.model}</b> — {x.a} <span className="xsmall">(slide {x.slide})</span>
                    </motion.div>
                  )}
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
      <Sources files={['reports/final_report.md §2', 'outputs/metrics/cleaningSummary.json', 'outputs/metrics/edaRevenue.json']} />
    </>
  )
}

/* ------------------------------------------------------------------ 4 */
type Src = { id: string; name: string; what: string; key: string; grain: 'year' | 'month' | 'day' | 'item' | 'shape'; angle: number }
const SRC: Src[] = [
  { id: 'wb', name: 'World Bank WDI', what: '6 country indicators', key: 'country · year', grain: 'year', angle: -150 },
  { id: 'ct', name: 'UN Comtrade', what: `imports, ${K.comtradeReporters} reporters`, key: 'country · year', grain: 'year', angle: -110 },
  { id: 'oecd', name: 'OECD confidence', what: `${R.sources.confidenceMarkets} markets, monthly`, key: 'country · month', grain: 'month', angle: -70 },
  { id: 'fred', name: 'FRED DEXUSUK', what: 'US$ per £, every day', key: 'invoice day', grain: 'day', angle: -30 },
  { id: 'ecb', name: 'ECB reference rates', what: 'buyer currency per £', key: 'country · day', grain: 'day', angle: 10 },
  { id: 'hol', name: 'Nager.Date holidays', what: `${fmt.int(R.sources.holidayRows)} public holidays`, key: 'country · day', grain: 'day', angle: 50 },
  { id: 'wx', name: 'Open-Meteo ERA5', what: 'temperature, rain, sun', key: 'country · day', grain: 'day', angle: 90 },
  { id: 'sem', name: 'Product names', what: `${fmt.int(R.sources.semanticProducts)} products embedded`, key: 'stock code', grain: 'item', angle: 130 },
  { id: 'ne', name: 'Natural Earth', what: 'country shapes', key: 'ISO-3', grain: 'shape', angle: 170 },
]
const GRAIN_COLOR: Record<Src['grain'], string> = { year: 'var(--baseline)', month: 'var(--s5)', day: 'var(--orange)', item: 'var(--s3)', shape: 'var(--muted-mark)' }
export function Constellation({ hover, setHover }: { hover: string | null; setHover: (s: string | null) => void }) {
  const W = 560, H = 380, cx = W / 2, cy = H / 2 + 6, rx = 212, ry = 150
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: '100%', height: 'auto', maxHeight: '58vh' }} role="img" aria-label="Online Retail II at the centre, joined to nine sources by their join keys">
      {SRC.map((s, i) => {
        const a = (s.angle * Math.PI) / 180, x = cx + rx * Math.cos(a), y = cy + ry * Math.sin(a)
        const on = hover === null || hover === s.id || hover === s.grain
        return (
          <g key={s.id} opacity={on ? 1 : 0.2} style={{ transition: 'opacity .25s' }} onMouseEnter={() => setHover(s.id)} onMouseLeave={() => setHover(null)}>
            <motion.line x1={cx} y1={cy} x2={x} y2={y} stroke={GRAIN_COLOR[s.grain]} strokeWidth={s.grain === 'day' ? 2.4 : 1.4} strokeDasharray={s.grain === 'year' ? '4 4' : undefined}
              initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.2 + i * 0.07, duration: 0.5 }} />
            <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.4 + i * 0.07 }}>
              <rect x={x - 68} y={y - 25} width={136} height={50} rx={9} fill="var(--surface)" stroke={GRAIN_COLOR[s.grain]} strokeWidth={1.4} />
              <text x={x} y={y - 9} textAnchor="middle" fontSize={11.5} fontWeight={650}>{s.name}</text>
              <text x={x} y={y + 5} textAnchor="middle" fontSize={9.8} fill="var(--ink-muted)">{s.what}</text>
              <text x={x} y={y + 18} textAnchor="middle" fontSize={9.5} fill="var(--ink-soft)" fontFamily="var(--font-mono)">{s.key}</text>
            </motion.g>
          </g>
        )
      })}
      <circle cx={cx} cy={cy} r={58} fill="#04101c" stroke="var(--orange)" strokeWidth={2} />
      <text x={cx} y={cy - 8} textAnchor="middle" fontSize={13} fontWeight={700} fill="#fff">Online Retail II</text>
      <text x={cx} y={cy + 8} textAnchor="middle" fontSize={10} fill="#c9cfdb">{fmt.int(K.rawRows)} lines</text>
      <text x={cx} y={cy + 22} textAnchor="middle" fontSize={10} fill="#c9cfdb">the outcomes</text>
    </svg>
  )
}
// Every source drawn at its true time resolution on one shared axis: annual values are flat blocks, monthly values steps, daily values daily marks
export function ResolutionTimeline({ setHover }: { setHover: (s: string | null) => void }) {
  const [ref, w] = useWidth<HTMLDivElement>(520)
  const t0 = Date.UTC(2009, 11, 1), t1 = Date.UTC(2011, 11, 10)
  const lab = 112, rh = 46
  const x = (d: number) => lab + ((d - t0) / (t1 - t0)) * (w - lab - 6)
  const monthly = R.monthly as { month: string; orders: number }[]
  const maxOrders = Math.max(...monthly.map((m) => m.orders))
  const fx = R.fx.daily as { date: string; rate: number }[]
  const fxY = d3.scaleLinear(d3.extent(fx, (d) => d.rate) as [number, number], [rh - 10, 14])
  const wk = R.weather.weekly as { week: string; temperatureAnomaly: number }[]
  const wxY = d3.scaleLinear([-6, 6], [rh - 10, 14])
  const hol = R.calendar.ukHolidays as [string, string][]
  const rows: { id: string; hover: string; name: string; key: string; g: Src['grain']; draw: ReactNode }[] = [
    { id: 'orii', hover: '', name: 'Online Retail II', key: 'InvoiceDate · Country', g: 'day', draw: monthly.map((m) => {
      const d = Date.UTC(Number(m.month.slice(0, 4)), Number(m.month.slice(5, 7)) - 1, 1)
      return <rect key={m.month} x={x(d)} width={Math.max(1, x(d + 30 * 864e5) - x(d) - 1)} y={rh - 8 - (m.orders / maxOrders) * (rh - 20)} height={(m.orders / maxOrders) * (rh - 20)} fill="var(--ink)" opacity={0.75} />
    }) },
    { id: 'wb', hover: 'year', name: 'World Bank · Comtrade', key: 'country · year (t − 1)', g: 'year', draw: [2010, 2011].map((y) => (
      <g key={y}><rect x={x(Date.UTC(y, 0, 1))} width={x(Date.UTC(y, 11, 31)) - x(Date.UTC(y, 0, 1)) - 2} y={14} height={rh - 24} rx={4} fill="var(--baseline)" opacity={0.35} />
        <text x={x(Date.UTC(y, 6, 1))} y={rh / 2 + 4} textAnchor="middle" fontSize={10} fill="var(--ink-soft)">one value: {y - 1} data</text></g>)) },
    { id: 'oecd', hover: 'oecd', name: 'OECD confidence', key: 'country · month', g: 'month', draw: d3.range(24).map((i) => {
      const d = Date.UTC(2010, i, 1)
      return <rect key={i} x={x(d)} width={Math.max(1, x(Date.UTC(2010, i + 1, 1)) - x(d) - 1.5)} y={18} height={rh - 28} rx={2} fill="var(--s5)" opacity={0.45} />
    }) },
    { id: 'fx', hover: 'fred', name: 'FRED · ECB rates', key: 'invoice day · currency', g: 'day', draw: <path d={d3.line<{ date: string; rate: number }>().x((d) => x(Date.parse(d.date))).y((d) => fxY(d.rate))(fx) ?? ''} fill="none" stroke="var(--orange)" strokeWidth={1.2} /> },
    { id: 'hol', hover: 'hol', name: 'Public holidays', key: 'country · day', g: 'day', draw: hol.filter(([d]) => Date.parse(d) >= t0 && Date.parse(d) <= t1).map(([d, nm]) => (
      <line key={d} x1={x(Date.parse(d))} x2={x(Date.parse(d))} y1={12} y2={rh - 8} stroke="var(--orange)" strokeWidth={2}><title>{nm}</title></line>)) },
    { id: 'wx', hover: 'wx', name: 'ERA5 weather', key: 'country · day (anomaly)', g: 'day', draw: <path d={d3.line<{ week: string; temperatureAnomaly: number }>().x((d) => x(Date.parse(d.week))).y((d) => wxY(d.temperatureAnomaly))(wk) ?? ''} fill="none" stroke="var(--blue)" strokeWidth={1.2} /> },
  ]
  return (
    <div ref={ref} className="no-swipe">
      <svg width={w} height={rows.length * rh + 22}>
        {[2010, 2011].map((y) => <line key={y} x1={x(Date.UTC(y, 0, 1))} x2={x(Date.UTC(y, 0, 1))} y1={0} y2={rows.length * rh} stroke="var(--rule)" />)}
        {rows.map((r, i) => (
          <motion.g key={r.id} transform={`translate(0, ${i * rh})`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.25 + i * 0.18, duration: 0.5 }}
            onMouseEnter={() => setHover(r.hover || null)} onMouseLeave={() => setHover(null)}>
            <rect x={0} y={2} width={w} height={rh - 4} rx={6} fill={i === 0 ? 'var(--orange-soft)' : 'transparent'} />
            <text x={6} y={18} fontSize={11.5} fontWeight={650}>{r.name}</text>
            <text x={6} y={32} fontSize={9.5} fill={GRAIN_COLOR[r.g]} fontFamily="var(--font-mono)">{r.key}</text>
            {r.draw}
          </motion.g>
        ))}
        <g className="axis">{[['Dec 2009', t0, 'start'], ['Jan 2011', Date.UTC(2011, 0, 1), 'middle'], ['Dec 2011', t1, 'end']].map(([l, d, a]) => <text key={l as string} x={x(d as number)} y={rows.length * rh + 14} textAnchor={a as 'start' | 'middle' | 'end'}>{l as string}</text>)}</g>
      </svg>
    </div>
  )
}

function S4({ n }: SlideProps) {
  const [hover, setHover] = useState<string | null>(null)
  const mechanisms: { g: Src['grain']; src: string; m: string; hover: string }[] = [
    { g: 'year', src: 'World Bank · Comtrade', m: 'market size, purchasing power, appetite for UK goods', hover: 'year' },
    { g: 'month', src: 'OECD confidence', m: 'household sentiment in the buyer’s market', hover: 'oecd' },
    { g: 'day', src: 'FRED · ECB rates', m: 'reporting currency (US$) and the buyer’s own price', hover: 'fred' },
    { g: 'day', src: 'Holidays', m: 'closures and operating schedules', hover: 'hol' },
    { g: 'day', src: 'Weather', m: 'which products people want this week', hover: 'wx' },
    { g: 'item', src: 'Product names', m: 'what a product is, before it has sales', hover: 'sem' },
  ]
  return (
    <>
      <SlideHead n={n} section="Joining the outside world" title="Country and InvoiceDate open the door to outside data"
        lede="Online Retail II has no customer addresses, only a country and a timestamp. Those two fields are enough to attach context, at whatever resolution each source offers. Hover a source." />
      <div className="body cols-73" style={{ alignItems: 'center' }}>
        <div className="card no-swipe" style={{ padding: 8 }}><Constellation hover={hover} setHover={setHover} /></div>
        <div className="stack">
          <h3 style={{ fontSize: '1.05em' }}>Aligned by geography and time, each at its own resolution</h3>
          <div className="card" style={{ padding: 8 }}><ResolutionTimeline setHover={setHover} /></div>
          <div className="row xsmall muted" style={{ gap: 10 }}>{mechanisms.map((m) => <span key={m.src}><b style={{ color: GRAIN_COLOR[m.g] }}>●</b> {m.src}: {m.m}</span>)}</div>
          <div className="callout blue small">Lagged to what a planner would have known (annual: <i>t − 1</i>; confidence: one month). National data describes a market, never a customer.</div>
        </div>
      </div>
      <Sources files={['docs/data_sources.md', 'config/datasets.yaml', 'reports/09_external_data_ablation.md', 'reports/14_enrichment.md']} tags={['historical']} />
    </>
  )
}


export const slides1to4: SlideDef[] = [
  {
    id: 'opening', title: 'Terrata Business Intelligence Engine', section: 'Opening', theme: 'dark', steps: 1, Component: S1,
    sources: ['reports/final_report.md (abstract)', 'data_samples/clean_sales_lines_sample.csv', 'outputs/api/markets.json'],
    notes: [],
  },
  {
    id: 'problem', title: 'The business problem', section: 'Problem', theme: 'light', steps: 3, Component: S2,
    sources: ['reports/final_report.md §2', 'outputs/metrics/cleaningSummary.json', 'outputs/metrics/edaRevenue.json'],
    notes: [],
  },
  {
    id: 'data', title: 'Dataset architecture', section: 'Data', theme: 'light', steps: 1, Component: S4,
    sources: ['docs/data_sources.md', 'reports/09_external_data_ablation.md', 'outputs/metrics/rawProfile.json'],
    notes: [],
  },
]
