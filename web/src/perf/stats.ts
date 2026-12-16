// Статистика кадров для замера G0-4 (16 §3.3, раздел 7): берутся только дельты
// requestAnimationFrame во время анимации камеры — MapLibre рисует по требованию, пассивные
// кадры не считаются. Бюджет задан для экрана 60 Гц, поэтому FPS кадра нормируется:
// min(60, 1000 / Δ) — на 120 Гц ровные 60 кадров в секунду не хуже, чем на 60 Гц.

export interface FrameStats {
  /** Число кадров в окне. */
  frames: number;
  /** Медиана FPS, нормированная на 60 Гц. */
  fps_median: number;
  /** 5-й перцентиль FPS (то есть 95-й перцентиль длительности кадра), норм. на 60 Гц. */
  fps_p5: number;
  /** 95-й перцентиль длительности кадра, мс (без нормировки). */
  frame_p95_ms: number;
  /** Самый долгий кадр, мс. */
  frame_max_ms: number;
}

const HZ_60_MS = 1000 / 60;

/** Перцентиль по ближайшему рангу: p ∈ [0, 100]. Пустой ряд — NaN. */
export function percentile(values: readonly number[], p: number): number {
  if (values.length === 0) return Number.NaN;
  const sorted = [...values].sort((a, b) => a - b);
  const rank = Math.max(1, Math.ceil((p / 100) * sorted.length));
  return sorted[Math.min(rank, sorted.length) - 1] ?? Number.NaN;
}

/** FPS кадра длительностью Δ мс, нормированный на экран 60 Гц. */
export function fps60(deltaMs: number): number {
  return Math.min(60, 1000 / Math.max(deltaMs, HZ_60_MS / 4));
}

const round1 = (x: number) => Math.round(x * 10) / 10;

/** Сводка по дельтам кадров одного или нескольких окон анимации. */
export function summarize(deltas: readonly number[]): FrameStats {
  const p50 = percentile(deltas, 50);
  const p95 = percentile(deltas, 95);
  return {
    frames: deltas.length,
    fps_median: round1(fps60(p50)),
    fps_p5: round1(fps60(p95)),
    frame_p95_ms: round1(p95),
    frame_max_ms: round1(deltas.length ? Math.max(...deltas) : Number.NaN),
  };
}

/**
 * Браузер душил кадры: вкладка скрыта или в фоне — requestAnimationFrame идёт ~1 раз в секунду.
 * Такой прогон ничего не говорит о карте, его результат недействителен.
 */
export function throttled(deltas: readonly number[]): boolean {
  return deltas.length < 10 || percentile(deltas, 50) > 200;
}

/** Бюджеты FPS D-24 (16 §3.3): медиана / p5. */
export const FPS_BUDGET = {
  desktop: { median: 55, p5: 40 },
  mobile: { median: 40, p5: 30 },
} as const;

/** Проходит ли сводка бюджет класса устройства. */
export function withinBudget(stats: FrameStats, device: keyof typeof FPS_BUDGET): boolean {
  const budget = FPS_BUDGET[device];
  return stats.fps_median >= budget.median && stats.fps_p5 >= budget.p5;
}

export type ResourceKind = 'js' | 'css' | 'tiles' | 'glyphs' | 'api' | 'fonts' | 'other';

/** Класс ресурса первой загрузки по пути URL. */
export function resourceKind(url: string): ResourceKind {
  const path = new URL(url, 'http://x').pathname;
  if (path.startsWith('/tiles/')) return 'tiles';
  if (path.startsWith('/fonts/')) return 'glyphs';
  if (path.startsWith('/v1/')) return 'api';
  if (/\.(m?js)$/.test(path)) return 'js';
  if (path.endsWith('.css')) return 'css';
  if (/\.(woff2?|ttf)$/.test(path)) return 'fonts';
  return 'other';
}
