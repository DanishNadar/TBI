import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import * as d3 from 'd3'
import { feature } from 'topojson-client'
import world from 'world-atlas/countries-110m.json'
import { R, fmt, markets, titleCase } from '../data'
import { SlideHead, Sources, Stat, CountUp, Tag } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

const K = R.kpis

/* ------------------------------------------------------------------ 1 */
function HeroViz() {
  const reduce = useReducedMotion()
  const lines = R.sampleLines.slice(0, 9) as { description: string; quantity: number; price: number; country: string; date: string }[]
  const models = [
    { id: 'rp', label: 'Repeat purchase', y: 110 },
    { id: 'cv', label: 'Customer value', y: 200 },
    { id: 'rec', label: 'Recommendations', y: 290 },
    { id: 'geo', label: 'Market demand', y: 380 },
  ]
  // market dots: equirectangular crop of Europe
  const eu = markets.filter((m) => m.geometry && m.geometry[0] > -12 && m.geometry[0] < 30 && m.geometry[1] > 34 && m.geometry[1] < 66)
  const proj = d3.geoMercator().fitExtent([[596, 80], [812, 450]], { type: 'MultiPoint', coordinates: [[-11, 36], [26, 36], [-11, 64], [26, 64]] } as GeoJSON.MultiPoint)
  const gpath = d3.geoPath(proj)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const countries = (feature(world as any, (world as any).objects.countries) as any).features as GeoJSON.Feature[]
  const px = (lng: number) => proj([lng, 50])![0]
  const py = (lat: number) => proj([0, lat])![1]
  const top = new Set(['CHE', 'DEU', 'BEL', 'FRA'])
  const hubX = 430
  const LBL: Record<string, [number, number]> = { GBR: [-10, -14], DEU: [4, -16], BEL: [-12, -10], FRA: [-14, 4], CHE: [12, 16] }
  return (
    <svg viewBox="0 0 820 500" style={{ width: '100%', height: 'auto', maxHeight: '62vh' }} role="img"
      aria-label="Transaction lines flow into four models, which produce market opportunity signals on a map of Europe">
      <defs>
        <linearGradient id="flow" x1="0" x2="1">
          <stop offset="0" stopColor="#6fa3d1" stopOpacity="0.05" />
          <stop offset="1" stopColor="#6fa3d1" stopOpacity="0.55" />
        </linearGradient>
      </defs>
      {/* labels */}
      {[['Transactions', 20], ['Models', hubX - 60], ['Opportunity signals', 600]].map(([t, x]) => (
        <text key={t as string} x={x as number} y={40} fill="var(--night-muted)" fontSize={11} letterSpacing="0.12em" fontFamily="var(--font-mono)">{(t as string).toUpperCase()}</text>
      ))}
      {/* transaction rows */}
      {lines.map((l, i) => (
        <motion.g key={i} initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.15 + i * 0.09, duration: 0.5 }}>
          <rect x={20} y={62 + i * 44} width={250} height={34} rx={6} fill="#142037" stroke="#263450" />
          <text x={32} y={76 + i * 44} fill="var(--night-ink)" fontSize={10.5} fontFamily="var(--font-mono)">{titleCase(l.description).slice(0, 30)}</text>
          <text x={32} y={89 + i * 44} fill="var(--night-muted)" fontSize={9.5} fontFamily="var(--font-mono)">{l.date} · {l.quantity} × ${l.price.toFixed(2)} · {l.country}</text>
        </motion.g>
      ))}
      {/* flows rows -> models */}
      {lines.map((_, i) => models.map((m, j) => (i + j) % 3 === 0 && (
        <motion.path key={`${i}-${m.id}`} d={`M270 ${79 + i * 44} C 330 ${79 + i * 44}, ${hubX - 90} ${m.y}, ${hubX - 70} ${m.y}`}
          stroke="url(#flow)" strokeWidth={1.1} fill="none" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.9 + i * 0.05, duration: 0.9 }} />
      )))}
      {/* models -> map */}
      {models.map((m, j) => (
        <motion.path key={m.id} d={`M${hubX + 70} ${m.y} C 540 ${m.y}, 560 ${250}, 600 ${150 + j * 70}`} stroke="#e2703a" strokeOpacity={0.45}
          strokeWidth={1.3} fill="none" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 1.7 + j * 0.1, duration: 0.8 }} />
      ))}
      {/* particles (restrained: one per model path, slow) */}
      {!reduce && models.map((m, j) => (
        <circle key={'p' + m.id} r={2.6} fill="#e2703a" visibility="hidden">
          <set attributeName="visibility" to="visible" begin={`${2.6 + j * 0.4}s`} />
          <animateMotion dur={`${4.5 + j * 0.7}s`} begin={`${2.6 + j * 0.4}s`} repeatCount="indefinite"
            path={`M${hubX + 70} ${m.y} C 540 ${m.y}, 560 ${250}, 600 ${150 + j * 70}`} />
        </circle>
      ))}
      {/* model nodes */}
      {models.map((m, j) => (
        <motion.g key={m.id} initial={{ opacity: 0, scale: 0.8 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 1.25 + j * 0.12 }} style={{ transformOrigin: `${hubX}px ${m.y}px` }}>
          <rect x={hubX - 70} y={m.y - 20} width={140} height={40} rx={20} fill="#18284a" stroke="#6fa3d1" strokeOpacity={0.7} />
          <text x={hubX} y={m.y + 4} textAnchor="middle" fill="var(--night-ink)" fontSize={12} fontWeight={600}>{m.label}</text>
        </motion.g>
      ))}
      {/* map */}
      <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.1, duration: 0.8 }}>
        <defs><clipPath id="heroClip"><rect x={596} y={80} width={216} height={370} rx={10} /></clipPath></defs>
        <g clipPath="url(#heroClip)">
          {countries.map((f, i) => <path key={i} d={gpath(f) ?? ''} fill="#16233d" stroke="#2b3b5c" strokeWidth={0.6} />)}
        </g>
        {eu.map((m) => {
          const r = 3 + Math.sqrt(m.customers) * 0.9
          const hot = top.has(m.countryCode)
          return (
            <g key={m.countryCode}>
              {hot && !reduce && (
                <circle cx={px(m.geometry![0])} cy={py(m.geometry![1])} r={r} fill="none" stroke="#e2703a">
                  <animate attributeName="r" values={`${r};${r + 14}`} dur="2.8s" begin="2.8s" repeatCount="indefinite" />
                  <animate attributeName="opacity" values="0.7;0" dur="2.8s" begin="2.8s" repeatCount="indefinite" />
                </circle>
              )}
              <circle cx={px(m.geometry![0])} cy={py(m.geometry![1])} r={Math.min(r, 16)} fill={m.countryCode === 'GBR' ? '#6fa3d1' : hot ? '#e2703a' : '#3a4d72'} fillOpacity={m.countryCode === 'GBR' ? 0.5 : 0.9} />
              {LBL[m.countryCode] && (
                <text x={px(m.geometry![0]) + LBL[m.countryCode][0]} y={py(m.geometry![1]) + LBL[m.countryCode][1]} fontSize={10.5} fill="var(--night-ink)" style={{ paintOrder: 'stroke', stroke: '#0d1524', strokeWidth: 3 }} textAnchor={LBL[m.countryCode][0] < 0 ? 'end' : 'start'}>{m.countryName}</text>
              )}
            </g>
          )
        })}
        <text x={600} y={468} fontSize={10} fill="var(--night-muted)">Size: customers · orange: top-4 market scores</text>
        <text x={600} y={482} fontSize={10} fill="var(--night-muted)">Historical data, 2009–2011</text>
      </motion.g>
    </svg>
  )
}

