// Стиль карты: тёмная тема, суша и границы стран (Natural Earth), слои маршрутов.
// Подписей городов из подложки нет: подписываются только точки маршрута (09 §5.3).
import type { StyleSpecification } from 'maplibre-gl';

import type { Projection } from './types';

export const BASEMAP_URL = '/basemap/countries.geojson';

export function baseStyle(projection: Projection): StyleSpecification {
  return {
    version: 8,
    projection: { type: projection },
    sky: {
      'sky-color': '#04070D',
      'horizon-color': '#1B6FB0',
      'fog-color': '#04070D',
      'atmosphere-blend': ['interpolate', ['linear'], ['zoom'], 0, 0.9, 5, 0.4, 7, 0],
    },
    sources: {
      countries: { type: 'geojson', data: BASEMAP_URL },
      routes: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
    },
    layers: [
      { id: 'sea', type: 'background', paint: { 'background-color': '#060F1C' } },
      { id: 'land', type: 'fill', source: 'countries', paint: { 'fill-color': '#16293F' } },
      {
        id: 'borders',
        type: 'line',
        source: 'countries',
        paint: { 'line-color': '#36608A', 'line-width': ['interpolate', ['linear'], ['zoom'], 1, 0.5, 6, 1.2] },
      },
      {
        id: 'route-connector',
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
