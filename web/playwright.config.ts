// Playwright: визуальная регрессия карты и сценарий приёмки (09 §17). Только в контейнере web-e2e
// (образ mcr.microsoft.com/playwright той же версии, что @playwright/test): make web-e2e.
// WebGL в headless Chromium — программный (SwiftShader): снимки детерминированы в образе,
// но FPS здесь не меряется (это G0-4 на устройствах).
import { defineConfig } from '@playwright/test';

const PORT = 5174;

export default defineConfig({
  testDir: 'e2e',
  snapshotPathTemplate: '{testDir}/__screenshots__/{arg}{ext}',
  fullyParallel: true,
  reporter: [['list']],
  timeout: 90_000,
  use: {
    baseURL: `http://127.0.0.1:${String(PORT)}`,
    viewport: { width: 800, height: 500 },
    deviceScaleFactor: 1,
    launchOptions: { args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] },
  },
  webServer: {
    command: `pnpm exec vite --host 127.0.0.1 --port ${String(PORT)} --strictPort`,
    url: `http://127.0.0.1:${String(PORT)}/e2e/harness.html?case=polar&proj=mercator`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
