// Полнота русского каталога: непереведённая строка молча показалась бы по-английски, а
// потерянная подстановка — исказила бы данные в тексте.
import { readFileSync } from 'node:fs';

import { describe, expect, it } from 'vitest';

interface Entry {
  id: string;
  text: string;
}

/** Записи .po: msgid и msgstr, в том числе разбитые на несколько строк. */
function parse(po: string): Entry[] {
  const field = (block: string, name: string) => {
    const match = new RegExp(`^${name} ((?:".*"\\n?)+)`, 'm').exec(block);
    return (match?.[1] ?? '')
      .split('\n')
      .filter(Boolean)
      .map((line) => JSON.parse(line) as string)
      .join('');
  };
  return po
    .split('\n\n')
    .map((block) => ({ id: field(block, 'msgid'), text: field(block, 'msgstr') }))
    .filter((entry) => entry.id !== '');
}

/** Имена подстановок: {0}, {vantage}, {n, plural, …}. */
const placeholders = (text: string) => [...new Set([...text.matchAll(/\{(\w+)(?=[,}])/g)].map((m) => m[1]))].sort();

const entries = parse(readFileSync('src/locales/ru/messages.po', 'utf8'));

describe('русский каталог', () => {
  it('переведены все строки', () => {
    expect(entries.length).toBeGreaterThan(200);
    expect(entries.filter((e) => e.text.trim() === '').map((e) => e.id)).toEqual([]);
  });

  it('подстановки совпадают с исходной строкой', () => {
    expect(entries.filter((e) => placeholders(e.id).join() !== placeholders(e.text).join()).map((e) => e.id)).toEqual([]);
  });

  it('у числительных есть все русские формы', () => {
    const plurals = entries.filter((e) => e.text.includes(', plural,'));
    expect(plurals.length).toBeGreaterThan(0);
    for (const { text } of plurals) {
      for (const form of ['one', 'few', 'many', 'other']) expect(text).toContain(`${form} {`);
    }
  });
});
