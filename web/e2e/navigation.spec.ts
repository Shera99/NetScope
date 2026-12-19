// Навигация панели: «назад» всегда ведёт к более раннему экрану и кончается на начальном,
// «Reset» убирает обе точки. Нужны API и данные, как для scenario.spec.ts.
import { expect, test, type Page } from '@playwright/test';

const back = (page: Page) => page.getByRole('button', { name: '← Back' });
const toRoute = (page: Page) => page.getByRole('link', { name: '← Back to the route' });

async function buildRoute(page: Page) {
  await page.goto('/');
  await page.getByRole('combobox', { name: 'Source endpoint A' }).fill('AS17117');
  await page.getByRole('combobox', { name: 'Destination endpoint B' }).fill('8.8.8.8');
  await page.getByRole('button', { name: 'Show route' }).click();
  await expect(page.getByText('Logical path · AS level').first()).toBeVisible({ timeout: 30_000 });
}

async function openAs(page: Page) {
  await page.getByRole('region', { name: 'Routes' }).getByRole('link', { name: /^AS\d+$/ }).first().click();
  await expect(page).toHaveURL(/\/as\/\d+/);
}

test('Back does not loop between a card and the route', async ({ page }) => {
  await buildRoute(page);
  await openAs(page);
  // Вглубь: карточка префикса из карточки AS, затем сразу к маршруту.
  await page.getByRole('link', { name: /^\d+\.\d+\.\d+\.\d+\/\d+$/ }).first().click();
  await expect(page).toHaveURL(/\/prefix\//);
  await toRoute(page).click();
  await expect(page).toHaveURL(/\/\?a=AS17117&b=8\.8\.8\.8$/);

  // Второй заход в карточку и обратно ничего не добавляет.
  await openAs(page);
  await toRoute(page).click();
  await expect(page).toHaveURL(/\/\?a=AS17117&b=8\.8\.8\.8$/);

  await back(page).click();
  await expect(page).toHaveURL(/:\d+\/$/);
  await expect(back(page)).toHaveCount(0);
});

test('a card opened by a direct link closes to the route and then to the start', async ({ page }) => {
  await page.goto('/as/15169?a=AS17117&b=8.8.8.8');
  await toRoute(page).click();
  await expect(page).toHaveURL(/\/\?a=AS17117&b=8\.8\.8\.8$/);
  await back(page).click();
  await expect(page).toHaveURL(/:\d+\/$/);
});

test('closing a card keeps the map view chosen on it', async ({ page }) => {
  await buildRoute(page);
  await openAs(page);
  await page.getByRole('radio', { name: '2D' }).click();
  await toRoute(page).click();
  await expect(page).toHaveURL(/\/\?a=AS17117&b=8\.8\.8\.8&proj=2d$/);
});

test('Reset clears both endpoints, typed or already in the route', async ({ page }) => {
  const a = page.getByRole('combobox', { name: 'Source endpoint A' });
  const b = page.getByRole('combobox', { name: 'Destination endpoint B' });
  const reset = page.getByRole('button', { name: 'Reset' });

  await page.goto('/');
  await expect(reset).toHaveCount(0);
  await a.fill('80.81.192.1'); // набрано, маршрут не построен
  await reset.click();
  await expect(a).toHaveValue('');

  await buildRoute(page);
  await openAs(page);
  await reset.click();
  await expect(page).toHaveURL(/:\d+\/$/);
  await expect(a).toHaveValue('');
  await expect(b).toHaveValue('');
  await expect(reset).toHaveCount(0);
});
