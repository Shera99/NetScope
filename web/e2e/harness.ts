// Стенд визуальной регрессии антимеридиана (09 §8.3, §17 п. 2; 17 §4, D-09 — на обеих
// проекциях). Карта без тайлов: фон, линия логической дуги и концы — снимок зависит только
// от геометрии (`bowedArc`, та же, что в Web Worker приложения) и от отрисовки MapLibre.
// Параметры: ?case=<id из ANTIMERIDIAN_CASES>&proj=globe|mercator. Готовность — window.__harnessReady.
import 'maplibre-gl/dist/maplibre-gl.css';
import { LngLatBounds, Map as MapLibreMap, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

import { ANTIMERIDIAN_CASES } from '../src/routes/antimeridian';
import { bowedArc } from '../src/routes/geometry';

declare global {
  interface Window {
    __harnessReady?: boolean;
  }
}

setWorkerUrl(workerUrl);
const params = new URLSearchParams(window.location.search);
const found = ANTIMERIDIAN_CASES.find((c) => c.id === params.get('case'));
if (!found) throw new Error(`unknown case: ${String(params.get('case'))}`);
const projection = params.get('proj') === 'globe' ? 'globe' : 'mercator';
const arc = bowedArc(found.a, found.b);
const end = arc.at(-1) ?? found.b;
const bounds = arc.reduce((acc, p) => acc.extend(p), new LngLatBounds(arc[0], arc[0]));

const map = new MapLibreMap({
  container: 'map',
  style: {
    version: 8,
    projection: { type: projection },
    sources: {
      arc: { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: arc } } },
      ends: {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: [found.a, end].map((p) => ({ type: 'Feature', properties: {}, geometry: { type: 'Point', coordinates: p } })),
        },
      },
    },
    layers: [
      { id: 'bg', type: 'background', paint: { 'background-color': '#0B1220' } },
      { id: 'arc', type: 'line', source: 'arc', paint: { 'line-color': '#CFEBFB', 'line-width': 3 } },
      { id: 'ends', type: 'circle', source: 'ends', paint: { 'circle-radius': 5, 'circle-color': '#E8EEF6' } },
    ],
  },
  bounds,
  fitBoundsOptions: { padding: 60 },
  renderWorldCopies: true,
  attributionControl: false,
  fadeDuration: 0,
  interactive: false,
});
map.once('idle', () => {
  window.__harnessReady = true;
});
