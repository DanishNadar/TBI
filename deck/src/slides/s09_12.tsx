import { useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import * as d3 from 'd3'
import { feature } from 'topojson-client'
import world from 'world-atlas/countries-110m.json'
import { R, fmt, markets, titleCase, categoryLabel, type Market } from '../data'
import { SlideHead, Sources, Stat, Tag, Seg, HBars, Expander, Figure, useWidth, Tip, type TipState } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

/* ------------------------------------------------------------------ 9 value */
type Cust = { id: string; country: string; recency: number; frequency: number; monetary: number; prob: number; predictedSpend: number; spendLow80: number; spendHigh80: number; segment: string; rfm: string }
function CustomerCard({ c, tone, title }: { c: Cust; tone: 'a' | 'b'; title: string }) {
  const col = tone === 'a' ? 'var(--orange)' : 'var(--blue)'
  return (
    <div className="card" style={{ borderTop: `4px solid ${col}` }}>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h3>{title}</h3><span className="xsmall muted mono">{c.country}</span>
      </div>
      <div className="xsmall muted" style={{ marginBottom: 6 }}>RFM: {c.rfm}</div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
        <Stat sm value={c.frequency} label="orders to date" />
        <Stat sm value={fmt.usdK(c.monetary)} label="spent to date" />
        <Stat sm value={`${Math.round(c.recency)}d`} label="since last order" />
      </div>
      <div className="hr" style={{ margin: '8px 0' }} />
      <div style={{ display: 'grid', gridTemplateColumns: '1.3fr 1fr', gap: 8 }}>
        <div className="stat sm"><div className="v" style={{ color: col }}>{fmt.usd(c.predictedSpend)}</div><div className="l">predicted spend, next 90 days</div></div>
        <div className="stat sm"><div className="v">{fmt.pct(c.prob, 0)}</div><div className="l">P(order in 60 days)</div></div>
      </div>
      <div className="xsmall muted" style={{ marginTop: 6 }}>Empirical 80% range: {fmt.usd(c.spendLow80)} – {fmt.usd(c.spendHigh80)}</div>
    </div>
  )
}
function S9({ step, n }: SlideProps) {
  const a = R.customers.active as Cust
  const b = R.customers.quiet as Cust
  type V = { model: string; label: string; mae: number; maeCiLow: number; maeCiHigh: number; valueWeightedMae: number; top10RevenueCapture: number; totalBias: number }
  const vm = (R.value.models as V[]).filter((m) => ['historicalBaseline', 'gradientBoosting', 'randomForest'].includes(m.model))
  const tone = (m: V) => (m.model === 'gradientBoosting' ? 'hl' : m.model === 'historicalBaseline' ? 'base' : undefined) as 'hl' | 'base' | undefined
  const S = R.survival
  const base = vm.find((m) => m.model === 'historicalBaseline')!, gb = vm.find((m) => m.model === 'gradientBoosting')!
  const linear = (R.value.models as V[]).filter((m) => ['linear', 'ridge', 'lasso'].includes(m.model))
  const maxMae = Math.max(...vm.map((m) => m.maeCiHigh)) * 1.1
  const maxVw = Math.max(...vm.map((m) => m.valueWeightedMae)) * 1.15
  return (
    <>
      <SlideHead n={n} section="Predictive modelling · customer value" title="How much will a customer spend in the next 90 days?"
        lede="Past spend is a feature; future spend is the target (zero if no order). Most customers spend nothing in a given quarter, which changes which error metric is fair." />
      <div className="body cols-2">
        <div className="stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><span className="small" style={{ fontWeight: 600 }}>Two real customers, both once valuable (scored as of 2011-12-10)</span><Tag kind="prediction" /></div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 12 }}>
            <CustomerCard c={a} tone="a" title="Frequent, recent buyer" />
            <CustomerCard c={b} tone="b" title="Once loyal, now quiet" />
          </div>
          <AnimatePresence>{step >= 2 && (
            <motion.div className="card sunk" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}><h3>Survival analysis: time to a second order</h3><Tag kind="historical" /></div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, marginTop: 6 }}>
                <Stat sm value={fmt.pct(S.within90)} label="of new customers order again within 90 days" accent />
                <Stat sm value={`${S.medianDays} days`} label="median time to second order" />
                <Stat sm value={S.holdoutConcordance.toFixed(2)} label="Cox holdout concordance (weak)" />
              </div>
              <p className="xsmall muted" style={{ marginTop: 6 }}>Kaplan–Meier, {fmt.int(S.customers)} customers ({fmt.int(S.censored)} censored, not “lost”). Bigger first orders return faster (log-rank p = {S.logrank.valueTercile.pValue.toExponential(1)}).</p>
              <div style={{ marginTop: 8 }}><Expander label="Show the Kaplan–Meier figure from the pipeline"><Figure src="surv_kaplan_meier.png" alt="Kaplan-Meier curves of time to second order" caption="outputs/figures/surv_kaplan_meier.png" /></Expander></div>
            </motion.div>
          )}</AnimatePresence>
        </div>
        <div className="card stack" style={{ opacity: step >= 1 ? 1 : 0.25, transition: 'opacity .4s' }}>
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Test period (Jul–Sep 2011 cutoffs)</h3><Tag kind="test" /></div>
          <div>
            <div className="small" style={{ fontWeight: 600 }}>Plain MAE: average $ error per customer <span className="muted">(lower is better)</span></div>
            <HBars rows={vm.map((m) => ({ label: m.label, value: m.mae, lo: m.maeCiLow, hi: m.maeCiHigh, tone: tone(m) }))} domain={[0, maxMae]} format={fmt.usd} height={22} />
          </div>
          <div>
            <div className="small" style={{ fontWeight: 600 }}>Value-weighted MAE: errors weighted by actual spend <span className="muted">(lower is better)</span></div>
            <HBars rows={vm.map((m) => ({ label: m.label, value: m.valueWeightedMae, tone: tone(m) }))} domain={[0, maxVw]} format={fmt.usdK} height={22} />
          </div>
          <div>
            <div className="small" style={{ fontWeight: 600 }}>Top-decile revenue capture <span className="muted">(higher is better)</span></div>
            <HBars rows={vm.map((m) => ({ label: m.label, value: m.top10RevenueCapture, tone: tone(m) }))} domain={[0.7, 0.9]} format={(v) => fmt.pct(v)} height={22} />
          </div>
          <div className="callout small">
            <b>{base.mae < gb.mae ? 'Plain MAE favours the baseline' : 'GBM wins plain MAE too'}</b> ({fmt.usd(base.mae)} vs {fmt.usd(gb.mae)}): “zero” is right for most customers. Where the money is, Poisson GBM wins: {fmt.usdK(gb.valueWeightedMae)} vs {fmt.usdK(base.valueWeightedMae)} value-weighted, top-decile capture {fmt.pct(gb.top10RevenueCapture)} vs {fmt.pct(base.top10RevenueCapture)}.
          </div>
          <Expander label="Regularization and why the linear models look bad">
            <p>Linear, ridge and lasso on log spend: plain MAE {fmt.usd(Math.min(...linear.map((m) => m.mae)))}–{fmt.usd(Math.max(...linear.map((m) => m.mae)))}, value-weighted above {fmt.usdK(Math.min(...linear.map((m) => m.valueWeightedMae)))}. They rank well but over-predict totals after back-transforming a target full of zeros.</p>
            <p>The chosen model over-predicts the test-period total by {fmt.pct(gb.totalBias, 0)}, so predicted spend ranks customers; it is not a revenue forecast.</p>
          </Expander>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (customerValue)', 'data/features/customerOpportunityFrame.pkl', 'outputs/metrics/survival.json', 'reports/06_customer_value_survival.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 10 product network */
