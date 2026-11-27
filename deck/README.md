# Terrata Opportunity Engine: interactive presentation

CSP 571 (Data Preparation & Analysis) final presentation, 18 slides, built with React, TypeScript, Vite, Framer Motion, and D3.
Every number comes from the project outputs: `scripts/extract.py` reads the research archive and writes `src/data/research.json`, and `scripts/validate-data.mjs` checks 36 headline results against it.

## Run

```bash
npm install
npm run dev          # http://localhost:5173
npm run validate     # 36 result checks against research.json
npm run build        # static site in dist/
npm run preview      # serve dist/ locally
```

Rebuild the data module after re-running the pipeline (unzip the archive next to this folder first):

```bash
python3 -I scripts/extract.py ../terrata-opportunity-engine-context src/data/research.json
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
src/slides/      18 slides in four files; each SlideDef has its notes and evidence files
src/data/        research.json (generated) + typed access and formatters
scripts/         extract.py (archive → JSON), validate-data.mjs
public/figures/  Selected pipeline figures (outputs/figures/*.png)
```

Evidence tags on every chart say what a value is: historical observation, held-out test result, model prediction, scenario estimate, or proposed product functionality.
