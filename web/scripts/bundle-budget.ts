// Бюджеты JS (FF-10, 16 §3.3, D-24) по продакшен-сборке: читает манифест Vite
// (dist/.vite/manifest.json) и считает gzip -9 чанков.
//   1. критический JS — входной чанк и его статические импорты: ≤ 180 КБ gz;
//   2. JS до первого кадра карты — критический + чанк карты (MapView) с импортами + воркер
//      MapLibre: ≤ 700 КБ gz (mobile; desktop — 800, сборка одна, поэтому проверяется строже);
//   предупреждение — запас меньше 30 КБ. Ленивые чанки после первого кадра (воркер геометрии
//   маршрута, каталог RU, замер ?perf=1) выводятся справочно.
// Запуск: pnpm budget (сборка + проверка); код выхода 1 — бюджет превышен.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';

interface Chunk {
  file: string;
  isEntry?: boolean;
  isDynamicEntry?: boolean;
  imports?: string[];
  dynamicImports?: string[];
  assets?: string[];
}

const DIST = 'dist';
const KB = 1024;
const BUDGET = { critical: 180, firstFrameMobile: 700, firstFrameDesktop: 800, warnMargin: 30 };

const manifest = JSON.parse(readFileSync(join(DIST, '.vite/manifest.json'), 'utf8')) as Record<string, Chunk>;
const gz = (file: string) => gzipSync(readFileSync(join(DIST, file)), { level: 9 }).length / KB;
const isJs = (file: string) => /\.m?js$/.test(file);

/** Чанк и его статические импорты (рекурсивно), только JS-файлы. */
function closure(key: string, seen = new Set<string>()): Set<string> {
  const chunk = manifest[key];
  if (!chunk || seen.has(chunk.file)) return seen;
  seen.add(chunk.file);
  for (const dep of chunk.imports ?? []) closure(dep, seen);
  return seen;
}

const sum = (files: Iterable<string>) => [...files].filter(isJs).reduce((acc, f) => acc + gz(f), 0);

const entryKey = Object.keys(manifest).find((k) => manifest[k]?.isEntry);
const mapKey = Object.keys(manifest).find((k) => k.endsWith('src/map/MapView.tsx'));
if (!entryKey || !mapKey) {
  console.error('bundle-budget: в манифесте нет входного чанка или чанка карты');
  process.exit(1);
}
const critical = closure(entryKey);
const firstFrame = closure(mapKey, new Set(critical));
const mapWorker = (manifest[mapKey]?.assets ?? []).filter((f) => f.includes('maplibre-gl-worker'));
for (const f of mapWorker) firstFrame.add(f);

const lazy: Record<string, number> = {};
for (const [key, chunk] of Object.entries(manifest)) {
  if (firstFrame.has(chunk.file) || !isJs(chunk.file)) continue;
  lazy[key.replace(/^.*node_modules\//, '').replace(/^_worker_assets\//, '')] = Math.round(gz(chunk.file) * 10) / 10;
}

const round = (x: number) => Math.round(x * 10) / 10;
const result = {
  critical_kb_gz: round(sum(critical)),
  first_frame_kb_gz: round(sum(firstFrame)),
  map_worker_kb_gz: round(sum(mapWorker)),
  lazy_kb_gz: lazy,
  budget_kb_gz: BUDGET,
};
writeFileSync(join(DIST, 'bundle-budget.json'), `${JSON.stringify(result, null, 2)}\n`);

const line = (name: string, value: number, limit: number) => {
  const margin = limit - value;
  const mark = margin < 0 ? 'FAIL' : margin < BUDGET.warnMargin ? 'WARN' : 'OK';
  console.log(`${name.padEnd(34)} ${value.toFixed(1).padStart(7)} KB gz / ${String(limit)}  ${mark} (запас ${margin.toFixed(1)})`);
  return margin >= 0;
};
const ok = [
  line('критический JS', result.critical_kb_gz, BUDGET.critical),
  line('JS до первого кадра карты (mobile)', result.first_frame_kb_gz, BUDGET.firstFrameMobile),
  line('JS до первого кадра карты (desktop)', result.first_frame_kb_gz, BUDGET.firstFrameDesktop),
].every(Boolean);
console.log(`  из них воркер MapLibre: ${result.map_worker_kb_gz.toFixed(1)} KB gz`);
for (const [name, size] of Object.entries(lazy)) console.log(`  после первого кадра: ${name} — ${size.toFixed(1)} KB gz`);
process.exit(ok ? 0 : 1);
