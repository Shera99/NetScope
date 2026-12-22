// map-core: экземпляр MapLibre, проекция, линии и маркеры маршрута.
// Экземпляр Map живёт в ref, а не в состоянии React (09 §3.2): иначе ре-рендер на каждый кадр.
import 'maplibre-gl/dist/maplibre-gl.css';

import {
  addProtocol,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  Popup,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';
import { Protocol } from 'pmtiles';
import { plural, t } from '@lingui/core/macro';
import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';

import type { LngLat } from '../routes/geometry';
import { IMAGERY_END, pmtilesUrl, syncBasemap } from './basemap';
import { aroundLongitude, globeZoom, sphericalCenter, startZoom } from './camera';
import { cableLabel, CABLES_HIT, CABLES_SOURCE_LAYER, cableSource, landingLabel, LANDINGS_HIT, LANDINGS_SOURCE_LAYER, syncCables } from './cables';
import { CITIES_HIT, CITIES_SOURCE_LAYER, cityLabel, citySource, syncCities } from './cities';
import { syncImagery } from './imagery';
import { IXP_POINTS, IXP_SOURCE_LAYER, ixpLabel, ixpSource, syncIxp } from './ixp';
import { OSM_HIT, OSM_POINTS, OSM_SOURCE_LAYER, osmLabel, osmSource, syncOsm } from './osm';
import type { MapLayer } from './manifest';
import styles from './MapView.module.css';
import { drawStarfield } from './starfield';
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
  /** Перелёт к точке (город из поиска). */
  flyTo: (lngLat: LngLat, zoom: number) => void;
  /** Подсветить город слоя городов по geonameid (null — снять подсветку). */
  markCity: (geonameid: number | null) => void;
}

const absoluteTiles = (path: string) => pmtilesUrl(path, window.location.origin);
const networks = (n: number) => plural(n, { one: '# network', other: '# networks' });
const telecomKinds = () => ({ dataCenter: t`Data center`, landing: t`Cable landing station` });

/**
 * Подсказка при наведении на слой: подсветка объекта (feature-state hover, если у слоя
 * есть стиль для неё) и текст. ``skip`` — пропустить событие (под курсором слой важнее).
 */
function hoverLayer(
  map: MapLibreMap,
  popup: Popup,
  layerId: string,
  sourceOf: () => string | null,
  sourceLayer: string,
  labelOf: (properties: Record<string, unknown> | null | undefined) => string | null,
  skip?: (event: MapLayerMouseEvent) => boolean,
): void {
  let hovered: { source: string; id: string | number } | null = null;
  // Своя подсветка снимается всегда; общая подсказка — только когда курсор ушёл со слоя:
  // при пропуске её уже показывает более важный слой.
  const unmark = () => {
    if (hovered) map.setFeatureState({ ...hovered, sourceLayer }, { hover: false });
    hovered = null;
  };
  const clear = () => {
    unmark();
    popup.remove();
  };
  map.on('mousemove', layerId, (event: MapLayerMouseEvent) => {
    if (skip?.(event)) {
      unmark();
      return;
    }
    const feature = event.features?.[0];
    const source = sourceOf();
    const label = labelOf(feature?.properties);
    if (!feature || feature.id === undefined || !source || !label) return;
    if (hovered?.id !== feature.id) {
      clear();
      hovered = { source, id: feature.id };
      map.setFeatureState({ ...hovered, sourceLayer }, { hover: true });
    }
    popup.setLngLat(event.lngLat).setText(label).addTo(map);
  });
  map.on('mouseleave', layerId, clear);
}

interface Props {
  drawing: MapDrawing;
  projection: Projection;
  /** Слой base из манифеста; нет — подложка не рисуется (только цвет моря). */
  basemap?: MapLayer;
  /** Слой imagery (снимок Земли); нет — видна векторная подложка. */
  imagery?: MapLayer;
  /** Слой open (города) из манифеста; нет — наведения на города нет. */
  cities?: MapLayer;
  /** Слой ixp (IXP из IX-F allowlist); нет — точек IXP нет. */
  ixp?: MapLayer;
  /** Слой osm (ЦОД и станции высадки), если включён переключателем. */
  osm?: MapLayer;
  /** Слой cables (подводные кабели), если он включён и на карте нет маршрута. */
  cables?: MapLayer;
  /** Кабель, чья карточка открыта: его id и точки высадки (карта показывает его целиком). */
  cable?: { id: string; points: LngLat[] } | null;
  /** Клик по кабелю. */
  onPickCable?: (cableId: string) => void;
}

