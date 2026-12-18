import { beforeEach, describe, expect, it } from 'vitest';

import { activate, initialLocale } from './i18n';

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
});
