import { describe, expect, it } from 'vitest';

import { screenKey, Trail } from './trail';

const start = screenKey('/', {});
const route = screenKey('/', { a: 'AS1', b: '8.8.8.8' });
const card = screenKey('/as/1', { a: 'AS1', b: '8.8.8.8' });

function trail(...keys: string[]): Trail {
  const t = new Trail();
  keys.forEach((key, i) => { t.record(i, key); });
  return t;
}

describe('Trail', () => {
  it('finds the nearest earlier entry of a screen', () => {
    expect(trail(start, route, card, card).offsetTo(route, 3)).toBe(-2);
    expect(trail(card).offsetTo(route, 0)).toBeNull();
  });

  it('skips repeats of the same screen on the way back', () => {
    expect(trail(start, route, route).offsetToPrevious(route, 2)).toBe(-2);
    expect(trail(route, route).offsetToPrevious(route, 1)).toBeNull();
  });

  it('steps back by one when earlier entries are unknown (after a reload)', () => {
    expect(new Trail().offsetToPrevious(route, 4)).toBe(-1);
  });

  it('a new entry replaces what was ahead of it', () => {
    const t = trail(start, route, card);
    t.record(1, card); // вернулись к началу и открыли карточку
    expect(t.offsetTo(route, 2)).toBeNull();
  });
});
