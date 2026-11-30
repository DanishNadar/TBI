import { useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import * as d3 from 'd3'
import { R, fmt, categoryLabel, countryName, titleCase } from '../data'
import { SlideHead, Sources, Stat, Tag, Seg, useWidth, Tip, Expander, type TipState } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

const FX = R.fx
const CAL = R.calendar
const WX = R.weather
const NC = R.nowcast
const SEM = R.semantics
const FAMILY_COLORS = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s5)', 'var(--s6)', 'var(--s7)', 'var(--s8)']
const OTHER = 'var(--muted-mark)'

type Interval = { estimate: number; ciLow: number; ciHigh: number }
const tipAt = (e: React.MouseEvent, html: React.ReactNode): TipState => {
  const b = ((e.currentTarget as SVGElement).ownerSVGElement ?? (e.currentTarget as SVGSVGElement)).getBoundingClientRect()
  return { x: e.clientX - b.left, y: e.clientY - b.top, html }
}
const pctPts = (v: number, d = 1) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toFixed(d)}%`

/* ------------------------------------------------------------------ shared: dataset card (why, join, precision, model, baseline, limits) */
type Card = { why: string; join: string; geo: string; time: string; features: string; target: string; model: string; baseline: string; result: string; limits: string }
const CARD_LABELS: [keyof Card, string][] = [['why', 'Why this source'], ['join', 'Join'], ['geo', 'Geographic precision'], ['time', 'Temporal precision'], ['features', 'Features'],
  ['target', 'Target'], ['model', 'Model'], ['baseline', 'Baseline'], ['result', 'Observed result'], ['limits', 'Limitations']]
function DatasetCard({ card }: { card: Card }) {
  return (
    <Expander label="Dataset & experiment card">
      <div style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '3px 12px' }}>
        {CARD_LABELS.map(([k, l]) => <div key={k} style={{ display: 'contents' }}><b className="xsmall" style={{ whiteSpace: 'nowrap' }}>{l}</b><span className="xsmall">{card[k]}</span></div>)}
      </div>
    </Expander>
  )
}
const ukRowsAll = () => NC.uk.rows as { key: string; mae: number; diffCiLow: number; diffCiHigh: number }[]
const CARDS: Record<string, Card> = {
  currency: { why: 'Invoices are in pounds; a US$ presentation must not mix exchange-rate moves into business performance.', join: 'invoice day → FRED DEXUSUK (US$ per £); weekends carry Friday’s rate', geo: 'not geographic: one rate for every line (all invoicing was in £)', time: 'daily',
    features: 'price_USD = price_GBP × rate; constant-rate revenue at one fixed rate', target: 'Jan–Nov revenue change, 2010 → 2011', model: 'additive bridge: lost products, new products, volume & mix, realised price, translation', baseline: 'reported US$ revenue',
    result: `reported ${fmt.pct(FX.bridge.growthUsd)} vs constant-rate ${fmt.pct(FX.bridge.growthConstantCurrency)}; FRED and ECB agree within ${fmt.pct(FX.crossCheck.meanAbsRelativeGap, 2)}`, limits: 'Converting to dollars does not mean sales happened in the US; “price” mixes list prices with quantity discounts.' },
  fx: { why: 'A weaker pound makes UK goods cheaper for foreign buyers; that could move export demand.', join: 'buyer country → its currency → ECB cross rate per £, monthly mean', geo: 'country (currency area)', time: 'monthly, lags 0–2',
    features: 'log(buyer currency per £), lagged; country and month fixed effects', target: 'log(1 + monthly export revenue in £ list-price terms)', model: 'two-way fixed-effects OLS; cluster bootstrap over countries; lead placebo', baseline: 'zero effect',
    result: `long-run ${FX.elasticity.longRun.estimate.toFixed(1)} (CI ${FX.elasticity.longRun.ciLow.toFixed(1)} to ${FX.elasticity.longRun.ciHigh.toFixed(1)}): not detectable`, limits: 'Mostly euro markets, two years, lumpy importers; association only.' },
  calendars: { why: 'Holidays close businesses and shift ordering; that is a direct, mechanical effect on daily orders.', join: 'country × day → Nager.Date national holidays', geo: 'country (regional holidays excluded)', time: 'daily',
    features: 'holiday flag, days to / since holiday, export-weighted holiday share', target: 'orders per country-day vs the same weekday in surrounding weeks', model: 'event study pooled over holidays; event bootstrap', baseline: 'index 1 = a normal day',
    result: 'UK orders stop on bank holidays; export markets order about half as much on their own holidays', limits: `${CAL.holidayMarkets} of 40 markets covered; tiny daily counts in small markets.` },
  weather: { why: 'Weather could change what people want this week (warm-weather vs cold-weather ranges).', join: 'country × day → ERA5 at the market’s label point (UK: central England)', geo: 'one point per country', time: 'daily, analysed weekly',
    features: 'temperature anomaly (vs smoothed day-of-year normal), rain, sun', target: 'weekly category share of UK revenue; weekly product units', model: 'OLS with month fixed effects; 4-week block bootstrap', baseline: 'no weather effect',
    result: `total ${WX.totalDemand.pctPerDegree.toFixed(1)}%/°C (n.s.); ${WX.productsSignificant} of ${WX.productsTested} products respond vs ~${(WX.productsTested * 0.01).toFixed(0)} by chance`, limits: 'Wholesale buyers stock ahead, which dilutes same-week weather; one point per country.' },
  nowcast: { why: 'If context is useful at all, it should show up where it is aligned in time with the target.', join: 'day → UK holidays and weather; export-weighted holidays, weather, FX index (lag 7), OECD confidence (lag 1 month)', geo: 'UK; export total weighted by 2010 revenue', time: 'daily',
    features: 'four blocks: calendar · holidays · weather · FX & confidence', target: 'invoices per day', model: 'Poisson gradient boosting (R gbm), rolling origin by month (Jan–Nov 2011)', baseline: 'calendar-only model (and seasonal naive)',
    result: `UK MAE ${ukRowsAll().find((r) => r.key === 'calendar')!.mae.toFixed(2)} → ${ukRowsAll().find((r) => r.key === 'weather')!.mae.toFixed(2)} orders/day`, limits: 'Observed weather = a nowcast, not a forecast; not comparable with the country-quarter revenue MAE (different target and unit).' },
  semantics: { why: 'Description is an original column that the models had only used through keyword categories.', join: 'stock code → its canonical name', geo: 'n/a', time: 'n/a (cold start uses first-sale date)',
    features: 'TF-IDF of names (colours/sizes removed) → 48-d; basket SVD → 48-d', target: 'a new product’s top-10 basket partners (by lift)', model: `K-Means families (k = ${SEM.themes.length}); nearest names for cold start`, baseline: 'random products; bestsellers',
    result: `precision@10 ${fmt.pct(SEM.coldStart.names.precisionAtK, 1)} vs ${fmt.pct(SEM.coldStart.random.precisionAtK, 1)} random`, limits: 'Low absolute precision; names in English only; families are descriptive labels, not a taxonomy.' },
}

/* ------------------------------------------------------------------ shared: horizontal interval (forest) plot */
type ForestRow = { label: string; v: number; lo: number; hi: number; tone?: 'hl' | 'base' | 'muted' }
function Forest({ rows, format, zeroLabel, better }: { rows: ForestRow[]; format: (v: number) => string; zeroLabel?: string; better?: 'left' | 'right' }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const lab = Math.max(Math.min(170, w * 0.36), Math.min(Math.max(...rows.map((r) => r.label.length)) * 7.2 + 18, w * 0.45))
  const ext = Math.max(...rows.map((r) => Math.max(Math.abs(r.lo), Math.abs(r.hi)))) * 1.12
  const x = d3.scaleLinear([-ext, ext], [lab, w - 70])
  const rh = 32
  const H = rows.length * rh + 34
  const col = (t?: ForestRow['tone']) => (t === 'hl' ? 'var(--orange)' : t === 'base' ? 'var(--baseline)' : t === 'muted' ? 'var(--muted-mark)' : 'var(--blue)')
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H}>
        <line x1={x(0)} x2={x(0)} y1={0} y2={H - 26} stroke="var(--ink)" strokeWidth={1.2} />
        <text x={x(0)} y={H - 10} textAnchor="middle" fontSize={10.5} fill="var(--ink-muted)">{zeroLabel ?? '0'}</text>
        {better && <text x={better === 'left' ? lab : w - 70} y={H - 10} textAnchor={better === 'left' ? 'start' : 'end'} fontSize={10.5} fill="var(--green)">{better === 'left' ? '← better' : 'better →'}</text>}
        {rows.map((r, i) => {
          const y = i * rh + 16
          return (
            <motion.g key={r.label} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.08 * i }}
              onMouseMove={(e) => setTip(tipAt(e, <><b>{r.label}</b><br />{format(r.v)} (95% CI {format(r.lo)} to {format(r.hi)})</>))}>
              <rect x={0} y={y - rh / 2} width={w} height={rh} fill="transparent" />
              <text x={lab - 10} y={y + 4} textAnchor="end" fontSize={12.5} fontWeight={r.tone === 'hl' ? 650 : 450}>{r.label}</text>
              <line x1={x(r.lo)} x2={x(r.hi)} y1={y} y2={y} stroke={col(r.tone)} strokeWidth={2.4} strokeLinecap="round" />
              <circle cx={x(r.v)} cy={y} r={6} fill={col(r.tone)} stroke="var(--gap)" strokeWidth={2} />
              <text x={w - 64} y={y + 4} fontSize={11.5} className="num" fill={r.hi < 0 || r.lo > 0 ? 'var(--ink)' : 'var(--ink-muted)'}>{format(r.v)}</text>
            </motion.g>
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}

/* ------------------------------------------------------------------ E1 currency bridge */
type Step = { key: string; label: string; value: number }
function Waterfall({ highlightFx }: { highlightFx: boolean }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const steps = FX.bridge.steps as Step[]
  const h = 300, m = { l: 52, r: 8, t: 22, b: 58 }
  const bars: (Step & { y0: number; y1: number })[] = []
  for (const s of steps) {
    const before = bars.length ? bars[bars.length - 1].y1 : 0
    bars.push(s.key === 'start' || s.key === 'end' ? { ...s, y0: 0, y1: s.value } : { ...s, y0: before, y1: before + s.value })
  }
  const lo = Math.min(...bars.map((b) => Math.min(b.y0, b.y1))) * 0.86
  const hi = Math.max(...bars.map((b) => Math.max(b.y0, b.y1))) * 1.04
  const x = d3.scaleBand(bars.map((b) => b.key), [m.l, w - m.r]).padding(0.28)
  const y = d3.scaleLinear([lo, hi], [h - m.b, m.t]).nice()
  const color = (b: Step) => (b.key === 'start' || b.key === 'end' ? 'var(--ink-soft)' : b.key === 'fxTranslation' ? 'url(#fxHatch)' : b.value >= 0 ? 'var(--blue)' : 'var(--orange)')
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h}>
        <defs>
          <pattern id="fxHatch" width="6" height="6" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
            <rect width="6" height="6" fill="var(--amber-soft)" /><line x1="0" y1="0" x2="0" y2="6" stroke="var(--amber)" strokeWidth="3" />
          </pattern>
        </defs>
        <g className="grid">{y.ticks(4).map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />)}</g>
        <g className="axis">{y.ticks(4).map((t) => <text key={t} x={m.l - 6} y={y(t) + 4} textAnchor="end">{`$${(t / 1e6).toFixed(1)}M`}</text>)}</g>
        {bars.map((b, i) => {
          const top = y(Math.max(b.y0, b.y1)), bottom = y(Math.min(b.y0, b.y1))
          const dim = highlightFx && b.key !== 'fxTranslation' && b.key !== 'start' && b.key !== 'end'
          return (
            <g key={b.key} opacity={dim ? 0.35 : 1} style={{ transition: 'opacity .4s' }}
              onMouseMove={(e) => setTip(tipAt(e, <><b>{b.label}</b><br />{b.key === 'start' || b.key === 'end' ? fmt.usdK(b.value) : `${b.value >= 0 ? '+' : ''}${fmt.usdK(b.value)}`}</>))}>
              <motion.rect x={x(b.key)} width={x.bandwidth()} rx={3} fill={color(b)} stroke={b.key === 'fxTranslation' ? 'var(--amber)' : 'none'}
                initial={{ y: y(lo), height: 0 }} animate={{ y: top, height: Math.max(2, bottom - top) }} transition={{ delay: 0.12 * i, duration: 0.5 }} />
              {i < bars.length - 1 && <line x1={x(b.key)! + x.bandwidth()} x2={x(bars[i + 1].key)} y1={y(b.y1)} y2={y(b.y1)} stroke="var(--rule-strong)" strokeDasharray="3 2" />}
              <text x={x(b.key)! + x.bandwidth() / 2} y={top - 6} textAnchor="middle" fontSize={11} className="num" fontWeight={600}>
                {b.key === 'start' || b.key === 'end' ? fmt.usdK(b.value) : `${b.value >= 0 ? '+' : '−'}${fmt.usdK(Math.abs(b.value))}`}
              </text>
              <foreignObject x={x(b.key)! - 8} y={h - m.b + 6} width={x.bandwidth() + 16} height={50}>
                <div style={{ fontSize: 10.5, lineHeight: 1.2, textAlign: 'center', color: 'var(--ink-soft)' }}>{b.label}</div>
              </foreignObject>
            </g>
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function CurrencyLines() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const data = (FX.monthly as { month: string; revenueUsd: number; revenueConstantRate: number; usdPerGbp: number }[]).filter((d) => d.month < '2011-12')
  const h = 170, m = { l: 48, r: 10, t: 10, b: 22 }
  const x = d3.scalePoint(data.map((d) => d.month), [m.l, w - m.r])
  const y = d3.scaleLinear([0, d3.max(data, (d) => Math.max(d.revenueUsd, d.revenueConstantRate))! * 1.05], [h - m.b, m.t]).nice()
  const line = (k: 'revenueUsd' | 'revenueConstantRate') => d3.line<typeof data[0]>().x((d) => x(d.month)!).y((d) => y(d[k]))(data) ?? ''
  const rates = FX.daily as { date: string; rate: number }[]
  const rh = 70
  const rx = d3.scaleTime(d3.extent(rates, (d) => new Date(d.date)) as [Date, Date], [m.l, w - m.r])
  const ry = d3.scaleLinear(d3.extent(rates, (d) => d.rate) as [number, number], [rh - 16, 6]).nice()
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h} onMouseMove={(e) => {
        const b = e.currentTarget.getBoundingClientRect(); const i = Math.max(0, Math.min(data.length - 1, Math.round((e.clientX - b.left - m.l) / x.step())))
        const d = data[i]; setTip({ x: x(d.month)!, y: y(d.revenueUsd), html: <><b>{d.month}</b><br />Reported {fmt.usdK(d.revenueUsd)}<br />At a fixed ${FX.fixedRate.toFixed(3)}/£: {fmt.usdK(d.revenueConstantRate)}<br />Month rate ${d.usdPerGbp.toFixed(3)}/£</> })
      }}>
        <g className="grid">{y.ticks(3).map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />)}</g>
        <g className="axis">
          {y.ticks(3).map((t) => <text key={t} x={m.l - 6} y={y(t) + 4} textAnchor="end">{t ? `$${(t / 1e6).toFixed(1)}M` : '0'}</text>)}
          {data.filter((_, i) => i % 4 === 0).map((d) => <text key={d.month} x={x(d.month)} y={h - 6} textAnchor="middle">{d.month}</text>)}
        </g>
        <path d={line('revenueConstantRate')} fill="none" stroke="var(--baseline)" strokeWidth={2} strokeDasharray="5 4" />
        <motion.path d={line('revenueUsd')} fill="none" stroke="var(--blue)" strokeWidth={2} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1 }} />
        {tip && <line x1={tip.x} x2={tip.x} y1={m.t} y2={h - m.b} stroke="var(--rule-strong)" />}
      </svg>
      <div className="legend" style={{ margin: '2px 0 6px 48px' }}>
        <span><i style={{ background: 'var(--blue)' }} />Reported in USD</span>
        <span><i style={{ background: 'var(--baseline)' }} />Same sterling sales at one fixed rate</span>
      </div>
      <svg width={w} height={rh}>
        <text x={m.l} y={10} fontSize={10.5} fill="var(--ink-muted)">FRED daily rate, US$ per £</text>
        <path d={d3.line<{ date: string; rate: number }>().x((d) => rx(new Date(d.date))).y((d) => ry(d.rate))(rates) ?? ''} fill="none" stroke="var(--amber)" strokeWidth={1.5} />
        <g className="axis">{ry.ticks(3).map((t) => <text key={t} x={m.l - 6} y={ry(t) + 4} textAnchor="end">{t.toFixed(2)}</text>)}</g>
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function E1({ step, n }: SlideProps) {
  const b = FX.bridge
  const fxShare = (b.growthUsd - b.growthConstantCurrency) / b.growthUsd
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · currency" title={<>In dollars, 2011 grew {fmt.pct(b.growthUsd)}. The business grew {fmt.pct(b.growthConstantCurrency)}.</>}
        lede="Every price is restated from sterling at its invoice-day exchange rate (FRED). The sales were still British; dollars are the reporting unit. Holding the rate fixed separates what the company did from what the pound did." />
      <div className="body cols-73">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>USD revenue bridge, Jan–Nov 2010 → Jan–Nov 2011</h3><Tag kind="historical" /></div>
          <Waterfall highlightFx={step >= 1} />
          <div className="legend">
            <span><i style={{ background: 'var(--blue)' }} />adds revenue</span><span><i style={{ background: 'var(--orange)' }} />removes revenue</span>
            <span><i style={{ background: 'repeating-linear-gradient(45deg, var(--amber) 0 3px, var(--amber-soft) 3px 6px)' }} />exchange-rate translation (not the business)</span>
          </div>
        </div>
        <div className="stack">
          <div className="card" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <Stat value={fmt.signedPct(b.growthUsd)} label="reported growth in USD" />
            <Stat value={fmt.signedPct(b.growthConstantCurrency)} label="growth at a constant exchange rate" accent />
          </div>
          <div className="card"><CurrencyLines /></div>
          <AnimatePresence>{step >= 1 && (
            <motion.div className="callout" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <b>{fmt.pct(fxShare, 0)} of reported growth was the pound</b> (${b.usdPerGbp2010.toFixed(3)} → ${b.usdPerGbp2011.toFixed(3)}). The real engine was the range: {fmt.int(b.productsLaunched)} new products added {fmt.usdK(b.steps[2].value)} while sales of continuing products fell.
            </motion.div>
          )}</AnimatePresence>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.currency} /></div>
      <Sources files={['outputs/metrics/enrichmentFx.json (bridge)', 'data/external/fredDexusuk.csv', 'reports/14_enrichment.md §1']} />
    </>
  )
}

/* ------------------------------------------------------------------ E2 FX elasticity */
type Tail = { iso3: string; currency: string; poundChangePct: number; revenue2011: number }
function PoundMoves() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const seen = new Set<string>()
  const rows = (FX.tailwinds as Tail[]).filter((t) => (t.currency === 'EUR' ? (seen.has('EUR') ? false : (seen.add('EUR'), true)) : true)).slice(0, 10)
    .sort((a, b) => a.poundChangePct - b.poundChangePct)
  const lab = 150, rh = 27
  const ext = Math.max(...rows.map((r) => Math.abs(r.poundChangePct))) * 1.15
  // leave room left of the longest negative bar for its value label
  const x = d3.scaleLinear([-ext, ext], [lab + 46, w - 50])
  const H = rows.length * rh + 26
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H}>
        <line x1={x(0)} x2={x(0)} y1={0} y2={H - 22} stroke="var(--ink-muted)" />
        <text x={x(-ext)} y={H - 6} fontSize={10.5} fill="var(--blue)">← pound cheaper for buyers</text>
        <text x={x(ext)} y={H - 6} fontSize={10.5} textAnchor="end" fill="var(--orange)">pound dearer →</text>
        {rows.map((r, i) => {
          const y = i * rh + 6
          const label = r.currency === 'EUR' ? 'Euro area' : `${countryName(r.iso3)}`
          return (
            <g key={r.iso3} onMouseMove={(e) => setTip(tipAt(e, <><b>{label} ({r.currency})</b><br />Pound {pctPts(r.poundChangePct)} in {r.currency}, Sep–Nov 2011 vs prior 12 months</>))}>
              <rect x={0} y={y - 2} width={w} height={rh} fill="transparent" />
              <text x={lab - 8} y={y + 13} textAnchor="end" fontSize={12}>{label} <tspan fill="var(--ink-muted)" fontSize={10.5}>{r.currency}</tspan></text>
              <motion.rect y={y + 3} height={14} rx={3} fill={r.poundChangePct < 0 ? 'var(--blue)' : 'var(--orange)'}
                initial={{ x: x(0), width: 0 }} animate={{ x: Math.min(x(0), x(r.poundChangePct)), width: Math.abs(x(r.poundChangePct) - x(0)) }} transition={{ delay: 0.05 * i, duration: 0.6 }} />
              <text x={r.poundChangePct < 0 ? x(r.poundChangePct) - 4 : x(r.poundChangePct) + 4} y={y + 14} textAnchor={r.poundChangePct < 0 ? 'end' : 'start'} fontSize={11} className="num">{pctPts(r.poundChangePct)}</text>
            </g>
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function E2({ step, n }: SlideProps) {
  const el = FX.elasticity
  const lr = el.longRun as Interval & { pNonNegative: number }
  const rows: ForestRow[] = [
    ...(el.coefficients as (Interval & { lagMonths: number })[]).map((c) => ({ label: c.lagMonths === 0 ? 'Same month' : `${c.lagMonths} month${c.lagMonths > 1 ? 's' : ''} later`, v: c.estimate, lo: c.ciLow, hi: c.ciHigh })),
    { label: 'Long run (sum)', v: lr.estimate, lo: lr.ciLow, hi: lr.ciHigh, tone: 'hl' },
    { label: 'Placebo: next month’s rate', v: el.placeboLead.estimate, lo: el.placeboLead.ciLow, hi: el.placeboLead.ciHigh, tone: 'muted' },
  ]
  const euroMarkets = (el.markets as string[]).filter((m) => (FX.tailwinds as Tail[]).find((t) => t.iso3 === m)?.currency === 'EUR').length
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · currency" title="Does a cheaper pound sell more abroad? Not detectably."
        lede="The ECB’s daily rates give each buyer’s own price of a £1 item. A two-way fixed-effects panel asks whether export demand moves when that price does." />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>How the pound moved in each buyer’s currency</h3><Tag kind="historical" /></div>
          <PoundMoves />
          <p className="xsmall muted">Most export revenue is priced against the euro, which moved {pctPts(((FX.tailwinds as Tail[]).find((t) => t.currency === 'EUR')?.poundChangePct) ?? 0)}. The franc and yen moves were large: Switzerland, the top-scored market, became cheaper to buy from.</p>
        </div>
        <div className="card stack" style={{ opacity: step >= 1 ? 1 : 0.25, transition: 'opacity .4s' }}>
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Elasticity of export revenue to the pound</h3><Tag kind="test" label={`${el.marketMonths} market-months · cluster bootstrap`} /></div>
          {step >= 1 && <Forest rows={rows} format={(v) => v.toFixed(1)} zeroLabel="0 = no response" />}
          <div className="callout neutral small">
            <b>Point estimate {lr.estimate.toFixed(1)}, interval {lr.ciLow.toFixed(0)} to +{lr.ciHigh.toFixed(0)}.</b> {euroMarkets} of the {el.markets.length} markets share the euro, so after month effects only a few currencies identify the effect. The placebo (future rates) is just as large, so the panel cannot separate a currency effect from noise.
          </div>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.fx} /></div>
      <Sources files={['outputs/metrics/enrichmentFx.json (elasticity, tailwinds)', 'data/external/ecbEurofxref.csv', 'reports/14_enrichment.md §1']} tags={['test']} />
    </>
  )
}

/* ------------------------------------------------------------------ E3 calendars */
type Ev = { offset: number; index: number; ciLow: number; ciHigh: number }
function EventStudy() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const series = [{ k: 'UK bank holidays', d: CAL.ukEventStudy as Ev[], c: 'var(--blue)' }, { k: 'Export-market holidays', d: CAL.exportEventStudy as Ev[], c: 'var(--orange)' }]
  const h = 260, m = { l: 40, r: 12, t: 14, b: 30 }
  const x = d3.scaleLinear([-7, 7], [m.l, w - m.r])
  const y = d3.scaleLinear([0, 1.8], [h - m.b, m.t])
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h} onMouseMove={(e) => {
        const b = e.currentTarget.getBoundingClientRect(); const o = Math.round(x.invert(e.clientX - b.left))
        const u = series[0].d.find((r) => r.offset === o), ex = series[1].d.find((r) => r.offset === o)
        if (u && ex) setTip({ x: x(o), y: y(Math.max(u.index, ex.index)), html: <><b>{o === 0 ? 'Holiday' : `${Math.abs(o)} day${Math.abs(o) > 1 ? 's' : ''} ${o < 0 ? 'before' : 'after'}`}</b><br />UK: {u.index.toFixed(2)}× usual<br />Exports: {ex.index.toFixed(2)}× usual</> })
      }}>
        <g className="grid">{[0.5, 1, 1.5].map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />)}</g>
        <line x1={m.l} x2={w - m.r} y1={y(1)} y2={y(1)} stroke="var(--ink-muted)" strokeDasharray="4 3" />
        <line x1={x(0)} x2={x(0)} y1={m.t} y2={h - m.b} stroke="var(--rule-strong)" />
        <g className="axis">
          {[0, 0.5, 1, 1.5].map((t) => <text key={t} x={m.l - 6} y={y(t) + 4} textAnchor="end">{t}×</text>)}
          {[-7, -5, -3, -1, 0, 1, 3, 5, 7].map((t) => <text key={t} x={x(t)} y={h - 10} textAnchor="middle">{t === 0 ? 'holiday' : t > 0 ? `+${t}` : t}</text>)}
        </g>
        {series.map((s, j) => (
          <g key={s.k}>
            <path d={d3.area<Ev>().x((d) => x(d.offset)).y0((d) => y(Math.min(1.8, d.ciLow))).y1((d) => y(Math.min(1.8, d.ciHigh)))(s.d) ?? ''} fill={s.c} opacity={0.1} />
            <motion.path d={d3.line<Ev>().x((d) => x(d.offset)).y((d) => y(d.index))(s.d) ?? ''} fill="none" stroke={s.c} strokeWidth={2}
              initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1, delay: j * 0.3 }} />
            {s.d.map((d) => <circle key={d.offset} cx={x(d.offset)} cy={y(d.index)} r={d.offset === 0 ? 5 : 3} fill={s.c} stroke="var(--gap)" strokeWidth={1.5} />)}
          </g>
        ))}
        {tip && <line x1={tip.x} x2={tip.x} y1={m.t} y2={h - m.b} stroke="var(--rule-strong)" />}
      </svg>
      <div className="legend"><span><i style={{ background: 'var(--blue)' }} />UK bank holidays ({CAL.ukEvents})</span><span><i style={{ background: 'var(--orange)' }} />Each export market’s own holidays ({CAL.exportEvents})</span><span>bands: 95% bootstrap interval</span></div>
      <Tip tip={tip} />
    </div>
  )
}
type Win = { iso3: string; season: number; orders: number; p25Date: string; p50Date: string; p75Date: string; p25DaysBefore: number; p50DaysBefore: number; p75DaysBefore: number }
export function ChristmasClock() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const latest = new Map<string, Win>()
  for (const r of CAL.christmasWindows as Win[]) if (!latest.has(r.iso3) || latest.get(r.iso3)!.season < r.season) latest.set(r.iso3, r)
  const rows = [...latest.values()].sort((a, b) => b.p50DaysBefore - a.p50DaysBefore)
  const lab = 108, rh = 25
  const x = d3.scaleLinear([130, 0], [lab, w - 14])
  const H = rows.length * rh + 34
  const marks = [{ d: 116, l: '1 Sep' }, { d: 85, l: '1 Oct' }, { d: 54, l: '1 Nov' }, { d: 24, l: '1 Dec' }]
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H}>
        <g className="grid">{marks.map((mk) => <line key={mk.d} x1={x(mk.d)} x2={x(mk.d)} y1={0} y2={H - 26} />)}</g>
        <g className="axis">{marks.map((mk) => <text key={mk.d} x={x(mk.d)} y={H - 8} textAnchor="middle">{mk.l}</text>)}</g>
        {rows.map((r, i) => {
          const y = i * rh + 12
          const gb = r.iso3 === 'GBR'
          return (
            <g key={r.iso3} onMouseMove={(e) => setTip(tipAt(e, <><b>{countryName(r.iso3)}, {r.season}</b><br />25% of seasonal-range revenue by {r.p25Date.slice(5)}<br />half by {r.p50Date.slice(5)} ({r.p50DaysBefore} days before Christmas)<br />75% by {r.p75Date.slice(5)} · {r.orders} orders</>))}>
              <rect x={0} y={y - rh / 2} width={w} height={rh} fill="transparent" />
              <text x={lab - 8} y={y + 4} textAnchor="end" fontSize={12} fontWeight={gb ? 650 : 450}>{countryName(r.iso3)}</text>
              <motion.line y1={y} y2={y} stroke={gb ? 'var(--baseline)' : 'var(--blue)'} strokeWidth={8} strokeLinecap="round" opacity={0.35}
                initial={{ x1: x(r.p50DaysBefore), x2: x(r.p50DaysBefore) }} animate={{ x1: x(r.p25DaysBefore), x2: x(r.p75DaysBefore) }} transition={{ duration: 0.6, delay: 0.04 * i }} />
              <circle cx={x(r.p50DaysBefore)} cy={y} r={5.5} fill={gb ? 'var(--ink-soft)' : 'var(--orange)'} stroke="var(--gap)" strokeWidth={1.5} />
            </g>
          )
        })}
      </svg>
      <div className="legend"><span><i style={{ background: 'var(--blue)', opacity: 0.4 }} />25–75% of the season’s seasonal-range revenue</span><span><i style={{ background: 'var(--orange)', borderRadius: 5 }} />half ordered</span></div>
      <Tip tip={tip} />
    </div>
  )
}
function E3({ n }: SlideProps) {
  const uk0 = (CAL.ukEventStudy as Ev[]).find((r) => r.offset === 0)!
  const ex0 = (CAL.exportEventStudy as Ev[]).find((r) => r.offset === 0)!
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · calendars" title="Every market runs on its own calendar"
        lede={`${fmt.int(CAL.holidayRows)} public holidays for ${CAL.holidayMarkets} markets (Nager.Date) joined on country and day. Orders are compared with the same weekday in the surrounding weeks.`} />
      <div className="body cols-2">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Orders around a public holiday</h3><Tag kind="historical" /></div>
          <EventStudy />
          <div className="row" style={{ gap: 24 }}>
            <Stat sm value={`${uk0.index.toFixed(2)}×`} label="UK orders on a bank holiday" />
            <Stat sm accent value={`${ex0.index.toFixed(2)}×`} label={`a market’s orders on its own holiday (CI ${ex0.ciLow.toFixed(2)}–${ex0.ciHigh.toFixed(2)})`} />
          </div>
        </div>
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>The Christmas clock: when each market buys seasonal ranges</h3><Tag kind="historical" /></div>
          <ChristmasClock />
          <p className="xsmall muted">Latest season with ≥ 12 seasonal-range orders. The UK calendar is the wrong clock for exports: a catalogue that lands on the UK’s date is weeks late for the earliest markets.</p>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.calendars} /></div>
      <Sources files={['outputs/metrics/enrichmentCalendar.json', 'data/external/publicHolidays.json', 'reports/14_enrichment.md §2']} />
    </>
  )
}

/* ------------------------------------------------------------------ E4 weather */
type WCat = { category: string; pctPerDegree: number; ciLow: number; ciHigh: number; revenueShare: number }
function WeatherBars() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const rows = [...(WX.categories as WCat[])].sort((a, b) => a.pctPerDegree - b.pctPerDegree)
  const lab = 140, rh = 28
  const ext = Math.max(...rows.map((r) => Math.max(Math.abs(r.ciLow), Math.abs(r.ciHigh)))) * 1.05
  const x = d3.scaleLinear([-ext, ext], [lab, w - 52])
  const H = rows.length * rh + 28
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H}>
        <line x1={x(0)} x2={x(0)} y1={0} y2={H - 22} stroke="var(--ink-muted)" />
        <text x={x(-ext)} y={H - 6} fontSize={10.5} fill="var(--blue)">← gains share in cold weeks</text>
        <text x={x(ext)} y={H - 6} textAnchor="end" fontSize={10.5} fill="var(--orange)">gains share in warm weeks →</text>
        {rows.map((r, i) => {
          const y = i * rh + 6
          const sig = r.ciLow > 0 || r.ciHigh < 0
          return (
            <g key={r.category} onMouseMove={(e) => setTip(tipAt(e, <><b>{categoryLabel(r.category)}</b><br />{pctPts(r.pctPerDegree, 2)} share per +1°C (95% CI {pctPts(r.ciLow, 1)} to {pctPts(r.ciHigh, 1)})<br />{fmt.pct(r.revenueShare)} of UK revenue</>))}>
              <rect x={0} y={y - 2} width={w} height={rh} fill="transparent" />
              <text x={lab - 8} y={y + 13} textAnchor="end" fontSize={12} fontWeight={sig ? 650 : 450}>{categoryLabel(r.category)}</text>
              <motion.rect y={y + 4} height={12} rx={3} fill={r.pctPerDegree < 0 ? 'var(--blue)' : 'var(--orange)'} opacity={sig ? 1 : 0.45}
                initial={{ x: x(0), width: 0 }} animate={{ x: Math.min(x(0), x(r.pctPerDegree)), width: Math.abs(x(r.pctPerDegree) - x(0)) }} transition={{ delay: 0.04 * i, duration: 0.5 }} />
              <line x1={x(r.ciLow)} x2={x(r.ciHigh)} y1={y + 10} y2={y + 10} stroke="var(--ink)" strokeWidth={1.2} opacity={0.6} />
            </g>
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function ChanceBar() {
  const expected = WX.productsTested * 0.01
  const max = Math.max(WX.productsSignificant, expected) * 1.15
  return (
    <div className="stack" style={{ gap: 8 }}>
      {[{ l: 'Products that respond to temperature (1% test)', v: WX.productsSignificant, c: 'var(--orange)' }, { l: 'Expected by pure chance', v: expected, c: 'var(--baseline)' }].map((r, i) => (
        <div key={r.l}>
          <div className="small" style={{ display: 'flex', justifyContent: 'space-between' }}><span>{r.l}</span><b className="num">{r.v.toFixed(0)}</b></div>
          <div style={{ height: 14, background: 'var(--sunken)', borderRadius: 4, overflow: 'hidden' }}>
            <motion.div initial={{ width: 0 }} animate={{ width: `${(r.v / max) * 100}%` }} transition={{ delay: 0.2 * i, duration: 0.7 }} style={{ height: '100%', background: r.c, borderRadius: 4 }} />
          </div>
        </div>
      ))}
    </div>
  )
}
function E4({ n }: SlideProps) {
  const t = WX.totalDemand
  type P = { description: string; pctPerDegree: number }
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · weather" title="Weather reshuffles the basket; it barely moves the total"
        lede={`ERA5 reanalysis (Open-Meteo) for every market, joined by day. Weather is measured as an anomaly: degrees above or below that date’s normal, so seasonality is never mistaken for weather. ${WX.weeks} full UK weeks.`} />
      <div className="body cols-73">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Change in a category’s share of weekly UK revenue per +1°C anomaly</h3><Tag kind="historical" /></div>
          <WeatherBars />
          <p className="xsmall muted">Month fixed effects; 4-week block bootstrap. Faded bars: interval includes zero. One standard deviation of weekly anomaly = {WX.anomalySd.toFixed(1)}°C.</p>
        </div>
        <div className="stack">
          <div className="card">
            <div className="bignum">{pctPts(t.pctPerDegree)}</div>
            <div className="small muted" style={{ marginTop: 6 }}>total weekly demand per +1°C (95% CI {pctPts(t.ciLow)} to {pctPts(t.ciHigh)}): <b>no reliable effect on the total</b></div>
          </div>
          <div className="card stack">
            <h3>Product level: a real but narrow signal</h3>
            <ChanceBar />
            <div className="row xsmall" style={{ gap: 18, alignItems: 'flex-start' }}>
              <div><b style={{ color: 'var(--blue)' }}>Colder week</b>{(WX.coldProducts as P[]).slice(0, 3).map((p) => <div key={p.description} className="muted">{titleCase(p.description)} <span className="num">{pctPts(-p.pctPerDegree, 0)}/°C colder</span></div>)}</div>
              <div><b style={{ color: 'var(--orange)' }}>Warmer week</b>{(WX.warmProducts as P[]).slice(0, 3).map((p) => <div key={p.description} className="muted">{titleCase(p.description)} <span className="num">{pctPts(p.pctPerDegree, 0)}/°C</span></div>)}</div>
            </div>
          </div>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.weather} /></div>
      <Sources files={['outputs/metrics/enrichmentWeather.json', 'data/external/weatherDaily.json', 'reports/14_enrichment.md §2']} />
    </>
  )
}

/* ------------------------------------------------------------------ E5 nowcast */
type NRow = { key: string; label: string; mae: number; wape: number; maeHolidayDays: number | null; diffVsCalendar: number; diffCiLow: number; diffCiHigh: number }
type NSample = { date: string; actual: number; calendar: number; full: number; holidays: number }
export function NowcastLine({ scope }: { scope: 'uk' | 'exports' }) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const data = NC[scope].sample as NSample[]
  const holidays = new Map((CAL.ukHolidays as [string, string][]).map(([d, nm]) => [d, nm]))
  const h = 230, m = { l: 36, r: 10, t: 12, b: 24 }
  const x = d3.scaleTime([new Date(data[0].date), new Date(data[data.length - 1].date)], [m.l, w - m.r])
  const y = d3.scaleLinear([0, d3.max(data, (d) => Math.max(d.actual, d.calendar, d.full))! * 1.05], [h - m.b, m.t]).nice()
  const ln = (k: 'actual' | 'calendar' | 'full') => d3.line<NSample>().x((d) => x(new Date(d.date))).y((d) => y(d[k]))(data) ?? ''
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h} onMouseMove={(e) => {
        const b = e.currentTarget.getBoundingClientRect(); const t = x.invert(e.clientX - b.left)
        const d = data.reduce((a, c) => (Math.abs(+new Date(c.date) - +t) < Math.abs(+new Date(a.date) - +t) ? c : a))
        setTip({ x: x(new Date(d.date)), y: y(d.actual), html: <><b>{d.date}</b>{holidays.get(d.date) && <> · {holidays.get(d.date)}</>}<br />Actual {d.actual} orders<br />Calendar-only {d.calendar.toFixed(1)} · full {d.full.toFixed(1)}</> })
      }}>
        <g className="grid">{y.ticks(4).map((t) => <line key={t} x1={m.l} x2={w - m.r} y1={y(t)} y2={y(t)} />)}</g>
        {data.filter((d) => holidays.has(d.date)).map((d) => (
          <g key={d.date}>
            <rect x={x(new Date(d.date)) - 5} y={m.t} width={10} height={h - m.t - m.b} fill="var(--amber-soft)" />
            <text x={x(new Date(d.date))} y={m.t + 10} textAnchor="middle" fontSize={9.5} fill="var(--amber)">★</text>
          </g>
        ))}
        <g className="axis">
          {y.ticks(4).map((t) => <text key={t} x={m.l - 6} y={y(t) + 4} textAnchor="end">{t}</text>)}
          {x.ticks(4).map((t) => <text key={+t} x={x(t)} y={h - 6} textAnchor="middle">{d3.timeFormat('%d %b')(t)}</text>)}
        </g>
        <path d={ln('actual')} fill="none" stroke="var(--ink-soft)" strokeWidth={1.2} opacity={0.6} />
        <path d={ln('calendar')} fill="none" stroke="var(--baseline)" strokeWidth={2} strokeDasharray="4 3" />
        <motion.path d={ln('full')} fill="none" stroke="var(--orange)" strokeWidth={2} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.2 }} />
        {tip && <line x1={tip.x} x2={tip.x} y1={m.t} y2={h - m.b} stroke="var(--rule-strong)" />}
      </svg>
      <div className="legend">
        <span><i style={{ background: 'var(--ink-soft)' }} />actual orders</span><span><i style={{ background: 'var(--baseline)' }} />calendar-only model</span>
        <span><i style={{ background: 'var(--orange)' }} />+ holidays, weather, markets</span><span style={{ color: 'var(--amber)' }}>★ UK bank holiday</span>
      </div>
      <Tip tip={tip} />
    </div>
  )
}
/* ------------------------------------------------------------------ resolution zoom: years → days */
export function ResolutionZoom() {
  const uk = NC.uk.rows as NRow[]
  const cal = uk.find((r) => r.key === 'calendar')!, wx = uk.find((r) => r.key === 'weather')!, mk = uk.find((r) => r.key === 'markets')!
  const lanes: { l: string; n: number; res: string; tone: 'no' | 'mid' | 'ok' }[] = [
    { l: 'Year', n: 2, res: 'World Bank · Comtrade: no reliable gain', tone: 'no' },
    { l: 'Quarter', n: 8, res: 'country-quarter revenue model (a different task; errors not compared)', tone: 'mid' },
    { l: 'Month', n: 24, res: `FX & confidence on top of daily context: ${fmt.signedPct(mk.mae / wx.mae - 1, 1)} (no gain)`, tone: 'no' },
    { l: 'Day', n: 96, res: `holidays + weather: ${fmt.signedPct(wx.mae / cal.mae - 1, 0)} daily order error`, tone: 'ok' },
  ]
  return (
    <div className="card" style={{ padding: '8px 14px', marginBottom: 12 }}>
      {lanes.map((ln, i) => (
        <div key={ln.l} style={{ display: 'grid', gridTemplateColumns: '64px 1fr 300px', gap: 10, alignItems: 'center', padding: '2px 0' }}>
          <span className="mono xsmall" style={{ textTransform: 'uppercase', letterSpacing: '0.08em' }}>{ln.l}</span>
          <div style={{ display: 'flex', gap: ln.n > 40 ? 1 : 2, height: 12 }}>
            {Array.from({ length: ln.n }, (_, j) => (
              <motion.span key={j} initial={{ scaleY: 0 }} animate={{ scaleY: 1 }} transition={{ delay: 0.2 + i * 0.35 + j * (0.25 / ln.n), duration: 0.25 }}
                style={{ flex: 1, borderRadius: 2, transformOrigin: 'bottom', background: ln.tone === 'ok' ? 'var(--orange)' : ln.tone === 'mid' ? 'var(--cyan)' : 'var(--baseline)', opacity: ln.tone === 'ok' ? 0.9 : 0.5 }} />
            ))}
          </div>
          <motion.span className={`pill ${ln.tone}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.45 + i * 0.35 }} style={{ justifySelf: 'start', whiteSpace: 'normal' }}>{ln.res}</motion.span>
        </div>
      ))}
    </div>
  )
}

