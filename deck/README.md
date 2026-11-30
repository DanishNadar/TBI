# Presentation deck

The interactive presentation for the project, built with React, TypeScript, Vite, Framer Motion, and D3. It's live at https://tbi-presentation.vercel.app.

There are two modes, and both use the same data and components:

- **Final presentation (`/#/1`, the default):** the graded nine-slide talk, timed to 9:15. After it comes an appendix with one slide per R Markdown figure. The slides are in `src/slides/sTalk.tsx`, and the speaker script with timings and click cues is in `src/slides/notesTalk.ts`.
- **Full research deck (`/?full#/1`):** 32 slides in six acts, covering the full analysis.

Every number on a slide comes from the analysis outputs, so nothing is typed in by hand:
- `scripts/extract.py` reads `../terrata-business-intelligence-engine` and writes `src/data/research.json`.
- `scripts/validate-data.mjs` checks the deck's claims against that file.

## Run

```bash
npm install
npm run dev          # http://localhost:5173
npm run validate     # check the deck's numbers against research.json
npm run build        # static site in dist/
```

After rerunning the pipeline, refresh the data with `npm run extract`, then run `npm run validate`. The extract step needs pandas, and the engine's `.venv` has it.

## Presenting

| Key | Action |
|---|---|
| → / Space | next step, then next slide |
| ← | previous |
| ↑ / ↓ | previous / next slide, skipping steps |
| O | overview of all slides |
| N | speaker notes |
| P | presenter window with the notes, timer, and next slide |
| F | fullscreen |
| L | pointer on or off |

URLs link straight to a slide and step: `#/7.3` is slide 7, step 4.

## Folders

```
src/deck/        navigation, steps, overview, notes, presenter sync
src/components/  shared pieces: slide headers, charts with confidence intervals, the globe, the pointer
src/slides/      the slides and speaker scripts (sTalk.tsx and notesTalk.ts for the final talk, sGeneralize.tsx for the generalization tests)
src/data/        research.json (generated) and typed access to it
scripts/         extract.py and validate-data.mjs
public/figures/  figures copied from the pipeline outputs
```

## Deploy

The build is a static site with relative paths. Vercel deploys it automatically on every push (framework: Vite, output: `dist`). For an offline copy, run `npm run build:single`. It writes `dist-single/index.html`, which opens without a server.
