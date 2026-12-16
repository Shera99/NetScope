import { describe, expect, it } from 'vitest';

import { ANTIMERIDIAN_CASES } from './antimeridian';
import { MAX_LAT, angularDistance, bowedArc, pointAt, slice, unwrap, type LngLat } from './geometry';

const COLOGNE: LngLat = [6.909, 50.949];
const TOKYO: LngLat = [139.754, 35.694];
const LOS_ANGELES: LngLat = [-118.24, 34.05];

describe('bowedArc', () => {
  it('starts at A, ends at B and has segments + 1 points', () => {
    const arc = bowedArc(COLOGNE, TOKYO, 32);
    expect(arc).toHaveLength(33);
    expect(arc[0]).toEqual(COLOGNE);
    expect(arc[32]).toEqual(TOKYO);
  });

  it('bows away from the geodesic to the north', () => {
    const plain = bowedArc(COLOGNE, TOKYO, 32, 0);
    const bowed = bowedArc(COLOGNE, TOKYO, 32, 0.18);
    expect(pointAt(bowed, 0.5)[1]).toBeGreaterThan(pointAt(plain, 0.5)[1]);
  });

  it('crosses the antimeridian without a 360° jump', () => {
    const arc = bowedArc(TOKYO, LOS_ANGELES, 64);
    for (let i = 1; i < arc.length; i++) {
      const prev = arc[i - 1];
      const cur = arc[i];
      if (!prev || !cur) throw new Error('missing point');
      expect(Math.abs(cur[0] - prev[0])).toBeLessThan(180);
    }
    // Лос-Анджелес «развёрнут» в долготу больше 180°, линия идёт через Тихий океан
    expect(arc.at(-1)?.[0]).toBeCloseTo(LOS_ANGELES[0] + 360, 6);
  });

  it('degenerates to the two points when A equals B', () => {
    expect(bowedArc(COLOGNE, COLOGNE)).toEqual([COLOGNE, COLOGNE]);
  });
});

describe('antimeridian set (09 §8.3)', () => {
  it.each(ANTIMERIDIAN_CASES)('$id: continuous, short way, 65 vertices, within Mercator latitude', ({ a, b }) => {
    const arc = bowedArc(a, b, 64);
    expect(arc).toHaveLength(65);
    for (let i = 1; i < arc.length; i++) {
      const prev = arc[i - 1];
      const cur = arc[i];
      if (!prev || !cur) throw new Error('missing point');
      // Непрерывность: соседние вершины близки, скачка через карту нет.
      expect(Math.abs(cur[0] - prev[0])).toBeLessThan(20);
      expect(Math.abs(cur[1])).toBeLessThanOrEqual(MAX_LAT);
    }
    const first = arc[0];
    const last = arc.at(-1);
    if (!first || !last) throw new Error('empty arc');
    // Конец совпадает с B с точностью до развёртки на 360°.
    expect(((last[0] - b[0]) % 360 + 360) % 360).toBeCloseTo(0, 6);
  });

  it('Pacific pairs cross ±180° the short way', () => {
    for (const { id, a, b } of ANTIMERIDIAN_CASES.filter((c) => c.id !== 'polar')) {
      const lons = bowedArc(a, b, 64).map(([lon]) => lon);
      expect(Math.max(...lons), id).toBeGreaterThan(180);
      // Короткий путь через Тихий океан: размах долгот меньше 180°, «обратного» перехода
      // через всю карту нет (у полярной пары путь идёт через Арктику, размах там больше).
      expect(Math.max(...lons) - Math.min(...lons), id).toBeLessThan(180);
    }
  });

  it('clamps the polar arc to the Mercator limit', () => {
    const polar = ANTIMERIDIAN_CASES.find((c) => c.id === 'polar');
    if (!polar) throw new Error('no polar case');
    const lats = bowedArc(polar.a, polar.b, 64).map(([, lat]) => lat);
    expect(Math.max(...lats)).toBe(MAX_LAT);
  });
});

describe('helpers', () => {
  it('unwraps longitudes', () => {
    expect(unwrap([[170, 0], [-170, 0], [-160, 0]])).toEqual([[170, 0], [190, 0], [200, 0]]);
  });

  it('slices by fractions of the path', () => {
    const arc = bowedArc(COLOGNE, TOKYO, 10);
    expect(slice(arc, 0, 0.5)).toHaveLength(6);
    expect(slice(arc, 0.5, 1)[0]).toEqual(pointAt(arc, 0.5));
  });

  it('measures angular distance', () => {
    expect(angularDistance([0, 0], [90, 0])).toBeCloseTo(Math.PI / 2, 9);
  });
});