/** Слой, под который встают кабели: они ниже ЦОД, IXP и маршрутов. */
const aboveCables = (map: MapLibreMap): string => [OSM_POINTS, IXP_POINTS].find((id) => map.getLayer(id)) ?? ROUTE_LAYERS_START;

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

export const MapView = forwardRef<MapHandle, Props>(function MapView({ drawing, projection, basemap, imagery, cities, ixp, osm, cables, cable, onPickCable }, ref) {
  const container = useRef<HTMLDivElement>(null);
  const starsRef = useRef<HTMLCanvasElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const drawingRef = useRef(drawing);
  const basemapRef = useRef(basemap);
  const imageryRef = useRef(imagery);
  const citiesRef = useRef(cities);
  const ixpRef = useRef(ixp);
  const osmRef = useRef(osm);
  const cablesRef = useRef(cables);
  const cableRef = useRef(cable);
  const onPickCableRef = useRef(onPickCable);
  onPickCableRef.current = onPickCable;
  const pickedRef = useRef<number | null>(null);
  const readyRef = useRef(false);
  const projectionRef = useRef(projection);
  projectionRef.current = projection;

  const fit = () => {
    const map = mapRef.current;
    const points = cableRef.current ? cableRef.current.points : pointsOf(drawingRef.current);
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
    flyTo: (lngLat, zoom) => mapRef.current?.flyTo({ center: lngLat, zoom, duration: 1200 }),
    markCity: (geonameid) => {
      const map = mapRef.current;
      const source = map ? citySource(map) : null;
      if (!map || !source) return;
      if (pickedRef.current !== null) {
        map.setFeatureState({ source, sourceLayer: CITIES_SOURCE_LAYER, id: pickedRef.current }, { picked: false });
      }
      pickedRef.current = geonameid;
      if (geonameid !== null) {
        map.setFeatureState({ source, sourceLayer: CITIES_SOURCE_LAYER, id: geonameid }, { picked: true });
      }
    },
  }));

  // Карта создаётся один раз; проекция дальше меняется через setProjection.
  useEffect(() => {
    if (!container.current) return;
    // ?perf=1 — замер G0-4 (perf/probe.ts, отдельный чанк): записи Resource Timing всех
    // запросов тайлов, а не первых 250.
    const perf = new URLSearchParams(window.location.search).has('perf');
    if (perf) performance.setResourceTimingBufferSize(5000);
    const map = new MapLibreMap({
      container: container.current,
      style: baseStyle(projection),
      center: [40, 35],
      zoom: startZoom(container.current.clientWidth, container.current.clientHeight),
      attributionControl: false,
      renderWorldCopies: true,
    });
    mapRef.current = map;
    map.on('load', () => {
      readyRef.current = true;
      syncBasemap(map, basemapRef.current);
      syncImagery(map, imageryRef.current, IMAGERY_END, absoluteTiles);
      syncCities(map, citiesRef.current, ROUTE_LAYERS_START, absoluteTiles);
      syncIxp(map, ixpRef.current, ROUTE_LAYERS_START, absoluteTiles);
      syncOsm(map, osmRef.current, map.getLayer(IXP_POINTS) ? IXP_POINTS : ROUTE_LAYERS_START, absoluteTiles);
      syncCables(map, cablesRef.current, cableRef.current?.id ?? null, aboveCables(map), absoluteTiles);
      render(map, drawingRef.current);
      if (cableRef.current) fit();
      if (perf) {
        void import('../perf/probe').then((m) => {
          m.attachProbe(map);
        });
      }
    });
    // Наведение (09 §5.3): город — точка (feature-state hover) и название; IXP — название и
    // число участников. Одна подсказка на карту; IXP поверх городов.
    const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 10, className: styles.cityPopup });
    hoverLayer(map, popup, IXP_POINTS, () => ixpSource(map), IXP_SOURCE_LAYER, (p) => ixpLabel(p, networks));
    // Под курсором важнее IXP, затем ЦОД, точка высадки, кабель и город.
    const above = (event: MapLayerMouseEvent, layers: string[]) => {
      const present = layers.filter((id) => map.getLayer(id));
      return present.length > 0 && map.queryRenderedFeatures(event.point, { layers: present }).length > 0;
    };
    hoverLayer(map, popup, OSM_HIT, () => osmSource(map), OSM_SOURCE_LAYER, (p) => osmLabel(p, telecomKinds()), (event) =>
      above(event, [IXP_POINTS]),
    );
    hoverLayer(map, popup, CITIES_HIT, () => citySource(map), CITIES_SOURCE_LAYER, cityLabel, (event) =>
      above(event, [IXP_POINTS, OSM_HIT, LANDINGS_HIT, CABLES_HIT]),
    );
    hoverLayer(map, popup, CABLES_HIT, () => cableSource(map), CABLES_SOURCE_LAYER, cableLabel, (event) =>
      above(event, [IXP_POINTS, OSM_HIT, LANDINGS_HIT]),
    );
    hoverLayer(map, popup, LANDINGS_HIT, () => cableSource(map), LANDINGS_SOURCE_LAYER, landingLabel, (event) =>
      above(event, [IXP_POINTS, OSM_HIT]),
    );
    // Клик по кабелю — карточка; у точки кабелей много, она только подсказывает названия.
    map.on('click', CABLES_HIT, (event) => {
      if (above(event, [IXP_POINTS, OSM_HIT, LANDINGS_HIT])) return;
      const id: unknown = event.features?.[0]?.properties.id;
      if (typeof id === 'string') onPickCableRef.current?.(id);
    });
    map.on('mousemove', CABLES_HIT, () => {
      map.getCanvas().style.cursor = 'pointer';
    });
    map.on('mouseleave', CABLES_HIT, () => {
      map.getCanvas().style.cursor = '';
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
    if (map && readyRef.current) syncBasemap(map, basemap);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется только с версией слоя
  }, [basemap?.version, basemap?.url]);

  useEffect(() => {
    imageryRef.current = imagery;
    const map = mapRef.current;
    if (map && readyRef.current) syncImagery(map, imagery, IMAGERY_END, absoluteTiles);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется только с версией слоя
  }, [imagery?.version, imagery?.url]);

  // Небо за глобусом: перерисовывается только при смене размера карты.
  useEffect(() => {
    const canvas = starsRef.current;
    if (!canvas) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) drawStarfield(canvas, entry.contentRect.width, entry.contentRect.height, window.devicePixelRatio);
    });
    observer.observe(canvas);
    return () => {
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    citiesRef.current = cities;
    const map = mapRef.current;
    if (map && readyRef.current) syncCities(map, cities, ROUTE_LAYERS_START, absoluteTiles);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется только с версией слоя
  }, [cities?.version, cities?.url]);

  useEffect(() => {
    ixpRef.current = ixp;
    const map = mapRef.current;
    if (map && readyRef.current) syncIxp(map, ixp, ROUTE_LAYERS_START, absoluteTiles);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется только с версией слоя
  }, [ixp?.version, ixp?.url]);

  useEffect(() => {
    osmRef.current = osm;
    const map = mapRef.current;
    if (map && readyRef.current) syncOsm(map, osm, map.getLayer(IXP_POINTS) ? IXP_POINTS : ROUTE_LAYERS_START, absoluteTiles);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- source меняется с версией слоя и переключателем
  }, [osm?.version, osm?.url]);

  useEffect(() => {
    cablesRef.current = cables;
    const map = mapRef.current;
    const changed = cableRef.current?.id !== cable?.id;
    cableRef.current = cable;
    if (!map || !readyRef.current) return;
    syncCables(map, cables, cable?.id ?? null, aboveCables(map), absoluteTiles);
    if (changed && cable) fit();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- слой меняется с версией, переключателем и выбором
  }, [cables?.version, cables?.url, cable?.id]);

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

  return (
    <div className={styles.space}>
      <canvas ref={starsRef} className={styles.stars} aria-hidden="true" />
      <div ref={container} className={styles.map} />
    </div>
  );
});
