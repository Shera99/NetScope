// Звёздное небо за глобусом: рисуется один раз на свой canvas под картой (вне шара холст
// MapLibre прозрачен). Глобус вращают как шар в руках, поэтому небо неподвижно и кадров не
// тратит. Звёзды условные, не каталог: положение и яркость — псевдослучайные с постоянным
// зерном, рисунок одинаков при каждом открытии.

export interface Star {
  x: number;
  y: number;
  radius: number;
  alpha: number;
  color: string;
}

const SEED = 20261222;
/** Звёзд на миллион CSS-пикселей: фон и сгущение Млечного Пути. */
const FIELD_DENSITY = 650;
const BAND_DENSITY = 1100;
/** Цвета звёзд от горячих к холодным; белых больше всего. */
const COLORS = ['#BFD4FF', '#E6EEFF', '#FFFFFF', '#FFFFFF', '#FFF3DF', '#FFD9B0'] as const;

/** Генератор mulberry32: одинаковая последовательность для одного зерна. */
function random(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Ось Млечного Пути: наискосок через экран; t — доля пути, off — отступ от оси в px. */
function bandPoint(width: number, height: number, t: number, off: number): [number, number] {
  const [dx, dy] = [width * 1.2, -height * 0.9];
  const length = Math.hypot(dx, dy) || 1;
  return [-width * 0.1 + dx * t - (dy / length) * off, height * 0.95 + dy * t + (dx / length) * off];
}

export function starfield(width: number, height: number): Star[] {
  const next = random(SEED);
  const area = (width * height) / 1e6;
  const pick = () => COLORS[Math.floor(next() * COLORS.length)] ?? '#FFFFFF';
  const stars: Star[] = [];
  for (let i = 0; i < Math.round(area * FIELD_DENSITY); i++) {
    // Степенной закон: ярких единицы, слабых — большинство, как на настоящем небе.
    const magnitude = next() ** 7;
    stars.push({ x: next() * width, y: next() * height, radius: 0.35 + magnitude * 1.25, alpha: 0.22 + next() * 0.3 + magnitude * 0.45, color: pick() });
  }
  const spread = Math.min(width, height) * 0.13;
  for (let i = 0; i < Math.round(area * BAND_DENSITY); i++) {
    const off = (next() + next() + next() - 1.5) * 2 * spread;
    const [x, y] = bandPoint(width, height, next(), off);
    stars.push({ x, y, radius: 0.3 + next() * 0.3, alpha: 0.08 + next() * 0.24, color: pick() });
  }
  return stars.filter((s) => s.x >= 0 && s.x <= width && s.y >= 0 && s.y <= height);
}

/** Рисует небо под размер элемента; повторный вызов (размер окна) перерисовывает целиком. */
export function drawStarfield(canvas: HTMLCanvasElement, width: number, height: number, pixelRatio: number): void {
  const context = canvas.getContext('2d');
  if (!context || width === 0 || height === 0) return;
  const ratio = Math.min(pixelRatio, 2);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  context.scale(ratio, ratio);
  const next = random(SEED + 1);
  // Свечение Млечного Пути: мягкие пятна вдоль оси.
  for (let i = 0; i < 46; i++) {
    const size = Math.min(width, height) * (0.1 + next() * 0.16);
    const [x, y] = bandPoint(width, height, i / 45, (next() - 0.5) * size * 0.9);
    const glow = context.createRadialGradient(x, y, 0, x, y, size);
    const tint = next() > 0.6 ? '148, 128, 176' : '104, 134, 190';
    glow.addColorStop(0, `rgba(${tint}, 0.05)`);
    glow.addColorStop(1, `rgba(${tint}, 0)`);
    context.fillStyle = glow;
    context.fillRect(x - size, y - size, size * 2, size * 2);
  }
  for (const star of starfield(width, height)) {
    context.fillStyle = star.color;
    if (star.radius > 1.1) {
      context.globalAlpha = 0.12;
      context.beginPath();
      context.arc(star.x, star.y, star.radius * 3, 0, Math.PI * 2);
      context.fill();
    }
    context.globalAlpha = Math.min(star.alpha, 1);
    context.beginPath();
    context.arc(star.x, star.y, star.radius, 0, Math.PI * 2);
    context.fill();
  }
  context.globalAlpha = 1;
}
