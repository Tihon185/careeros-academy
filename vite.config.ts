import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:10000',
        changeOrigin: true,
      },
    },
  },
  // The SQL editor runs PGlite inside a Web Worker. Prebundle it up-front so
  // Vite does not restart the page when the worker first imports this package.
  optimizeDeps: {
    exclude: ['@electric-sql/pglite'],
  },
  worker: { format: 'es' },
  build: { outDir: 'dist', sourcemap: false },
});
