import type { SlideDef } from '../deck/types'
import { ACTS, ACT_VIEW } from '../deck/acts'
import { Globe } from './Globe'
import { DATASET_ARCS } from '../slides/s01_04'

// Where the Earth sits on screen in each act, so moving between acts feels like travelling around it
const PLACE: { left: string; top: string; size?: string }[] = [
  { left: '58%', top: '30%' },
  { left: '62%', top: '-8%' },
  { left: '54%', top: '38%', size: 'min(132vh, 100vw)' },
  { left: '60%', top: '12%' },
  { left: '64%', top: '34%' },
  { left: '50%', top: '4%', size: 'min(132vh, 100vw)' },
]
const UK = { at: [-2, 53] as [number, number], r: 5, color: '#e2703a', pulse: true }

function coordLabel([lng, lat]: [number, number]) {
  return `${Math.abs(lat).toFixed(1)}°${lat >= 0 ? 'N' : 'S'} · ${Math.abs(lng).toFixed(1)}°${lng >= 0 ? 'E' : 'W'}`
}

// One persistent night-Earth behind every slide: it turns a little with each slide and moves with each act
export function Journey({ slides, idx }: { slides: SlideDef[]; idx: number }) {
  const slide = slides[idx]
  const act = slide.act ?? 0
  const inAct = slides.slice(0, idx).filter((s) => s.act === act).length
  const view = ACT_VIEW[act]
  const center: [number, number] = [view.center[0] + inAct * 9, view.center[1] - inAct * 1.5]
  const place = PLACE[act]
  const hidden = idx === 0
  return (
    <div className="journey" aria-hidden>
      <div className="aurora" />
      <div className="sky" />
      <div className="earth" style={{ left: place.left, top: place.top, width: place.size, opacity: hidden ? 0 : 0.62 }}>
        <Globe center={center} scale={0.92} spin={1.2} arcs={DATASET_ARCS} markers={[UK]} highlight={['United Kingdom']}
          layers={{ arcs: 0.55, particles: 0.7, graticule: 1, borders: 1, land: 1, markers: 1 }} />
      </div>
      <div className="veil" />
      <div className={`grid ${slide.bg === 'grid' ? 'on' : ''}`} />
      {!hidden && <div className="coords">{coordLabel(center)}</div>}
    </div>
  )
}

// Progress as a route: the six acts in the research deck, one stop per slide in the final presentation
export function Route({ slides, idx, step, mode, core }: { slides: SlideDef[]; idx: number; step: number; mode: 'talk' | 'full'; core: number }) {
  const total = Math.max(1, core - 1)
  const pos = Math.min(1, (idx + (slides[idx].steps > 1 ? step / slides[idx].steps : 0)) / total)
  const stops = mode === 'talk'
    ? slides.slice(0, core).map((_, i) => ({ at: i, label: String(i + 1), cur: i === idx }))
    : ACTS.map((a, i) => ({ at: slides.findIndex((s) => s.act === i), label: a.n, cur: (slides[idx].act ?? 0) === i })).filter((s) => s.at >= 0)
  return (
    <div className="route" aria-hidden>
      <div className="line" />
      <div className="done" style={{ width: `${pos * 100}%` }} />
      {stops.map((s) => (
        <div key={s.at} className={`stop ${s.at <= idx ? 'past' : ''} ${s.cur ? 'cur' : ''}`} style={{ left: `${(s.at / total) * 100}%` }}>
          {(mode === 'full' || s.cur) && <span>{s.label}</span>}
        </div>
      ))}
      <div className="me" style={{ left: `${pos * 100}%` }} />
    </div>
  )
}
