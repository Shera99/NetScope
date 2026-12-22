// Снимок Земли (класс imagery-*, NASA Blue Marble): растр поверх заливки суши и воды и под
// границами стран. Решение владельца 2026-12-22 (17 §4): реалистичный глобус. Нет слоя в
// манифесте — остаётся векторная подложка. Ближе zoom 6 у снимка нет деталей: он плавно
// уступает место векторной карте с чёткими берегами.
import type { Map as MapLibreMap, RasterLayerSpecification } from 'maplibre-gl';

import type { MapLayer } from './manifest';

const SOURCE_PREFIX = 'imagery@';
/** Выше снимка не видно: слой не рисуется и тайлы не запрашиваются. */
const FADE_FROM = 5.5;
const FADE_TO = 7.5;

export function imageryLayer(source: string): RasterLayerSpecification {
  return {
    id: `${source}/image`,
    type: 'raster',
    source,
    maxzoom: FADE_TO,
    paint: {
      'raster-opacity': ['interpolate', ['linear'], ['zoom'], FADE_FROM, 1, FADE_TO, 0],
      // Снимок — фон: приглушён, чтобы на льдах и пустынях читались линии и точки.
      'raster-brightness-max': 0.88,
      'raster-saturation': 0.12,
    },
  };
}

/**
 * Размер тайла для MapLibre. Тайлы — 512 px; на экране с удвоенной плотностью заявляем 256:
 * карта берёт уровень на единицу подробнее, и снимок остаётся резким.
 */
export function imageryTileSize(pixelRatio: number): number {
  return pixelRatio > 1 ? 256 : 512;
}

/** Приводит снимок на карте к слою манифеста: новая версия — новый source, прежний удаляется. */
export function syncImagery(
  map: MapLibreMap,
  layer: MapLayer | undefined,
  beforeId: string,
  absolute: (path: string) => string,
): void {
  const wanted = layer?.url && layer.version ? `${SOURCE_PREFIX}${layer.version}` : null;
  if (wanted && layer?.url && !map.getSource(wanted)) {
    map.addSource(wanted, {
      type: 'raster',
      url: absolute(layer.url),
      tileSize: imageryTileSize(window.devicePixelRatio),
      maxzoom: layer.max_zoom ?? undefined,
    });
    map.addLayer(imageryLayer(wanted), beforeId);
  }
  const stale = Object.keys(map.getStyle().sources).filter((id) => id.startsWith(SOURCE_PREFIX) && id !== wanted);
  for (const id of stale) {
    const spec = imageryLayer(id);
    if (map.getLayer(spec.id)) map.removeLayer(spec.id);
    map.removeSource(id);
  }
}
