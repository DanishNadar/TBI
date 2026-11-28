# Terrata Business Intelligence Engine: interactive presentation

CSP 571 / DS 451 final presentation, built with React, TypeScript, Vite, Framer Motion, and D3. Two modes share the same data and components:

- **Final presentation (default, `/#/1`)**: the graded nine-slide version, timed to 9:15 (`finalSlides` in `src/slides/sTalk.tsx`, script with per-slide timings, pointing cues, and interactions in `src/slides/notesTalk.ts`). The presenter window (P) shows each slide's slot and the elapsed-time target.
- **Full research deck (`/?full#/1`)**: 32 slides in six acts, including the generalization tests.

Every number comes from the project outputs: `scripts/extract.py` reads `../terrata-business-intelligence-engine` and writes `src/data/research.json`, and `scripts/validate-data.mjs` checks the deck's claims against it. All money is in US dollars, converted from sterling at each invoice's daily FRED rate inside the pipeline.

The acts: I the original dataset (lineage, cleaning, EDA, features) · II customer behaviour · III products and geography · IV external context (annual ablation, currency, FX, holidays, weather, daily nowcast) · V recommendations (semantics, taste profiles, engine, opportunities, backtest, playbook, what didn't work) · VI generalization tests (countries never served, Olist, CDNOW), then Terrata and proposed global, event-aware intelligence. Act order, act questions, and findings live in `src/deck/acts.ts` and `src/App.tsx`; the full speaker script is `src/slides/notes.ts`.

## Run

```bash
npm install
npm run dev          # http://localhost:5173
npm run validate     # claim checks against research.json
npm run build        # static site in dist/
npm run preview      # serve dist/ locally
```

Rebuild the data module after re-running the pipeline (needs pandas; the engine's `.venv` works):

```bash
npm run extract      # python -I scripts/extract.py ../terrata-business-intelligence-engine src/data/research.json
npm run validate
```

## Present

| Key | Action |
|---|---|
| → / Space / PageDown | next build, then next slide |
| ← / PageUp | previous |
| ↑ / ↓ | previous / next slide, skipping builds |
| O | slide overview |
| N | speaker notes drawer |
| P | presenter window (notes, timer, next slide; synced with the deck) |
| F | fullscreen |
| ? | key help |

Touch: swipe left or right. Maps, the network, and charts ignore swipes so they stay interactive.
URLs deep-link to a slide and build: `#/11.4` is slide 11, build 5. Slides remount on each visit, so animations replay.

## Deploy

The build is a static site with relative paths, so it works from any folder.

- **Vercel:** `npx vercel` (framework: Vite, output: `dist`), or import the repo in the dashboard.
- **Netlify:** `npx netlify deploy --prod --dir=dist`
- **GitHub Pages:** push `dist/` to a `gh-pages` branch.
- **Offline / USB:** `npm run build:single` makes `dist-single/index.html` (with a `figures/` folder next to it) that opens without a server.

## Structure

```
src/deck/        Deck engine: navigation, builds, overview, notes, presenter sync
src/components/  Reusable pieces: SlideHead, Sources, Stat, Tag (evidence type), HBars (bars + CI), Expander
src/slides/      slide components (sStory.tsx = lineage, features, lessons, Terrata, proposed event intelligence; sEnrich.tsx = enrichment) and notes.ts (speaker script)
src/data/        research.json (generated) + typed access and formatters
scripts/         extract.py (engine outputs → JSON), validate-data.mjs
public/figures/  Selected pipeline figures (outputs/figures/*.png)
```

Evidence tags on every chart say what a value is: historical observation, held-out test result, model prediction, scenario estimate, or proposed product functionality.