function E5({ step, n }: SlideProps) {
  const [scope, setScope] = useState<'uk' | 'exports'>('uk')
  const rows = NC[scope].rows as NRow[]
  const cal = rows.find((r) => r.key === 'calendar')!
  const best = rows.filter((r) => r.key !== 'seasonalNaive').reduce((a, b) => (a.mae < b.mae ? a : b))
  const forest: ForestRow[] = rows.filter((r) => r.key !== 'calendar').map((r) => ({
    label: r.label.replace('Seasonal naive (same weekday last year)', 'Seasonal naive'), v: r.diffVsCalendar, lo: r.diffCiLow, hi: r.diffCiHigh,
    tone: r.key === best.key ? 'hl' : r.key === 'seasonalNaive' ? 'base' : undefined,
  }))
  const ukCal = (NC.uk.rows as NRow[]).find((r) => r.key === 'calendar')!
  const ukBest = (NC.uk.rows as NRow[]).find((r) => r.key === 'weather')!
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · the payoff" title="The discovery: context helps only at the right resolution"
        lede={`Rolling-origin test: for each month of 2011, a Poisson gradient-boosting model trained on all earlier days predicts every day of that month (${NC.uk.testDays} test days). Feature blocks are added one at a time; the baseline already knows weekdays and season.`} />
      <ResolutionZoom />
      <div className="body cols-37">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <Seg value={scope} onChange={setScope} options={[{ v: 'uk', l: 'UK orders' }, { v: 'exports', l: 'Export orders' }]} />
            <Tag kind="test" />
          </div>
          <h3>Change in daily error vs the calendar-only model <span className="xsmall muted" style={{ fontWeight: 400 }}>(MAE {cal.mae.toFixed(2)} orders/day)</span></h3>
          <Forest key={scope} rows={forest} format={(v) => v.toFixed(2)} zeroLabel="calendar only" better="left" />
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <Stat sm accent value={fmt.signedPct(best.diffVsCalendar / cal.mae)} label={`daily error, best model (${best.label.replace('+ ', '')})`} />
            {best.maeHolidayDays !== null && cal.maeHolidayDays !== null && <Stat sm value={fmt.signedPct(best.maeHolidayDays / cal.maeHolidayDays - 1, 0)} label={`error on holiday days (${NC[scope].holidayDays} days)`} />}
          </div>
        </div>
        <div className="stack">
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Spring 2011, day by day</h3><Tag kind="prediction" label="out-of-sample predictions" /></div>
            <NowcastLine key={scope} scope={scope} />
          </div>
          <AnimatePresence>{step >= 1 && (
            <motion.div className="callout" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}>
              <b>The same lesson as the annual ablation, from the other side.</b> World Bank and Comtrade (one value per country-year) never helped. Holiday calendars and weather (one value per day) cut UK error from {ukCal.mae.toFixed(1)} to {ukBest.mae.toFixed(1)} orders/day. Exchange rates and consumer confidence, which move monthly, add nothing on top. Context helps when it moves at the speed of the decision.
            </motion.div>
          )}</AnimatePresence>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.nowcast} /></div>
      <Sources files={['outputs/metrics/enrichmentNowcast.json', 'outputs/tables/enrich_nowcast_uk.csv', 'reports/14_enrichment.md §3']} />
    </>
  )
}

