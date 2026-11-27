import { Deck, Presenter } from './deck/Deck'
import type { SlideDef } from './deck/types'
import { slides1to4 } from './slides/s01_04'
import { slides5to8 } from './slides/s05_08'
import { slides9to12 } from './slides/s09_12'
import { slides13to18 } from './slides/s13_18'
import { enrichSlides } from './slides/sEnrich'
import { storySlides } from './slides/sStory'
import { NOTES } from './slides/notes'

// Story slides take precedence when an id exists in both places (the expanded Terrata slide replaces the original)
const POOL = new Map<string, SlideDef>([...slides1to4, ...slides5to8, ...slides9to12, ...slides13to18, ...enrichSlides].map((s) => [s.id, s]))
for (const s of Object.values(storySlides)) POOL.set(s.id, s)

// Six acts, in the order the reasoning happened: each act's motivation comes before its methods
const ORDER: [number, string[]][] = [
  [0, ['opening', 'problem', 'lineage', 'cleaning', 'eda', 'features']],
  [1, ['segmentation', 'repeat', 'value']],
  [2, ['network', 'recommendation', 'markets']],
  [3, ['data', 'ablation', 'currency', 'fx', 'calendars', 'weather', 'nowcast']],
  [4, ['semantics', 'taste', 'architecture', 'explorer', 'backtest', 'playbook', 'lessons']],
  [5, ['global', 'terrata', 'events', 'anywhere', 'conclusions']],
]

// Model and statistics slides sit on a coordinate grid; other light slides use the topographic background, dark slides the atmosphere
const GRID = new Set(['features', 'segmentation', 'repeat', 'value', 'network', 'recommendation', 'ablation', 'fx', 'weather', 'nowcast', 'backtest'])

export const SLIDES: SlideDef[] = ORDER.flatMap(([act, ids]) => ids.map((id) => {
  const s = POOL.get(id)
  if (!s) throw new Error(`Unknown slide id: ${id}`)
  return { ...s, act, notes: NOTES[id] ?? s.notes, bg: GRID.has(id) && s.theme === 'light' ? 'grid' as const : s.bg }
}))

export default function App() {
  if (window.location.hash.startsWith('#/presenter')) return <Presenter slides={SLIDES} />
  return <Deck slides={SLIDES} />
}
