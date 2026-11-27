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
          <text x={32} y={89 + i * 44} fill="var(--night-muted)" fontSize={9.5} fontFamily="var(--font-mono)">{l.date} · {l.quantity} × £{l.price.toFixed(2)} · {l.country}</text>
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
        <motion.div className="kicker" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>CSP 571 · Data Preparation &amp; Analysis · Illinois Tech</motion.div>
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
          {fmt.int(K.rawRows)} transaction lines · Online Retail II, World Bank, UN Comtrade · every number from the reproducible pipeline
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
  { q: 'Which customers need attention?', model: 'Value at risk', a: 'Flags high spenders whose next order looks unlikely', slide: 15 },
  { q: 'Which countries merit investigation?', model: 'Market demand model', a: 'Forecasts next-quarter demand with an 80% range', slide: 12 },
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
            <Stat value={<CountUp to={K.netRevenue / 1e6} format={(v) => `£${v.toFixed(2)}M`} />} label="net merchandise revenue" />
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
          <p className="sub" style={{ marginBottom: 14 }}>The four questions the business can’t answer from reports</p>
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

/* ------------------------------------------------------------------ 3 */
const STAGES = [
  { t: 'Descriptive', q: 'What happened?', m: 'Cleaning, EDA, revenue concentration, seasonality', o: 'Trusted facts' },
  { t: 'Diagnostic', q: 'Why, and who is similar?', m: 'RFM, PCA, K-Means, GMM, hypothesis tests', o: 'Segments & drivers' },
  { t: 'Predictive', q: 'What will happen?', m: 'Repeat purchase, 90-day value, survival, recommenders, demand forecasts', o: 'Held-out predictions' },
  { t: 'Prescriptive', q: 'What should we investigate next?', m: 'Opportunity Engine: score, evidence, confidence, action', o: 'Ranked opportunities' },
]
const HYP = [
  { id: 'A', h: 'RFM alone ranks customers better than chance', base: 'Base rate (32.5% positives)', v: 'Supported', tone: 'ok' },
  { id: 'B', h: 'Behavioral features improve on RFM', base: 'Experiment A (RFM features)', v: 'Supported', tone: 'ok' },
  { id: 'C', h: 'Country economic context improves on B', base: 'Experiment B', v: 'Not supported', tone: 'no' },
  { id: 'D', h: 'Trade enrichment improves on C', base: 'Experiment C', v: 'Not supported', tone: 'no' },
  { id: 'E', h: 'Combined ranking beats RFM, spend, and recency rankings', base: 'RFM · historical spend · recency', v: 'Partly supported', tone: 'mid' },
]
function S3({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Research contribution" title="Four stages, each tested against a simple baseline"
        lede="Hypothesis: behaviour, product relationships, and external context should beat descriptive analytics. Every model has to beat something a business could do without machine learning." />
      <div className="body" style={{ gridTemplateRows: 'auto auto' }}>
        <div style={{ position: 'relative', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 14 }}>
          {STAGES.map((s, i) => (
            <motion.div key={s.t} className="card" initial={false}
              animate={{ opacity: step >= i ? 1 : 0.28, y: step >= i ? 0 : 6, borderColor: step === i ? 'var(--orange)' : 'var(--rule)' }} transition={{ duration: 0.45 }}>
              <div className="num xsmall" style={{ color: 'var(--orange)' }}>STAGE {i + 1}</div>
              <h3 style={{ fontSize: '1.3em', fontFamily: 'var(--font-display)', fontWeight: 500, margin: '4px 0 6px' }}>{s.t}</h3>
              <div style={{ fontWeight: 600 }}>{s.q}</div>
              <div className="small muted" style={{ marginTop: 6 }}>{s.m}</div>
              <div className="hr" />
              <div className="small">→ {s.o}</div>
            </motion.div>
          ))}
        </div>
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Pre-registered experiments and their baselines</h3>
            {step >= 4 ? <Tag kind="test" label="verdicts from held-out tests" /> : <span className="xsmall muted">verdicts revealed at the end of this slide</span>}
          </div>
          <table className="t" style={{ marginTop: 8 }}>
            <thead><tr><th>ID</th><th>Hypothesis</th><th>Compared with</th><th>Verdict</th></tr></thead>
            <tbody>
              {HYP.map((h) => (
                <tr key={h.id}>
                  <td className="num">{h.id}</td><td>{h.h}</td><td className="muted">{h.base}</td>
                  <td>{step >= 4 ? (
                    <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ fontWeight: 600, color: h.tone === 'ok' ? 'var(--green)' : h.tone === 'no' ? 'var(--red)' : 'var(--amber)' }}>
                      {h.tone === 'ok' ? '✓ ' : h.tone === 'no' ? '✕ ' : '≈ '}{h.v}
                    </motion.span>) : <span className="muted">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="xsmall muted" style={{ marginTop: 8 }}>Other baselines: RFM rule for repeat purchase · last-quarter spend for value · bestseller list for recommendations · seasonal naive for country demand.</p>
        </div>
      </div>
      <Sources files={['reports/final_report.md §3', 'experiments/experiment_A–E.json']} />
    </>
  )
}

/* ------------------------------------------------------------------ 4 */
const SOURCES = [
  {
    id: 'retail', name: 'Online Retail II', who: 'UCI #502 · CC BY 4.0', role: 'Purchase outcomes', grain: 'One row per invoice line',
    vars: ['Invoice', 'StockCode', 'Description', 'Quantity', 'InvoiceDate', 'Price', 'Customer ID', 'Country'],
    meta: `${fmt.int(K.rawRows)} rows, 2 sheets, 2009-12-01 → 2011-12-09`, key: ['Country', 'InvoiceDate'],
  },
  {
    id: 'wb', name: 'World Bank WDI', who: 'CC BY 4.0', role: 'Country context', grain: 'One row per country-year',
    vars: ['GDP per capita (US$)', 'GDP per capita (PPP)', 'Population', 'Household consumption per capita', 'Internet users %', 'GDP growth %'],
    meta: '40 study countries, 2008–2011; 92–100% coverage', key: ['ISO3', 'year'],
  },
  {
    id: 'ct', name: 'UN Comtrade', who: 'Public preview API', role: 'Trade context', grain: 'One row per reporter-year-HS chapter',
    vars: ['Imports from the UK', 'Imports from the world', 'HS chapters 39, 42, 48, 63, 69, 70, 71, 83, 94, 95 + total'],
    meta: '38 reporters, 2008–2011, 3,343 tidy rows', key: ['ISO3', 'year'],
  },
]
function S4({ n }: SlideProps) {
  const [sel, setSel] = useState<string | null>(null)
  const hl = (id: string) => sel === null || sel === id || (sel === 'key')
  return (
    <>
      <SlideHead n={n} section="Data architecture" title="One dataset for outcomes, two for context"
        lede="Online Retail II says who bought what, when. World Bank and Comtrade describe the buyer’s country in the previous year. They meet on a country-year key." />
      <div className="body cols-3" style={{ alignItems: 'start', alignContent: 'start' }}>
        {SOURCES.map((s, i) => (
          <motion.div key={s.id} className="card" onMouseEnter={() => setSel(s.id)} onMouseLeave={() => setSel(null)}
            initial={{ opacity: 0, y: 10 }} animate={{ opacity: hl(s.id) ? 1 : 0.45, y: 0 }} transition={{ delay: i * 0.08 }}
            style={{ borderColor: i === 0 ? 'var(--orange)' : 'var(--blue)', borderTopWidth: 4 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ fontSize: '1.15em' }}>{s.name}</h3>
              <span className="xsmall muted">{s.who}</span>
            </div>
            <div className="small" style={{ fontWeight: 600, color: i === 0 ? 'var(--orange)' : 'var(--blue)' }}>{s.role}</div>
            <div className="xsmall muted">{s.grain} · {s.meta}</div>
            <div className="row" style={{ gap: 6, marginTop: 10 }}>
              {s.vars.map((v) => (
                <span key={v} className="mono xsmall" style={{ padding: '3px 7px', borderRadius: 6, background: s.key.some((k) => v.startsWith(k)) ? (i === 0 ? 'var(--orange-soft)' : 'var(--blue-soft)') : 'var(--sunken)', border: s.key.some((k) => v.startsWith(k)) ? `1px solid ${i === 0 ? 'var(--orange)' : 'var(--blue)'}` : '1px solid transparent' }}>{v}</span>
              ))}
            </div>
          </motion.div>
        ))}
        <div className="card sunk" style={{ gridColumn: '1 / -1' }} onMouseEnter={() => setSel('key')} onMouseLeave={() => setSel(null)}>
          <h3>The join: country-year, lagged one year</h3>
          <JoinDiagram />
          <div className="row" style={{ marginTop: 8, alignItems: 'stretch' }}>
            <div className="callout grow small"><b>National indicators are not customer attributes.</b> A shop in Lyon gets France’s GDP per capita; it says nothing about that shop. External data can describe a market, never a person.</div>
            <div className="callout blue grow small"><b>Publication lag:</b> an order in year <i>t</i> sees indicator year <i>t − 1</i>, which is what a planner would actually have had. Missing values take the same year’s cross-country median and are flagged.</div>
          </div>
        </div>
      </div>
      <Sources files={['docs/data_sources.md', 'reports/09_external_data_ablation.md', 'outputs/metrics/rawProfile.json']} tags={['historical']} />
    </>
  )
}
function JoinDiagram() {
  const steps = [
    { t: 'Country label', ex: '“EIRE”, “RSA”, “Channel Islands”' },
    { t: 'ISO-3166 alpha-3', ex: 'IRL, ZAF, CHI · 40 countries' },
    { t: 'Invoice year t', ex: 'from InvoiceDate' },
    { t: 'Context year t − 1', ex: 'World Bank + Comtrade' },
    { t: 'Market & customer features', ex: 'Experiments C and D' },
  ]
  return (
    <div className="no-swipe" style={{ display: 'grid', gridTemplateColumns: `repeat(${steps.length}, 1fr)`, gap: 0, marginTop: 10, overflowX: 'auto' }}>
      {steps.map((s, i) => (
        <motion.div key={s.t} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3 + i * 0.12 }} style={{ position: 'relative', paddingRight: 18, minWidth: 120 }}>
          <div style={{ fontWeight: 600, fontSize: '0.92em' }}>{s.t}</div>
          <div className="xsmall muted">{s.ex}</div>
          {i < steps.length - 1 && <span style={{ position: 'absolute', right: 4, top: 4, color: 'var(--orange)' }}>→</span>}
        </motion.div>
      ))}
    </div>
  )
}

