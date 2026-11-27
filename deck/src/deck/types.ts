import type { ComponentType } from 'react'

export type SlideProps = { step: number; setStep: (s: number) => void; n: number }

export type SlideDef = {
  id: string
  title: string
  section: string
  theme: 'light' | 'dark'
  /** number of build steps (1 = no builds). Next/Space advances builds before slides. */
  steps: number
  Component: ComponentType<SlideProps>
  notes: string[]
  /** index into ACTS (0-5); assigned in App.tsx */
  act?: number
  /** background treatment: 'grid' = coordinate grid for model slides; default light = topographic, dark = atmosphere */
  bg?: 'grid'
  sources: string[]
  // talk mode: target speaking time in seconds, and the overview group (10-minute talk or appendix)
  budget?: number
  group?: string
}
