import { beforeEach, describe, expect, it } from 'vitest';

import { activate, chooseLocale, i18n, initialLocale } from './i18n';

const open = (search: string) => {
  window.history.replaceState(null, '', `/${search}`);
};

describe('язык интерфейса', () => {
  beforeEach(() => {
    window.localStorage.clear();
    open('');
  });

  it('без выбора в хранилище браузера ничего не пишется (политика приватности)', async () => {
    const locale = initialLocale();
    await activate(locale);
    expect(locale).toBe('en');
    expect(window.localStorage).toHaveLength(0);
  });

  it('выбор через ?lang= запоминается', () => {
    open('?lang=ru');
    expect(initialLocale()).toBe('ru');
    open('');
    expect(initialLocale()).toBe('ru');
  });

  it('неизвестный язык не сохраняется', () => {
    open('?lang=xx');
    expect(initialLocale()).toBe('en');
    expect(window.localStorage).toHaveLength(0);
  });

  it('выбор в переключателе применяется и запоминается', async () => {
    expect(await chooseLocale('ru')).toBe(true);
    expect(i18n.locale).toBe('ru');
    expect(document.documentElement.lang).toBe('ru');
    expect(initialLocale()).toBe('ru');
    expect(await chooseLocale('en')).toBe(true);
    expect(initialLocale()).toBe('en');
  });

  it('при быстрых нажатиях остаётся последний выбор', async () => {
    const first = chooseLocale('ru');
    const second = chooseLocale('en');
    expect(await Promise.all([first, second])).toEqual([false, true]);
    expect(i18n.locale).toBe('en');
    expect(initialLocale()).toBe('en');
  });
});