export const slides1to4: SlideDef[] = [
  {
    id: 'opening', title: 'Terrata Opportunity Engine', section: 'Opening', theme: 'dark', steps: 1, Component: S1,
    sources: ['reports/final_report.md (abstract)', 'data_samples/clean_sales_lines_sample.csv', 'outputs/api/markets.json'],
    notes: [
      'Hi everyone. My project is the Terrata Opportunity Engine. The short version: I took two years of raw transaction lines from an online wholesaler and asked whether I could turn them into a ranked list of things the business should actually do next.',
      'What you see on the right is literally that pipeline. The rows on the left are real cleaned sales lines from the dataset. They feed four models (repeat purchase, customer value, recommendations, and market demand), and those produce signals like the orange markets on the map, which are the four countries with the highest market scores.',
      'The research question is on the slide: can behaviour, product relationships, and external geographic-economic data find actionable opportunities better than standard descriptive analytics? I want to flag now that the answer is "yes, mostly, but not for the reason you might expect." The external data turns out to be the weak part.',
      'Every number in this deck comes from the saved pipeline outputs. Nothing is typed in by hand, and each slide shows which file it came from.',
    ],
  },
  {
    id: 'problem', title: 'The business problem', section: 'Problem', theme: 'light', steps: 3, Component: S2,
    sources: ['reports/final_report.md §2', 'outputs/metrics/cleaningSummary.json', 'outputs/metrics/edaRevenue.json'],
    notes: [
      'Here is the business. It\'s a UK giftware wholesaler, so the customers are mostly small shops. After cleaning we have about £19.1 million in revenue, 36 thousand orders, 5,843 identified customers, 4,716 products, and 40 countries.',
      'A normal BI dashboard shows exactly this left panel. It tells you the top 10% of customers bring in 63% of identified revenue, which is useful, but it doesn\'t tell an account manager whom to call on Monday morning.',
      '(Advance) These are the four decisions the business really needs to make: who will buy next, what to recommend, which customers need attention, and which countries are worth a closer look.',
      '(Advance) Each question becomes a model later in the talk. The rest of the presentation is basically me working through these four questions one at a time and checking each answer against a baseline.',
    ],
  },
  {
    id: 'contribution', title: 'Research contribution', section: 'Approach', theme: 'light', steps: 5, Component: S3,
    sources: ['reports/final_report.md §3, §9', 'experiments/experiment_A.json … experiment_E.json'],
    notes: [
      'The project moves through the four classic levels of analytics. Descriptive first: clean the data and find out what happened.',
      '(Advance) Diagnostic: segment customers and test which differences are real. (Advance) Predictive: build models that are scored on a time period they never saw. (Advance) Prescriptive: combine everything into ranked opportunities with evidence attached.',
      'The important design decision was that every model has to beat something a business could already do without ML: an RFM rule, last quarter\'s spend, a bestseller list, or "same quarter last year" for countries.',
      'I also wrote down five experiments, A through E, before running them. A to D add one block of information at a time: RFM, then behaviour, then World Bank context, then trade data. E backtests the full opportunity ranking. (Advance) Spoiler for the verdicts: behaviour helps, external context does not, and the combined ranking wins on some metrics but not all. I\'ll show each of these honestly.',
    ],
  },
  {
    id: 'data', title: 'Dataset architecture', section: 'Data', theme: 'light', steps: 1, Component: S4,
    sources: ['docs/data_sources.md', 'reports/09_external_data_ablation.md', 'outputs/metrics/rawProfile.json'],
    notes: [
      'Three sources. Online Retail II is the core: about 1.07 million invoice lines with eight fields. It\'s the only dataset with outcomes, meaning who bought what and when.',
      'World Bank gives six country indicators like GDP per capita, population, and internet use. UN Comtrade gives each country\'s imports from the UK and from the world in ten product chapters that I mapped to the retailer\'s categories.',
      'They join on country and year. Two details matter. First, the retailer\'s country labels are messy ("EIRE", "RSA"), so everything is normalized to ISO codes. Second, there\'s a one-year lag: an order in 2011 only sees 2010 indicators, because that\'s what a planner would have had at the time. Otherwise I\'d be leaking the future.',
      'And the most important conceptual point: national indicators are not customer attributes. Germany\'s GDP says nothing about one particular shop in Berlin. That ends up explaining a lot of the results later.',
    ],
  },
]