type Edge = { a: string; b: string; aName: string; bName: string; count: number; support: number; confidence: number; reverseConfidence: number | null; lift: number }
type Node = { id: string; name: string; family: number; x?: number; y?: number }
function useNetworkLayout(w: number, h: number) {
  return useMemo(() => {
    const nodes: (Node & d3.SimulationNodeDatum)[] = (R.network.nodes as Node[]).map((n) => ({ ...n }))
    const links = (R.network.edges as Edge[]).map((e) => ({ source: e.a, target: e.b, e }))
    const sim = d3.forceSimulation(nodes)
      .force('link', d3.forceLink(links).id((d) => (d as Node).id).distance(26).strength(0.9))
      .force('charge', d3.forceManyBody().strength(-34))
      .force('x', d3.forceX(w / 2).strength(0.06))
      .force('y', d3.forceY(h / 2).strength(0.09))
      .force('collide', d3.forceCollide(8))
      .stop()
    for (let i = 0; i < 320; i++) sim.tick()
    const xs = d3.extent(nodes, (n) => n.x!) as [number, number], ys = d3.extent(nodes, (n) => n.y!) as [number, number]
    const sx = d3.scaleLinear(xs, [24, w - 24]), sy = d3.scaleLinear(ys, [20, h - 20])
    const pos = new Map(nodes.map((n) => [n.id, { ...n, x: sx(n.x!), y: sy(n.y!) }]))
    return { pos, edges: R.network.edges as Edge[] }
  }, [w, h])
}
function S10({ n }: SlideProps) {
  const [ref, w] = useWidth<HTMLDivElement>(700)
  const h = Math.min(540, Math.max(300, w * 0.66))
  const { pos, edges } = useNetworkLayout(w, h)
  const [selEdge, setSelEdge] = useState<Edge>(() => (R.network.edges as Edge[]).find((e) => e.aName.includes('EGG COSY')) ?? R.network.edges[0])
  const [hover, setHover] = useState<string | null>(null)
  const [tip, setTip] = useState<TipState>(null)
  const maxLift = d3.max(edges, (e) => e.lift)!
  const lw = d3.scaleSqrt([0, maxLift], [0.6, 3.4])
  const pB = selEdge.confidence / selEdge.lift
  const baskets = R.network.basketCount
  const nodeEdges = hover ? edges.filter((e) => e.a === hover || e.b === hover) : []
  return (
    <>
      <SlideHead n={n} section="Product intelligence" title="Which products are bought together?"
        lede="Each dot is a product; each line is a pair that shares at least 30 invoices and appears in the top-500 rules by lift. Click a line to read its rule." />
      <div className="body cols-73">
        <div className="card no-swipe" ref={ref} style={{ padding: 8, position: 'relative' }} onMouseLeave={() => { setHover(null); setTip(null) }}>
          <svg width={w - 18} height={h} style={{ display: 'block' }}>
            {edges.map((e, i) => {
              const s = pos.get(e.a)!, t = pos.get(e.b)!
              const on = selEdge === e
              const touched = hover && (e.a === hover || e.b === hover)
              return (
                <g key={i} style={{ cursor: 'pointer' }} onClick={() => setSelEdge(e)}>
                  <line x1={s.x} y1={s.y} x2={t.x} y2={t.y} stroke="transparent" strokeWidth={9} />
                  <motion.line x1={s.x} y1={s.y} x2={t.x} y2={t.y} stroke={on ? 'var(--orange)' : touched ? 'var(--blue)' : '#b9b4a6'} strokeWidth={on ? 3.4 : lw(e.lift)}
                    initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: on || touched ? 1 : 0.6 }} transition={{ duration: 0.6, delay: 0.2 + (i % 40) * 0.01 }} />
                </g>
              )
            })}
            {[...pos.values()].map((p, i) => {
              const on = selEdge.a === p.id || selEdge.b === p.id
              return (
                <motion.circle key={p.id} cx={p.x} cy={p.y} r={on ? 7 : 5} fill={on ? 'var(--orange)' : hover === p.id ? 'var(--blue)' : '#3e6e98'} stroke="#fff" strokeWidth={1.5}
                  initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 0.1 + (i % 50) * 0.008 }} style={{ cursor: 'pointer' }}
                  onMouseMove={(ev) => { setHover(p.id); const b = (ev.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect(); setTip({ x: ev.clientX - b.left, y: ev.clientY - b.top, html: <><b>{titleCase(p.name)}</b><br />{nodeEdges.length || edges.filter((e) => e.a === p.id || e.b === p.id).length} strong pairs</> }) }} />
              )
            })}
            {[selEdge.a, selEdge.b].map((id, k) => { const p = pos.get(id)!; const other = pos.get(k ? selEdge.a : selEdge.b)!; const below = k === 1 ? p.y >= other.y : p.y > other.y; return (
              <text key={id} x={p.x + 10} y={below ? p.y + 18 : p.y - 10} fontSize={11.5} fontWeight={600} fill="var(--ink)" style={{ paintOrder: 'stroke', stroke: '#fff', strokeWidth: 3 }}>{titleCase(p.name).slice(0, 34)}</text>) })}
          </svg>
          <Tip tip={tip} />
          <div className="xsmall muted" style={{ padding: '0 8px 4px' }}>{R.network.note} Clusters are mostly the same design in different colours or sizes (herb markers, children’s tableware, storage boxes). Line width = lift.</div>
        </div>
        <div className="stack">
          <motion.div key={selEdge.a + selEdge.b} className="card" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><span className="kicker">Selected rule</span><Tag kind="historical" /></div>
            <div style={{ fontWeight: 650, margin: '6px 0 2px' }}>{titleCase(selEdge.aName)}</div>
            <div className="small muted">→ {titleCase(selEdge.bName)}</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginTop: 12 }}>
              <Stat value={fmt.pct(selEdge.support, 2)} label={`support: ${selEdge.count} of ${fmt.int(baskets)} baskets`} />
              <Stat value={fmt.pct(selEdge.confidence, 0)} label="confidence A → B" />
              <Stat value={selEdge.lift.toFixed(0)} label="lift" accent />
            </div>
          </motion.div>
          <div className="card sunk small">
            <h3>Reading lift, with this rule</h3>
            {[{ l: 'P(B): any basket', v: pB, c: 'var(--baseline)' }, { l: 'P(B | A): baskets with A', v: selEdge.confidence, c: 'var(--orange)' }].map((r) => (
              <div key={r.l} style={{ margin: '6px 0' }}>
                <div className="xsmall" style={{ display: 'flex', justifyContent: 'space-between' }}><span>{r.l}</span><b className="num">{fmt.pct(r.v, r.v < 0.1 ? 2 : 0)}</b></div>
                <div style={{ height: 10, background: 'var(--surface)', borderRadius: 4 }}><motion.div key={selEdge.a + r.l} initial={{ width: 0 }} animate={{ width: `${Math.max(0.6, r.v * 100)}%` }} style={{ height: '100%', background: r.c, borderRadius: 4 }} /></div>
              </div>
            ))}
            <p style={{ marginTop: 6 }}>Lift = ratio of the two bars ≈ <b>{selEdge.lift.toFixed(0)}×</b>; 1 means independent.</p>
          </div>
          <div className="callout small"><b>Association, not causation.</b> A rule says the items travel together; it doesn’t say offering one causes a purchase of the other, and colour variants may even cannibalize each other.</div>
        </div>
      </div>
      <Sources files={['outputs/tables/rec_association_rules_top500.csv', 'outputs/metrics/edaProducts.json', 'reports/07_product_intelligence.md']} tags={['historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ 11 recommendation jump */
function RecArchitecture({ step }: { step: number }) {
  const gens = ['Popularity', 'Association rules', 'Item-item CF', 'SVD factors']
  return (
    <svg viewBox="0 0 560 210" style={{ width: '100%', height: 'auto' }} role="img" aria-label="Four candidate generators feed a candidate pool, which a gradient-boosted reranker scores into a top 10">
      {gens.map((g, i) => (
        <g key={g}>
          <rect x={4} y={14 + i * 46} width={130} height={34} rx={8} fill="var(--blue-soft)" stroke="var(--blue)" />
          <text x={69} y={35 + i * 46} textAnchor="middle" fontSize={12} fill="var(--ink)">{g}</text>
          <path id={`rp${i}`} d={`M134 ${31 + i * 46} C 180 ${31 + i * 46}, 186 105, 216 105`} fill="none" stroke="var(--rule-strong)" />
          {step >= 6 && <circle r={3} fill="var(--blue)"><animateMotion dur="2.4s" begin={`${i * 0.3}s`} repeatCount="indefinite"><mpath href={`#rp${i}`} /></animateMotion></circle>}
        </g>
      ))}
      <rect x={216} y={78} width={130} height={54} rx={10} fill="var(--surface)" stroke="var(--ink-muted)" />
      <text x={281} y={101} textAnchor="middle" fontSize={12} fontWeight={600}>Candidate pool</text>
      <text x={281} y={118} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">new-to-customer only</text>
      <path id="rpx" d="M346 105 L 384 105" stroke="var(--rule-strong)" />
      <rect x={384} y={72} width={100} height={66} rx={10} fill={step >= 5 ? 'var(--orange)' : 'var(--sunken)'} style={{ transition: 'fill .4s' }} />
      <text x={434} y={100} textAnchor="middle" fontSize={12} fontWeight={650} fill={step >= 5 ? '#fff' : 'var(--ink)'}>GBM reranker</text>
      <text x={434} y={117} textAnchor="middle" fontSize={10.5} fill={step >= 5 ? '#fff' : 'var(--ink-muted)'}>scores each pair</text>
      {step >= 6 && <circle r={3.5} fill="var(--orange)"><animateMotion dur="1.4s" repeatCount="indefinite"><mpath href="#rpx" /></animateMotion></circle>}
      <path d="M484 105 L 512 105" stroke="var(--rule-strong)" />
      <rect x={512} y={86} width={44} height={38} rx={8} fill="var(--ink)" />
      <text x={534} y={110} textAnchor="middle" fontSize={11.5} fontWeight={700} fill="#fff">Top 10</text>
      <text x={281} y={160} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">pool contains {fmt.pct(R.recs.candidateRecall)} of future new purchases</text>
      <text x={281} y={174} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">(the reranker’s ceiling)</text>
      <text x={434} y={44} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">features: items owned, SVD score,</text>
      <text x={434} y={58} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">popularity, rule lift, item trend…</text>
    </svg>
  )
}
function S11({ step, n }: SlideProps) {
  type M = { method: string; label: string; hitRateAt10: number; hitRateAt10CiLow: number; hitRateAt10CiHigh: number; ndcgAt10: number }
  const models = R.recs.models as M[]
  const rows = models.map((m) => ({ label: m.label.replace(' (untrained hybrid)', '').replace('Matrix factorization (SVD)', 'SVD (matrix factorization)').replace('Learned reranker (GBM)', 'Learned reranker'),
    value: m.hitRateAt10, lo: m.hitRateAt10CiLow, hi: m.hitRateAt10CiHigh,
    tone: (m.method === 'reranker' ? 'hl' : m.method === 'popularity' ? 'base' : undefined) as 'hl' | 'base' | undefined,
    note: `NDCG@10 ${m.ndcgAt10.toFixed(3)}` }))
  const cur = models[Math.min(step, models.length - 1)]
  const pop = models.find((m) => m.method === 'popularity')!, rr = models.find((m) => m.method === 'reranker')!
  return (
    <>
      <SlideHead n={n} section="Recommendations" title="From a bestseller list to personal recommendations"
        lede="Task: recommend 10 products each customer has never bought, using history before 1 Sep 2011, and check against what they actually added from Sep to Dec 2011." />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Hit Rate@10 on future new-product purchases</h3><Tag kind="test" />
          </div>
          <HBars rows={rows} reveal={step + 1} domain={[0, 0.55]} format={(v) => fmt.pct(v)} height={34} />
          <div className="row" style={{ alignItems: 'flex-end', gap: 28 }}>
            <div className="stat"><div className="v" style={{ color: 'var(--baseline)' }}>{fmt.pct(pop.hitRateAt10)}</div><div className="l">popularity</div></div>
            <div style={{ fontSize: 28, color: 'var(--orange)' }}>→</div>
            <motion.div className="stat accent" animate={{ opacity: step >= 5 ? 1 : 0.2 }}><div className="v">{fmt.pct(rr.hitRateAt10)}</div><div className="l">learned reranker</div></motion.div>
            <div className="small muted grow">NDCG@10 {pop.ndcgAt10.toFixed(3)} → {rr.ndcgAt10.toFixed(3)} · 95% bootstrap intervals over {fmt.int(R.recs.customersWithNewPurchases)} customers.</div>
          </div>
          <div className="callout blue small">
            <b>Hit Rate@10</b> = share of customers with <i>at least one</i> of 10 suggestions among their later new purchases. Not a conversion rate: one suggestion lands {fmt.pct(R.recs.models.find((m: { method: string }) => m.method === 'reranker').precisionAt10, 1)} of the time.
          </div>
        </div>
        <div className="stack">
          <div className="card">
            <h3>Candidate generation, then reranking</h3>
            <RecArchitecture step={step} />
          </div>
          <motion.div key={cur.method} className="card sunk small" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <b>{cur.label}.</b>{' '}
            {{
              popularity: 'Recommend what most customers bought recently. Same list for everyone: the baseline any shop already has.',
              associationRules: 'For each product the customer owns, suggest its highest-confidence partner. Gives a readable “because you bought…” reason.',
              itemCF: 'Item-item collaborative filtering: products are similar if the same customers buy them (cosine similarity of purchase vectors).',
              matrixFactorization: 'Truncated SVD compresses the customer × product matrix into 64 latent “taste” factors, so it can link products no single customer bought together.',
              rankFusion: 'Average the ranks from the four lists with no training. Already beats each one alone.',
              reranker: 'A gradient-boosted classifier trained on Jun–Sep 2011 outcomes learns how to weigh the four signals plus customer and item context.',
            }[cur.method]}
          </motion.div>
          <p className="xsmall muted">Cold start: {fmt.int(R.recs.coldStart.newCustomers)} brand-new customers get the popularity list (hit rate {fmt.pct(R.recs.coldStart.hitRateAt10)}).</p>
        </div>
      </div>
      <Sources files={['outputs/api/performance.json (recommendations)', 'outputs/tables/rec_model_comparison.csv', 'reports/07_product_intelligence.md']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ 12 map */
type MapMetric = 'revenue' | 'customers' | 'repeatRate' | 'marketScore' | 'forecastNextQuarter'
const NAME_FIX: Record<string, string> = { 'Hong Kong SAR, China': 'Hong Kong', 'Korea, Rep.': 'South Korea', 'United States': 'United States of America', Czechia: 'Czechia' }
function WorldMap({ metric, sel, setSel, scope }: { metric: MapMetric; sel: string; setSel: (c: string) => void; scope: 'europe' | 'world' }) {
  const [ref, w] = useWidth<HTMLDivElement>(700)
  const [tip, setTip] = useState<TipState>(null)
  const h = Math.min(500, Math.max(300, w * 0.68))
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const countries = useMemo(() => (feature(world as any, (world as any).objects.countries) as any).features as GeoJSON.Feature[], [])
  const byName = useMemo(() => new Map(markets.map((m) => [NAME_FIX[m.countryName] ?? m.countryName, m])), [])
  const projection = useMemo(() => {
    const p = d3.geoNaturalEarth1()
    if (scope === 'europe') p.fitExtent([[10, 10], [w - 10, h - 10]], { type: 'MultiPoint', coordinates: [[-11, 35], [32, 35], [-11, 66], [32, 66]] } as GeoJSON.MultiPoint)
    else p.fitExtent([[10, 10], [w - 10, h - 10]], { type: 'Sphere' } as d3.GeoPermissibleObjects)
    return p
  }, [w, h, scope])
  const path = d3.geoPath(projection)
  const vals = markets.filter((m) => m.countryCode !== 'GBR').map((m) => m[metric] as number | null).filter((v): v is number => v !== null)
  const color = metric === 'repeatRate'
    ? d3.scaleSequential([0.3, 1], d3.interpolateRgb('#e3ecf5', '#1f4b72'))
    : metric === 'marketScore' ? d3.scaleSequential([0, 100], d3.interpolateRgb('#e3ecf5', '#1f4b72'))
    : d3.scaleSequentialLog([Math.max(1, d3.min(vals)!), d3.max(vals)!], d3.interpolateRgb('#e3ecf5', '#1f4b72'))
  const fmtM = (m: Market) => {
    const v = m[metric] as number | null
    if (v === null) return 'n/a'
    return metric === 'repeatRate' ? fmt.pct(v, 0) : metric === 'customers' ? fmt.int(v) : metric === 'marketScore' ? v.toFixed(1) : fmt.usdK(v)
  }
  return (
    <div className="chartbox no-swipe" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h} style={{ display: 'block', background: '#eef2f5', borderRadius: 10 }}>
        {countries.map((f, i) => {
          const m = byName.get((f.properties as { name: string }).name)
          const v = m ? (m[metric] as number | null) : null
          const isUk = m?.countryCode === 'GBR'
          const fill = !m ? '#f7f6f2' : isUk ? '#cfd6cf' : v === null ? '#ece9e0' : color(v)
          const on = m?.countryCode === sel
          return (
            <path key={i} d={path(f) ?? ''} fill={fill} stroke={on ? 'var(--orange)' : '#c9c4b6'} strokeWidth={on ? 2.4 : 0.5}
              style={{ cursor: m ? 'pointer' : 'default' }}
              onClick={() => m && m.countryCode !== 'GBR' && setSel(m.countryCode)}
              onMouseMove={(e) => { if (!m) { setTip(null); return } const b = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect(); setTip({ x: e.clientX - b.left, y: e.clientY - b.top, html: <><b>{m.countryName}</b>{isUk && ' (home market, not scored)'}<br />{fmtM(m)}<br />{fmt.int(m.customers)} customers · {fmt.usdK(m.revenue)} revenue</> }) }} />
          )
        })}
        {markets.filter((m) => m.geometry && m.countryCode !== 'GBR' && (scope === 'world' || ['CHI', 'MLT', 'CYP'].includes(m.countryCode))).map((m) => {
          const [x, y] = projection(m.geometry!) ?? [0, 0]
          if (scope === 'world' && !['CHI', 'MLT', 'SGP', 'HKG', 'BHR', 'BMU', 'CYP', 'LBN', 'ISR'].includes(m.countryCode)) return null
          const v = m[metric] as number | null
          return <circle key={m.countryCode} cx={x} cy={y} r={4} fill={v === null ? '#ccc' : color(v)} stroke={m.countryCode === sel ? 'var(--orange)' : '#fff'} strokeWidth={m.countryCode === sel ? 2.5 : 1}
            style={{ cursor: 'pointer' }} onClick={() => setSel(m.countryCode)} />
        })}
      </svg>
      <Tip tip={tip} />
      <div className="row xsmall muted" style={{ marginTop: 6 }}>
        <span style={{ width: 120, height: 8, borderRadius: 4, background: 'linear-gradient(90deg,#e3ecf5,#1f4b72)', display: 'inline-block' }} />
        <span>{metric === 'repeatRate' ? '30% → 100%' : metric === 'marketScore' ? '0 → 100' : 'low → high (log scale)'}</span>
        <span>· UK shaded grey: the home market is the reference, not scored · small markets drawn as dots</span>
      </div>
    </div>
  )
}
function ForecastBar({ m }: { m: Market }) {
  if (!m.forecastNextQuarter || !m.forecastInterval) return null
  const [lo, hi] = m.forecastInterval
  const max = hi * 1.05
  const x = (v: number) => `${(v / max) * 100}%`
  return (
    <div style={{ position: 'relative', height: 54, marginTop: 6 }}>
      <div style={{ position: 'absolute', left: x(lo), width: `calc(${x(hi)} - ${x(lo)})`, top: 14, height: 12, background: 'var(--orange-soft)', border: '1px solid #efc4ad', borderRadius: 6 }} />
      <div style={{ position: 'absolute', left: x(m.forecastNextQuarter), top: 9, width: 3, height: 22, background: 'var(--orange)', borderRadius: 2 }} />
      {m.sameSeasonLastYear !== null && <div title="same season last year" style={{ position: 'absolute', left: `calc(${x(m.sameSeasonLastYear)} - 5px)`, top: 15, width: 10, height: 10, borderRadius: 5, background: 'var(--blue)' }} />}
      <div className="xsmall num" style={{ position: 'absolute', left: 0, top: 34 }}>$0</div>
      <div className="xsmall num" style={{ position: 'absolute', right: 0, top: 34 }}>{fmt.usdK(hi)}</div>
    </div>
  )
}
function S12({ n }: SlideProps) {
  const [sel, setSel] = useState('CHE')
  const [metric, setMetric] = useState<MapMetric>('marketScore')
  const [scope, setScope] = useState<'europe' | 'world'>('europe')
  const m = markets.find((x) => x.countryCode === sel)!
  const tail = (R.fx.tailwinds as { iso3: string; currency: string; poundChangePct: number }[]).find((x) => x.iso3 === sel)
  return (
    <>
      <SlideHead n={n} section="Geographic intelligence" title="Where could the business grow?"
        lede="Country is the only location in the data, so every geographic result is country-level. Click a market, or jump to the four the brief asked about." />
      <div className="body cols-73">
        <div className="card stack" style={{ padding: 12 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <Seg value={metric} onChange={setMetric} options={[{ v: 'marketScore', l: 'Market score' }, { v: 'revenue', l: 'Revenue' }, { v: 'customers', l: 'Customers' }, { v: 'repeatRate', l: 'Repeat rate' }, { v: 'forecastNextQuarter', l: 'Forecast' }]} />
            <Seg value={scope} onChange={setScope} options={[{ v: 'europe', l: 'Europe' }, { v: 'world', l: 'World' }]} />
          </div>
          <WorldMap metric={metric} sel={sel} setSel={setSel} scope={scope} />
        </div>
        <div className="stack">
          <div className="row" style={{ gap: 6 }}>
            {['DEU', 'FRA', 'NLD', 'CHE'].map((c) => <button key={c} className={`chip ${sel === c ? 'on' : ''}`} onClick={() => setSel(c)}>{markets.find((x) => x.countryCode === c)!.countryName}</button>)}
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={sel} className="card" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ fontSize: '1.3em', fontFamily: 'var(--font-display)', fontWeight: 500 }}>{m.countryName}</h3>
                {m.marketScore !== null && <span className="num" style={{ fontWeight: 700, color: 'var(--orange)' }}>score {m.marketScore.toFixed(1)}</span>}
              </div>
              <div className="xsmall muted">{m.marketCluster ?? 'not clustered'} · data quality: {m.dataQuality}</div>
              <div className="row" style={{ marginTop: 6 }}><Tag kind="historical" label="Historical 2009–2011" /></div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 10, marginTop: 10 }}>
                <Stat value={fmt.usdK(m.revenue)} label="revenue" />
                <Stat value={fmt.int(m.customers)} label="customers" />
                <Stat value={fmt.usd(m.avgOrderValue)} label="avg order" />
              </div>
              <div className="small" style={{ marginTop: 10 }}>Repeat rate <b>{fmt.pct(m.repeatRate, 0)}</b>{m.repeatRateInterval && <span className="muted"> (95% interval {fmt.pct(m.repeatRateInterval[0], 0)}–{fmt.pct(m.repeatRateInterval[1], 0)})</span>}</div>
              <div className="small muted">Leads with: {m.topCategories.slice(0, 3).map((c) => categoryLabel(c.category)).join(', ')}</div>
              {m.forecastNextQuarter && (<>
                <div className="hr" style={{ margin: '8px 0' }} />
                <div className="row" style={{ justifyContent: 'space-between' }}><span className="small" style={{ fontWeight: 600 }}>Forecast, Dec 2011 – Feb 2012</span><Tag kind="prediction" /></div>
                <div className="small"><b style={{ color: 'var(--orange)' }}>{fmt.usd(m.forecastNextQuarter)}</b> <span className="muted">80% range {fmt.usd(m.forecastInterval![0])}–{fmt.usd(m.forecastInterval![1])} · <span style={{ color: 'var(--blue)' }}>●</span> same season last year {fmt.usd(m.sameSeasonLastYear ?? 0)}</span></div>
                <ForecastBar m={m} />
              </>)}
              <div className="xsmall muted">Context (2010): GDP per capita ${fmt.int(m.context.gdpPerCapitaUsd2010 ?? 0)} · {fmt.int(m.context.distanceFromUkKm ?? 0)} km from UK{tail && <> · <b style={{ color: tail.poundChangePct < 0 ? 'var(--blue)' : 'var(--orange)' }}>£ {tail.poundChangePct > 0 ? '+' : ''}{tail.poundChangePct.toFixed(1)}% in {tail.currency}</b> (Sep–Nov 2011)</>}</div>
            </motion.div>
          </AnimatePresence>
          <Expander label="How the market score is built">
            <p>Weighted percentiles: forecast revenue 35%, growth 20%, repeat rate 20% (shrunk toward 0.7 with 10 pseudo-customers so tiny markets can’t score 100%), customer base 15%, economic context 10%. A ranking index, not a probability.</p>
            <p>Forecast model: random forest on the country-quarter panel (+ Comtrade), 80% interval from test residuals. Intervals are wide because a few importers drive each market.</p>
          </Expander>
        </div>
      </div>
      <Sources files={['outputs/api/markets.json', 'data/features/marketScores.pkl', 'outputs/metrics/enrichmentFx.json', 'outputs/tables/geo_forecast_next_quarter.csv', 'reports/08_geographic_market_analysis.md']} />
    </>
  )
}

const CA = R.customers.active as Cust, CB = R.customers.quiet as Cust
type VM = { model: string; mae: number; valueWeightedMae: number; top10RevenueCapture: number }
const VB = (R.value.models as VM[]).find((m) => m.model === 'historicalBaseline')!, VG = (R.value.models as VM[]).find((m) => m.model === 'gradientBoosting')!
const REC = (m: string) => (R.recs.models as { method: string; hitRateAt10: number; precisionAt10: number }[]).find((x) => x.method === m)!
const MK = (c: string) => markets.find((m) => m.countryCode === c)!

export const slides9to12: SlideDef[] = [
  {
    id: 'value', title: 'Estimating future customer value', section: 'Predictive', theme: 'light', steps: 3, Component: S9,
    sources: ['outputs/api/performance.json', 'outputs/tables/value_model_comparison.csv', 'data_samples/customer_opportunity_frame_sample.csv', 'outputs/metrics/survival.json'],
    notes: [
      `Knowing who will order is half the story; the other half is how much. The target here is US dollars spent in the next 90 days, and it's zero if they don't order.`,
      `These are two real customers from the scored base. The left one has ordered ${CA.frequency} times and last ordered ${Math.round(CA.recency)} days ago; the model expects about ${fmt.usd(CA.predictedSpend)} next quarter. The right one has ${CB.frequency} orders but went silent ${Math.round(CB.recency)} days ago; the model expects about ${fmt.usd(CB.predictedSpend)}. Lifetime value alone wouldn't separate them like that.`,
      `(Advance) This is where I want to be careful. On plain MAE, the naive baseline (just repeat last quarter's spend) scores ${fmt.usd(VB.mae)} against ${fmt.usd(VG.mae)} for gradient boosting. Most customers spend nothing in a quarter, and the baseline gets all those zeros right.`,
      `But a business cares about getting the big accounts right. Value-weighted MAE, which weights errors by actual spend, drops from ${fmt.usd(VB.valueWeightedMae)} to ${fmt.usd(VG.valueWeightedMae)} with Poisson gradient boosting, and its predicted top 10% holds ${fmt.pct(VG.top10RevenueCapture, 0)} of the revenue an oracle top 10% would, versus ${fmt.pct(VB.top10RevenueCapture, 0)}. So I picked the model by value-weighted error, and I documented that choice.`,
      `(Advance) Survival analysis looks at time to a second order. Customers who never reorder within the data are censored, not counted as lost. ${fmt.pct(R.survival.within90, 0)} of new customers come back within 90 days, and the median is ${R.survival.medianDays} days. A bigger first order means a faster return. The Cox model's holdout concordance is only ${R.survival.holdoutConcordance.toFixed(2)}, though, so first-order information is a weak early signal.`,
    ],
  },
  {
    id: 'network', title: 'Understanding product relationships', section: 'Products', theme: 'light', steps: 1, Component: S10,
    sources: ['outputs/tables/rec_association_rules_top500.csv', 'outputs/metrics/edaProducts.json', 'reports/07_product_intelligence.md'],
    notes: [
      'Now products. This network is built from the actual association rules: each dot is a product and each line is a pair that shared at least 30 invoices.',
      'The clusters are very telling: they\'re mostly the same design in a different colour or size. The big one is herb markers: rosemary, thyme, basil, mint. People buy the set.',
      'Three numbers describe a rule. Support is how common the pair is. Confidence is the probability of B given A. Lift compares that confidence to how common B is anyway; the two bars on the right show exactly that ratio for the selected rule. Lift of 1 means the items are independent.',
      'Those lifts are extreme because they\'re matching sets: the same design in another colour or size.',
      'And the caveat: this is association, not causation. It tells us what travels together, not that recommending one causes a sale. That\'s why the next slide tests recommendations on future purchases.',
    ],
  },
  {
    id: 'recommendation', title: 'The product recommendation jump', section: 'Products', theme: 'light', steps: 7, Component: S11,
    sources: ['outputs/api/performance.json', 'outputs/tables/rec_model_comparison.csv', 'outputs/tables/rec_reranker_importance.csv'],
    notes: [
      'This is my favourite result. The test: for each customer, recommend ten products they have never bought, using only history before September 2011, then check what new products they actually bought from September to December.',
      `The baseline is the bestseller list, same for everyone: ${fmt.pct(REC('popularity').hitRateAt10)} hit rate. (Advance through the bars.) Association rules, item-item collaborative filtering, SVD, and a simple rank fusion of all four each improve on it.`,
      `(Advance) Then the learned reranker. It's a gradient-boosted classifier that takes candidates from all four generators and learns how to weigh them using customer and item context. It reaches ${fmt.pct(REC('reranker').hitRateAt10)}, and the confidence intervals don't overlap with popularity.`,
      `I want to be precise about the metric. Hit rate at 10 means at least one of the ten suggestions was among the new products the customer actually bought later. It is not a conversion rate. Precision at 10 is about ${fmt.pct(REC('reranker').precisionAt10, 0)}, so any single suggestion lands much less often.`,
      `(Advance) The architecture is candidate generation then reranking, which is how large recommenders usually work. One limitation shows up on the diagram: the candidate pool only contains about ${fmt.pct(R.recs.candidateRecall, 0)} of future new purchases, so that's the ceiling for any reranker.`,
    ],
  },
  {
    id: 'markets', title: 'Global market intelligence', section: 'Geography', theme: 'light', steps: 1, Component: S12,
    sources: ['outputs/api/markets.json', 'data_samples/market_scores_full.csv', 'outputs/tables/geo_forecast_next_quarter.csv'],
    notes: [
      'Now geography. The data only records a customer\'s country, so this is all country-level, and it\'s all historical, 2009 to 2011.',
      'The map defaults to the market score. The UK is grey because it\'s the home market and the reference point, not something we score. You can switch to revenue, customers, repeat rate, or the forecast.',
      `Let me click through the four markets. Germany: ${MK('DEU').customers} customers, ${fmt.pct(MK('DEU').repeatRate, 0)} repeat rate, forecast around ${fmt.usdK(MK('DEU').forecastNextQuarter ?? 0)} next quarter. France: ${MK('FRA').customers} customers. The Netherlands has only ${MK('NLD').customers} customers but very large orders, about ${fmt.usd(MK('NLD').avgOrderValue)} on average, so it's concentrated in a few importers.`,
      `Switzerland scores ${MK('CHE').marketScore?.toFixed(1)}. It has ${MK('CHE').customers} customers, ${fmt.pct(MK('CHE').repeatRate, 0)} of them ordered more than once, and a forecast of ${fmt.usd(MK('CHE').forecastNextQuarter ?? 0)} against ${fmt.usd(MK('CHE').sameSeasonLastYear ?? 0)} in the same season last year. The card also shows the pound's recent move in francs, from the enrichment layer.`,
      `Look at the forecast range, though: ${fmt.usdK(MK('CHE').forecastInterval?.[0] ?? 0)} to ${fmt.usdK(MK('CHE').forecastInterval?.[1] ?? 0)}. Small markets swing with single accounts. So the business message is "investigate Switzerland", not "Switzerland will make exactly this much". The 80% interval is what should drive that decision.`,
    ],
  },
]
