import { describe, expect, it } from 'vitest';

import { starfield } from './starfield';

describe('starfield', () => {
  it('is the same every time and stays inside the screen', () => {
    const stars = starfield(1200, 800);
    expect(starfield(1200, 800)).toEqual(stars);
    expect(stars.length).toBeGreaterThan(900);
    expect(stars.every((s) => s.x >= 0 && s.x <= 1200 && s.y >= 0 && s.y <= 800)).toBe(true);
  });

  it('has few bright stars and many faint ones', () => {
    const stars = starfield(1200, 800);
    const bright = stars.filter((s) => s.radius > 1.1).length;
    expect(bright).toBeGreaterThan(5);
    expect(bright / stars.length).toBeLessThan(0.08);
  });

  it('draws nothing on an empty screen', () => {
    expect(starfield(0, 0)).toEqual([]);
  });
});
