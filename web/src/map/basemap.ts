// Подложка из класса base-* (D-08): выборка Protomaps, схема v4, в PMTiles.
// Утверждённый вид (09 §7): тёмная тема, только суша, вода и границы стран; подписей из
// подложки нет — подписываются лишь точки маршрута. Шаблон слоёв живёт здесь, URL файла —
// в манифесте (09 §5.3): новая версия — новый source «base@версия», старый удаляется.
import type { ExpressionSpecification, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const SEA = '#060F1C';
const LAND = '#16293F';
const BORDER = '#36608A';
const SOURCE_PREFIX = 'base@';

const borderWidth: ExpressionSpecification = ['interpolate', ['linear'], ['zoom'], 1, 0.5, 6, 1.2];

/** Слои подложки для source с данным id; id слоёв уникальны для версии source. */
export function basemapLayers(source: string): LayerSpecification[] {
  return [
    {
      id: `${source}/earth`,
      type: 'fill',
      source,
      'source-layer': 'earth',
      paint: { 'fill-color': LAND },
    },
    {
      // Озёра и океан поверх суши; линии и точки слоя water fill-слой не рисует.
      id: `${source}/water`,
      type: 'fill',
      source,
      'source-layer': 'water',
      paint: { 'fill-color': SEA },
    },
    {
      id: `${source}/borders`,
      type: 'line',
      source,
      'source-layer': 'boundaries',
      filter: ['all', ['==', ['get', 'kind'], 'country'], ['!=', ['get', 'disputed'], true]],
      layout: { 'line-join': 'round' },
      paint: { 'line-color': BORDER, 'line-width': borderWidth },
    },
    {
      // Спорные границы — пунктиром: карта не утверждает, чья это территория.
      id: `${source}/borders-disputed`,
      type: 'line',
      source,
      'source-layer': 'boundaries',
      filter: ['all', ['==', ['get', 'kind'], 'country'], ['==', ['get', 'disputed'], true]],
      paint: { 'line-color': BORDER, 'line-width': borderWidth, 'line-dasharray': [2, 2] },
    },
  ];
}

/** Абсолютный адрес файла для протокола pmtiles:// (в манифесте — путь от origin). */
export function pmtilesUrl(path: string, origin: string): string {
  return `pmtiles://${new URL(path, origin).href}`;
}

/**
 * Приводит подложку на карте к слою манифеста: добавляет source новой версии под слои
 * маршрутов (beforeId) и удаляет прежние версии; слоя нет — подложка убирается.
 */
export function syncBasemap(map: MapLibreMap, layer: MapLayer | undefined, beforeId: string): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  if (wanted && layer?.url && !map.getSource(wanted)) {
    map.addSource(wanted, {
      type: 'vector',
      url: pmtilesUrl(layer.url, window.location.origin),
      maxzoom: layer.max_zoom ?? undefined,
    });
    for (const spec of basemapLayers(wanted)) map.addLayer(spec, map.getLayer(beforeId) ? beforeId : undefined);
  }
  const stale = Object.keys(map.getStyle().sources).filter((id) => id.startsWith(SOURCE_PREFIX) && id !== wanted);
  for (const id of stale) {
    for (const spec of basemapLayers(id)) if (map.getLayer(spec.id)) map.removeLayer(spec.id);
    map.removeSource(id);
  }
}
