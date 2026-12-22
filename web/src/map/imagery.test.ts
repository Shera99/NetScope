import type { LayerSpecification, Map as MapLibreMap, SourceSpecification } from 'maplibre-gl';
import { beforeAll, describe, expect, it, vi } from 'vitest';

import { BORDERS_END, FILL_END, IMAGERY_END, syncBasemap } from './basemap';
import { imageryTileSize, syncImagery } from './imagery';
import type { MapLayer } from './manifest';
import { baseStyle, ROUTE_LAYERS_START } from './style';

/** Карта без WebGL: только порядок слоёв и список source — то, чем управляет модуль. */
function fakeMap() {
  const style = baseStyle('globe');
  const layers = style.layers.map((l) => l.id);
  const sources: Record<string, SourceSpecification> = { ...style.sources };
  const map = {
    getSource: (id: string) => sources[id],
    addSource: (id: string, spec: SourceSpecification) => { sources[id] = spec; },
    removeSource: (id: string) => { Reflect.deleteProperty(sources, id); },
    getLayer: (id: string) => (layers.includes(id) ? { id } : undefined),
    addLayer: (spec: LayerSpecification, before: string) => {
      const at = layers.indexOf(before);
      if (at < 0) throw new Error(`no layer ${before}`);
      layers.splice(at, 0, spec.id);
    },
    removeLayer: (id: string) => { layers.splice(layers.indexOf(id), 1); },
    getStyle: () => ({ sources }),
  };
  return { map: map as unknown as MapLibreMap, layers, sources };
}

const layer = (id: string, version: string): MapLayer => ({
  id,
  class: id,
  available: true,
  url: `/tiles/${id}-${version}.pmtiles`,
  version,
  max_zoom: 5,
});
const absolute = (path: string) => `pmtiles://http://h${path}`;

beforeAll(() => {
  vi.stubGlobal('window', { devicePixelRatio: 2, location: { origin: 'http://h' } });
});

describe('imagery', () => {
  it('lies above land and water and below borders, whichever arrives first', () => {
    const { map, layers } = fakeMap();
    syncImagery(map, layer('imagery', 'v1'), IMAGERY_END, absolute);
    syncBasemap(map, layer('base', 'b1'));
    expect(layers.slice(0, layers.indexOf(ROUTE_LAYERS_START))).toEqual([
      'sea',
      'base@b1/earth',
      'base@b1/water',
      FILL_END,
      'imagery@v1/image',
      IMAGERY_END,
      'base@b1/borders',
      'base@b1/borders-disputed',
      BORDERS_END,
    ]);
  });

  it('replaces the old version and disappears when the layer is withdrawn', () => {
    const { map, layers, sources } = fakeMap();
    syncImagery(map, layer('imagery', 'v1'), IMAGERY_END, absolute);
    syncImagery(map, layer('imagery', 'v2'), IMAGERY_END, absolute);
    expect(Object.keys(sources)).toEqual(['routes', 'imagery@v2']);
    syncImagery(map, undefined, IMAGERY_END, absolute);
    expect(Object.keys(sources)).toEqual(['routes']);
    expect(layers.some((id) => id.startsWith('imagery@'))).toBe(false);
  });

  it('asks for one more zoom level on dense screens', () => {
    expect([imageryTileSize(1), imageryTileSize(2), imageryTileSize(3)]).toEqual([512, 256, 256]);
  });
});
