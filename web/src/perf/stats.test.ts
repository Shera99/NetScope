import { describe, expect, it } from 'vitest';

import { fps60, percentile, resourceKind, summarize, throttled, withinBudget } from './stats';

describe('perf stats', () => {
  it('перцентиль по ближайшему рангу', () => {
    const xs = Array.from({ length: 100 }, (_, i) => i + 1);
    expect(percentile(xs, 50)).toBe(50);
    expect(percentile(xs, 95)).toBe(95);
    expect(percentile([], 50)).toBeNaN();
  });

  it('FPS нормируется на 60 Гц: кадр 120 Гц не даёт больше 60', () => {
    expect(fps60(1000 / 120)).toBe(60);
    expect(fps60(1000 / 30)).toBeCloseTo(30);
  });

  it('сводка: медиана и p5 по длительностям кадров', () => {
    const deltas = [...Array<number>(95).fill(1000 / 60), ...Array<number>(5).fill(50)];
    const s = summarize(deltas);
    expect(s).toMatchObject({ frames: 100, fps_median: 60, fps_p5: 60, frame_max_ms: 50 });
    const slow = summarize([...Array<number>(90).fill(1000 / 60), ...Array<number>(10).fill(40)]);
    expect(slow.fps_p5).toBe(25);
    expect(withinBudget(slow, 'desktop')).toBe(false);
    expect(withinBudget(slow, 'mobile')).toBe(false);
    expect(withinBudget(s, 'desktop')).toBe(true);
  });

  it('прогон в скрытой вкладке недействителен', () => {
    expect(throttled(Array<number>(30).fill(1000))).toBe(true);
    expect(throttled(Array<number>(5).fill(16))).toBe(true);
    expect(throttled(Array<number>(300).fill(16.7))).toBe(false);
  });

  it('классы ресурсов первой загрузки', () => {
    expect(resourceKind('http://h/assets/MapView-x.js')).toBe('js');
    expect(resourceKind('http://h/assets/maplibre-gl-worker-x.mjs')).toBe('js');
    expect(resourceKind('http://h/tiles/base-20261216-z7.pmtiles')).toBe('tiles');
    expect(resourceKind('http://h/fonts/Noto%20Sans%20Medium/0-255.pbf')).toBe('glyphs');
    expect(resourceKind('http://h/v1/sources?x=1')).toBe('api');
    expect(resourceKind('http://h/assets/inter.woff2')).toBe('fonts');
  });
});
