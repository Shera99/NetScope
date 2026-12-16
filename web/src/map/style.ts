// Стиль карты: тёмная тема, цвет моря и слои маршрутов. Подложку (суша, вода, границы)
// добавляет basemap.ts по манифесту слоёв — под слои маршрутов (ROUTE_LAYERS_START).
// Подписей городов из подложки нет: подписываются только точки маршрута (09 §5.3).
import type { StyleSpecification } from 'maplibre-gl';

import { SEA } from './basemap';
import type { Projection } from './types';

/** Первый слой маршрутов: подложка вставляется перед ним. */
export const ROUTE_LAYERS_START = 'route-connector';

export function baseStyle(projection: Projection): StyleSpecification {
  return {
    version: 8,
    projection: { type: projection },
    // Свои глифы подписей (09 §5.2): Noto Sans Medium, web/public/fonts.
    glyphs: '/fonts/{fontstack}/{range}.pbf',
    sky: {
      'sky-color': '#04070D',
      'horizon-color': '#1B6FB0',
      'fog-color': '#04070D',
      'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 0.9, 5, 0.4, 7, 0],
    },
    sources: {
      routes: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
    },
    layers: [
      { id: 'sea', type: 'background', paint: { 'background-color': SEA } },
      {
        id: ROUTE_LAYERS_START,
        type: 'line',
        source: 'routes',
        filter: ['in', ['get', 'style'], ['literal', ['attachment', 'substitution']]],
        layout: { 'line-cap': 'round' },
        paint: { 'line-color': '#9AA7B8', 'line-width': 1.5, 'line-dasharray': [2, 2], 'line-opacity': 0.85 },
      },
      {
        id: 'route-glow',
        type: 'line',
        source: 'routes',
        filter: ['==', ['get', 'style'], 'logical'],
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': ['get', 'color'],
          'line-width': 10,
          'line-blur': 6,
          'line-opacity': ['*', 0.55, ['get', 'opacity']],
        },
      },
      {
        id: 'route-dots',
        type: 'line',
        source: 'routes',
        filter: ['==', ['get', 'style'], 'logical'],
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: {
          'line-color': ['get', 'dotColor'],
          'line-width': 3.5,
          'line-dasharray': [0, 2.2],
          'line-opacity': ['get', 'opacity'],
        },
      },
    ],
  };
}
