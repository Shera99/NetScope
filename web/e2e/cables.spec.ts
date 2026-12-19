// Подводные кабели: слой виден при входе, карточка кабеля открывается по ссылке, при маршруте
// слой скрыт, выключатель запоминается в адресе. Нужны API, тайлы и каталог кабелей.
import { expect, test } from '@playwright/test';

// Обозначения с выключателем развёрнуты на десктопе (на узком экране — свёрнуты).
test.use({ viewport: { width: 1280, height: 800 } });

const toggle = /Submarine cables and landing points/;

test('cables are on from the start and can be switched off', async ({ page }) => {
  await page.goto('/');
  const box = page.getByRole('checkbox', { name: toggle });
  await expect(box).toBeChecked();
  await expect(page.getByRole('link', { name: 'Submarine cables: NetScope' })).toBeVisible();
  await box.uncheck();
  await expect(page).toHaveURL(/l=nocables/);
  await expect(page.getByRole('link', { name: 'Submarine cables: NetScope' })).toHaveCount(0);
});

test('a cable card lists landing points and sources', async ({ page }) => {
  await page.goto('/cable/marea');
  await expect(page.getByRole('heading', { name: 'MAREA' })).toBeVisible();
  await expect(page.getByText('Virginia Beach')).toBeVisible();
  await expect(page.getByText(/The line on the map is schematic/)).toBeVisible();
  await page.getByRole('link', { name: '← Close' }).click();
  await expect(page).toHaveURL(/:\d+\/$/);
});

test('a cable is found by name and the endpoint field keeps its value', async ({ page }) => {
  await page.goto('/?a=AS17117');
  const a = page.getByRole('combobox', { name: 'Source endpoint A' });
  await a.fill('sea me we 5');
  await page.getByRole('option', { name: /SEA-ME-WE 5/ }).click();
  await expect(page).toHaveURL(/\/cable\/sea-me-we-5\?a=AS17117$/);
  await expect(page.getByRole('heading', { name: 'SEA-ME-WE 5' })).toBeVisible();
  await expect(a).toHaveValue('AS17117');
});

test('cables are hidden while a route is shown', async ({ page }) => {
  await page.goto('/?a=80.81.192.1&b=133.242.0.1');
  await expect(page.getByText('Logical path · AS level').first()).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole('checkbox', { name: /hidden while a route is shown/ })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Submarine cables: NetScope' })).toHaveCount(0);
});
