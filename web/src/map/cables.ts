// Подводные кабели каталога NetScope (класс cables, решение владельца 2026-12-20): условные
// линии (source-layer «cables») и точки высадки («landings»). Слой включён при входе и скрыт,
// пока на карте маршрут: кабели с маршрутом не связаны, а две системы линий путались бы (09 §7).
// Линия пунктиром не рисуется — пунктир на карте означает маршрут.
import type { ExpressionSpecification, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const CABLES_SOURCE_LAYER = 'cables';
export const LANDINGS_SOURCE_LAYER = 'landings';
export const CABLES_LINE = 'cables-line';
export const CABLES_HIT = 'cables-hit';
export const CABLES_PICKED = 'cables-picked';
export const LANDINGS_POINTS = 'cables-landings';
export const LANDINGS_HIT = 'cables-landings-hit';
const CABLES_GLOW = 'cables-picked-glow';
const SOURCE_PREFIX = 'cables@';
const LINE = '#4DB6CB';
const BRIGHT = '#D6F4FB';
const HALO = '#04070D';

const hover: ExpressionSpecification = ['boolean', ['feature-state', 'hover'], false];
const byZoom = (low: number, high: number): ExpressionSpecification => ['interpolate', ['linear'], ['zoom'], 1, low, 6, high];
const isPicked = (id: string | null): ExpressionSpecification => ['==', ['get', 'id'], id ?? ''];

/** Слои кабелей снизу вверх; picked — id кабеля, чья карточка открыта. */
export function cableLayers(source: string, picked: string | null): LayerSpecification[] {
  const line = { source, 'source-layer': CABLES_SOURCE_LAYER, layout: { 'line-cap': 'round', 'line-join': 'round' } } as const;
  const point = { source, 'source-layer': LANDINGS_SOURCE_LAYER } as const;
  return [
    {
      id: CABLES_LINE,
      type: 'line',
      ...line,
      paint: {
        'line-color': ['case', hover, BRIGHT, LINE],
        'line-width': byZoom(1.2, 2.2),
        // Строящиеся — бледнее: сплошная линия, чтобы не спутать с маршрутом.
        'line-opacity': ['case', hover, 1, ['==', ['get', 'status'], 'planned'], 0.45, 0.9],
      },
    },
    {
      id: CABLES_GLOW,
      type: 'line',
      ...line,
      filter: isPicked(picked),
      paint: { 'line-color': LINE, 'line-width': byZoom(9, 14), 'line-blur': 6, 'line-opacity': 0.8 },
    },
    {
      id: CABLES_PICKED,
      type: 'line',
      ...line,
      filter: isPicked(picked),
      paint: { 'line-color': BRIGHT, 'line-width': byZoom(2.5, 4) },
    },
    {
      id: CABLES_HIT,
      type: 'line',
      ...line,
      paint: { 'line-width': 12, 'line-opacity': 0 },
    },
    {
      id: LANDINGS_POINTS,
      type: 'circle',
      ...point,
      paint: {
        // Размер — по числу кабелей в точке; на маленьком глобусе (телефон) точки мельче.
        'circle-radius': [
          'interpolate', ['linear'], ['zoom'],
          0.8, ['interpolate', ['linear'], ['to-number', ['get', 'n'], 1], 1, 1, 10, 2.4],
          2.2, ['interpolate', ['linear'], ['to-number', ['get', 'n'], 1], 1, 1.8, 10, 4.5],
        ],
        'circle-color': ['case', hover, '#FFFFFF', '#A9DCE6'],
        'circle-stroke-color': HALO,
        'circle-stroke-width': 0.75,
      },
    },
    {
      id: LANDINGS_HIT,
      type: 'circle',
      ...point,
      paint: { 'circle-radius': 8, 'circle-opacity': 0, 'circle-stroke-opacity': 0 },
    },
  ];
}

/** Текущий source кабелей на карте (id с версией) или null. */
export function cableSource(map: MapLibreMap): string | null {
  return Object.keys(map.getStyle().sources).find((id) => id.startsWith(SOURCE_PREFIX)) ?? null;
}

/** Приводит кабели к манифесту и переключателю; тот же source — обновляется только выбранный. */
export function syncCables(
  map: MapLibreMap,
  layer: MapLayer | undefined,
  picked: string | null,
  beforeId: string,
  absolute: (path: string) => string,
): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  const current = cableSource(map);
  if (current === wanted) {
    if (wanted) for (const id of [CABLES_GLOW, CABLES_PICKED]) map.setFilter(id, isPicked(picked));
    return;
  }
  if (current) {
    for (const spec of cableLayers(current, null)) if (map.getLayer(spec.id)) map.removeLayer(spec.id);
    map.removeSource(current);
  }
  if (!wanted || !layer?.url) return;
  map.addSource(wanted, { type: 'vector', url: absolute(layer.url), maxzoom: layer.max_zoom ?? undefined });
  for (const spec of cableLayers(wanted, picked)) map.addLayer(spec, map.getLayer(beforeId) ? beforeId : undefined);
}

/** Подсказка кабеля — название; клик открывает карточку. */
export function cableLabel(properties: Record<string, unknown> | null | undefined): string | null {
  return typeof properties?.name === 'string' ? properties.name : null;
}

/** Подсказка точки высадки: «Fortaleza · BR — Monet, EllaLink». */
export function landingLabel(properties: Record<string, unknown> | null | undefined): string | null {
  if (typeof properties?.name !== 'string') return null;
  const place = [properties.name, properties.cc].filter(Boolean).join(' · ');
  return typeof properties.cables === 'string' ? `${place} — ${properties.cables}` : place;
}
