import { motion } from 'framer-motion'
import { Deck, Presenter } from './deck/Deck'
import type { SlideDef, SlideProps } from './deck/types'
import { slides1to4 } from './slides/s01_04'
import { slides5to8 } from './slides/s05_08'
import { slides9to12 } from './slides/s09_12'
import { slides13to18 } from './slides/s13_18'
import { enrichSlides } from './slides/sEnrich'
import { storySlides } from './slides/sStory'
import { talkSlides } from './slides/sTalk'
import { NOTES } from './slides/notes'
import { TALK_NOTES } from './slides/notesTalk'
import { SlideHead } from './components/ui'

// Story slides take precedence when an id exists in both places (the expanded Terrata slide replaces the original)
const POOL = new Map<string, SlideDef>([...slides1to4, ...slides5to8, ...slides9to12, ...slides13to18, ...enrichSlides].map((s) => [s.id, s]))
for (const s of Object.values(storySlides)) POOL.set(s.id, s)
const research = (id: string) => {
  const s = POOL.get(id)
  if (!s) throw new Error(`Unknown slide id: ${id}`)
  return s
}

// Six acts, in the order the reasoning happened: each act's motivation comes before its methods
const ORDER: [number, string[]][] = [
  [0, ['opening', 'problem', 'lineage', 'cleaning', 'eda', 'features']],
  [1, ['segmentation', 'repeat', 'value']],
  [2, ['network', 'recommendation', 'markets']],
  [3, ['data', 'ablation', 'currency', 'fx', 'calendars', 'weather', 'nowcast']],
  [4, ['semantics', 'taste', 'architecture', 'explorer', 'backtest', 'playbook', 'lessons']],
  [5, ['global', 'terrata', 'events', 'anywhere', 'conclusions']],
]
const fullAct = (id: string) => ORDER.find(([, ids]) => ids.includes(id))![0]

// Model and statistics slides add a coordinate grid over the night Earth
const GRID = new Set(['features', 'segmentation', 'repeat', 'value', 'network', 'recommendation', 'ablation', 'fx', 'weather', 'nowcast', 'backtest', 't-predict', 't-recs', 't-external'])
const finish = (s: SlideDef, act: number): SlideDef => ({ ...s, act, theme: 'dark', bg: GRID.has(s.id) ? 'grid' : s.bg })

const FULL: SlideDef[] = ORDER.flatMap(([act, ids]) => ids.map((id) => ({ ...finish(research(id), act), notes: NOTES[id] ?? research(id).notes })))

// The 10-minute talk: [slide, act that positions the Earth, seconds]; the times add up to exactly 10:00
const TALK_PLAN: [string, number, number][] = [
  ['opening', 0, 30], ['dataset', 0, 45], ['transform', 0, 60], ['eda', 0, 55], ['segmentation', 1, 45], ['predict', 1, 60],
  ['recs', 2, 60], ['global', 2, 60], ['external', 3, 60], ['engine', 4, 55], ['terrata', 5, 45], ['conclusion', 5, 25],
]
const CORE: SlideDef[] = TALK_PLAN.map(([key, act, budget]) => {
  const s = talkSlides[key] ?? research(key)
  return { ...finish(s, act), id: talkSlides[key] ? s.id : `talk-${key}`, budget, group: '10-minute talk', notes: TALK_NOTES[key] ?? [] }
})

// Appendix: every research slide after the talk, reachable for questions; the index groups them by the talk slide they support
const APPENDIX_FOR: [string, string[]][] = [
  ['2–3 · Data and transformation', ['problem', 'lineage', 'cleaning', 'features']],
  ['4–5 · EDA and segmentation', ['eda', 'segmentation']],
  ['6 · Customer prediction', ['repeat', 'value']],
  ['7 · Recommendations', ['network', 'recommendation']],
  ['8 · Geography and joins', ['data', 'markets']],
  ['9 · External data', ['ablation', 'currency', 'fx', 'calendars', 'weather', 'nowcast', 'semantics', 'taste']],
  ['10 · Engine and validation', ['architecture', 'explorer', 'backtest', 'playbook', 'lessons']],
  ['11–12 · Terrata and close', ['global', 'terrata', 'events', 'anywhere', 'conclusions']],
]
const appendixIds = APPENDIX_FOR.flatMap(([, ids]) => ids)
const APPENDIX_START = CORE.length + 1
const appendixAt = (id: string) => APPENDIX_START + appendixIds.indexOf(id)
function AppendixIndex({ n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Appendix" title="Appendix: the full research, for questions"
        lede="Every analysis behind the ten minutes. Click a slide to jump to it; Overview (O) lists them too, and ?full opens the original 31-slide research deck." />
      <div className="body" style={{ gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', alignItems: 'start' }}>
        {APPENDIX_FOR.map(([label, ids], g) => (
          <motion.div key={label} className="card stack" style={{ gap: 2, padding: '10px 12px' }} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: g * 0.05 }}>
            <div className="kicker" style={{ fontSize: 11 }}>Talk slide{label.includes('–') ? 's' : ''} {label}</div>
            {ids.map((id) => (
              <button key={id} className="small" onClick={() => document.dispatchEvent(new CustomEvent('deck-goto', { detail: appendixAt(id) }))}
                style={{ textAlign: 'left', border: 0, background: 'transparent', padding: '3px 0', color: 'var(--ink-soft)' }}>
                <span className="num xsmall" style={{ color: 'var(--orange)', marginRight: 6 }}>A{appendixAt(id) - APPENDIX_START + 1}</span>{research(id).title}
              </button>
            ))}
          </motion.div>
        ))}
      </div>
    </>
  )
}
const TALK: SlideDef[] = [
  ...CORE,
  { id: 'appendix', title: 'Appendix', section: 'Appendix', theme: 'dark', steps: 1, Component: AppendixIndex, act: 5, group: 'Appendix', sources: ['every research slide'],
    notes: ['Say: Only for questions. Each card jumps to the detailed research slide behind one part of the talk.'] },
  ...appendixIds.map((id) => ({ ...finish(research(id), fullAct(id)), id: `a-${id}`, group: 'Appendix', notes: NOTES[id] ?? research(id).notes })),
]

// Default is the 10-minute talk; ?full opens the original six-act research deck
const MODE: 'talk' | 'full' = new URLSearchParams(window.location.search).has('full') ? 'full' : 'talk'
const SLIDES = MODE === 'full' ? FULL : TALK
const CORE_COUNT = MODE === 'full' ? FULL.length : CORE.length

export default function App() {
  if (window.location.hash.startsWith('#/presenter')) return <Presenter slides={SLIDES} core={CORE_COUNT} />
  return <Deck slides={SLIDES} mode={MODE} core={CORE_COUNT} />
}
