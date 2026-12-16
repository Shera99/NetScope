// Геометрия логической дуги A→B на сфере. Чистые функции: вызываются из Web Worker
// (workers/geometry.worker.ts), а здесь их удобно тестировать.
//
// Логический путь — схема, не география (09 §7.2): дуга отогнута от геодезической,
// чтобы её не путали с трассой кабеля. Долготы «развёрнуты» без скачка через ±180°,
// поэтому линия через антимеридиан рисуется непрерывно и на глобусе, и в Mercator.

export type LngLat = [number, number];
/** Предел широты Web Mercator (09 §8.2 п. 4): полярная дуга не уходит в бесконечность. */
export const MAX_LAT = 85.0511;
type Vec = [number, number, number];

const toRad = (deg: number) => (deg * Math.PI) / 180;
const toDeg = (rad: number) => (rad * 180) / Math.PI;

function toVec([lon, lat]: LngLat): Vec {
  const p = toRad(lat);
  const l = toRad(lon);
  return [Math.cos(p) * Math.cos(l), Math.cos(p) * Math.sin(l), Math.sin(p)];
}

function toLngLat([x, y, z]: Vec): LngLat {
  return [toDeg(Math.atan2(y, x)), toDeg(Math.asin(Math.max(-1, Math.min(1, z))))];
}

const dot = (a: Vec, b: Vec) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Vec, b: Vec): Vec => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];
const scale = (a: Vec, k: number): Vec => [a[0] * k, a[1] * k, a[2] * k];
const add = (a: Vec, b: Vec): Vec => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
function normalize(a: Vec): Vec {
  const len = Math.hypot(a[0], a[1], a[2]);
  return len === 0 ? a : scale(a, 1 / len);
}

/** Угловое расстояние между точками, радианы. */
export function angularDistance(a: LngLat, b: LngLat): number {
  return Math.acos(Math.max(-1, Math.min(1, dot(toVec(a), toVec(b)))));
}

/** Долготы без скачков больше 180° между соседними точками. */
export function unwrap(points: LngLat[]): LngLat[] {
  const out: LngLat[] = [];
  for (const [lon, lat] of points) {
    let next = lon;
    const prev = out.at(-1);
    if (prev) {
      while (next - prev[0] > 180) next -= 360;
      while (next - prev[0] < -180) next += 360;
    }
    out.push([next, lat]);
  }
  return out;
}

/**
 * Дуга от A к B из `segments + 1` точек, выгнутая к северу на долю `bow` углового расстояния.
 * Концы совпадают с A и B (долгота B — развёрнутая); широта ограничена ±MAX_LAT.
 */
export function bowedArc(a: LngLat, b: LngLat, segments = 64, bow = 0.18): LngLat[] {
  const va = toVec(a);
  const vb = toVec(b);
  const d = Math.acos(Math.max(-1, Math.min(1, dot(va, vb))));
  if (d < 1e-9) return [a, b];
  let normal = cross(va, vb);
  if (Math.hypot(...normal) < 1e-9) normal = [0, 0, 1]; // A и B диаметрально противоположны
  normal = normalize(normal);
  if (normal[2] < 0) normal = scale(normal, -1);
  const points: LngLat[] = [];
  const s = Math.sin(d);
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const onCircle = add(scale(va, Math.sin((1 - t) * d) / s), scale(vb, Math.sin(t * d) / s));
    const lifted = add(onCircle, scale(normal, bow * d * Math.sin(Math.PI * t)));
    points.push(toLngLat(normalize(lifted)));
  }
  points[0] = a;
  points[segments] = b;
  return unwrap(points).map(([lon, lat]): LngLat => [lon, Math.max(-MAX_LAT, Math.min(MAX_LAT, lat))]);
}

/** Точка дуги для доли пути `t` от 0 до 1. */
export function pointAt(arc: LngLat[], t: number): LngLat {
  const index = Math.round(Math.max(0, Math.min(1, t)) * (arc.length - 1));
  const point = arc[index];
  if (!point) throw new Error('Пустая дуга');
  return point;
}

/** Участок дуги между долями пути `from` и `to`. */
export function slice(arc: LngLat[], from: number, to: number): LngLat[] {
  const last = arc.length - 1;
  return arc.slice(Math.round(from * last), Math.round(to * last) + 1);
}
