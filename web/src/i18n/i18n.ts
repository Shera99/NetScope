// Язык интерфейса (09 §3.3): ?lang=ru|en, затем сохранённый выбор, иначе английский.
// Английский каталог входит в сборку; остальные грузятся по требованию.
import { i18n } from '@lingui/core';

import { messages as en } from '../locales/en/messages.po';

export const LOCALES = ['en', 'ru'] as const;
export type Locale = (typeof LOCALES)[number];

const STORAGE_KEY = 'netscope.lang';

function isLocale(value: string | null): value is Locale {
  return value !== null && (LOCALES as readonly string[]).includes(value);
}

export function initialLocale(): Locale {
  const fromUrl = new URLSearchParams(window.location.search).get('lang');
  // Запоминается только явный выбор: без него сайт ничего не пишет в браузер (/privacy).
  if (isLocale(fromUrl)) {
    window.localStorage.setItem(STORAGE_KEY, fromUrl);
    return fromUrl;
  }
  const saved = window.localStorage.getItem(STORAGE_KEY);
  return isLocale(saved) ? saved : 'en';
}

// Каталоги кроме английского — отдельные чанки.
const loaders: Record<Exclude<Locale, 'en'>, () => Promise<{ messages: typeof en }>> = {
  ru: () => import('../locales/ru/messages.po'),
};

export async function activate(locale: Locale): Promise<void> {
  const messages = locale === 'en' ? en : (await loaders[locale]()).messages;
  i18n.loadAndActivate({ locale, messages });
  document.documentElement.lang = locale;
}

let lastChoice = 0;

/**
 * Выбор языка пользователем: активируется и запоминается. false — не применён: каталог не
 * загрузился (язык прежний) или пользователь уже выбрал другой.
 */
export async function chooseLocale(locale: Locale): Promise<boolean> {
  const choice = ++lastChoice;
  try {
    if (locale !== 'en') await loaders[locale]();
  } catch {
    return false;
  }
  if (choice !== lastChoice) return false;
  await activate(locale);
  window.localStorage.setItem(STORAGE_KEY, locale);
  return true;
}

// Английский активен сразу, чтобы первый кадр не ждал загрузки каталога.
i18n.loadAndActivate({ locale: 'en', messages: en });

export { i18n };
