import { useEffect, useRef, useState, type ReactNode } from 'react'
import { animate, motion, useReducedMotion } from 'framer-motion'

export type Evidence = 'historical' | 'test' | 'prediction' | 'scenario' | 'concept'
const EVIDENCE_LABEL: Record<Evidence, string> = {
  historical: 'Historical observation',
  test: 'Held-out test result',
  prediction: 'Model prediction',
  scenario: 'Scenario estimate',
  concept: 'Proposed product functionality',
}
export function Tag({ kind, label }: { kind: Evidence; label?: string }) {
  return <span className={`tag ${kind}`}>{label ?? EVIDENCE_LABEL[kind]}</span>
}

export function SlideHead({ n, section, title, lede, wide }: { n: number; section: string; title: ReactNode; lede?: ReactNode; wide?: boolean }) {
  return (
    <header className="head">
      <motion.div className="kicker" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4 }}>
        <span>{String(n).padStart(2, '0')}</span>
        <span className="sec">{section}</span>
      </motion.div>
      <motion.h2 className={`title${wide ? ' wide' : ''}`} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay: 0.05 }}>
        {title}
      </motion.h2>
      {lede && (
        <motion.p className="lede" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.5, delay: 0.15 }}>
          {lede}
        </motion.p>
      )}
    </header>
  )
}

export function Sources({ files, tags }: { files: string[]; tags?: Evidence[] }) {
  return (
    <footer className="srcline">
      {tags?.map((t) => <Tag key={t} kind={t} />)}
      <span>Source: {files.map((f, i) => <span key={f}>{i > 0 && ' · '}<code>{f}</code></span>)}</span>
    </footer>
  )
}

export function Stat({ value, label, accent, delay = 0, sm }: { value: ReactNode; label: ReactNode; accent?: boolean; delay?: number; sm?: boolean }) {
  return (
    <motion.div className={`stat${accent ? ' accent' : ''}${sm ? ' sm' : ''}`} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay, duration: 0.45 }}>
      <div className="v">{value}</div>
      <div className="l">{label}</div>
    </motion.div>
  )
}

/** Counts up to a value once on mount (replays on revisit because slides remount). */
export function CountUp({ to, format, duration = 1.1, delay = 0 }: { to: number; format: (v: number) => string; duration?: number; delay?: number }) {
  const [v, setV] = useState(0)
  const reduce = useReducedMotion()
  useEffect(() => {
    if (reduce) { setV(to); return }
    const c = animate(0, to, { duration, delay, ease: [0.2, 0.7, 0.2, 1], onUpdate: setV })
    return () => c.stop()
  }, [to, duration, delay, reduce])
  return <span className="tnum">{format(v)}</span>
}

export function Expander({ label, children, defaultOpen = false }: { label: string; children: ReactNode; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="expander">
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <span style={{ transform: open ? 'rotate(90deg)' : 'none', transition: 'transform .2s', display: 'inline-block' }}>▸</span>
        {label}
      </button>
      {open && <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>{children}</motion.div>}
    </div>
  )
}

export function Seg<T extends string>({ value, options, onChange, label }: { value: T; options: { v: T; l: string }[]; onChange: (v: T) => void; label?: string }) {
  return (
    <div className="seg" role="tablist" aria-label={label}>
      {options.map((o) => (
        <button key={o.v} role="tab" aria-selected={value === o.v} className={value === o.v ? 'on' : ''}
          onClick={(e) => { e.stopPropagation(); onChange(o.v) }}>{o.l}</button>
      ))}
    </div>
  )
}

/** Width of a container, for responsive SVG charts. */
export function useWidth<T extends HTMLElement>(fallback = 600): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null)
  const [w, setW] = useState(fallback)
  useEffect(() => {
    if (!ref.current) return
    const ro = new ResizeObserver((e) => setW(Math.max(240, e[0].contentRect.width)))
    ro.observe(ref.current)
    return () => ro.disconnect()
  }, [])
  return [ref, w]
}

export type TipState = { x: number; y: number; html: ReactNode } | null
export function Tip({ tip }: { tip: TipState }) {
  if (!tip) return null
  return <div className="tip" style={{ left: tip.x + 14, top: tip.y + 10 }}>{tip.html}</div>
}

