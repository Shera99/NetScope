// Сценарий приёмки шага 1 (17 §5): «найти → построить маршрут → сравнить» в настоящем
// приложении на dev-данных: поиск с подсказками, маршрут A→B, два маршрута в сравнении.
// Нужны API и тайлы (сервисы backend и tiles, данные в БД). Утверждения — о сценарии, а не
// о конкретных путях: данные обновляются, а уровень подстановки зависит от них.
import { expect, test } from '@playwright/test';

test('find → build a route → compare', async ({ page }) => {
  await page.goto('/');
  const a = page.getByRole('combobox', { name: 'Source endpoint A' });
  const b = page.getByRole('combobox', { name: 'Destination endpoint B' });

  // Найти: подсказки поиска по номеру AS, выбор подсказки.
  await a.fill('AS17117');
  const suggestions = page.getByRole('listbox', { name: 'Suggestions' });
  await expect(suggestions.getByRole('option').first()).toBeVisible({ timeout: 15_000 });
  await suggestions.getByRole('option').first().click();

  // Построить маршрут до 8.8.8.8 и добавить его в сравнение.
  await b.fill('8.8.8.8');
  await page.getByRole('button', { name: 'Show route' }).click();
  await expect(page.getByText('Logical path · AS level').first()).toBeVisible({ timeout: 30_000 });
  await page.getByRole('button', { name: 'Add to comparison' }).first().click();

  // Второй маршрут — до 1.1.1.1.
  await page.getByRole('button', { name: 'Clear B' }).click();
  await b.fill('1.1.1.1');
  await page.getByRole('button', { name: 'Show route' }).click();
  await expect(page).toHaveURL(/b=1\.1\.1\.1/);
  await expect(page.getByText('Logical path · AS level').first()).toBeVisible({ timeout: 30_000 });
  await page.getByRole('button', { name: 'Add to comparison' }).first().click();

  // Сравнить.
  const tray = page.getByRole('region', { name: 'Comparison' });
  await expect(tray).toContainText('2 routes in comparison');
  await tray.getByRole('button', { name: 'Compare' }).click();
  await expect(page.getByRole('tablist', { name: 'Comparison views' })).toBeVisible({ timeout: 30_000 });
  await expect(page).toHaveURL(/\/compare/);
});
