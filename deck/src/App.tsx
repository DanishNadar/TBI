import { Deck, Presenter } from './deck/Deck'
import type { SlideDef } from './deck/types'
import { slides1to4 } from './slides/s01_04'
import { slides5to8 } from './slides/s05_08'
import { slides9to12 } from './slides/s09_12'
import { slides13to18 } from './slides/s13_18'
import { enrichSlides } from './slides/sEnrich'
import { storySlides } from './slides/sStory'
import { finalSlides } from './slides/sTalk'
import { appendixSlides } from './slides/sAppendix'
import { generalizeSlide } from './slides/sGeneralize'
import { NOTES } from './slides/notes'
import { TALK_NOTES } from './slides/notesTalk'

// Story slides take precedence when an id exists in both places (the expanded Terrata slide replaces the original)
const POOL = new Map<string, SlideDef>([...slides1to4, ...slides5to8, ...slides9to12, ...slides13to18, ...enrichSlides].map((s) => [s.id, s]))
for (const s of Object.values(storySlides)) POOL.set(s.id, s)
POOL.set(generalizeSlide.id, generalizeSlide)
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
  [5, ['generalize', 'global', 'terrata', 'events', 'anywhere', 'conclusions']],
]

// Model and statistics slides add a coordinate grid over the night Earth
const GRID = new Set(['features', 'segmentation', 'repeat', 'value', 'network', 'recommendation', 'ablation', 'fx', 'weather', 'nowcast', 'backtest', 'f-predict', 'f-features', 'generalize'])
const finish = (s: SlideDef, act: number): SlideDef => ({ ...s, act, theme: 'dark', bg: GRID.has(s.id) ? 'grid' : s.bg })

const FULL: SlideDef[] = ORDER.flatMap(([act, ids]) => ids.map((id) => ({ ...finish(research(id), act), notes: NOTES[id] ?? research(id).notes })))

// The graded final presentation: nine slides; [key, act that positions the Earth]; slide budgets add up to 9:15
const FINAL_PLAN: [string, number][] = [['exec', 0], ['plan', 0], ['processing', 0], ['eda', 0], ['features', 1], ['predict', 1], ['geo', 3], ['opps', 4], ['close', 5]]
const FINAL: SlideDef[] = finalSlides.map((s, i) => ({ ...finish(s, FINAL_PLAN[i][1]), group: 'Final presentation', notes: TALK_NOTES[FINAL_PLAN[i][0]] ?? [] }))

// Default is the nine-slide final presentation; ?full opens the original six-act research deck
const MODE: 'talk' | 'full' = new URLSearchParams(window.location.search).has('full') ? 'full' : 'talk'
// The graded presentation ends at slide 9; the appendix follows for questions, one slide per R Markdown figure
const APPENDIX: SlideDef[] = appendixSlides.map((s) => ({ ...finish(s, 5), group: 'Appendix: R Markdown figures' }))
const SLIDES = MODE === 'full' ? FULL : [...FINAL, ...APPENDIX]
const CORE_COUNT = MODE === 'full' ? FULL.length : FINAL.length

export default function App() {
  if (window.location.hash.startsWith('#/presenter')) return <Presenter slides={SLIDES} core={CORE_COUNT} />
  return <Deck slides={SLIDES} mode={MODE} core={CORE_COUNT} />
}
