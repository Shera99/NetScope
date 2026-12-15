// Сборка и dev-сервер frontend NetScope. Запросы /v1 проксируются на backend,
// поэтому SPA и API живут на одном origin — как в проде (07 §13.1).
import { lingui } from '@lingui/vite-plugin';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const apiTarget = process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000';

export default defineConfig({
  // Макросы Lingui (<Trans>, t``) и каталоги .po компилирует плагин lingui() — без Babel.
  plugins: [react(), lingui({ macroTransform: true })],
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
    setupFiles: ['src/i18n/test-setup.ts'],
  },
});
