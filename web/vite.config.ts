// Сборка и dev-сервер frontend NetScope. Запросы /v1 проксируются на backend,
// поэтому SPA и API живут на одном origin — как в проде (07 §13.1).
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const apiTarget = process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/v1': { target: apiTarget },
    },
  },
  test: {
    environment: 'jsdom',
  },
});
