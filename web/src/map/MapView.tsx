// map-core: экземпляр MapLibre, проекция, линии и маркеры маршрута.
// Экземпляр Map живёт в ref, а не в состоянии React (09 §3.2): иначе ре-рендер на каждый кадр.
import 'maplibre-gl/dist/maplibre-gl.css';

import { LngLatBounds, Map as MapLibreMap, Marker, setWorkerUrl, type GeoJSONSource } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';

import styles from './MapView.module.css';
import { baseStyle } from './style';
import type { DrawnMarker, MapDrawing, Projection } from './types';

// MapLibre ищет свой воркер рядом с файлом библиотеки, а Vite перекладывает библиотеку
// в кеш зависимостей; поэтому адрес воркера задаётся явно (файл воркера самодостаточен).
setWorkerUrl(workerUrl);

export interface MapHandle {
  zoomIn: () => void;
  zoomOut: () => void;
  fit: () => void;
}

interface Props {
  drawing: MapDrawing;
  projection: Projection;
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

function boundsOf(drawing: MapDrawing): LngLatBounds | null {
  const points = [...drawing.lines.flatMap((l) => l.coords), ...drawing.markers.map((m) => m.lngLat)];
  const first = points[0];
  if (!first) return null;
  const bounds = new LngLatBounds(first, first);
  for (const point of points) bounds.extend(point);
  return bounds;
}

export const MapView = forwardRef<MapHandle, Props>(function MapView({ drawing, projection }, ref) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const drawingRef = useRef(drawing);
  const readyRef = useRef(false);

  const fit = () => {
    const map = mapRef.current;
    const bounds = boundsOf(drawingRef.current);
    if (!map || !bounds) return;
    const padding = map.getContainer().clientWidth < 768 ? { top: 60, bottom: 40, left: 40, right: 70 } : 120;
    map.fitBounds(bounds, { padding, maxZoom: 5, duration: 900 });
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