function S1() {
  return (
    <div className="body cols-37" style={{ alignItems: 'center' }}>
      <div className="stack" style={{ gap: 18 }}>
        <motion.div className="kicker" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>CSP 571 / DS 451 · Data Preparation &amp; Analysis · Illinois Tech</motion.div>
        <motion.h1 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
          style={{ fontFamily: 'var(--font-display)', fontWeight: 460, fontSize: 'clamp(40px, 4.4vw + 6px, 84px)', letterSpacing: '-0.025em', lineHeight: 1.0 }}>
          Terrata<br />Opportunity Engine
        </motion.h1>
        <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.25 }} style={{ fontSize: '1.25em', color: 'var(--night-soft)', maxWidth: '30ch' }}>
          From Transactions to Decisions: Predictive Customer, Product, and Global Market Intelligence
        </motion.p>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }} className="card" style={{ maxWidth: 560 }}>
          <div className="kicker" style={{ marginBottom: 8 }}>Research question</div>
          <p style={{ fontSize: '1.05em', lineHeight: 1.5 }}>
            Can customer purchasing behavior, product relationships, and external geographic-economic information identify actionable
            business opportunities more effectively than traditional descriptive business analytics?
          </p>
        </motion.div>
        <motion.p className="small muted" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.8 }}>
          {fmt.int(K.rawRows)} transaction lines · Online Retail II + 9 joined sources · all money in US$ at invoice-day rates · every number from the reproducible pipeline
        </motion.p>
      </div>
      <HeroViz />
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
          <p className="sub" style={{ marginBottom: 14 }}>Dec 2009 – Dec 2011, after cleaning</p>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 18 }}>
            <Stat value={<CountUp to={K.netRevenue / 1e6} format={(v) => `$${v.toFixed(2)}M`} />} label="net merchandise revenue" />
            <Stat value={<CountUp to={K.orders} format={fmt.int} />} label="customer orders" delay={0.05} />
            <Stat value={<CountUp to={K.customers} format={fmt.int} />} label="identified customers" delay={0.1} />
            <Stat value={<CountUp to={K.products} format={fmt.int} />} label="products" delay={0.15} />
            <Stat value={<CountUp to={K.countries} format={fmt.int} />} label="countries" delay={0.2} />
            <Stat value={fmt.pct(K.concentration.customerTop10Share, 0)} label="of identified revenue from the top 10% of customers" delay={0.25} />
          </div>
          <div className="callout neutral" style={{ marginTop: 18 }}>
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
const GRAIN_COLOR: Record<Src['grain'], string> = { year: 'var(--baseline)', month: 'var(--s5)', day: 'var(--orange)', item: 'var(--s3)', shape: '#b9b4a6' }
function Constellation({ hover, setHover }: { hover: string | null; setHover: (s: string | null) => void }) {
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
      <circle cx={cx} cy={cy} r={58} fill="var(--ink)" />
      <text x={cx} y={cy - 8} textAnchor="middle" fontSize={13} fontWeight={700} fill="#fff">Online Retail II</text>
      <text x={cx} y={cy + 8} textAnchor="middle" fontSize={10} fill="#c9cfdb">{fmt.int(K.rawRows)} lines</text>
      <text x={cx} y={cy + 22} textAnchor="middle" fontSize={10} fill="#c9cfdb">the outcomes</text>
    </svg>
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
          <h3 style={{ fontSize: '1.05em' }}>Each source tests a different mechanism</h3>
          {mechanisms.map((r, i) => (
            <motion.div key={r.src} className="card" initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.3 + i * 0.1 }}
              onMouseEnter={() => setHover(r.hover)} onMouseLeave={() => setHover(null)}
              style={{ borderLeft: `5px solid ${GRAIN_COLOR[r.g]}`, padding: '7px 12px', display: 'grid', gridTemplateColumns: '1fr auto', gap: 4, alignItems: 'center' }}>
              <div><div style={{ fontWeight: 650 }} className="small">{r.src}</div><div className="xsmall muted">{r.m}</div></div>
              <span className="mono xsmall muted">{r.g === 'item' ? 'per product' : `per ${r.g}`}</span>
            </motion.div>
          ))}
          <div className="callout blue small">Lagged to what a planner would have known (annual: <i>t − 1</i>; confidence: one month). National data describes a market, never a customer.</div>
        </div>
      </div>
      <Sources files={['docs/data_sources.md', 'config/datasets.yaml', 'reports/09_external_data_ablation.md', 'reports/14_enrichment.md']} tags={['historical']} />
    </>
  )
}


export const slides1to4: SlideDef[] = [
  {
    id: 'opening', title: 'Terrata Opportunity Engine', section: 'Opening', theme: 'dark', steps: 1, Component: S1,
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