/* ------------------------------------------------------------------ E6 semantic map */
type Theme = { theme: number; label: string; products: number; examples: string[]; terms: string[] }
type Mom = { theme: number; label: string; revenue: number; share: number; growth: number | null; products: number }
const themeRank = () => [...(SEM.momentum as Mom[])].sort((a, b) => b.revenue - a.revenue).map((m) => m.theme)
function themeColor(theme: number) {
  const i = themeRank().indexOf(theme)
  return i >= 0 && i < FAMILY_COLORS.length ? FAMILY_COLORS[i] : OTHER
}
function SemanticMap({ sel, setSel }: { sel: number | null; setSel: (t: number | null) => void }) {
  const [ref, w] = useWidth<HTMLDivElement>(700)
  const [tip, setTip] = useState<TipState>(null)
  const pts = SEM.map as { code: string; name: string; x: number; y: number; theme: number; revenue: number }[]
  const h = Math.min(470, Math.max(280, window.innerHeight * 0.4), Math.max(280, w * 0.72))
  const x = useMemo(() => d3.scaleLinear(d3.extent(pts, (p) => p.x) as [number, number], [12, w - 12]), [w, pts])
  const y = useMemo(() => d3.scaleLinear(d3.extent(pts, (p) => p.y) as [number, number], [h - 12, 12]), [h, pts])
  const r = d3.scaleSqrt([0, d3.max(pts, (p) => p.revenue)!], [1.8, 11])
  const themes = new Map((SEM.themes as Theme[]).map((t) => [t.theme, t]))
  return (
    <div className="chartbox no-swipe" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={h}>
        {pts.map((p, i) => {
          const dim = sel !== null && sel !== p.theme
          return (
            <motion.circle key={p.code} cx={x(p.x)} cy={y(p.y)} r={r(p.revenue)} fill={themeColor(p.theme)} stroke="var(--gap)" strokeWidth={0.6}
              initial={{ opacity: 0 }} animate={{ opacity: dim ? 0.08 : 0.85 }} transition={{ duration: 0.5, delay: (i % 80) * 0.006 }}
              style={{ cursor: 'pointer' }} onClick={() => setSel(sel === p.theme ? null : p.theme)}
              onMouseMove={(e) => setTip(tipAt(e, <><b>{titleCase(p.name)}</b><br />Family: {themes.get(p.theme)?.label}<br />{fmt.usdK(p.revenue)} revenue</>))} />
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}
function MiniBars({ rows, format, max }: { rows: { l: string; v: number; lo?: number; hi?: number; c: string }[]; format: (v: number) => string; max: number }) {
  return (
    <div className="stack" style={{ gap: 7 }}>
      {rows.map((r, i) => (
        <div key={r.l}>
          <div className="small" style={{ display: 'flex', justifyContent: 'space-between' }}><span>{r.l}</span><b className="num">{format(r.v)}</b></div>
          <div style={{ position: 'relative', height: 13, background: 'var(--sunken)', borderRadius: 4 }}>
            <motion.div initial={{ width: 0 }} animate={{ width: `${(r.v / max) * 100}%` }} transition={{ delay: 0.15 * i, duration: 0.6 }} style={{ height: '100%', background: r.c, borderRadius: 4 }} />
            {r.lo !== undefined && r.hi !== undefined && <div style={{ position: 'absolute', top: 6, height: 1.5, background: 'var(--ink)', left: `${(r.lo / max) * 100}%`, width: `${((r.hi - r.lo) / max) * 100}%` }} />}
          </div>
        </div>
      ))}
    </div>
  )
}
function E6({ n }: SlideProps) {
  const [sel, setSel] = useState<number | null>(null)
  const order = themeRank()
  const themes = new Map((SEM.themes as Theme[]).map((t) => [t.theme, t]))
  const co = SEM.coherence, cs = SEM.coldStart
  const t = sel !== null ? themes.get(sel) : null
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · product semantics" title="Product names carry meaning that baskets confirm"
        lede={`${fmt.int(SEM.products)} products embedded twice, by name (TF-IDF, colours and sizes removed) and by basket (SVD of the invoice matrix), then clustered into ${SEM.themes.length} families. Click a family.`} />
      <div className="body cols-73">
        <div className="card stack" style={{ padding: 12 }}>
          <div className="row" style={{ gap: 6 }}>
            {order.slice(0, FAMILY_COLORS.length).map((th) => (
              <button key={th} className={`chip ${sel === th ? 'on' : ''}`} onClick={() => setSel(sel === th ? null : th)}>
                <span style={{ width: 9, height: 9, borderRadius: 5, background: themeColor(th), display: 'inline-block' }} />{themes.get(th)?.label}
              </button>
            ))}
            <span className="chip" style={{ cursor: 'default' }}><span style={{ width: 9, height: 9, borderRadius: 5, background: OTHER, display: 'inline-block' }} />{order.length - FAMILY_COLORS.length} smaller families</span>
          </div>
          <SemanticMap sel={sel} setSel={setSel} />
          <p className="xsmall muted">t-SNE layout of the top {SEM.map.length} products by revenue; dot size = revenue. Families are labelled by the words most over-represented in them.</p>
        </div>
        <div className="stack">
          <AnimatePresence mode="wait">
            {t ? (
              <motion.div key={t.theme} className="card sunk small" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <b>{t.label}</b> · {t.products} products<div className="muted">{t.examples.map((e) => titleCase(e)).join(' · ')}</div>
              </motion.div>
            ) : null}
          </AnimatePresence>
          <div className="card stack">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Does meaning predict behaviour?</h3><Tag kind="historical" /></div>
            <MiniBars max={Math.max(co.meanSimilarityStrong, co.meanSimilarityRandom) * 1.15} format={(v) => v.toFixed(3)} rows={[
              { l: `Name similarity, strongly co-bought pairs (${fmt.int(co.strongPairs)})`, v: co.meanSimilarityStrong, c: 'var(--orange)' },
              { l: 'Name similarity, random pairs', v: co.meanSimilarityRandom, c: 'var(--baseline)' }]} />
          </div>
          <div className="card stack">
            <div className="row" style={{ justifyContent: 'space-between' }}><h3>Cold start: partners for a brand-new product</h3><Tag kind="test" /></div>
            <MiniBars max={cs.names.ciHigh * 1.1} format={(v) => fmt.pct(v, 1)} rows={[
              { l: 'Most similar names', v: cs.names.precisionAtK, lo: cs.names.ciLow, hi: cs.names.ciHigh, c: 'var(--orange)' },
              { l: 'Random products', v: cs.random.precisionAtK, lo: cs.random.ciLow, hi: cs.random.ciHigh, c: 'var(--baseline)' },
              { l: 'Bestsellers', v: cs.popularity.precisionAtK, c: 'var(--blue)' }]} />
            <p className="xsmall muted">Precision@{cs.k} against each of {cs.newProducts} products launched after March 2011, before any of their sales were seen: names find {(cs.names.precisionAtK / cs.random.precisionAtK).toFixed(0)}× more real basket partners than chance.</p>
          </div>
        </div>
      </div>
      <div style={{ marginTop: 10 }}><DatasetCard card={CARDS.semantics} /></div>
      <Sources files={['outputs/metrics/enrichmentSemantics.json', 'outputs/tables/enrich_product_map.csv', 'reports/14_enrichment.md §4']} />
    </>
  )
}

/* ------------------------------------------------------------------ E7 families x markets */
function LiftHeatmap() {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  const lift = SEM.marketLift as Record<string, Record<string, number>>
  const themes = new Map((SEM.themes as Theme[]).map((t) => [t.theme, t]))
  const cols = themeRank().slice(0, 10)
  const rows = Object.keys(lift).sort((a, b) => (a === 'GBR' ? -1 : b === 'GBR' ? 1 : countryName(a).localeCompare(countryName(b))))
  const lab = 104, top = 92
  // right margin leaves room for the last rotated column label
  const cw = Math.max(26, (w - lab - 58) / cols.length), ch = 24
  const color = d3.scaleDiverging([Math.log(0.25), 0, Math.log(4)], (t) => d3.interpolateRgbBasis(['#4a9be0', '#1f3448', '#ec7a40'])(t)).clamp(true)
  return (
    <div className="chartbox no-swipe" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={top + rows.length * ch + 6}>
        {cols.map((c, j) => (
          <text key={c} transform={`translate(${lab + j * cw + cw / 2},${top - 6}) rotate(-40)`} fontSize={10.5} fill="var(--ink-soft)">{themes.get(c)?.terms.slice(0, 2).join(' · ')}</text>
        ))}
        {rows.map((r, i) => (
          <g key={r}>
            <text x={lab - 8} y={top + i * ch + ch / 2 + 4} textAnchor="end" fontSize={11.5} fontWeight={r === 'GBR' ? 650 : 450}>{countryName(r)}</text>
            {cols.map((c, j) => {
              const v = lift[r][String(c)] ?? 0
              return (
                <rect key={c} x={lab + j * cw} y={top + i * ch} width={cw - 2} height={ch - 2} rx={3} fill={v > 0 ? color(Math.log(v)) : '#13283c'}
                  onMouseMove={(e) => setTip(tipAt(e, <><b>{countryName(r)} · {themes.get(c)?.label}</b><br />{v.toFixed(2)}× its share of all revenue</>))} />
              )
            })}
          </g>
        ))}
      </svg>
      <div className="row xsmall muted" style={{ gap: 8 }}>
        <span>under-indexed</span><span style={{ width: 140, height: 8, borderRadius: 4, background: 'linear-gradient(90deg,#285a83,#f2f0ea,#c2501c)', display: 'inline-block' }} /><span>over-indexed (¼× → 1× → 4×)</span>
      </div>
      <Tip tip={tip} />
    </div>
  )
}
function E7({ n }: SlideProps) {
  const mom = [...(SEM.momentum as Mom[])].filter((m) => m.growth !== null && m.share >= 0.02).sort((a, b) => b.growth! - a.growth!)
  const ladder = SEM.discountLadder as { band: string; relativePrice: number; revenueShare: number }[]
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · product semantics" title="Each market has a taste profile, and the catalogue is shifting under it"
        lede="Revenue share of each product family in a market divided by its share of all revenue. Orange = the market over-buys the family; blue = it under-buys." />
      <div className="body cols-73">
        <div className="card stack">
          <div className="row" style={{ justifyContent: 'space-between' }}><h3>Family preference index by market</h3><Tag kind="historical" /></div>
          <LiftHeatmap />
        </div>
        <div className="stack">
          <div className="card stack">
            <h3>Family momentum, Jan–Nov 2011 vs 2010</h3>
            <div className="stack" style={{ gap: 5 }}>
              {mom.map((m, i) => {
                const max = Math.max(...mom.map((z) => Math.abs(z.growth!)))
                return (
                  <div key={m.theme} style={{ display: 'grid', gridTemplateColumns: '1.1fr 1fr 52px', gap: 8, alignItems: 'center' }} className="small">
                    <span><span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 4, background: themeColor(m.theme), marginRight: 6 }} />{m.label}</span>
                    <div style={{ position: 'relative', height: 12 }}>
                      <div style={{ position: 'absolute', left: '50%', top: -2, bottom: -2, width: 1, background: 'var(--rule-strong)' }} />
                      <motion.div initial={{ width: 0 }} animate={{ width: `${(Math.abs(m.growth!) / max) * 50}%` }} transition={{ delay: 0.04 * i }}
                        style={{ position: 'absolute', height: '100%', borderRadius: 3, background: m.growth! >= 0 ? 'var(--blue)' : 'var(--orange)', [m.growth! >= 0 ? 'left' : 'right']: '50%' }} />
                    </div>
                    <span className="num" style={{ textAlign: 'right' }}>{fmt.signedPct(m.growth!, 0)}</span>
                  </div>
                )
              })}
            </div>
          </div>
          <div className="card stack">
            <h3>The wholesale discount ladder</h3>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 4, height: 92 }}>
              {ladder.map((l, i) => (
                <div key={l.band} style={{ flex: 1, textAlign: 'center' }}>
                  <div className="num xsmall">{l.relativePrice < 0.995 ? fmt.signedPct(l.relativePrice - 1, 0) : 'list'}</div>
                  <motion.div initial={{ height: 0 }} animate={{ height: 64 * l.relativePrice }} transition={{ delay: 0.05 * i }} style={{ background: l.relativePrice < 0.995 ? 'var(--orange)' : 'var(--blue)', borderRadius: '4px 4px 0 0', marginTop: 2 }} />
                  <div className="xsmall muted">{l.band}</div>
                </div>
              ))}
            </div>
            <p className="xsmall muted">Median unit price vs the product’s small-order price, by units per line. Lines of 48+ units carry {fmt.pct(ladder.filter((l) => l.relativePrice < 0.995).reduce((a, b) => a + b.revenueShare, 0), 0)} of revenue.</p>
          </div>
        </div>
      </div>
      <Sources files={['outputs/metrics/enrichmentSemantics.json (marketLift, momentum, discountLadder)', 'reports/14_enrichment.md §4']} />
    </>
  )
}

