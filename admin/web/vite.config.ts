import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the UI calls the API through this proxy, so cookies stay same-origin (no CORS).
// In production serve dist/ and the API from the same host (see admin/README.md).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5183,
    proxy: { '/api': 'http://127.0.0.1:8010' },
  },
});
