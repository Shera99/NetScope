// Что рисует карта. map-core не знает о маршрутах и AS (09 §3.2): модуль routes
// переводит RouteSet в эти примитивы, карта их только отображает.
import type { LngLat } from '../routes/geometry';

export type Projection = 'globe' | 'mercator';

/** Стиль линии: путь, присоединение A→U (S2, не наблюдалось) или соединитель A→точка наблюдения. */
export type LineStyle = 'logical' | 'attachment' | 'substitution';

export interface DrawnLine {
  id: string;
  coords: LngLat[];
  style: LineStyle;
  /** Цвет слота маршрута (свечение) и светлый цвет точек линии. */
  color: string;
  dotColor: string;
  /** Прозрачность по уровню достоверности из API (09 §7.3). */
  opacity: number;
}

export interface DrawnMarker {
  id: string;
  lngLat: LngLat;
  kind: 'endpoint-a' | 'endpoint-b' | 'stop';
  /** Номер сети в пути (для остановок и концов). */
  number?: number;
  title: string;
  subtitle?: string;
  color: string;
  /** Где подпись относительно точки. */
  labelSide: 'above' | 'below';
}

export interface MapDrawing {
  key: string;
  lines: DrawnLine[];
  markers: DrawnMarker[];
}

export const EMPTY_DRAWING: MapDrawing = { key: 'empty', lines: [], markers: [] };
