// Камера карты: куда смотреть, чтобы были видны все точки рисунка.
//
// Дуги через антимеридиан записаны с «развёрнутыми» долготами (до ±360°, 09 §8). Рамка
// LngLatBounds по таким точкам нескольких маршрутов охватывает до 360° долготы, и fitBounds
// уводил камеру на полюс с отрицательным зумом — ссылка на сравнение открывалась видом на
// пустой океан. Поэтому:
// - на глобусе центр — сферический центр точек, зум — по наибольшему угловому расстоянию
//   от центра (видимый радиус R · sin θ должен поместиться в окно). MapLibre увеличивает
//   глобус к полюсам: R = worldSize / 2π / cos φ центра (globe_utils, getGlobeRadiusPixels);
// - в 2D рамка строится по долготам, приведённым к окрестности того же центра.
import type { LngLat } from '../routes/geometry';

const DEG = Math.PI / 180;
// Радиус глобуса MapLibre в пикселях при зуме 0 на экваторе: мир — плитка 512 px, R = 512 / 2π.
const GLOBE_RADIUS_Z0 = 512 / (2 * Math.PI);
// MAX_VALID_LATITUDE MapLibre: дальше масштаб к полюсу не растёт.
const MAX_LATITUDE = 85.051129;

/** Центр точек на сфере (нормированная сумма единичных векторов); точки уравновешены — первая. */
export function sphericalCenter(points: readonly LngLat[]): LngLat | null {
  const first = points[0];
  if (!first) return null;
  let x = 0;
  let y = 0;
  let z = 0;
  for (const [lon, lat] of points) {
    x += Math.cos(lat * DEG) * Math.cos(lon * DEG);
    y += Math.cos(lat * DEG) * Math.sin(lon * DEG);
    z += Math.sin(lat * DEG);
  }
  const norm = Math.hypot(x, y, z);
  if (norm < 1e-9) return first;
  return [Math.atan2(y, x) / DEG, Math.asin(z / norm) / DEG];
}

/** Угловое расстояние между точками по большой окружности, градусы. */
export function angularDistance(a: LngLat, b: LngLat): number {
  const h =
    Math.sin(((b[1] - a[1]) * DEG) / 2) ** 2 +
    Math.cos(a[1] * DEG) * Math.cos(b[1] * DEG) * Math.sin(((b[0] - a[0]) * DEG) / 2) ** 2;
  return (2 * Math.asin(Math.min(1, Math.sqrt(h)))) / DEG;
}

/** Зум глобуса, при котором все точки в пределах ``availablePx`` (меньшая сторона окна без отступов). */
export function globeZoom(points: readonly LngLat[], center: LngLat, availablePx: number, maxZoom: number): number {
  const theta = Math.max(1, ...points.map((p) => angularDistance(center, p)));
  // Дальше 90° точка за горизонтом: показываем полушарие целиком.
  const visible = Math.sin(Math.min(theta, 90) * DEG);
  const polar = Math.cos(Math.min(Math.abs(center[1]), MAX_LATITUDE) * DEG);
  const zoom = Math.log2((availablePx * polar) / (2 * GLOBE_RADIUS_Z0 * visible));
  // Не мельче всего глобуса: у полюса это отрицательный зум (глобус там рисуется крупнее).
  return Math.max(Math.log2(polar), Math.min(maxZoom, zoom));
}

/** Долготы, приведённые к окрестности ``centerLon`` (±180°): рамка без скачка через 360°. */
export function aroundLongitude(points: readonly LngLat[], centerLon: number): LngLat[] {
  return points.map(([lon, lat]) => [centerLon + ((((lon - centerLon + 180) % 360) + 360) % 360) - 180, lat]);
}

/** Доля меньшей стороны окна под глобус при входе: вокруг остаётся небо. */
const START_FILL = 0.78;

/** Zoom при входе: глобус целиком в окне карты (диаметр шара — 512·2^zoom / π px). */
export function startZoom(width: number, height: number): number {
  const diameter = Math.min(width, height) * START_FILL;
  return Math.min(Math.max(Math.log2((diameter * Math.PI) / 512), 0.6), 2.6);
}
