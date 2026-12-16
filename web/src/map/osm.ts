// Слой OSM из класса open-osm-* (D-08, 06 §7.1): ЦОД и станции высадки кабелей, ODbL,
// source-layer «telecom». По 09 §5.3 — точки с отдельным переключателем и пунктом легенды,
// подпись «OSM, неполно»; по умолчанию слой выключен (UI-1). Цвета нейтральные (09 §7).
import type { LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const OSM_POINTS = 'osm-telecom';
/** Невидимая зона наведения: точки ЦОД мелкие, курсором их не поймать. */
export const OSM_HIT = 'osm-telecom-hit';
export const OSM_SOURCE_LAYER = 'telecom';
const SOURCE_PREFIX = 'osm@';
const HALO = '#04070D';

/** Слои OSM: ЦОД — мелкие точки, станции высадки — кольца; поверх — зона наведения. */
export function osmLayers(source: string): LayerSpecification[] {
  return [
    {
      id: OSM_POINTS,
      type: 'circle',
      source,
      'source-layer': OSM_SOURCE_LAYER,
      paint: {
        'circle-radius': ['match', ['get', 'kind'], 'cable_landing_station', 4, 2.5],
        'circle-color': ['match', ['get', 'kind'], 'cable_landing_station', HALO, '#8C9BB0'],
        'circle-stroke-color': ['match', ['get', 'kind'], 'cable_landing_station', '#8C9BB0', HALO],
        'circle-stroke-width': ['match', ['get', 'kind'], 'cable_landing_station', 1.5, 0.75],
        'circle-opacity': 0.9,
      },
    },
    {
      id: OSM_HIT,
      type: 'circle',
      source,
      'source-layer': OSM_SOURCE_LAYER,
      paint: { 'circle-radius': 7, 'circle-opacity': 0, 'circle-stroke-opacity': 0 },
    },
  ];
}

/** Текущий source OSM на карте (id с версией) или null. */
export function osmSource(map: MapLibreMap): string | null {
  return Object.keys(map.getStyle().sources).find((id) => id.startsWith(SOURCE_PREFIX)) ?? null;
}

/** Приводит слой OSM к манифесту и переключателю: слой нет или выключен — source убирается. */
export function syncOsm(map: MapLibreMap, layer: MapLayer | undefined, beforeId: string, absolute: (path: string) => string): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  const current = osmSource(map);
  if (current === wanted) return;
  for (const id of [OSM_HIT, OSM_POINTS]) if (map.getLayer(id)) map.removeLayer(id);
  if (current) map.removeSource(current);
  if (!wanted || !layer?.url) return;
  map.addSource(wanted, { type: 'vector', url: absolute(layer.url), maxzoom: layer.max_zoom ?? undefined });
  for (const spec of osmLayers(wanted)) map.addLayer(spec, map.getLayer(beforeId) ? beforeId : undefined);
}

/** Подсказка: «Equinix FR5 · Equinix»; без имени — вид объекта. */
export function osmLabel(
  properties: Record<string, unknown> | null | undefined,
  kinds: { dataCenter: string; landing: string },
): string | null {
  const kind = properties?.kind;
  if (kind !== 'data_center' && kind !== 'cable_landing_station') return null;
  const fallback = kind === 'data_center' ? kinds.dataCenter : kinds.landing;
  const name = typeof properties?.name === 'string' ? properties.name : null;
  const operator = typeof properties?.operator === 'string' ? properties.operator : null;
  return [name ?? fallback, operator && operator !== name ? operator : null].filter(Boolean).join(' · ');
}