/* ------------------------------------------------------------------ E8 playbook */
type Play = { iso3: string; countryName: string; marketScore: number; forecastRevenue: number; customers: number; poundChangePct: number | null; currency: string
  consumerConfidence: number | null; confidenceMomentum: number | null; favouriteFamily: string | null; familyLift: number | null; contactBy: string | null
  christmasMedianDaysBefore: number | null; workingDaysLostNextQuarter: number; action: string }
function E8({ n }: SlideProps) {
  const rows = (R.playbook as Play[]).filter((p) => p.iso3 !== 'CHI').slice(0, 9)
  const [sel, setSel] = useState(rows[0].iso3)
  const cur = rows.find((r) => r.iso3 === sel)!
  const months = [{ l: 'Aug', d: 0 }, { l: 'Sep', d: 31 }, { l: 'Oct', d: 61 }, { l: 'Nov', d: 92 }, { l: 'Dec', d: 122 }]
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
  const dayOf = (s: string) => {
    const [day, mon] = s.split(' ')
    return Math.max(0, (Date.UTC(2011, MONTHS.indexOf(mon), Number(day)) - Date.UTC(2011, 7, 1)) / 864e5)
  }
  const pos = (d: number) => `${(d / 146) * 100}%`
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · synthesis" title="The market playbook: when to call, what to lead with, how hard to push"
        lede="Each export market’s engine score joined with its Christmas clock, the pound in its currency, consumer-confidence momentum (OECD), and the product family it over-buys. Click a market." />
      <div className="body" style={{ gridTemplateRows: 'auto auto' }}>
        <div className="card" style={{ padding: '10px 14px' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '120px 90px 1fr 88px 96px 1.1fr', gap: 10, alignItems: 'center' }} className="xsmall muted">
            <span>Market</span><span>Engine score</span>
            <div style={{ position: 'relative', height: 14 }}>{months.map((m) => <span key={m.l} style={{ position: 'absolute', left: pos(m.d) }}>{m.l}</span>)}</div>
            <span>£ for buyers</span><span>Confidence (6 mo)</span><span>Lead family</span>
          </div>
          {rows.map((r, i) => (
            <motion.button key={r.iso3} onClick={() => setSel(r.iso3)} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.04 * i }}
              style={{ display: 'grid', gridTemplateColumns: '120px 90px 1fr 88px 96px 1.1fr', gap: 10, alignItems: 'center', width: '100%', textAlign: 'left', border: 0, borderTop: '1px solid var(--rule)', padding: '6px 0', background: sel === r.iso3 ? 'var(--orange-soft)' : 'transparent' }}>
              <span style={{ fontWeight: 600 }}>{r.countryName}</span>
              <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ width: 44, height: 8, background: 'var(--sunken)', borderRadius: 4, overflow: 'hidden' }}><span style={{ display: 'block', height: '100%', width: `${r.marketScore}%`, background: 'var(--blue)' }} /></span>
                <span className="num xsmall">{r.marketScore.toFixed(0)}</span>
              </span>
              <div style={{ position: 'relative', height: 18 }}>
                {months.map((m) => <span key={m.l} style={{ position: 'absolute', left: pos(m.d), top: 0, bottom: 0, width: 1, background: 'var(--rule)' }} />)}
                {r.contactBy ? (<>
                  <span style={{ position: 'absolute', left: pos(dayOf(r.contactBy)), width: pos(21), top: 5, height: 8, borderRadius: 4, background: 'var(--orange)' }} title="outreach window" />
                  <span className="xsmall num" style={{ position: 'absolute', left: `calc(${pos(dayOf(r.contactBy) + 23)})`, top: 1 }}>{r.contactBy}</span>
                </>) : <span className="xsmall muted" style={{ position: 'absolute', left: 4, top: 1 }}>too few seasonal orders to time</span>}
              </div>
              <span className="num small" style={{ color: r.poundChangePct === null ? 'var(--ink-muted)' : r.poundChangePct < -2 ? 'var(--blue)' : r.poundChangePct > 2 ? 'var(--orange)' : 'var(--ink-soft)' }}>
                {r.poundChangePct === null ? 'sterling' : pctPts(r.poundChangePct)}
              </span>
              <span className="num small">{r.confidenceMomentum === null ? <span className="muted">n/a</span> : <>{r.confidenceMomentum < 0 ? '▼' : '▲'} {Math.abs(r.confidenceMomentum).toFixed(1)}</>}</span>
              <span className="small">{r.favouriteFamily ? <>{r.favouriteFamily} <span className="muted num xsmall">{r.familyLift?.toFixed(1)}×</span></> : <span className="muted">—</span>}</span>
            </motion.button>
          ))}
        </div>
        <AnimatePresence mode="wait">
          <motion.div key={cur.iso3} className="callout" initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <b>{cur.countryName}.</b> {cur.action} <span className="muted small">Forecast next quarter {fmt.usdK(cur.forecastRevenue)} · {cur.customers} customers · {cur.workingDaysLostNextQuarter} weekday holidays Dec–Feb.</span>
          </motion.div>
        </AnimatePresence>
      </div>
      <Sources files={['outputs/metrics/enrichmentPlaybook.json', 'outputs/tables/enrich_market_playbook.csv', 'reports/14_enrichment.md §5']} tags={['prediction', 'historical']} />
    </>
  )
}

