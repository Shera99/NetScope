// Визуальная регрессия антимеридиана (09 §8.3, §17 п. 2): 4 пары × глобус и Mercator.
// Эталоны — e2e/__screenshots__ (обновить: make web-e2e-update, затем просмотреть снимки).
import { expect, test } from '@playwright/test';

import { ANTIMERIDIAN_CASES } from '../src/routes/antimeridian';

for (const { id } of ANTIMERIDIAN_CASES) {
  for (const proj of ['mercator', 'globe'] as const) {
    test(`${id} on ${proj}`, async ({ page }) => {
      await page.goto(`/e2e/harness.html?case=${id}&proj=${proj}`);
      await page.waitForFunction(() => window.__harnessReady === true);
      await expect(page).toHaveScreenshot(`${id}-${proj}.png`, { maxDiffPixelRatio: 0.002 });
    });
  }
}
