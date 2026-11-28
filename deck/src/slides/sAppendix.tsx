import { motion } from 'framer-motion'
import { SlideHead } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'
import { APPENDIX_FIGURES, REPORT_TITLES, type AppendixFigure } from './appendixFigures'

// Appendix slides for the R Markdown figures: the chart on the left, what it added beyond the talk on the right
function figureSlide(figure: AppendixFigure, index: number): SlideDef {
  function AppendixSlide({ n }: SlideProps) {
    return (
      <>
        <SlideHead n={n} section={`Appendix A${index + 1} · R report ${REPORT_TITLES[figure.report]}`} title={figure.title} />
        <div className="body" style={{ gridTemplateColumns: '1.6fr 1fr', alignItems: 'start' }}>
          <motion.div className="card" style={{ padding: 10, background: '#fcfcfb' }} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
            <img src={`${import.meta.env.BASE_URL}r/${figure.report}/${figure.file}-1.png`} alt={figure.title} loading="lazy"
              style={{ width: '100%', maxHeight: '64vh', objectFit: 'contain', display: 'block' }} />
          </motion.div>
          <div className="stack">
            <div className="kicker">What this additionally told me</div>
            {figure.told.map((line, i) => (
              <motion.div key={line} className="card" style={{ borderLeft: '3px solid var(--orange)', padding: '12px 16px', fontSize: '1.02em', lineHeight: 1.5 }}
                initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 + i * 0.15 }}>
                {line}
              </motion.div>
            ))}
            <div className="xsmall muted">Chart and full analysis: <code>terrata-business-intelligence-engine/r_analysis/{figure.report}.md</code></div>
          </div>
        </div>
      </>
    )
  }
  return {
    id: `appendix-${figure.report.slice(0, 2)}-${figure.file}`, title: figure.title, section: 'Appendix', theme: 'dark', steps: 1, Component: AppendixSlide,
    notes: ['Say: Appendix, for questions only. ' + figure.told.join(' ')], sources: [`r_analysis/${figure.report}.md`, `r_analysis/${figure.report}_files/figure-gfm/${figure.file}-1.png`],
  }
}

export const appendixSlides: SlideDef[] = APPENDIX_FIGURES.map(figureSlide)