/* ------------------------------------------------------------------ definitions */
export const enrichSlides: SlideDef[] = [
  {
    id: 'currency', title: 'Dollars, not pounds', section: 'Enrichment', theme: 'light', steps: 2, Component: E1,
    sources: ['outputs/metrics/enrichmentFx.json', 'data/external/fredDexusuk.csv'],
    notes: [],
  },
  {
    id: 'fx', title: 'Exchange rates and export demand', section: 'Enrichment', theme: 'light', steps: 2, Component: E2,
    sources: ['outputs/metrics/enrichmentFx.json', 'data/external/ecbEurofxref.csv'],
    notes: [],
  },
  {
    id: 'calendars', title: 'Calendars', section: 'Enrichment', theme: 'light', steps: 1, Component: E3,
    sources: ['outputs/metrics/enrichmentCalendar.json', 'data/external/publicHolidays.json'],
    notes: [],
  },
  {
    id: 'weather', title: 'Weather', section: 'Enrichment', theme: 'light', steps: 1, Component: E4,
    sources: ['outputs/metrics/enrichmentWeather.json', 'data/external/weatherDaily.json'],
    notes: [],
  },
  {
    id: 'nowcast', title: 'High-frequency context pays off', section: 'Enrichment', theme: 'light', steps: 2, Component: E5,
    sources: ['outputs/metrics/enrichmentNowcast.json', 'outputs/tables/enrich_nowcast_uk.csv'],
    notes: [],
  },
  {
    id: 'semantics', title: 'Product semantics', section: 'Enrichment', theme: 'light', steps: 1, Component: E6,
    sources: ['outputs/metrics/enrichmentSemantics.json'],
    notes: [],
  },
  {
    id: 'taste', title: 'Market taste profiles', section: 'Enrichment', theme: 'light', steps: 1, Component: E7,
    sources: ['outputs/metrics/enrichmentSemantics.json'],
    notes: [],
  },
  {
    id: 'playbook', title: 'Market timing playbook', section: 'Enrichment', theme: 'light', steps: 1, Component: E8,
    sources: ['outputs/metrics/enrichmentPlaybook.json'],
    notes: [],
  },
]
