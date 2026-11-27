import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { R, fmt } from '../data'
import { SlideHead, Sources, Tag, Seg, HBars, Expander, useWidth } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

/* ------------------------------------------------------------------ 13 ablation */
type Abl = { label: string; maeLog: number; ciLow: number; ciHigh: number; diff: number | null; diffLow: number | null; diffHigh: number | null; p: number | null }
const FAMILIES = [
  { v: 'Random forest', l: 'Random forest' }, { v: 'GAM (splines)', l: 'GAM' }, { v: 'Ridge', l: 'Ridge' }, { v: 'Lasso', l: 'Lasso' }, { v: 'Multiple regression', l: 'OLS' },
]
const SETS = ['Transactions only', '+ World Bank', '+ UN Comtrade', 'Combined']
function Forest({ rows, dark }: { rows: { label: string; d: number; lo: number; hi: number; p: number | null; best?: boolean }[]; dark?: boolean }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const lab = Math.min(150, w * 0.32)
  const ext = Math.max(0.1, ...rows.map((r) => Math.max(Math.abs(r.lo), Math.abs(r.hi)))) * 1.1
  const lo = -ext, hi = ext
  const x = (v: number) => lab + ((v - lo) / (hi - lo)) * (w - lab - 120)
  return (
    <div ref={ref}>
      <svg width={w} height={rows.length * 34 + 30}>
        <line x1={x(0)} x2={x(0)} y1={0} y2={rows.length * 34 + 6} stroke="var(--ink)" strokeWidth={1.2} />
        <text x={x(0)} y={rows.length * 34 + 22} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">0 = no change</text>
        <text x={x(lo)} y={rows.length * 34 + 22} fontSize={10.5} fill="var(--green)">← lower error</text>
        <text x={x(hi)} y={rows.length * 34 + 22} textAnchor="end" fontSize={10.5} fill="var(--red)">higher error →</text>
        {rows.map((r, i) => {
          const y = i * 34 + 16
          const sig = r.hi < 0 || r.lo > 0
          return (
            <motion.g key={r.label} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.15 * i }}>
              <text x={lab - 8} y={y + 4} textAnchor="end" fontSize={12.5} fontWeight={r.best ? 650 : 450} fill={dark ? 'var(--night-ink)' : 'var(--ink)'}>{r.label}</text>
              <line x1={x(r.lo)} x2={x(r.hi)} y1={y} y2={y} stroke={r.best ? 'var(--orange)' : 'var(--blue)'} strokeWidth={2.4} />
              <circle cx={x(r.d)} cy={y} r={6} fill={r.best ? 'var(--orange)' : 'var(--blue)'} stroke="#fff" strokeWidth={2} />
              <text x={w - 112} y={y + 4} fontSize={11} className="num" fill={sig ? (r.d > 0 ? 'var(--red)' : 'var(--green)') : 'var(--ink-muted)'}>
                {r.d > 0 ? '+' : ''}{r.d.toFixed(3)}{r.p !== null ? ` p=${r.p.toFixed(2)}` : ''}
              </text>
            </motion.g>
          )
        })}
      </svg>
    </div>
  )
}
function S13({ step, n }: SlideProps) {
  const [fam, setFam] = useState('Random forest')
  const all = R.marketAblation as Abl[]
  const naive = all.find((a) => a.label.startsWith('Historical baseline'))!
  const fr = SETS.map((s) => all.find((a) => a.label === `${s} · ${fam}`)!).filter(Boolean)
  const best = fr.reduce((a, b) => (a.maeLog < b.maeLog ? a : b))
  const cust = (R.customerAblation as { experiment: string; task: string; model: string; prAuc: number | null; delta: number | null; deltaLow: number | null; deltaHigh: number | null; p: number | null }[])
    .filter((c) => c.task === 'repeatPurchase' && c.model === 'gradientBoosting')
  return (
    <>
      <SlideHead n={n} section="External-data ablation" title="Did more data improve predictions?"
        lede="Same task, same split, same model families. Only the feature set changes. If World Bank or Comtrade information helps, the error should drop by more than noise." />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Country demand: next-quarter log-revenue error</h3><Tag kind="test" label="test: last 2 quarters, 48 country-quarters" />
          </div>
          <Seg value={fam} onChange={setFam} options={FAMILIES} />
          <HBars key={fam} domain={[0, 1.6]} format={(v) => v.toFixed(3)} height={32} refLine={naive.maeLog} refLabel={`seasonal naive ${naive.maeLog.toFixed(3)}`}
            rows={fr.map((r) => ({ label: r.label.split(' · ')[0], value: r.maeLog, lo: r.ciLow, hi: r.ciHigh, tone: r === best ? 'hl' : r.label.startsWith('Transactions') ? 'base' : undefined }))} />
          <div className="small" style={{ fontWeight: 600 }}>Difference from transactions-only (bootstrap 95% CI)</div>
          <Forest rows={fr.filter((r) => !r.label.startsWith('Transactions')).map((r) => ({ label: r.label.split(' · ')[0], d: r.diff!, lo: r.diffLow!, hi: r.diffHigh!, p: r.p, best: r === best }))} />
          {fam === 'Random forest' && (
            <div className="callout small"><b>Comtrade + random forest is the lowest error observed: 1.120 vs 1.153.</b> But the difference, −0.033, has a 95% interval of −0.076 to +0.005 that includes zero (Wilcoxon p = 0.10). Not statistically conclusive.</div>
          )}
        </div>
        <div className="stack">
          <div className="card" style={{ opacity: step >= 1 ? 1 : 0.25, transition: 'opacity .4s' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Customer level: repeat-purchase PR-AUC</h3><Tag kind="test" /></div>
            <p className="xsmall muted">Gradient boosting, experiments A → D, each adding one block</p>
            <table className="t" style={{ marginTop: 6 }}>
              <thead><tr><th>Exp.</th><th>Adds</th><th className="r">PR-AUC</th><th className="r">Δ vs previous (95% CI)</th></tr></thead>
              <tbody>
                {cust.map((c) => (
                  <tr key={c.experiment} className={c.experiment === 'B' ? 'hl' : ''}>
                    <td className="num">{c.experiment}</td>
                    <td>{({ A: 'RFM only', B: '+ behaviour', C: '+ World Bank', D: '+ Comtrade' } as Record<string, string>)[c.experiment]}</td>
                    <td className="r num">{c.prAuc!.toFixed(3)}</td>
                    <td className="r num">{c.delta === null ? '—' : <span style={{ color: c.deltaLow! > 0 ? 'var(--green)' : 'var(--ink-muted)' }}>{c.delta > 0 ? '+' : ''}{c.delta.toFixed(4)} ({c.deltaLow!.toFixed(4)}, {c.deltaHigh!.toFixed(4)})</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="xsmall muted" style={{ marginTop: 6 }}>Behaviour adds +0.025. Country context subtracts a little; for 90-day value, World Bank features raise error (MAE £378 → £417).</p>
          </div>
          <AnimatePresence>{step >= 2 && (
            <motion.div className="card sunk small" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <h3>Why extra variables failed to help</h3>
              <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                <li>85% of revenue is UK: for most customers the external features are the same constant.</li>
                <li>Indicators are annual and national; they barely move over two years.</li>
                <li>A customer’s own history already reveals what its market implies.</li>
                <li>Only 24 export countries: more columns add variance faster than signal.</li>
              </ul>
            </motion.div>
          )}</AnimatePresence>
          {step >= 2 && (
            <motion.div className="callout" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3 }} style={{ fontSize: '1.08em' }}>
              <b>More data is useful only when it adds reliable predictive information.</b> The engine keeps external indicators as labelled context and weights them at 10% of the market score.
            </motion.div>
          )}
          <Expander label="What is an ablation study?">
            <p>Add or remove one block of inputs while holding everything else fixed (data, split, models, tuning), then compare with uncertainty intervals. It isolates what that block contributes, rather than crediting it for the whole model.</p>
          </Expander>
        </div>
      </div>
      <Sources files={['outputs/tables/geo_external_ablation.csv', 'outputs/tables/exp_customer_ablation.csv', 'reports/09_external_data_ablation.md']} />
    </>
  )
}

/* ------------------------------------------------------------------ 14 architecture */
const STAGES = [
  { t: 'Clean transactions', d: `${fmt.int(R.kpis.salesLines)} sales lines, ${fmt.int(R.kpis.returnLines)} returns, ${fmt.int(R.kpis.orders)} orders after 10 logged rules and 21 checks.` },
  { t: 'Customer features', d: '30 leakage-safe columns per monthly snapshot: RFM, order rhythm, basket, product mix, returns, seasonality.' },
  { t: 'Product associations', d: 'Exact pair counts from a sparse invoice × product matrix; rules need ≥ 30 shared baskets.' },
  { t: 'Geographic features', d: 'Country-quarter panel for 24 export markets with lagged World Bank and Comtrade context.' },
  { t: 'Trained models', d: 'Gradient boosting (repeat purchase), Poisson GBM (value), GBM reranker (cross-sell), random forest (demand). Each beat its baseline on held-out data.' },
  { t: 'Predictions', d: 'P(order in 60 days), 90-day spend with an empirical 80% range, top-10 new products, next-quarter country demand with an 80% range.' },
  { t: 'Ranking', d: 'Percentile-normalized components combined with documented weights into a 0–100 priority index within each opportunity type.' },
  { t: 'Evidence & confidence', d: 'Evidence items with sources; HIGH / MEDIUM / LOW / EMERGING from weighted factors (history, recency, certainty, sample size).' },
  { t: 'Business recommendation', d: '674 opportunities, each with explanation, predicted outcome, uncertainty, limitations, and a suggested action.' },
]
function ConfidenceMix() {
  const cc = R.engine.confidenceCounts as Record<string, number>
  const order = ['HIGH', 'MEDIUM', 'LOW', 'EMERGING']
  const col: Record<string, string> = { HIGH: '#7ccaa1', MEDIUM: '#e7b764', LOW: '#f0877e', EMERGING: 'var(--blue-n)' }
  const tot = order.reduce((a, k) => a + (cc[k] ?? 0), 0)
  const et = R.engine.evidenceTypeCounts as Record<string, number>
  return (
    <div className="card small">
      <h3>{tot} opportunities by confidence label</h3>
      <div style={{ display: 'flex', height: 18, borderRadius: 4, overflow: 'hidden', gap: 2, margin: '8px 0' }}>
        {order.map((k) => <motion.div key={k} initial={{ width: 0 }} animate={{ width: `${(100 * (cc[k] ?? 0)) / tot}%` }} transition={{ duration: 0.8 }} style={{ background: col[k] }} />)}
      </div>
      <div className="row xsmall" style={{ gap: 14 }}>
        {order.map((k) => <span key={k}><span style={{ display: 'inline-block', width: 9, height: 9, borderRadius: 2, background: col[k], marginRight: 6 }} />{k} {cc[k]}</span>)}
      </div>
      <p className="xsmall muted" style={{ marginTop: 6 }}>Evidence type: {et.predicted} predicted · {et.demonstrated} demonstrated (observed demand) · {et.speculative} speculative (labelled “unproven”).</p>
    </div>
  )
}
type FrameRow = { id: string; prob: number; pctSpend: number; pctHistorical: number; engineScore: number; predictedSpend: number; frequency: number; recency: number }
function S14({ n }: SlideProps) {
  const [sel, setSel] = useState(4)
  const sample = R.oppFrameSample as FrameRow[]
  const picks = ['S074', 'S088', 'S054', 'S040'].map((id) => sample.find((s) => s.id === id)!)
  const [cust, setCust] = useState('S088')
  const c = picks.find((p) => p.id === cust)!
  const W = R.engine.weights
  const parts = [
    { k: 'Predicted spend percentile', w: W.predictedSpend, v: c.pctSpend, col: 'var(--orange-n)' },
    { k: 'P(order in 60 days)', w: W.purchaseProbability, v: c.prob, col: 'var(--blue-n)' },
    { k: 'Historical spend percentile', w: W.historicalValue, v: c.pctHistorical, col: '#7ccaa1' },
  ]
  const total = parts.reduce((a, p) => a + 100 * p.w * p.v, 0)
  return (
    <>
      <SlideHead n={n} section="System architecture" title="The Opportunity Engine: from models to ranked decisions"
        lede="Nine stages, each reproducible from the pipeline. Select a stage to inspect it." />
      <div className="body" style={{ gridTemplateRows: 'auto 1fr' }}>
        <div className="no-swipe" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(118px, 1fr))', gap: 8, position: 'relative' }}>
          {STAGES.map((s, i) => (
            <motion.button key={s.t} onClick={() => setSel(i)} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.06 * i }}
              style={{ textAlign: 'left', borderRadius: 10, padding: '10px 10px', border: `1px solid ${sel === i ? 'var(--orange-n)' : 'var(--night-rule)'}`, background: sel === i ? 'rgba(226,112,58,0.14)' : 'rgba(20,32,55,0.7)', color: 'var(--night-ink)', position: 'relative', overflow: 'hidden' }}>
              <div className="num xsmall" style={{ color: 'var(--orange-n)' }}>{String(i + 1).padStart(2, '0')}</div>
              <div style={{ fontWeight: 600, fontSize: '0.88em', lineHeight: 1.25 }}>{s.t}</div>
              <motion.div style={{ position: 'absolute', left: 0, bottom: 0, height: 2, background: 'var(--orange-n)' }}
                initial={{ width: '0%' }} animate={{ width: ['0%', '100%', '100%'] }} transition={{ duration: 2.4, delay: 0.5 + i * 0.25, times: [0, 0.4, 1] }} />
            </motion.button>
          ))}
        </div>
        <div className="cols-2" style={{ display: 'grid', gap: 18 }}>
          <div className="stack">
            <AnimatePresence mode="wait">
              <motion.div key={sel} className="card" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
                <div className="kicker">Stage {sel + 1}</div>
                <h3 style={{ fontSize: '1.3em', marginTop: 4, fontFamily: 'var(--font-display)', fontWeight: 500 }}>{STAGES[sel].t}</h3>
                <p style={{ marginTop: 8, color: 'var(--night-soft)' }}>{STAGES[sel].d}</p>
              </motion.div>
            </AnimatePresence>
            <div className="card small">
              <h3>How scores combine, by opportunity type</h3>
              <table className="t" style={{ marginTop: 4 }}>
                <tbody>
                  <tr><td>Customer growth</td><td className="mono xsmall">0.45·pct(pred. spend) + 0.35·P(order) + 0.20·pct(spend to date)</td></tr>
                  <tr><td>Retention</td><td className="mono xsmall">pct(12-mo spend × (1 − P(order))); top-20% spenders with P &lt; 0.4</td></tr>
                  <tr><td>Cross-sell</td><td className="mono xsmall">0.5·pct(reranker) + 0.5·pct(customer score)</td></tr>
                  <tr><td>Market growth</td><td className="mono xsmall">forecast .35 · growth .20 · repeat .20 · base .15 · context .10</td></tr>
                </tbody>
              </table>
            </div>
            <ConfidenceMix />
          </div>
          <div className="card stack">
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h3>Customer-growth score, decomposed</h3>
              <Seg value={cust} onChange={setCust} options={picks.map((p) => ({ v: p.id, l: p.id }))} />
            </div>
            <div style={{ display: 'flex', height: 34, borderRadius: 6, overflow: 'hidden', background: 'rgba(255,255,255,0.05)', gap: 2 }}>
              {parts.map((p) => (
                <motion.div key={p.k + cust} title={p.k} initial={{ width: 0 }} animate={{ width: `${100 * p.w * p.v}%` }} transition={{ duration: 0.7 }} style={{ background: p.col }} />
              ))}
            </div>
            <div className="stack" style={{ gap: 4 }}>
              {parts.map((p) => (
                <div key={p.k} className="row small" style={{ justifyContent: 'space-between' }}>
                  <span><span style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: p.col, marginRight: 8 }} />{p.k}</span>
                  <span className="num">{p.w.toFixed(2)} × {p.v.toFixed(3)} × 100 = <b>{(100 * p.w * p.v).toFixed(1)}</b></span>
                </div>
              ))}
              <div className="row" style={{ justifyContent: 'space-between', borderTop: '1px solid var(--night-rule)', paddingTop: 6 }}>
                <span>Priority score</span><span className="num" style={{ fontSize: '1.4em', color: 'var(--orange-n)', fontWeight: 700 }}>{total.toFixed(1)}</span>
              </div>
              <span className="xsmall muted">Pipeline value for {c.id}: {c.engineScore.toFixed(2)} (recomputed here from its saved components). Sample customer: {c.frequency} orders, last {Math.round(c.recency)} days ago.</span>
            </div>
            <div className="callout small"><b>The 0–100 score is a weighted ranking index, not a probability of success.</b> A score of 90 means “ranks above most customers on these weighted signals.” Calibrated quantities (probability, spend) are shown separately as predicted outcomes.</div>
          </div>
        </div>
      </div>
      <Sources files={['reports/10_opportunity_engine.md', 'docs/architecture.md', 'outputs/metrics/opportunityEngine.json', 'data_samples/customer_opportunity_frame_sample.csv']} />
    </>
  )
}

