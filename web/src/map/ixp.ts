// Слой IXP из класса ixf-* (D-08): IXP экспортов IX-F allowlist, source-layer «ixp».
// По 09 §5.3: точки с подписью при zoom ≥ порога, ранг — из свойств тайла (members),
// пометка «неполные данные». Цвет нейтральный: цвет на карте — только у маршрутов (09 §7).
import type { ExpressionSpecification, LayerSpecification, Map as MapLibreMap } from 'maplibre-gl';

import type { MapLayer } from './manifest';

export const IXP_POINTS = 'ixp-points';
export const IXP_LABELS = 'ixp-labels';
export const IXP_SOURCE_LAYER = 'ixp';
/** Шрифт подписей — свои глифы (/fonts, 09 §5.2). */
export const LABEL_FONT = ['Noto Sans Medium'];
const SOURCE_PREFIX = 'ixf@';
const COLOR = '#C9D4E3';
const HALO = '#04070D';

const members: ExpressionSpecification = ['to-number', ['get', 'members'], 0];

/** Слои IXP для source с данным id: точки (размер — по участникам) и подписи. */
export function ixpLayers(source: string): LayerSpecification[] {
  return [
    {
      id: IXP_POINTS,
      type: 'circle',
      source,
      'source-layer': IXP_SOURCE_LAYER,
      paint: {
        'circle-radius': ['interpolate', ['linear'], members, 1, 3, 100, 4.5, 1000, 7],
        'circle-color': COLOR,
        'circle-opacity': 0.85,
        'circle-stroke-color': HALO,
        'circle-stroke-width': 1,
      },
    },
    {
      // Подписи — с zoom 3; при наложении остаётся IXP с большим числом участников.
      id: IXP_LABELS,
      type: 'symbol',
      source,
      'source-layer': IXP_SOURCE_LAYER,
      minzoom: 3,
      layout: {
        'text-field': ['get', 'name'],
        'text-font': LABEL_FONT,
        'text-size': 11,
        'text-anchor': 'top',
        'text-offset': [0, 0.7],
        'symbol-sort-key': ['-', 0, members],
      },
      paint: { 'text-color': COLOR, 'text-halo-color': HALO, 'text-halo-width': 1.2 },
    },
  ];
}

/** Текущий source IXP на карте (id с версией) или null. */
export function ixpSource(map: MapLibreMap): string | null {
  return Object.keys(map.getStyle().sources).find((id) => id.startsWith(SOURCE_PREFIX)) ?? null;
}

/** Приводит слой IXP к манифесту: новая версия — новый source, id слоёв постоянные. */
export function syncIxp(map: MapLibreMap, layer: MapLayer | undefined, beforeId: string, absolute: (path: string) => string): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  const current = ixpSource(map);
  if (current === wanted) return;
  for (const id of [IXP_LABELS, IXP_POINTS]) if (map.getLayer(id)) map.removeLayer(id);
  if (current) map.removeSource(current);
  if (!wanted || !layer?.url) return;
  map.addSource(wanted, { type: 'vector', url: absolute(layer.url), maxzoom: layer.max_zoom ?? undefined });
  for (const spec of ixpLayers(wanted)) map.addLayer(spec, map.getLayer(beforeId) ? beforeId : undefined);
}

/** Подсказка IXP: «DE-CIX Frankfurt · 1100 networks». */
export function ixpLabel(properties: Record<string, unknown> | null | undefined, networks: (n: number) => string): string | null {
  const name = typeof properties?.name === 'string' ? properties.name : null;
  if (!name) return null;
  const count = Number(properties?.members);
  return Number.isFinite(count) && count > 0 ? `${name} · ${networks(count)}` : name;
}
