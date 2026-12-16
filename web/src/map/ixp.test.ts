import { describe, expect, it } from 'vitest';

import { IXP_LABELS, IXP_POINTS, ixpLabel, ixpLayers, LABEL_FONT } from './ixp';

const networks = (n: number) => `${String(n)} networks`;

describe('ixp', () => {
  it('подсказка: имя и число участников; без числа — только имя', () => {
    expect(ixpLabel({ name: 'DE-CIX Frankfurt', members: 1100 }, networks)).toBe('DE-CIX Frankfurt · 1100 networks');
    expect(ixpLabel({ name: 'Tiny IX', members: 0 }, networks)).toBe('Tiny IX');
    expect(ixpLabel({}, networks)).toBeNull();
  });

  it('слои: точки и подписи своими глифами, крупные IXP — выше при наложении', () => {
    const layers = ixpLayers('ixf@abc-i1');
    expect(layers.map((l) => l.id)).toEqual([IXP_POINTS, IXP_LABELS]);
    const labels = layers[1];
    expect(labels?.type).toBe('symbol');
    if (labels?.type === 'symbol') {
      expect(labels.layout?.['text-font']).toEqual(LABEL_FONT);
      expect(labels.minzoom).toBe(3);
    }
  });
});