/* ------------------------------------------------------------------ 15 explorer */
type Opp = {
  id: string; type: string; typeLabel: string; title: string; score: number; confidence: string; evidenceType: string
  rawModel: { k: string; v: string }[]; explanation: string; action: string; uncertainty: string; scoreDef: { k: string; w: string }[]; limits: string
}
const OPPS: Opp[] = [
  {
    id: 'growth', type: 'customer_growth', typeLabel: 'Customer growth', title: 'Grow a high-value active frequent buyers account in United Kingdom', score: 98.0, confidence: 'HIGH', evidenceType: 'predicted',
    rawModel: [{ k: 'P(order ≤ 60 days)', v: '0.94' }, { k: 'predicted 90-day spend', v: '£14,754' }, { k: 'segment', v: 'High-value active frequent buyers' }],
    explanation: 'Predicted to spend about £14,754 in the next 90 days with a 94% chance of ordering within 60 days. Main reasons: usually orders every 15 days (raises the likelihood); placed 9 orders in the last 90 days (raises the likelihood); has been a customer for 738 days (raises the likelihood).',
    action: 'Assign to account management: share new seasonal ranges early and attach the top cross-sell suggestions for this customer.',
    uncertainty: 'In the 2011-09-01 backtest, 80% of customers with similar predictions spent between £0 and £23,154 when scaled to this prediction; individual spend is far less certain than the ranking.',
    scoreDef: [{ k: 'Predicted spend percentile', w: '0.45' }, { k: 'P(order in 60 days)', w: '0.35' }, { k: 'Spend-to-date percentile', w: '0.20' }],
    limits: 'Predicted sales are not incremental revenue; outreach uplift is not measured.',
  },
  {
    id: 'retention', type: 'customer_retention', typeLabel: 'Customer retention', title: 'Re-engage a high-value customer in United Kingdom who has gone quiet', score: 100.0, confidence: 'LOW', evidenceType: 'predicted',
    rawModel: [{ k: 'P(order ≤ 60 days)', v: '0.12' }, { k: 'spend to date', v: '£44,534' }, { k: 'recency vs usual gap', v: '2.4×' }],
    explanation: 'In the top 20% of customers by spend (£44,534 to date) but only a 12% chance of ordering in the next 60 days. Main reasons: is 2.4x their usual gap since the last order (lowers the likelihood); has spent £44,534 to date (raises the likelihood); buys 3 different products per order on average (lowers the likelihood).',
    action: 'Personal check-in from the account manager with their previously bought ranges; ask about stock needs before the next season.',
    uncertainty: 'A low probability means an order is unlikely soon, not that the customer has left; seasonal buyers often return in autumn.',
    scoreDef: [{ k: 'Value at risk percentile = 12-month spend × (1 − P(order))', w: '1.00' }],
    limits: 'Not a churn prediction. Low confidence: unusual ordering history for this account.',
  },
  {
    id: 'crosssell', type: 'cross_sell', typeLabel: 'Cross-sell', title: 'Offer Mini Jigsaw Spaceboy to a high-value active frequent buyers customer', score: 100.0, confidence: 'MEDIUM', evidenceType: 'predicted',
    rawModel: [{ k: 'reranker rank', v: '#1 of candidates' }, { k: 'rule confidence', v: '63%' }, { k: 'rule lift', v: '87.9' }],
    explanation: 'New to this customer and ranked first among candidate products by the learned reranker. Customers who bought Mini Jigsaw Go To The Fair (which this customer buys) also bought it in 63% of cases (lift 87.9).',
    action: 'Include in the customer’s next order confirmation or account-manager call as a suggested add-on.',
    uncertainty: 'In the Sep-Dec 2011 backtest, 49% of customers bought at least one of their top-10 recommended new products; a single suggestion succeeds less often.',
    scoreDef: [{ k: 'Reranker score percentile', w: '0.50' }, { k: 'Customer engine-score percentile', w: '0.50' }],
    limits: 'Co-purchase is not causal; margins and stock levels are not modelled.',
  },
  {
    id: 'market', type: 'market_growth', typeLabel: 'Market expansion', title: 'Expand in Switzerland', score: 82.2, confidence: 'MEDIUM', evidenceType: 'predicted',
    rawModel: [{ k: 'forecast next quarter', v: '£16,500' }, { k: '80% range', v: '£6,965 – £56,484' }, { k: 'customers / repeat', v: '22 / 86%' }],
    explanation: 'Switzerland has 22 customers (86% ordered more than once) and is forecast at £16,500 next quarter (80% range £6,965-£56,484), against £7,631 in the same quarter last year. Market cluster: Developing nearby markets (4).',
    action: 'Prioritize account development and localized seasonal catalogues.',
    uncertainty: 'The 80% forecast interval spans a factor of 8.1; small markets swing with single accounts.',
    scoreDef: [{ k: 'Forecast revenue', w: '0.35' }, { k: 'Growth vs last year', w: '0.20' }, { k: 'Repeat rate (shrunk)', w: '0.20' }, { k: 'Customer base', w: '0.15' }, { k: 'Economic context', w: '0.10' }],
    limits: 'Country-level only; 2009–2011 data; external context is descriptive, not predictive.',
  },
]
const CONF_COLOR: Record<string, string> = { HIGH: 'var(--green)', MEDIUM: 'var(--amber)', LOW: 'var(--red)', EMERGING: 'var(--blue)' }
function S15({ n }: SlideProps) {
  const [sel, setSel] = useState('growth')
  const [view, setView] = useState<'opp' | 'raw'>('opp')
  const o = OPPS.find((x) => x.id === sel)!
  const counts = R.engine.opportunityCounts as Record<string, number>
  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  return (
    <>
      <SlideHead n={n} section="Opportunity explorer" title="A prediction is not a recommendation until it says what to do and why"
        lede="Four real opportunities, verbatim from the engine output. Switch between the raw model output and the opportunity a business user would see." />
      <div className="body cols-37" style={{ alignItems: 'start' }}>
        <div className="stack">
          {OPPS.map((x) => (
            <button key={x.id} onClick={() => setSel(x.id)} className="card" style={{ textAlign: 'left', borderColor: sel === x.id ? 'var(--orange)' : 'var(--rule)', boxShadow: sel === x.id ? '0 0 0 1px var(--orange)' : 'none', padding: '10px 14px' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <span className="mono xsmall" style={{ color: 'var(--orange)', textTransform: 'uppercase' }}>{x.typeLabel}</span>
                <span className="num" style={{ fontWeight: 700 }}>{x.score.toFixed(1)}</span>
              </div>
              <div style={{ fontWeight: 600, fontSize: '0.92em', margin: '2px 0' }}>{x.title}</div>
              <span className="xsmall" style={{ color: CONF_COLOR[x.confidence], fontWeight: 600 }}>● {x.confidence} confidence</span>
            </button>
          ))}
          <div className="card sunk small">
            <b>{total} opportunities</b> generated: {Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${v} ${k.replace(/_/g, ' ')}`).join(' · ')}.
          </div>
        </div>
        <div className="card stack" style={{ minHeight: 0 }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <Seg value={view} onChange={setView} options={[{ v: 'raw', l: 'ML prediction' }, { v: 'opp', l: 'Business recommendation' }]} />
            <Tag kind="prediction" label="Engine output · scored as of 2011-12-10" />
          </div>
          <AnimatePresence mode="wait">
            {view === 'raw' ? (
              <motion.div key={'raw' + sel} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="stack">
                <div className="mono small" style={{ background: 'var(--ink)', color: '#d7dbe4', borderRadius: 10, padding: 16, lineHeight: 1.7 }}>
                  {o.rawModel.map((r) => <div key={r.k}><span style={{ color: '#8fb5d8' }}>{r.k}</span>: <span style={{ color: '#f0a57f' }}>{r.v}</span></div>)}
                </div>
                <div className="callout neutral small">This is what a model gives you: numbers. It doesn’t say whether this matters, how sure we are, what to do, or what could go wrong. A manager can’t act on it.</div>
              </motion.div>
            ) : (
              <motion.div key={'opp' + sel} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="stack" style={{ gap: 10 }}>
                <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <h3 style={{ fontSize: '1.15em', maxWidth: '36ch' }}>{o.title}</h3>
                  <div style={{ textAlign: 'right' }}>
                    <div className="num" style={{ fontSize: '1.8em', fontWeight: 700, color: 'var(--orange)', lineHeight: 1 }}>{o.score.toFixed(1)}</div>
                    <div className="xsmall muted">priority index (not a probability)</div>
                  </div>
                </div>
                <div className="row xsmall">
                  <span style={{ color: CONF_COLOR[o.confidence], fontWeight: 700 }}>● {o.confidence} confidence</span>
                  <span className="muted">evidence type: {o.evidenceType}</span>
                </div>
                <div><div className="xsmall muted" style={{ fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.06em' }}>Score components (weights)</div>
                  <div className="row" style={{ gap: 6, marginTop: 4 }}>{o.scoreDef.map((s) => <span key={s.k} className="chip xsmall">{s.k} <b className="num">{s.w}</b></span>)}</div></div>
                <div><div className="xsmall muted" style={{ fontWeight: 600, textTransform: 'uppercase', letterSpacing: '.06em' }}>Evidence & predicted outcome</div><p className="small">{o.explanation}</p></div>
                <div className="callout small"><b>Suggested action.</b> {o.action}</div>
                <div className="small"><b>Uncertainty.</b> <span className="muted">{o.uncertainty}</span></div>
                <div className="small"><b>Limitations.</b> <span className="muted">{o.limits}</span></div>
              </motion.div>
            )}
          </AnimatePresence>
          <p className="xsmall muted">Customer references are pseudonyms; explanations are built only from each opportunity’s own evidence items. Text quoted from reports/10_opportunity_engine.md.</p>
        </div>
      </div>
      <Sources files={['reports/10_opportunity_engine.md (example opportunities)', 'outputs/metrics/opportunityEngine.json']} />
    </>
  )
}

/* ------------------------------------------------------------------ 16 backtest */
type Strat = Record<string, number | string> & { strategy: string }
function S16({ step, n }: SlideProps) {
  const [k, setK] = useState<'100' | '250' | '500' | '1000'>('500')
  const [metric, setMetric] = useState<'revenueCapture' | 'purchaseRate'>('revenueCapture')
  const strat = R.engine.rankingComparison as Strat[]
  const name = (s: string) => s.replace(' (combined)', '').replace(' (R+F+M quintiles)', '').replace(' (most recent first)', '')
  const rows = strat.map((s) => ({ label: name(s.strategy), value: s[`${metric}At${k}`] as number,
    tone: (s.strategy.startsWith('Opportunity') ? 'hl' : s.strategy.startsWith('RFM') ? 'base' : undefined) as 'hl' | 'base' | undefined }))
  const ev = R.engine.engineVsRfm, rb = R.engine.retentionBacktest, sens = R.engine.sensitivity
  return (
    <>
      <SlideHead n={n} section="Validation · Experiment E" title="Would the engine’s list have found more revenue?"
        lede={`Backtest at ${R.engine.backtestCutoff}: models trained only on earlier labels rank ${fmt.int(R.engine.backtestCustomers)} customers; we then look at who actually ordered and spent afterwards.`} />
      <div className="body cols-73">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <Seg value={metric} onChange={setMetric} options={[{ v: 'revenueCapture', l: 'Share of next-90-day revenue' }, { v: 'purchaseRate', l: 'Ordered within 60 days' }]} />
            <Seg value={k} onChange={setK} options={[{ v: '100', l: 'Top 100' }, { v: '250', l: 'Top 250' }, { v: '500', l: 'Top 500' }, { v: '1000', l: 'Top 1000' }]} />
          </div>
          <HBars key={k + metric} rows={rows} domain={metric === 'revenueCapture' ? [0, 0.8] : [0, 1]} format={(v) => fmt.pct(v)} height={34} />
          {metric === 'revenueCapture' && k === '500' && (
            <div className="callout small"><b>Top 500: engine 58.4% vs RFM 55.9%</b>, a gain of +{(ev.difference * 100).toFixed(1)} points (95% CI +{(ev.ciLow * 100).toFixed(1)} to +{(ev.ciHigh * 100).toFixed(1)}). <b>But simply ranking by historical spend captures 58.8%</b>, and predicted spend alone matches that.</div>
          )}
          {metric === 'revenueCapture' && k === '100' && <div className="callout small"><b>At the very top, the engine loses:</b> 36.4% vs 37.5% for RFM, and predicted spend alone reaches 38.2%.</div>}
          {metric === 'purchaseRate' && <div className="callout blue small">On “will they actually order?”, the engine beats RFM at every list size: 100% of its top 100 ordered within 60 days, versus 94% for RFM.</div>}
          <Tag kind="test" label="backtest on held-out outcomes" />
        </div>
        <div className="stack">
          <div className="card" style={{ opacity: step >= 1 ? 1 : 0.25, transition: 'opacity .4s' }}>
            <h3>Retention flags</h3>
            <p className="xsmall muted">Share with no order in the next 60 days (higher = flag found real risk)</p>
            <HBars rows={[
              { label: 'Engine retention flags', value: rb.flaggedNoOrderRate60d, tone: 'hl', note: `${rb.flagged} customers flagged` },
              { label: 'RFM “at risk” rule', value: rb.rfmAtRiskNoOrderRate60d, tone: 'base', note: `${rb.rfmAtRiskCustomers} customers` },
              { label: 'All top-20% spenders', value: rb.highValueNoOrderRate60d, note: `${fmt.int(rb.highValueCustomers)} customers` },
            ]} domain={[0, 1]} format={(v) => fmt.pct(v)} height={28} />
          </div>
          <div className="card sunk small" style={{ opacity: step >= 1 ? 1 : 0.25 }}>
            <b>Sensitivity.</b> Across 106 weight scenarios, top-250 revenue capture stays between {fmt.pct(sens.captureMin)} and {fmt.pct(sens.captureMax)}; the top-100 list keeps a median Jaccard overlap of {sens.medianTop100Jaccard.toFixed(2)}. The conclusions don’t hinge on the exact weights.
          </div>
          {step >= 2 && (
            <motion.div className="callout" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
              <b>The best ranking depends on the objective.</b> Maximize next-quarter revenue per call → rank by spend. Avoid wasted calls on customers who won’t order → the combined engine. Protect relationships → retention flags. The engine trades a little revenue concentration for customers who are more likely to order, and it shows its reasons.
            </motion.div>
          )}
        </div>
      </div>
      <Sources files={['outputs/metrics/opportunityEngine.json', 'outputs/tables/opp_backtest_rankings.csv', 'outputs/tables/opp_sensitivity.csv', 'experiments/experiment_E.json']} />
    </>
  )
}

/* ------------------------------------------------------------------ 17 Terrata */
function S17({ step, n }: SlideProps) {
  const feat = R.geoFeatureCHE
  const lanes = [
    { t: 'Inputs', items: ['Historical or uploaded business transactions', 'External market context (World Bank, Comtrade)'], built: true },
    { t: 'Engine', items: ['Python pipeline: 22 steps, seed 571, 43 tests', 'FastAPI: opportunities, markets, GeoJSON, customer insights, model performance'], built: true },
    { t: 'Contract', items: ['Structured opportunities, schema 1.0.0', '{data, meta} envelopes, ConfidenceBreakdown, evidence, GeoJSON [lng, lat]'], built: true },
    { t: 'Terrata (Next.js)', items: ['Markets in the “economic” map layer', 'Opportunity dashboard', 'Ask Terrata cites evidence', 'Score-change alerts'], built: false },
  ]
  const walk = [
    { t: 'Upload or connect transactions', d: 'A business-plan user brings their own sales history; the same pipeline cleans, validates, and scores it.' },
    { t: 'See markets on the map', d: 'Each market is a GeoJSON point in Terrata’s existing economic layer, with score, forecast, and customers.' },
    { t: 'Open an opportunity', d: 'Score components, evidence, confidence, predicted outcome, limitations, and a suggested action.' },
    { t: 'Ask Terrata why', d: 'Grounded answers may only cite the opportunity’s own evidence items; unsupported sentences are dropped.' },
  ]
  return (
    <>
      <SlideHead n={n} section="Product integration" title="How the research plugs into Terrata"
        lede="The engine is deliberately independent: no Terrata file was modified. Integration happens through versioned JSON contracts that mirror Terrata’s own types." />
      <div className="body cols-73">
        <div className="stack">
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 10 }}>
            {lanes.map((l, i) => (
              <motion.div key={l.t} className="card" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.12 }}
                style={{ borderStyle: l.built ? 'solid' : 'dashed', borderColor: l.built ? 'var(--night-rule)' : 'var(--orange-n)' }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <span className="kicker">{l.t}</span>
                </div>
                <div style={{ marginTop: 4 }}>{l.built ? <Tag kind="test" label="built & tested" /> : <Tag kind="concept" label="proposed" />}</div>
                <ul style={{ margin: '8px 0 0', paddingLeft: 16 }} className="small">
                  {l.items.map((x) => <li key={x} style={{ marginBottom: 4, color: 'var(--night-soft)', overflowWrap: 'anywhere' }}>{x}</li>)}
                </ul>
              </motion.div>
            ))}
          </div>
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Intended business experience</h3><Tag kind="concept" /></div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))', gap: 10, marginTop: 8 }}>
              {walk.map((w, i) => (
                <motion.div key={w.t} animate={{ opacity: step >= i ? 1 : 0.3 }} style={{ borderLeft: `2px solid ${step >= i ? 'var(--orange-n)' : 'var(--night-rule)'}`, paddingLeft: 10 }}>
                  <div className="num xsmall" style={{ color: 'var(--orange-n)' }}>{i + 1}</div>
                  <div style={{ fontWeight: 600, fontSize: '0.92em' }}>{w.t}</div>
                  <div className="xsmall muted">{w.d}</div>
                </motion.div>
              ))}
            </div>
            <p className="xsmall muted" style={{ marginTop: 10 }}>Described from docs/terrata_integration.md. No Terrata screenshots are shown because these screens are not built yet.</p>
          </div>
        </div>
        <div className="stack">
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Real API output</h3><span className="xsmall muted mono">GET /api/markets/geojson</span></div>
            <pre className="mono" style={{ margin: '8px 0 0', fontSize: 11.5, lineHeight: 1.5, whiteSpace: 'pre-wrap', color: '#d7dbe4', background: '#0a111d', padding: 12, borderRadius: 8, overflowX: 'auto' }}>
{JSON.stringify(feat, null, 2)}
            </pre>
            <p className="xsmall muted" style={{ marginTop: 6 }}>1 of {R.geoFeatureCount} features in outputs/api/marketsGeo.json. Coordinates are [lng, lat], the same convention as Terrata’s GeoPoint.</p>
          </div>
          <div className="card small">
            <b>Privacy carried over.</b> Customer IDs become salted SHA-256 pseudonyms; spend is shown in bands; no customer is ever placed on a map; national indicators are never attributed to a person.
          </div>
        </div>
      </div>
      <Sources files={['docs/terrata_integration.md', 'reports/13_terrata_integration.md', 'outputs/api/marketsGeo.json', 'outputs/api/meta.json']} />
    </>
  )
}

/* ------------------------------------------------------------------ 18 conclusions */
const FINDINGS = [
  { t: 'Customer behaviour supports meaningful repeat-purchase prediction.', e: 'ROC-AUC 0.810 vs 0.784; precision@100 0.99 vs 0.77', v: 'yes' },
  { t: 'Personalized recommendations substantially beat generic popularity.', e: 'Hit Rate@10 49.0% vs 30.6%', v: 'yes' },
  { t: 'Customer value and segmentation prioritize different business needs.', e: 'Top-decile capture 85.0% vs 80.6%; segments ≈ RFM (ARI 0.30)', v: 'yes' },
  { t: 'External macroeconomic context does not automatically improve forecasts.', e: 'Best market gain −0.033 log MAE, CI includes 0', v: 'no' },
  { t: 'Combining models gives explainable opportunities, not universally better rankings.', e: 'Top-500: 58.4% vs RFM 55.9%; historical spend 58.8%', v: 'mid' },
  { t: 'Terrata can use these methods as a reusable intelligence foundation.', e: 'Versioned API, 674 opportunities, schema-tested', v: 'yes' },
]
function S18({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Conclusions" title="What we learned" />
      <div className="body cols-73">
        <div className="stack" style={{ gap: 8 }}>
          {FINDINGS.map((f, i) => (
            <motion.div key={f.t} className="card" initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.08 * i }}
              style={{ display: 'grid', gridTemplateColumns: '32px 1fr', gap: 10, padding: '10px 14px' }}>
              <span style={{ width: 26, height: 26, borderRadius: 7, display: 'grid', placeItems: 'center', fontWeight: 700, fontSize: 13,
                background: f.v === 'yes' ? 'rgba(124,202,161,0.18)' : f.v === 'no' ? 'rgba(240,120,110,0.18)' : 'rgba(231,183,100,0.18)',
                color: f.v === 'yes' ? '#7ccaa1' : f.v === 'no' ? '#f0877e' : '#e7b764' }}>{f.v === 'yes' ? '✓' : f.v === 'no' ? '✕' : '≈'}</span>
              <div>
                <div style={{ fontWeight: 600 }}>{f.t}</div>
                <div className="xsmall muted num">{f.e}</div>
              </div>
            </motion.div>
          ))}
        </div>
        <div className="stack">
          <div className="card">
            <h3>Limitations that travel with every result</h3>
            <ul className="small" style={{ margin: '6px 0 0', paddingLeft: 18, color: 'var(--night-soft)' }}>
              <li>One UK wholesaler, historical data from 2009–2011</li>
              <li>Country-level geography only</li>
              <li>Priority scores are rankings, not probabilities</li>
              <li>Predicted sales are not proven incremental revenue</li>
              <li>Not validated for arbitrary modern businesses</li>
            </ul>
          </div>
          <div className="card" style={{ opacity: step >= 1 ? 1 : 0.3, transition: 'opacity .4s' }}>
            <h3>Future work</h3>
            <ul className="small" style={{ margin: '6px 0 0', paddingLeft: 18, color: 'var(--night-soft)' }}>
              <li>Validate on contemporary business data and more backtest cutoffs</li>
              <li>Better probability calibration and value intervals</li>
              <li>Real intervention experiments (A/B outreach) to measure uplift</li>
              <li>Join Terrata’s local news and event intelligence as context</li>
            </ul>
          </div>
        </div>
      </div>
      <AnimatePresence>
        {step >= 2 && (
          <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}
            style={{ marginTop: 20, display: 'flex', alignItems: 'center', gap: 'clamp(12px, 2vw, 32px)', flexWrap: 'wrap', justifyContent: 'center', textAlign: 'center' }}>
            <span style={{ fontFamily: 'var(--font-display)', fontSize: 'clamp(20px, 1.6vw + 8px, 34px)', color: 'var(--night-muted)' }}>From knowing what happened</span>
            <motion.span initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ delay: 0.5, duration: 0.6 }} style={{ height: 2, width: 80, background: 'var(--orange-n)', transformOrigin: 'left' }} />
            <motion.span initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1 }} style={{ fontFamily: 'var(--font-display)', fontSize: 'clamp(20px, 1.6vw + 8px, 34px)', color: 'var(--night-ink)' }}>
              to understanding what a business should <span style={{ color: 'var(--orange-n)' }}>investigate next</span>.
            </motion.span>
          </motion.div>
        )}
      </AnimatePresence>
      <Sources files={['reports/final_report.md §17', 'reports/12_limitations_ethics.md', 'IMPLEMENTATION_STATUS.md']} />
      <p className="xsmall muted" style={{ marginTop: 4 }}>Data: Chen, D. (2019). Online Retail II. UCI ML Repository, doi:10.24432/C5CG6D (CC BY 4.0) · World Bank WDI (CC BY 4.0) · UN Comtrade · Natural Earth via world-atlas.</p>
    </>
  )
}

export const slides13to18: SlideDef[] = [
  {
    id: 'ablation', title: 'Did more data improve predictions?', section: 'Science', theme: 'light', steps: 3, Component: S13,
    sources: ['outputs/tables/geo_external_ablation.csv', 'outputs/tables/exp_customer_ablation.csv', 'reports/09_external_data_ablation.md'],
    notes: [
      'This is the central scientific slide, and the result goes against my original hypothesis. I expected World Bank and trade data to help. The question was simple: holding everything else fixed, does adding them reduce error?',
      'At the country level, the best configuration I observed is random forest plus Comtrade, with log MAE 1.120 versus 1.153 for transactions only. That looks like a win. But the forest plot shows the difference, minus 0.033, with a 95% interval from minus 0.076 to plus 0.005. It crosses zero, and the Wilcoxon p-value is 0.10. So it\'s not statistically conclusive. If you switch the model family to GAM, Comtrade actually makes things significantly worse.',
      '(Advance) At the customer level, experiments A to D: adding behaviour improves PR-AUC by about 0.025, with an interval clearly above zero. Adding World Bank data makes it slightly worse, and Comtrade doesn\'t recover it.',
      '(Advance) Why? 85% of revenue is UK, so for most customers the external features are a constant. National indicators barely change in two years. A customer\'s own history already reflects its market. And with only 24 export countries, extra columns mostly add variance.',
      'So the lesson is: more data is useful only when it adds reliable predictive information. The engine still shows external indicators, but as labelled context, and they get just 10% of the market score.',
    ],
  },
  {
    id: 'architecture', title: 'Opportunity Engine architecture', section: 'System', theme: 'dark', steps: 1, Component: S14,
    sources: ['reports/10_opportunity_engine.md', 'docs/architecture.md', 'outputs/metrics/opportunityEngine.json'],
    notes: [
      'This is where the pieces come together. Nine stages: clean data, three feature families, trained models, predictions, ranking, evidence and confidence, and finally the business recommendation. You can click each stage.',
      'The key question is how different model outputs become one priority score. For customer growth it\'s 45% predicted-spend percentile, 35% purchase probability, and 20% historical-spend percentile. Percentiles are used because spend is extremely heavy-tailed; one huge account would otherwise dominate.',
      'On the right I\'m recomputing the score live for real sample customers from their saved components, and it matches the pipeline\'s stored value.',
      'The thing I want everyone to remember: the 0 to 100 score is a ranking index, not a probability. A 90 does not mean a 90% chance of success. The calibrated quantities, probability and spend, are shown separately as predicted outcomes.',
      'Confidence follows Terrata\'s ConfidenceBreakdown structure: weighted factors like order history, recency, and certainty map to HIGH, MEDIUM, LOW, or EMERGING.',
    ],
  },
  {
    id: 'explorer', title: 'Real business recommendations', section: 'Decisions', theme: 'light', steps: 1, Component: S15,
    sources: ['reports/10_opportunity_engine.md', 'outputs/metrics/opportunityEngine.json'],
    notes: [
      'Here\'s what the output actually looks like. These four are real opportunities, quoted verbatim from the engine output.',
      'Let me toggle to "ML prediction" first. For the growth customer, a model gives you 0.94 and £14,754. That\'s it. A manager can\'t do anything with that.',
      'Now the business recommendation view: a title, a priority score with its components, the evidence (usually orders every 15 days, nine orders in the last 90 days), a confidence label, a concrete action, the uncertainty, and the limitations.',
      'The retention case is a good one: top-20% spender, £44,534 to date, but only a 12% chance of ordering in 60 days. Its uncertainty note says a low probability isn\'t churn, because seasonal buyers often come back in autumn. And confidence is LOW, which is the engine being honest.',
      'The cross-sell suggests Mini Jigsaw Spaceboy because customers who buy the "Go To The Fair" jigsaw also bought it 63% of the time. Switzerland is the market candidate, with the wide forecast range we saw earlier. In total the engine produced 674 opportunities.',
    ],
  },
  {
    id: 'backtest', title: 'Validating business decisions', section: 'Validation', theme: 'light', steps: 3, Component: S16,
    sources: ['outputs/metrics/opportunityEngine.json', 'outputs/tables/opp_backtest_rankings.csv', 'outputs/tables/opp_sensitivity.csv'],
    notes: [
      'Is the combined list actually better? Experiment E is a backtest: pretend it\'s September 1st, 2011, rank customers using only what was known then, and see what they actually did.',
      'At the top 500, the engine\'s list holds 58.4% of next-quarter revenue against 55.9% for RFM. That\'s +2.5 points with a bootstrap interval of +1.4 to +4.2, so it\'s a real gain over RFM.',
      'But I don\'t want to hide this: ranking by historical spend gets 58.8%, slightly higher. And at the top 100 the engine is behind RFM, 36.4 versus 37.5. If I switch to "ordered within 60 days", though, the engine wins at every list size; 100% of its top 100 ordered.',
      '(Advance) Retention flags: 83% of flagged customers didn\'t order in the next 60 days, against 34% of high spenders overall and 78% for RFM\'s at-risk rule. And the ranking is stable across 106 weight scenarios.',
      '(Advance) So the honest conclusion: the best strategy depends on the goal. If you only want revenue concentration, sort by spend. If you want fewer wasted calls and a reason attached to each one, the engine is better. That\'s a business decision, not a modelling one.',
    ],
  },
  {
    id: 'terrata', title: 'Terrata product integration', section: 'Product', theme: 'dark', steps: 4, Component: S17,
    sources: ['docs/terrata_integration.md', 'reports/13_terrata_integration.md', 'outputs/api/marketsGeo.json'],
    notes: [
      'Finally, how this connects to Terrata, which is the location-intelligence product I\'m building. I kept the engine completely independent: no Terrata file was modified. The connection is a versioned API.',
      'What\'s built and tested: the Python pipeline, a FastAPI service with endpoints for opportunities, markets, GeoJSON, customer insights, and model performance, plus schema tests that check every exported opportunity. The contracts mirror Terrata\'s own types: the data-and-meta envelope, the confidence breakdown, and GeoJSON with longitude first.',
      'On the right is a real feature from the API output: Switzerland as a point in the "economic" layer. That\'s exactly the shape Terrata\'s map layers already consume.',
      '(Advance through the walkthrough) The intended experience: a business uploads transactions, sees its markets on the map, opens an opportunity with its evidence, and asks Ask Terrata why. Because explanations are built only from evidence items, the grounded answer can cite them. I\'m labelling these steps as proposed, because the Terrata-side screens don\'t exist yet, so there are no screenshots here.',
    ],
  },
  {
    id: 'conclusions', title: 'Conclusions and future work', section: 'Close', theme: 'dark', steps: 3, Component: S18,
    sources: ['reports/final_report.md', 'reports/12_limitations_ethics.md'],
    notes: [
      'To wrap up. Behaviour predicts repeat purchase well: 0.81 ROC-AUC and 99 of the top 100 correct. Personalized recommendations clearly beat the bestseller list, 49 versus 31 percent. Value prediction and segmentation serve different needs.',
      'External macro data did not automatically help, and I think that\'s one of the most useful findings. Combining models gives explainable opportunities, but not a ranking that wins on every metric. And all of this sits behind an API that Terrata can use.',
      'The limitations are real: one retailer, 2009 to 2011, country-level only, and scores that are rankings, not probabilities.',
      '(Advance) Next steps would be validating on current data, improving calibration, running actual outreach experiments to measure uplift, and adding Terrata\'s local news and events as context.',
      '(Advance) The one-line takeaway: the project moves a business from knowing what happened to understanding what it should investigate next. Thank you. I\'m happy to take questions or open any slide in the overview.',
    ],
  },
]
