import { Deck, Presenter } from './deck/Deck'
import { slides1to4 } from './slides/s01_04'
import { slides5to8 } from './slides/s05_08'
import { slides9to12 } from './slides/s09_12'
import { slides13to18 } from './slides/s13_18'
import { enrichSlides } from './slides/sEnrich'

// The enrichment section follows the annual-context ablation it answers
export const SLIDES = [...slides1to4, ...slides5to8, ...slides9to12, slides13to18[0], ...enrichSlides, ...slides13to18.slice(1)]

export default function App() {
  if (window.location.hash.startsWith('#/presenter')) return <Presenter slides={SLIDES} />
  return <Deck slides={SLIDES} />
}
