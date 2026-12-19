// Переключатель языка: интерфейс меняется сразу, выбор переживает перезагрузку, ?lang= из
// ссылки его не перебивает, маршрут на экране остаётся.
import { expect, test } from '@playwright/test';

test('the language switch applies at once and is remembered', async ({ page }) => {
  await page.goto('/?a=AS17117&b=8.8.8.8');
  await expect(page.getByText('Logical path · AS level').first()).toBeVisible({ timeout: 30_000 });

  await page.getByRole('radio', { name: 'Русский' }).click();
  await expect(page.getByText('Логический путь · уровень AS').first()).toBeVisible();
  await expect(page).toHaveURL(/\/\?a=AS17117&b=8\.8\.8\.8$/);
  await page.reload();
  await expect(page.getByRole('button', { name: 'Показать путь' })).toBeVisible();

  // Ссылка с языком, затем другой выбор: после перезагрузки — выбранный, а не из ссылки.
  await page.goto('/?lang=ru');
  await page.getByRole('radio', { name: 'English' }).click();
  await expect(page.getByRole('button', { name: 'Show route' })).toBeVisible();
  await expect(page).not.toHaveURL(/lang=/);
  await page.reload();
  await expect(page.getByRole('button', { name: 'Show route' })).toBeVisible();
});
