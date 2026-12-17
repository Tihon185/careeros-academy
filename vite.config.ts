import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:10000',
        changeOrigin: true,
      },
    },
  },
  // Keep PGlite out of dependency optimization: Vite must preserve its .wasm
  // and .data asset URLs for the browser SQL Worker.
  optimizeDeps: {
    exclude: ['@electric-sql/pglite'],
  },
  worker: { format: 'es' },
  build: { outDir: 'dist', sourcemap: false },
});
