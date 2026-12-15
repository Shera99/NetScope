import { describe, expect, it } from 'vitest';

import { angularDistance, bowedArc, pointAt, slice, unwrap, type LngLat } from './geometry';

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
