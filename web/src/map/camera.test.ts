import { describe, expect, it } from 'vitest';

import { angularDistance, aroundLongitude, globeZoom, sphericalCenter, startZoom } from './camera';

describe('sphericalCenter', () => {
  it('returns the point itself for one point', () => {
    const [lon, lat] = sphericalCenter([[37.6, 55.8]]) ?? [0, 0];
    expect(lon).toBeCloseTo(37.6, 6);
    expect(lat).toBeCloseTo(55.8, 6);
  });

  it('takes the short way across the antimeridian, unwrapped longitudes too', () => {
    const [lon, lat] = sphericalCenter([
      [170, 0],
      [190, 0],
    ]) ?? [0, 0];
    expect(Math.abs(lon)).toBeCloseTo(180, 6);
    expect(lat).toBeCloseTo(0, 6);
  });

  it('handles empty input and points that cancel out', () => {
    expect(sphericalCenter([])).toBeNull();
    expect(
      sphericalCenter([
        [0, 0],
        [180, 0],
      ]),
    ).toEqual([0, 0]);
  });
});

describe('angularDistance', () => {
  it('measures the great circle, not the longitude difference', () => {
    expect(angularDistance([0, 0], [90, 0])).toBeCloseTo(90, 6);
    expect(angularDistance([170, 0], [-170, 0])).toBeCloseTo(20, 6);
    expect(angularDistance([0, 89], [180, 89])).toBeCloseTo(2, 6);
  });
});

describe('globeZoom', () => {
  it('shows a whole hemisphere for points 90° apart and zooms in for a small area', () => {
    const wide = globeZoom([[0, 0], [90, 0]], [45, 0], 400, 5);
    const narrow = globeZoom([[8, 50], [9, 51]], [8.5, 50.5], 400, 5);
    expect(wide).toBeGreaterThan(0.5);
    expect(wide).toBeLessThan(2);
    expect(narrow).toBe(5);
  });

  it('zooms out near the poles, where MapLibre draws the globe larger', () => {
    const equator = globeZoom([[0, 0], [20, 0]], [10, 0], 400, 5);
    const north = globeZoom([[0, 75], [20, 75]], [10, 75], 400, 5);
    expect(north).toBeLessThan(equator);
  });

  it('never zooms out below the whole globe', () => {
    expect(globeZoom([[0, 0], [180, 0]], [0, 0], 100, 5)).toBe(0);
  });
});

describe('aroundLongitude', () => {
  it('brings unwrapped longitudes next to the center', () => {
    const [first, second] = aroundLongitude([[237.9, 40], [-122, 37]], -150);
    expect(first?.[0]).toBeCloseTo(-122.1, 6);
    expect(second).toEqual([-122, 37]);
  });
});

describe('startZoom', () => {
  const diameter = (zoom: number) => (512 * 2 ** zoom) / Math.PI;

  it('fits the whole globe with sky around it on desktop and phone', () => {
    for (const [w, h] of [[1040, 836], [390, 420], [390, 650]] as const) {
      expect(diameter(startZoom(w, h)) / Math.min(w, h)).toBeCloseTo(0.78);
    }
  });

  it('stays sane for an empty or huge container', () => {
    expect(startZoom(0, 0)).toBe(0.6);
    expect(startZoom(8000, 8000)).toBe(2.6);
  });
});