/** Horizontal bar comparison with optional confidence intervals. One axis, labels in ink, highlight via color. */
export type BarRow = { label: string; value: number; lo?: number; hi?: number; tone?: 'hl' | 'base' | 'mid' | 'muted'; note?: string }
export function HBars({ rows, domain: requested, format, height = 30, reveal = rows.length, dark, refLine, refLabel, tickFormat }: {
  rows: BarRow[]; domain: [number, number]; format: (v: number) => string; height?: number; reveal?: number; dark?: boolean
  refLine?: number; refLabel?: string; tickFormat?: (v: number) => string
}) {
  const [ref, w] = useWidth<HTMLDivElement>()
  const [tip, setTip] = useState<TipState>(null)
  // widen the axis so interval whiskers and their value labels stay inside the chart
  const tickStep = (requested[1] - requested[0]) / 4
  const ticks = Math.max(4, Math.ceil((Math.max(requested[1], ...rows.map((r) => r.hi ?? r.value)) - requested[0]) / tickStep - 1e-9))
  const domain: [number, number] = [requested[0], requested[0] + ticks * tickStep]
  const compact = w < 520
  const labelNeed = Math.max(...rows.map((r) => r.label.length)) * 7.2 + 14
  const labelW = compact ? 12 : Math.max(Math.min(210, w * 0.36), Math.min(labelNeed, w * 0.45))
  const lh = compact ? 15 : 0
  const valW = compact ? 70 : 62
  const plotW = Math.max(60, w - labelW - valW - 8)
  const x = (v: number) => labelW + ((v - domain[0]) / (domain[1] - domain[0])) * plotW
  const top = refLabel ? 16 : 0
  const H = rows.length * (height + lh) + 26 + top
  const color = (t?: BarRow['tone']) =>
    t === 'hl' ? (dark ? 'var(--orange-n)' : 'var(--orange)') : t === 'base' ? 'var(--baseline)' : t === 'muted' ? (dark ? '#3a4865' : 'var(--muted-mark)') : (dark ? 'var(--blue-n)' : 'var(--blue)')
  return (
    <div className="chartbox" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg width={w} height={H} role="img">
        <g className="grid">
          {Array.from({ length: ticks + 1 }, (_, i) => domain[0] + ((domain[1] - domain[0]) * i) / ticks).map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={0} y2={H - 20} />
              <text x={x(t)} y={H - 6} textAnchor={x(t) < 24 ? 'start' : x(t) > w - 24 ? 'end' : 'middle'} fontSize={10.5} fill={dark ? 'var(--night-muted)' : 'var(--ink-muted)'}>{(tickFormat ?? format)(t)}</text>
            </g>
          ))}
        </g>
        {refLine !== undefined && (
          <g>
            <line x1={x(refLine)} x2={x(refLine)} y1={0} y2={H - 20} stroke={dark ? '#e7b764' : 'var(--amber)'} strokeDasharray="4 3" strokeWidth={1.5} />
            {refLabel && <text x={Math.min(x(refLine) + 4, w - 120)} y={11} fontSize={10.5} fill={dark ? '#e7b764' : 'var(--amber)'}>{refLabel}</text>}
          </g>
        )}
        {rows.map((r, i) => {
          const y = i * (height + lh) + 4 + top + lh
          const shown = i < reveal
          const bh = Math.min(16, height - 12)
          return (
            <g key={r.label} opacity={shown ? 1 : 0.12} style={{ transition: 'opacity .4s' }}
              onMouseMove={(e) => {
                const b = (e.currentTarget.ownerSVGElement as SVGSVGElement).getBoundingClientRect()
                setTip({ x: e.clientX - b.left, y: e.clientY - b.top, html: <><b>{r.label}</b><br />{format(r.value)}{r.lo !== undefined && r.hi !== undefined && <> (95% CI {format(r.lo)}–{format(r.hi)})</>}{r.note && <><br />{r.note}</>}</> })
              }}>
              <rect x={0} y={y - 2} width={w} height={height} fill="transparent" />
              <text x={compact ? 0 : labelW - 10} y={compact ? y - 4 : y + bh / 2 + 4} textAnchor={compact ? 'start' : 'end'} fontSize={compact ? 11.5 : 12.5} fontWeight={r.tone === 'hl' ? 650 : 450}
                fill={dark ? 'var(--night-ink)' : 'var(--ink)'}>{r.label}</text>
              <motion.rect x={labelW} y={y} height={bh} rx={3} fill={color(r.tone)}
                initial={{ width: 0 }} animate={{ width: shown ? Math.max(0, x(r.value) - labelW) : 0 }} transition={{ duration: 0.7, delay: shown ? 0.05 * i : 0, ease: [0.2, 0.7, 0.2, 1] }} />
              {r.lo !== undefined && r.hi !== undefined && shown && (
                <g stroke={dark ? '#e9edf5' : 'var(--ink)'} strokeWidth={1.4} opacity={0.75}>
                  <line x1={x(r.lo)} x2={x(r.hi)} y1={y + bh / 2} y2={y + bh / 2} />
                  <line x1={x(r.lo)} x2={x(r.lo)} y1={y + 3} y2={y + bh - 3} />
                  <line x1={x(r.hi)} x2={x(r.hi)} y1={y + 3} y2={y + bh - 3} />
                </g>
              )}
              {shown && (
                <text x={Math.max(x(r.value), r.hi !== undefined ? x(r.hi) : 0) + 6} y={y + bh / 2 + 4} fontSize={12} className="num"
                  fontWeight={r.tone === 'hl' ? 700 : 500} fill={dark ? 'var(--night-ink)' : 'var(--ink)'}>{format(r.value)}</text>
              )}
            </g>
          )
        })}
      </svg>
      <Tip tip={tip} />
    </div>
  )
}

export function Figure({ src, alt, caption }: { src: string; alt: string; caption?: string }) {
  return (
    <figure style={{ margin: 0 }}>
      <img className="figure-img" src={`${import.meta.env.BASE_URL}figures/${src}`} alt={alt} loading="lazy" />
      {caption && <figcaption className="xsmall muted" style={{ marginTop: 6 }}>{caption}</figcaption>}
    </figure>
  )
}

// Research logic for one slide: question → method → experiment → result → interpretation → next decision
export type Logic = { q: string; m: string; e: string; r: ReactNode; i: string; n: string }
export function ResearchStrip({ logic }: { logic: Logic }) {
  const cells: [string, ReactNode][] = [['Question', logic.q], ['Method', logic.m], ['Experiment', logic.e], ['Result', logic.r], ['Meaning', logic.i], ['Next', logic.n]]
  return (
    <div className="strip">
      {cells.map(([k, v], i) => (
        <motion.div key={k} className={k === 'Result' ? 'hl' : ''} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 + i * 0.06 }}>
          <b>{k}</b>{v}
        </motion.div>
      ))}
    </div>
  )
}

// Collapsible technical detail: equations, definitions, assumptions
export function TechPanel({ children, label = 'Technical detail' }: { children: ReactNode; label?: string }) {
  return <Expander label={label}>{children}</Expander>
}
