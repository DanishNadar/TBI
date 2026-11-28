import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The dev server proxies the REST API and static figures to the FastAPI backend.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5571,
    proxy: {
      '/api': 'http://127.0.0.1:8571',
      '/figures': 'http://127.0.0.1:8571',
    },
  },
  build: { chunkSizeWarningLimit: 6000 },
});
