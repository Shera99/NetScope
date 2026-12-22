// Подложка из класса base-* (D-08): выборка Protomaps, схема v4, в PMTiles.
// Вид (09 §7): только суша, вода и границы стран; подписей из подложки нет — подписываются
// лишь точки маршрута. Поверх заливки лежит снимок Земли (imagery.ts), границы — над ним;
// цвета заливки близки к снимку: она видна, пока он грузится, и вместо него вблизи. Шаблон слоёв живёт здесь, URL файла —
// в манифесте (09 §5.3): новая версия — новый source «base@версия», старый удаляется.
import type { ExpressionSpecification, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const SEA = '#0A1F3F';
const LAND = '#232E22';
const BORDER = 'rgba(206, 222, 240, 0.42)';
/**
 * Закладки порядка в стиле (style.ts), снизу вверх: заливка, снимок, границы, затем слои
 * данных и маршрутов. Слой встаёт перед своей закладкой, в каком бы порядке ни пришли данные.
 */
export const FILL_END = 'slot-fill-end';
export const IMAGERY_END = 'slot-imagery-end';
export const BORDERS_END = 'slot-borders-end';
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
 * Приводит подложку на карте к слою манифеста: добавляет source новой версии (заливка — под
 * снимок, границы — над ним) и удаляет прежние; слоя нет — подложка убирается.
 */
export function syncBasemap(map: MapLibreMap, layer: MapLayer | undefined): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  if (wanted && layer?.url && !map.getSource(wanted)) {
    map.addSource(wanted, {
      type: 'vector',
      url: pmtilesUrl(layer.url, window.location.origin),
      maxzoom: layer.max_zoom ?? undefined,
    });
    for (const spec of basemapLayers(wanted)) map.addLayer(spec, spec.type === 'fill' ? FILL_END : BORDERS_END);
  }
  const stale = Object.keys(map.getStyle().sources).filter((id) => id.startsWith(SOURCE_PREFIX) && id !== wanted);
  for (const id of stale) {
    for (const spec of basemapLayers(id)) if (map.getLayer(spec.id)) map.removeLayer(spec.id);
    map.removeSource(id);
  }
}
