// Тестовый набор антимеридиана (09 §8.3, D-30): пары, на которых ломаются дуги через ±180°
// и у полюса. Общий для unit-тестов геометрии и визуальной регрессии (web/e2e).
import type { LngLat } from './geometry';

export interface ArcCase {
  id: string;
  a: LngLat;
  b: LngLat;
}

export const ANTIMERIDIAN_CASES: readonly ArcCase[] = [
  { id: 'fiji-samoa', a: [178.44, -18.14], b: [-171.77, -13.83] }, // Сува → Апиа
  { id: 'tokyo-los-angeles', a: [139.754, 35.694], b: [-118.24, 34.05] },
  { id: 'auckland-honolulu', a: [174.76, -36.85], b: [-157.86, 21.31] },
  { id: 'polar', a: [15.63, 78.22], b: [-156.79, 71.29] }, // Лонгйир → Уткиагвик
];
