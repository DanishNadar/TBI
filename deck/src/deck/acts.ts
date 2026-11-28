// The six-act research story: each act opens with a question and closes with the finding that motivates the next.
export type Act = { n: string; title: string; question: string; finding: string }

export const ACTS: Act[] = [
  { n: 'I', title: 'Understanding the original dataset', question: 'What do 1.067 million invoice lines actually contain, and what can eight columns support?',
    finding: 'Revenue is concentrated, rhythmic, seasonal, and basket-rich. Each pattern points to a specific model.' },
  { n: 'II', title: 'Discovering customer behaviour', question: 'Can past behaviour say who will buy next, and how much?',
    finding: 'Behaviour predicts customers well. The next questions: what do they buy together, and where?' },
  { n: 'III', title: 'Predicting products and markets', question: 'Which products travel together, and which countries merit a closer look?',
    finding: 'Country and InvoiceDate are the dataset’s only links to the outside world. Can outside context add signal?' },
  { n: 'IV', title: 'Integrating the outside world', question: 'Does external context improve predictions beyond purchasing behaviour?',
    finding: 'Annual context did not help; daily context did. Time and geographic resolution decide whether context is useful.' },
  { n: 'V', title: 'Turning analysis into business decisions', question: 'How do separate predictions become actions a manager can check and trust?',
    finding: 'Evidence-backed, ranked opportunities, with an honest record of what did not work. Could this serve other businesses?' },
  { n: 'VI', title: 'Terrata and global intelligence', question: 'Could the same pipeline serve a business anywhere, with its own local context?',
    finding: '' },
]

// Where the act-transition globe turns to: the UK origin, then Europe's customers, the export markets, the outside world, back to Europe, and the whole planet
export const ACT_VIEW: { center: [number, number]; scale: number }[] = [
  { center: [-2, 50], scale: 1.25 },
  { center: [4, 46], scale: 1.15 },
  { center: [25, 30], scale: 1.0 },
  { center: [-30, 20], scale: 0.95 },
  { center: [8, 44], scale: 1.1 },
  { center: [-60, 25], scale: 0.9 },
]
