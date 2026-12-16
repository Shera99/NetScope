import { describe, expect, it } from 'vitest';

import { basemapLayers, pmtilesUrl } from './basemap';
import { availableLayer, layerAttribution, type MapLayers } from './manifest';

const osm = { source_id: 'protomaps_basemap', text: 'Protomaps © OpenStreetMap', url: 'https://www.openstreetmap.org/copyright' };

const base = {
  id: 'base',
  class: 'base',
  kind: 'pmtiles' as const,
  url: '/tiles/base-20261216-z7.pmtiles',
  version: '20261216-z7',
  available: true,
  incomplete: false,
  data_as_of: '2026-12-16T04:00:00Z',
  tile_distribution: 'static' as const,
  min_zoom: 0,
  max_zoom: 7,
  attribution: [osm],
};

const manifest: MapLayers = {
  manifest_version: 2,
  published_at: '2026-12-17T08:00:00Z',
  retained_versions_days: 7,
  layers: [
    base,
    { id: 'ixp', class: 'ixf', available: false, reason_code: 'SOURCE_NOT_DISPLAYABLE', attribution: [] },
  ],
};

describe('manifest', () => {
  it('отдаёт только доступный слой с файлом', () => {
    expect(availableLayer(manifest, 'base')?.version).toBe('20261216-z7');
    expect(availableLayer(manifest, 'ixp')).toBeUndefined();
    expect(availableLayer(undefined, 'base')).toBeUndefined();
  });

  it('атрибуция — только видимых слоёв и без повторов', () => {
    const twice: MapLayers = { ...manifest, layers: [...manifest.layers, { ...base, id: 'base2' }] };
    expect(layerAttribution(twice)).toEqual([osm]);
    expect(layerAttribution(undefined)).toEqual([]);
  });
});

describe('basemap', () => {
  it('слои подложки привязаны к версии source и рисуют суша → вода → границы', () => {
    const layers = basemapLayers('base@20261216-z7');
    expect(layers.map((l) => l.id)).toEqual([
      'base@20261216-z7/earth',
      'base@20261216-z7/water',
      'base@20261216-z7/borders',
      'base@20261216-z7/borders-disputed',
    ]);
    expect(layers.every((l) => 'source' in l && l.source === 'base@20261216-z7')).toBe(true);
  });

  it('адрес файла для протокола pmtiles — абсолютный', () => {
    expect(pmtilesUrl('/tiles/base-1.pmtiles', 'http://127.0.0.1:5173')).toBe(
      'pmtiles://http://127.0.0.1:5173/tiles/base-1.pmtiles',
    );
  });
});
