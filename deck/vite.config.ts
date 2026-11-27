import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { viteSingleFile } from 'vite-plugin-singlefile'

// `npm run build` -> dist/ (static site for Vercel/Netlify/GitHub Pages)
// `npm run build:single` -> dist-single/index.html (one self-contained file; figures folder copied alongside)
export default defineConfig(({ mode }) => ({
  base: './',
  plugins: mode === 'single' ? [react(), viteSingleFile()] : [react()],
  build: mode === 'single' ? { outDir: 'dist-single' } : { chunkSizeWarningLimit: 1500 },
}))
