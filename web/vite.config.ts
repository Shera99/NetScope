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
    // Исходники примонтированы в контейнер с macOS: события файловой системы доходят
    // ненадёжно, поэтому Vite опрашивает файлы сам.
    watch: { usePolling: true, interval: 300 },
  },
  build: {
    // Чанк карты — это MapLibre (~300 КБ gzip, 09 §3.4); он грузится отдельно от оболочки.
    chunkSizeWarningLimit: 1200,
  },
  test: {
    environment: 'jsdom',
  },
});
