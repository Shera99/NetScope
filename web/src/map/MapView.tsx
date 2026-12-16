// map-core: экземпляр MapLibre, проекция, линии и маркеры маршрута.
// Экземпляр Map живёт в ref, а не в состоянии React (09 §3.2): иначе ре-рендер на каждый кадр.
import 'maplibre-gl/dist/maplibre-gl.css';

import {
  addProtocol,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  setWorkerUrl,
  type GeoJSONSource,
} from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { Protocol } from 'pmtiles';
import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';

import type { LngLat } from '../routes/geometry';
import { syncBasemap } from './basemap';
import { aroundLongitude, globeZoom, sphericalCenter } from './camera';
import type { MapLayer } from './manifest';
import styles from './MapView.module.css';
import { baseStyle, ROUTE_LAYERS_START } from './style';
import type { DrawnMarker, MapDrawing, Projection } from './types';

// MapLibre ищет свой воркер рядом с файлом библиотеки, а Vite перекладывает библиотеку
// в кеш зависимостей; поэтому адрес воркера задаётся явно (файл воркера самодостаточен).
setWorkerUrl(workerUrl);
// Файлы PMTiles читаются Range-запросами через протокол pmtiles:// (09 §5.2). Метаданные
// файла не запрашиваются: атрибуция и диапазон zoom — из манифеста.
addProtocol('pmtiles', new Protocol({ metadata: false }).tile);

export interface MapHandle {
  zoomIn: () => void;
  zoomOut: () => void;
  fit: () => void;
}

interface Props {
  drawing: MapDrawing;
  projection: Projection;
  /** Слой base из манифеста; нет — подложка не рисуется (только цвет моря). */
  basemap?: MapLayer;
}

function markerElement(marker: DrawnMarker): HTMLElement {
  const root = document.createElement('div');
  const side = marker.labelSide === 'above' ? styles.above : styles.below;
  const kind = marker.kind === 'stop' ? styles.stopMarker : '';
  root.className = [styles.marker, side, kind].filter(Boolean).join(' ');
  const pin = document.createElement('span');
  if (marker.kind === 'stop') {
    pin.className = styles.stop ?? '';
    pin.style.background = marker.color;
    pin.textContent = String(marker.number ?? '');
  } else {
    pin.className = marker.kind === 'endpoint-a' ? (styles.pinA ?? '') : (styles.pinB ?? '');
  }
  const label = document.createElement('span');
  label.className = styles.label ?? '';
  const title = document.createElement('strong');
  title.textContent = marker.title;
  label.append(title);
  if (marker.subtitle) {
    const sub = document.createElement('span');
    sub.textContent = marker.subtitle;
    label.append(sub);
  }
  root.append(pin, label);
  root.setAttribute('aria-label', [marker.title, marker.subtitle].filter(Boolean).join(', '));
  return root;
}

function pointsOf(drawing: MapDrawing): LngLat[] {
  return [...drawing.lines.flatMap((l) => l.coords), ...drawing.markers.map((m) => m.lngLat)];
}

function boundsOf(points: readonly LngLat[]): LngLatBounds | null {
  const first = points[0];
  if (!first) return null;
  const bounds = new LngLatBounds(first, first);
  for (const point of points) bounds.extend(point);
  return bounds;
}

export const MapView = forwardRef<MapHandle, Props>(function MapView({ drawing, projection, basemap }, ref) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const drawingRef = useRef(drawing);
  const basemapRef = useRef(basemap);
  const readyRef = useRef(false);
  const projectionRef = useRef(projection);
  projectionRef.current = projection;

  const fit = () => {
    const map = mapRef.current;
    const points = pointsOf(drawingRef.current);
    const center = sphericalCenter(points);
    if (!map || !center) return;
    const el = map.getContainer();
    const compact = el.clientWidth < 768;
    const padding = compact ? { top: 60, bottom: 40, left: 40, right: 70 } : 120;
    if (projectionRef.current === 'globe') {
      // Глобус: сферический центр и зум по угловому разбросу точек (camera.ts).
      const pad = compact ? 70 : 120;
      const available = Math.min(el.clientWidth, el.clientHeight) - 2 * pad;
      map.easeTo({ center, zoom: globeZoom(points, center, Math.max(available, 120), 5), duration: 900 });
      return;
    }
    const bounds = boundsOf(aroundLongitude(points, center[0]));
    if (bounds) map.fitBounds(bounds, { padding, maxZoom: 5, duration: 900 });
  };

  useImperativeHandle(ref, () => ({
    zoomIn: () => mapRef.current?.zoomIn(),
    zoomOut: () => mapRef.current?.zoomOut(),
    fit,
  }));

  // Карта создаётся один раз; проекция дальше меняется через setProjection.
  useEffect(() => {
    if (!container.current) return;
    const map = new MapLibreMap({
      container: container.current,
      style: baseStyle(projection),
      center: [40, 35],
      zoom: 1.4,
      attributionControl: false,
      renderWorldCopies: true,
    });
    mapRef.current = map;
    map.on('load', () => {
      readyRef.current = true;
      syncBasemap(map, basemapRef.current, ROUTE_LAYERS_START);
      render(map, drawingRef.current);
    });
    return () => {
      readyRef.current = false;
      markersRef.current.forEach((m) => m.remove());
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- карта создаётся один раз
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (map && readyRef.current) map.setProjection({ type: projection });
  }, [projection]);

  // Новая версия подложки в манифесте — новый source, прежний удаляется (09 §5.3).
  useEffect(() => {
    basemapRef.current = basemap;
    const map = mapRef.current;
    if (map && readyRef.current) syncBasemap(map, basemap, ROUTE_LAYERS_START);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется только с версией слоя
  }, [basemap?.version, basemap?.url]);

  useEffect(() => {
    drawingRef.current = drawing;
    const map = mapRef.current;
    if (map && readyRef.current) render(map, drawing);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- рисуем при смене ключа рисунка
  }, [drawing.key]);

  function render(map: MapLibreMap, current: MapDrawing) {
    const source = map.getSource<GeoJSONSource>('routes');
    void source?.setData({
      type: 'FeatureCollection',
      features: current.lines.map((line) => ({
        type: 'Feature',
        properties: { style: line.style, color: line.color, dotColor: line.dotColor, opacity: line.opacity },
        geometry: { type: 'LineString', coordinates: line.coords },
      })),
    });
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = current.markers.map((marker) =>
      new Marker({ element: markerElement(marker), anchor: 'center', opacityWhenCovered: 0 })
        .setLngLat(marker.lngLat)
        .addTo(map),
    );
    if (current.lines.length > 0 || current.markers.length > 0) fit();
  }

  return <div ref={container} className={styles.map} />;
});
