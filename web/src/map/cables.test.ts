import { describe, expect, it } from 'vitest';

import { cableLabel, cableLayers, CABLES_PICKED, landingLabel } from './cables';

describe('кабели', () => {
  it('подсказки кабеля и точки высадки', () => {
    expect(cableLabel({ id: 'marea', name: 'MAREA' })).toBe('MAREA');
    expect(cableLabel({})).toBeNull();
    expect(landingLabel({ name: 'Fortaleza', cc: 'BR', n: 2, cables: 'Monet, EllaLink' })).toBe('Fortaleza · BR — Monet, EllaLink');
    expect(landingLabel(null)).toBeNull();
  });

  it('линии сплошные (пунктир — только у маршрута), id слоёв уникальны', () => {
    const layers = cableLayers('cables@v', null);
    expect(new Set(layers.map((l) => l.id)).size).toBe(layers.length);
    for (const layer of layers) expect(layer.paint ?? {}).not.toHaveProperty('line-dasharray');
  });

  it('выделен только выбранный кабель', () => {
    const picked = cableLayers('cables@v', 'echo').find((l) => l.id === CABLES_PICKED);
    expect(picked).toMatchObject({ filter: ['==', ['get', 'id'], 'echo'] });
  });
});
