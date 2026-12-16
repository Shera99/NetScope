// Сборка и dev-сервер frontend NetScope. Запросы /v1 проксируются на backend, /tiles —
// на раздачу тайлов, поэтому SPA, API и тайлы на одном origin — как в проде (07 §13.1).
import { lingui } from '@lingui/vite-plugin';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const apiTarget = process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000';
// Тайлы и манифест слоёв раздаёт статический сервер (в dev — nginx, на шаге 2 — R2 за CDN).
const tilesTarget = process.env.TILES_PROXY_TARGET ?? 'http://127.0.0.1:8080';

export default defineConfig({
  // Макросы Lingui (<Trans>, t``) и каталоги .po компилирует плагин lingui() — без Babel.
  plugins: [react(), lingui({ macroTransform: true })],
  server: {
    proxy: {
      '/v1': { target: apiTarget },
      '/tiles': { target: tilesTarget },
    },
    // Исходники примонтированы в контейнер с macOS: события файловой системы доходят
    // ненадёжно, поэтому Vite опрашивает файлы сам.
    watch: { usePolling: true, interval: 300 },
  },
  build: {
    // Чанк карты — это MapLibre (~300 КБ gzip, 09 §3.4); он грузится отдельно от оболочки.
    chunkSizeWarningLimit: 1200,
    // Манифест чанков читает проверка бюджетов JS (scripts/bundle-budget.ts, FF-10).
    manifest: true,
  },
  test: {
    environment: 'jsdom',
    // e2e/*.spec.ts — Playwright (make web-e2e), не Vitest.
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['src/i18n/test-setup.ts'],
  },
});
