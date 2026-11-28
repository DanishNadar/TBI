import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import type { SlideDef } from './types'
import { ACTS, ACT_VIEW } from './acts'
import { Globe } from '../components/Globe'
import { Journey, Route } from '../components/Journey'
import { PointerGlow } from '../components/PointerGlow'
import { useFitSlide } from './useFitSlide'

const CHANNEL = 'terrata-deck-sync'

function parseHash(n: number) {
  const m = window.location.hash.match(/#\/(\d+)(?:\.(\d+))?/)
  if (!m) return { slide: 0, step: 0 }
  return { slide: Math.min(n - 1, Math.max(0, parseInt(m[1], 10) - 1)), step: m[2] ? parseInt(m[2], 10) : 0 }
}

export function Deck({ slides, mode = 'full', core }: { slides: SlideDef[]; mode?: 'talk' | 'full'; core: number }) {
  const initial = parseHash(slides.length)
  const [idx, setIdx] = useState(initial.slide)
  const [step, setStep] = useState(Math.min(initial.step, slides[initial.slide].steps - 1))
  const [dir, setDir] = useState(1)
  const [visit, setVisit] = useState(0)
  const [notes, setNotes] = useState(false)
  const [overview, setOverview] = useState(false)
  const [help, setHelp] = useState(false)
  const [pointer, setPointer] = useState(true)
  const chan = useRef<BroadcastChannel | null>(null)
  const slide = slides[idx]
  const fitRef = useFitSlide(`${slide.id}-${visit}`, step)

  const [actIntro, setActIntro] = useState<number | null>(null)
  const go = useCallback((i: number, s = 0, d?: number) => {
    const ni = Math.max(0, Math.min(slides.length - 1, i))
    setDir(d ?? (ni >= idx ? 1 : -1))
    // Moving forward into a new act plays a short globe transition (skipped for reduced motion)
    const entering = ni === idx + 1 && slides[ni].act !== undefined && slides[ni].act !== slides[idx].act && ni > 0
    if (mode === 'full' && entering && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) setActIntro(slides[ni].act!)
    if (ni !== idx) setVisit((v) => v + 1)
    setIdx(ni)
    setStep(Math.max(0, Math.min(slides[ni].steps - 1, s)))
  }, [idx, slides, mode])

  const next = useCallback(() => {
    if (step < slide.steps - 1) setStep(step + 1)
    else if (idx < slides.length - 1) go(idx + 1, 0, 1)
  }, [step, slide.steps, idx, slides.length, go])
  const prev = useCallback(() => {
    if (step > 0) setStep(step - 1)
    else if (idx > 0) go(idx - 1, slides[idx - 1].steps - 1, -1)
  }, [step, idx, slides, go])

  useEffect(() => {
    if (actIntro === null) return
    const timer = setTimeout(() => setActIntro(null), 1500)
    return () => clearTimeout(timer)
  }, [actIntro])

  // hash sync
  useEffect(() => {
    const h = `#/${idx + 1}${step ? '.' + step : ''}`
    try { if (window.location.hash !== h) window.history.replaceState(null, '', h) } catch { /* sandboxed host */ }
    chan.current?.postMessage({ type: 'state', slide: idx, step })
    document.title = `${idx + 1}. ${slide.title} — Terrata Business Intelligence Engine`
  }, [idx, step, slide.title])
  useEffect(() => {
    const onHash = () => { const p = parseHash(slides.length); if (p.slide !== idx) go(p.slide, p.step) }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [idx, go, slides.length])

  // presenter sync (one channel for the deck's lifetime; state read through a ref)
  const live = useRef({ idx, step })
  live.current = { idx, step }
  useEffect(() => {
    if (!('BroadcastChannel' in window)) return
    const c = new BroadcastChannel(CHANNEL)
    chan.current = c
    c.onmessage = (e) => {
      const m = e.data
      if (m?.type === 'cmd') {
        if (m.cmd === 'next') document.dispatchEvent(new CustomEvent('deck-next'))
        if (m.cmd === 'prev') document.dispatchEvent(new CustomEvent('deck-prev'))
        if (m.cmd === 'goto') document.dispatchEvent(new CustomEvent('deck-goto', { detail: m.slide }))
        if (m.cmd === 'hello') c.postMessage({ type: 'state', slide: live.current.idx, step: live.current.step })
      }
    }
    return () => { chan.current = null; c.close() }
  }, [])
  useEffect(() => {
    const n = () => next(), p = () => prev()
    const g = (e: Event) => go((e as CustomEvent).detail, 0)
    document.addEventListener('deck-next', n); document.addEventListener('deck-prev', p); document.addEventListener('deck-goto', g)
    return () => { document.removeEventListener('deck-next', n); document.removeEventListener('deck-prev', p); document.removeEventListener('deck-goto', g) }
  }, [next, prev, go])

  const toggleFs = () => {
    if (document.fullscreenElement) document.exitFullscreen()
    else document.documentElement.requestFullscreen?.().catch(() => {})
  }
  const openPresenter = () => { try { if (!window.open(`${window.location.pathname}${window.location.search}#/presenter`, 'terrata-presenter', 'width=1100,height=760')) setNotes(true) } catch { setNotes(true) } }

  // keyboard
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key
      if (k === 'ArrowRight' || k === ' ' || k === 'PageDown' || k === 'Enter') { e.preventDefault(); if (overview) return; next() }
      else if (k === 'ArrowLeft' || k === 'PageUp' || k === 'Backspace') { e.preventDefault(); if (overview) return; prev() }
      else if (k === 'ArrowDown') { e.preventDefault(); go(idx + 1, 0, 1) }
      else if (k === 'ArrowUp') { e.preventDefault(); go(idx - 1, 0, -1) }
      else if (k === 'Home') go(0, 0)
      else if (k === 'End') go(slides.length - 1, 0)
      else if (k === 'o' || k === 'O' || k === 'g' || k === 'G') setOverview((o) => !o)
      else if (k === 'n' || k === 'N') setNotes((o) => !o)
      else if (k === 'f' || k === 'F') toggleFs()
      else if (k === 'p' || k === 'P') openPresenter()
      else if (k === 'l' || k === 'L') setPointer((p) => !p)
      else if (k === '?') setHelp((h) => !h)
      else if (k === 'Escape') { setOverview(false); setHelp(false); setNotes(false) }
      else if (/^[0-9]$/.test(k) && overview) go(parseInt(k, 10) - 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [next, prev, go, idx, slides.length, overview])

  // touch swipe
  const touch = useRef<{ x: number; y: number; ok: boolean } | null>(null)
  const onTouchStart = (e: React.TouchEvent) => {
    const t = e.touches[0]
    const ok = !(e.target as HTMLElement).closest('.no-swipe')
    touch.current = { x: t.clientX, y: t.clientY, ok }
  }
  const onTouchEnd = (e: React.TouchEvent) => {
    const s = touch.current; touch.current = null
    if (!s || !s.ok) return
    const t = e.changedTouches[0]
    const dx = t.clientX - s.x, dy = t.clientY - s.y
    if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.6) { if (dx < 0) next(); else prev() }
  }

  const C = slide.Component
  const actStart = mode === 'full' && slide.act !== undefined && (idx === 0 || slides[idx - 1].act !== slide.act)
  const actEnd = mode === 'full' && slide.act !== undefined && idx < slides.length - 1 && slides[idx + 1].act !== slide.act

  return (
    <div className={`deck theme-${slide.theme}`} onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
      <Journey slides={slides} idx={idx} />
      <Route slides={slides} idx={idx} step={step} mode={mode} core={core} />
      <div className="stage">
        <AnimatePresence initial={false} custom={dir} mode="popLayout">
          <motion.section
            key={`${slide.id}-${visit}`}
            ref={fitRef}
            className={`slide ${slide.theme}${slide.bg ? ` bg-${slide.bg}` : ''}`}
            custom={dir}
            initial={{ opacity: 0, x: dir * 48, scale: 0.985 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: dir * -48, scale: 1.01 }}
            transition={{ duration: 0.5, ease: [0.2, 0.7, 0.2, 1] }}
            aria-roledescription="slide"
            aria-label={`${idx + 1} of ${slides.length}: ${slide.title}`}
          >
            {actStart && idx > 0 && slide.act !== undefined && (
              <motion.div className={`actband ${slide.theme}`} initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}>
                <span className="actn">Act {ACTS[slide.act].n}</span><b>{ACTS[slide.act].title}</b><span className="actq">{ACTS[slide.act].question}</span>
              </motion.div>
            )}
            <C step={step} setStep={setStep} n={idx + 1} />
            {actEnd && slide.act !== undefined && ACTS[slide.act].finding && (
              <motion.div className={`actbridge ${slide.theme}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 }}>
                <span className="actn">Act {ACTS[slide.act].n} finding</span>{ACTS[slide.act].finding}<span className="actnext">→ Act {ACTS[slide.act + 1]?.n}</span>
              </motion.div>
            )}
          </motion.section>
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {actIntro !== null && (
          <motion.div className="act-overlay" key={actIntro} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.35 }} aria-hidden>
            <motion.div initial={{ x: -16, opacity: 0 }} animate={{ x: 0, opacity: 1 }} transition={{ delay: 0.1, duration: 0.45 }}>
              <div className="n">Act {ACTS[actIntro].n}</div>
              <h2>{ACTS[actIntro].title}</h2>
              <p>{ACTS[actIntro].question}</p>
            </motion.div>
            <div style={{ height: 'min(70vh, 520px)' }}>
              <Globe center={ACT_VIEW[actIntro].center} scale={ACT_VIEW[actIntro].scale * 0.75} spin={4} markers={[{ at: [-2, 53], r: 5, color: '#e2703a', pulse: true }]} highlight={['United Kingdom']} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <PointerGlow on={pointer} />

      <nav className="chrome" aria-label="Presentation controls">
        <span className="brand"><i /><span className="bt">Terrata Business Intelligence Engine</span><span className="hide-sm muted" style={{ fontWeight: 400 }}>· CSP 571 / DS 451</span></span>
        {mode === 'full' && slide.act !== undefined && <span className="hide-sm actchip">Act {ACTS[slide.act].n} · {ACTS[slide.act].title}</span>}
        {mode === 'talk' && idx < core && <button className="ctrl hide-sm" onClick={() => go(core, 0)} title="Appendix: one slide per R Markdown figure">Appendix</button>}
        {mode === 'talk' && <span className="hide-sm actchip">{idx < core ? `Final presentation${slide.budget ? ` · ${clock(slide.budget)} slot` : ''}` : 'Appendix · for questions'}</span>}
        <span className="spacer" />
        {slide.steps > 1 && <span className="counter hide-sm">build {step + 1}/{slide.steps}</span>}
        <button className="ctrl" onClick={prev} aria-label="Previous">←</button>
        <span className="counter">{idx < core ? `${String(idx + 1).padStart(2, '0')} / ${core}` : `A${idx - core + 1} / ${slides.length - core}`}</span>
        <button className="ctrl" onClick={next} aria-label="Next">→</button>
        <button className="ctrl hide-sm" onClick={() => setOverview((o) => !o)} title="Overview (O)">Overview</button>
        <a className="ctrl hide-sm" style={{ textDecoration: 'none' }} href={mode === 'talk' ? `${window.location.pathname}?full#/1` : `${window.location.pathname}#/1`}
          title={mode === 'talk' ? 'Open the original 31-slide research deck' : 'Back to the nine-slide final presentation'}>{mode === 'talk' ? 'Full research' : 'Final presentation'}</a>
        <button className="ctrl" onClick={() => setNotes((o) => !o)} title="Speaker notes (N)">Notes</button>
        <button className="ctrl hide-sm" onClick={openPresenter} title="Presenter view (P)">Presenter</button>
        <button className="ctrl hide-sm" onClick={toggleFs} title="Fullscreen (F)" aria-label="Fullscreen">⛶</button>
        <button className="ctrl hide-sm" onClick={() => setHelp((h) => !h)} aria-label="Keyboard help">?</button>
      </nav>

      <AnimatePresence>
        {notes && (
          <motion.aside className="notes" initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 40, opacity: 0 }}>
            <h4>Speaker notes · {idx + 1}. {slide.title}</h4>
            {slide.notes.map((p, i) => <NoteLine key={i} text={p} />)}
            <div className="src"><b>Evidence:</b> {slide.sources.map((s) => <div key={s}><code>{s}</code></div>)}</div>
          </motion.aside>
        )}
      </AnimatePresence>

      {help && (
        <div className="help" onClick={() => setHelp(false)}>
          <span><span className="kbd">→</span> <span className="kbd">Space</span></span><span>next build / slide</span>
          <span><span className="kbd">←</span></span><span>previous</span>
          <span><span className="kbd">↑</span> <span className="kbd">↓</span></span><span>skip builds</span>
          <span><span className="kbd">O</span></span><span>slide overview</span>
          <span><span className="kbd">N</span></span><span>speaker notes</span>
          <span><span className="kbd">P</span></span><span>presenter window</span>
          <span><span className="kbd">F</span></span><span>fullscreen</span>
          <span><span className="kbd">L</span></span><span>pointer glow on / off</span>
          <span>swipe</span><span>next / previous on touch</span>
        </div>
      )}

      {overview && (
        <div className="overview" role="dialog" aria-label="Slide overview">
          <div className="row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
            <h3>All slides</h3>
            <button className="chip" onClick={() => setOverview(false)}>Close · Esc</button>
          </div>
          <div className="ov-grid">
            {slides.map((s, i) => (<Fragment key={s.id}>
              {mode === 'talk' && (i === 0 || slides[i - 1].group !== s.group) && (
                <div key={`grp-${s.group}`} className="ov-act"><b>{s.group}</b></div>
              )}
              {mode === 'full' && s.act !== undefined && (i === 0 || slides[i - 1].act !== s.act) && (
                <div key={`act-${s.act}`} className="ov-act"><b>Act {ACTS[s.act].n}</b> · {ACTS[s.act].title}<div className="muted small">{ACTS[s.act].question}</div></div>
              )}
              <button key={s.id} className={`ov-card ${s.theme === 'dark' ? 'dark' : ''} ${i === idx ? 'current' : ''}`}
                onClick={() => { go(i, 0); setOverview(false) }}>
                <span className="n">{i < core ? String(i + 1).padStart(2, '0') : `A${i - core + 1}`} · {s.section}{s.budget ? ` · ${clock(s.budget)}` : ''}</span>
                <span className="t">{s.title}</span>
                <span className="s">{s.steps > 1 ? `${s.steps} builds` : 'single view'}</span>
              </button>
            </Fragment>))}
          </div>
        </div>
      )}
    </div>
  )
}

const clock = (sec: number) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`

// Speaker-note paragraphs start with a label ("Technical:", "Transition:") that is set in bold
const NOTE_LABEL = /^(Time|Say|Point|Do|Numbers|Concepts|Technical|Why it matters|Limitation|Limitations|Transition|Evidence|Delivery):\s*/
function NoteLine({ text }: { text: string }) {
  const m = text.match(NOTE_LABEL)
  return <p style={{ marginBottom: '0.8em' }}>{m ? <><b>{m[1]}.</b> {text.slice(m[0].length)}</> : text}</p>
}

/** Separate presenter window: notes, next slide, timer, remote controls. Synced over BroadcastChannel. */
export function Presenter({ slides, core }: { slides: SlideDef[]; core: number }) {
  const [state, setState] = useState({ slide: 0, step: 0 })
  const [t0] = useState(() => Date.now())
  const [now, setNow] = useState(Date.now())
  const chan = useRef<BroadcastChannel | null>(null)
  useEffect(() => {
    const c = new BroadcastChannel(CHANNEL)
    chan.current = c
    c.onmessage = (e) => { if (e.data?.type === 'state') setState({ slide: e.data.slide, step: e.data.step }) }
    c.postMessage({ type: 'cmd', cmd: 'hello' })
    const t = setInterval(() => setNow(Date.now()), 1000)
    const onKey = (e: KeyboardEvent) => {
      if (['ArrowRight', ' ', 'PageDown'].includes(e.key)) { e.preventDefault(); c.postMessage({ type: 'cmd', cmd: 'next' }) }
      if (['ArrowLeft', 'PageUp'].includes(e.key)) { e.preventDefault(); c.postMessage({ type: 'cmd', cmd: 'prev' }) }
    }
    window.addEventListener('keydown', onKey)
    return () => { c.close(); clearInterval(t); window.removeEventListener('keydown', onKey) }
  }, [])
  const s = slides[state.slide]
  const nx = slides[state.slide + 1]
  const el = Math.floor((now - t0) / 1000)
  const due = s.budget ? slides.slice(0, state.slide + 1).reduce((a, x) => a + (x.budget ?? 0), 0) : null
  const send = (cmd: string, slide?: number) => chan.current?.postMessage({ type: 'cmd', cmd, slide })
  return (
    <div style={{ position: 'fixed', inset: 0, display: 'grid', gridTemplateColumns: '1.6fr 1fr', gap: 24, padding: 28, background: 'var(--paper)', overflow: 'auto' }}>
      <div className="stack">
        <div className="kicker">Presenter view · slide {state.slide + 1}/{core}{s.steps > 1 && ` · build ${state.step + 1}/${s.steps}`}</div>
        <h2 className="title" style={{ fontSize: 36 }}>{s.title}</h2>
        <div className="card" style={{ fontSize: 18, lineHeight: 1.6 }}>
          {s.notes.map((p, i) => <NoteLine key={i} text={p} />)}
        </div>
      </div>
      <div className="stack">
        <div className="card">
          <div className="sub">Elapsed</div>
          <div className="num" style={{ fontSize: 44, color: due !== null && el > due ? 'var(--red)' : undefined }}>{String(Math.floor(el / 60)).padStart(2, '0')}:{String(el % 60).padStart(2, '0')}</div>
          {due !== null && <div className="small muted">This slide: {clock(s.budget!)} · finish it by {clock(due)} · presentation total {clock(slides.slice(0, core).reduce((a, x) => a + (x.budget ?? 0), 0))}</div>}
        </div>
        <div className="row">
          <button className="chip" onClick={() => send('prev')}>← Prev</button>
          <button className="chip on" onClick={() => send('next')}>Next →</button>
        </div>
        <div className="card">
          <div className="sub">Up next</div>
          <div style={{ fontWeight: 600, fontSize: 18 }}>{nx ? `${state.slide + 2}. ${nx.title}` : 'End of deck'}</div>
        </div>
        <div className="card">
          <div className="sub" style={{ marginBottom: 6 }}>Jump to</div>
          <div className="stack" style={{ gap: 4 }}>
            {slides.map((x, i) => (
              <button key={x.id} onClick={() => send('goto', i)} className="small"
                style={{ textAlign: 'left', border: 0, background: i === state.slide ? 'var(--orange-soft)' : 'transparent', padding: '3px 6px', borderRadius: 6 }}>
                {i + 1}. {x.title}
              </button>
            ))}
          </div>
        </div>
        <div className="card small muted">Evidence: {s.sources.join(', ')}</div>
      </div>
    </div>
  )
}
