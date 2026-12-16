// Слой городов из класса open-* (D-08): города GeoNames cities5000, source-layer «cities».
// По утверждённому дизайну (09 §7) города на карте не рисуются и не подписываются — подписаны
// только точки маршрута. Слой нужен для наведения (09 §5.3: «прозрачные circle-слои для
// выбора»): под курсором город подсвечивается точкой, название — во всплывающей подсказке.
// Подсказка — HTML, поэтому своих глифов карте пока не нужно.
import type { ExpressionSpecification, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const CITIES_HIT = 'cities-hit';
export const CITIES_HOVER = 'cities-hover';
const SOURCE_PREFIX = 'open@';
const SOURCE_LAYER = 'cities';

// Точка видна у города под курсором и у города, выбранного в поиске.
const shown: ExpressionSpecification = [
  'any',
  ['boolean', ['feature-state', 'hover'], false],
  ['boolean', ['feature-state', 'picked'], false],
];

/** Слои городов для source с данным id: невидимая зона наведения и точка под курсором. */
export function cityLayers(source: string): LayerSpecification[] {
  return [
    {
      id: CITIES_HIT,
      type: 'circle',
      source,
      'source-layer': SOURCE_LAYER,
      paint: { 'circle-radius': 7, 'circle-opacity': 0, 'circle-stroke-opacity': 0 },
    },
    {
      id: CITIES_HOVER,
      type: 'circle',
      source,
      'source-layer': SOURCE_LAYER,
      paint: {
        'circle-radius': 3.5,
        'circle-color': '#E8EEF6',
        'circle-stroke-color': '#04070D',
        'circle-stroke-width': 1,
        'circle-opacity': ['case', shown, 1, 0],
        'circle-stroke-opacity': ['case', shown, 1, 0],
      },
    },
  ];
}

/** Текущий source городов на карте (id с версией) или null. */
export function citySource(map: MapLibreMap): string | null {
  return Object.keys(map.getStyle().sources).find((id) => id.startsWith(SOURCE_PREFIX)) ?? null;
}

/**
 * Приводит слой городов к манифесту: новая версия — новый source «open@версия» под слоями
 * маршрутов; id слоёв постоянные, поэтому обработчики наведения не перевешиваются.
 */
export function syncCities(map: MapLibreMap, layer: MapLayer | undefined, beforeId: string, absolute: (path: string) => string): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  const current = citySource(map);
  if (current === wanted) return;
  for (const id of [CITIES_HOVER, CITIES_HIT]) if (map.getLayer(id)) map.removeLayer(id);
  if (current) map.removeSource(current);
  if (!wanted || !layer?.url) return;
  map.addSource(wanted, {
    type: 'vector',
    url: absolute(layer.url),
    maxzoom: layer.max_zoom ?? undefined,
  });
  for (const spec of cityLayers(wanted)) map.addLayer(spec, map.getLayer(beforeId) ? beforeId : undefined);
}

/** geonameid из id результата поиска «gn_524901»; не город — null. */
export function geonameId(searchId: string): number | null {
  const match = /^gn_(\d+)$/.exec(searchId);
  return match ? Number(match[1]) : null;
}

/** Подпись города в подсказке: «Frankfurt am Main · DE». */
export function cityLabel(properties: Record<string, unknown> | null | undefined): string | null {
  const name = typeof properties?.name === 'string' ? properties.name : null;
  const cc = typeof properties?.cc === 'string' ? properties.cc : null;
  if (!name) return null;
  return cc ? `${name} · ${cc}` : name;
}

export { SOURCE_LAYER as CITIES_SOURCE_LAYER };
