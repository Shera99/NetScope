// Замер G0-4 в браузере (16 §3.3, ADF §7.1): включается параметром ?perf=1 и грузится
// отдельным чанком — в бюджет первого кадра не входит. Одинаковый сценарий камеры на любом
// устройстве: вращение глобуса, перелёт к Франкфурту, панорама в 2D, отдаление. Считаются
// FPS (медиана / p5, норм. на 60 Гц) только во время анимации камеры, время до
// интерактивной карты, объём первой загрузки по классам ресурсов и куча JS (если браузер её
// отдаёт). Результат — панель на экране, JSON в window.__netscopePerf и в поле для копирования.
import { t } from '@lingui/core/macro';
import type { Map as MapLibreMap, MapLibreEvent } from 'maplibre-gl';

import { type FrameStats, type ResourceKind, resourceKind, summarize, throttled, withinBudget } from './stats';

interface Phase {
  name: string;
  /** Подготовка без замера (проекция, стартовая точка). */
  setup: (map: MapLibreMap) => void;
  /** Анимация камеры, во время которой считаются кадры. */
  move: (map: MapLibreMap) => void;
}

const linear = (x: number) => x;
const FRANKFURT: [number, number] = [8.68, 50.11];

/** Сценарий камеры: ~25 с анимации, одинаковый на всех устройствах. */
const PHASES: Phase[] = [
  {
    name: 'globe-rotate',
    setup: (map) => {
      map.setProjection({ type: 'globe' });
      map.jumpTo({ center: [10, 30], zoom: 1.6, bearing: 0, pitch: 0 });
    },
    move: (map) => map.easeTo({ center: [130, 30], duration: 6000, easing: linear }),
  },
  {
    name: 'fly-to-city',
    setup: () => undefined,
    move: (map) => map.flyTo({ center: FRANKFURT, zoom: 9, duration: 6000 }),
  },
  {
    name: 'mercator-pan',
    setup: (map) => {
      map.setProjection({ type: 'mercator' });
      map.jumpTo({ center: [-5, 48], zoom: 5 });
    },
    move: (map) => map.easeTo({ center: [25, 48], duration: 6000, easing: linear }),
  },
  {
    name: 'zoom-out',
    setup: () => undefined,
    move: (map) => map.flyTo({ center: [40, 35], zoom: 1.4, duration: 5000 }),
  },
];

export interface PerfReport {
  url: string;
  user_agent: string;
  device_pixel_ratio: number;
  viewport: [number, number];
  /** От начала навигации до первого idle карты (всё нарисовано), мс. */
  time_to_map_ms: number;
  /** Сжатые байты ответов до первого idle по классам ресурсов (encodedBodySize). */
  first_load_bytes: Partial<Record<ResourceKind, number>> & { total: number };
  js_heap_mb: number | null;
  phases: Record<string, FrameStats>;
  overall: FrameStats;
  /** false — браузер душил кадры (вкладка скрыта, в фоне, режим энергосбережения): FPS не в счёт. */
  valid: boolean;
  within_budget: { desktop: boolean; mobile: boolean } | null;
}

declare global {
  interface Window {
    __netscopePerf?: PerfReport;
  }
}

interface ChromeMemory {
  memory?: { usedJSHeapSize: number };
}

/** Ждёт событие карты, но не дольше timeout мс. */
function waitFor(map: MapLibreMap, type: 'idle' | 'moveend', timeout = 20000): Promise<void> {
  return new Promise((resolve) => {
    const timer = window.setTimeout(done, timeout);
    function done(): void {
      window.clearTimeout(timer);
      map.off(type, done);
      resolve();
    }
    map.once(type, done as (e: MapLibreEvent) => void);
  });
}

/** Длительности кадров, пока камера движется (до moveend). */
async function recordMove(map: MapLibreMap, start: () => void): Promise<number[]> {
  const deltas: number[] = [];
  let last = 0;
  let running = true;
  const tick = (now: number) => {
    if (last) deltas.push(now - last);
    last = now;
    if (running) requestAnimationFrame(tick);
  };
  const ended = waitFor(map, 'moveend');
  start();
  requestAnimationFrame(tick);
  await ended;
  running = false;
  return deltas;
}

function loadMetrics(timeToMap: number): Pick<PerfReport, 'time_to_map_ms' | 'first_load_bytes' | 'js_heap_mb'> {
  const bytes: PerfReport['first_load_bytes'] = { total: 0 };
  const entries = performance.getEntriesByType('resource') as PerformanceResourceTiming[];
  const nav = performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming | undefined;
  for (const e of [...(nav ? [nav] : []), ...entries]) {
    if (e.startTime > timeToMap) continue;
    const kind = e === nav ? 'other' : resourceKind(e.name);
    bytes[kind] = (bytes[kind] ?? 0) + e.encodedBodySize;
    bytes.total += e.encodedBodySize;
  }
  const memory = (performance as Performance & ChromeMemory).memory;
  return {
    time_to_map_ms: Math.round(timeToMap),
    first_load_bytes: bytes,
    js_heap_mb: memory ? Math.round(memory.usedJSHeapSize / 1048576) : null,
  };
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, style: Partial<CSSStyleDeclaration>, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  Object.assign(node.style, style);
  node.textContent = text;
  return node;
}

const kb = (n: number | undefined) => `${String(Math.round((n ?? 0) / 1024))} KB`;

function format(r: PerfReport): string {
  const rows = Object.entries(r.phases).map(
    ([name, s]) => `${name.padEnd(14)} ${String(s.fps_median).padStart(5)} ${String(s.fps_p5).padStart(5)} ${String(s.frame_p95_ms).padStart(6)}`,
  );
  const b = r.first_load_bytes;
  return [
    `${'phase'.padEnd(14)}   med    p5  p95ms`,
    ...rows,
    `${'overall'.padEnd(14)} ${String(r.overall.fps_median).padStart(5)} ${String(r.overall.fps_p5).padStart(5)} ${String(r.overall.frame_p95_ms).padStart(6)}`,
    '',
    `time to map    ${String(r.time_to_map_ms)} ms`,
    `first load     ${kb(b.total)} (js ${kb(b.js)}, tiles ${kb(b.tiles)}, glyphs ${kb(b.glyphs)}, fonts ${kb(b.fonts)}, api ${kb(b.api)})`,
    `JS heap        ${r.js_heap_mb === null ? 'n/a' : `${String(r.js_heap_mb)} MB`}`,
    r.within_budget
      ? `budget         desktop ${r.within_budget.desktop ? 'OK' : 'FAIL'}, mobile ${r.within_budget.mobile ? 'OK' : 'FAIL'}`
      : 'budget         INVALID RUN: frames were throttled (tab hidden or in background, or power saving) — rerun with the tab in front',
  ].join('\n');
}

/** Подключает панель замера к карте; карта уже загружена (событие load). */
export function attachProbe(map: MapLibreMap): void {
  const panel = el('div', {
    position: 'fixed', top: '64px', left: '50%', transform: 'translateX(-50%)', zIndex: '1000',
    background: 'rgba(4,7,13,0.94)', color: '#E8EEF6', border: '1px solid #2A3547', borderRadius: '10px',
    padding: '10px 12px', font: '12px/1.45 ui-monospace, monospace', maxWidth: 'min(560px, 94vw)',
  });
  const title = el('div', { fontWeight: '700', marginBottom: '6px' }, t`Map performance (G0-4)`);
  const status = el('div', { opacity: '0.8' }, t`Waiting for the map to finish loading…`);
  const run = el('button', { marginTop: '8px', padding: '4px 10px', cursor: 'pointer' }, t`Run camera scenario`);
  run.type = 'button';
  run.disabled = true;
  const out = el('pre', { margin: '8px 0 0', whiteSpace: 'pre-wrap' });
  const json = el('textarea', { display: 'none', width: '100%', height: '90px', marginTop: '6px', font: 'inherit' });
  json.readOnly = true;
  // Копирование целиком: выделение мышью легко обрезает JSON. На телефоне по адресу в сети
  // (не secure context) Clipboard API нет — тогда выделяется поле и работает execCommand.
  const copy = el('button', { display: 'none', marginTop: '6px', marginLeft: '8px', padding: '4px 10px', cursor: 'pointer' }, t`Copy JSON`);
  copy.type = 'button';
  copy.addEventListener('click', () => {
    const done = () => {
      copy.textContent = t`Copied`;
    };
    if (window.isSecureContext && 'clipboard' in navigator) {
      void navigator.clipboard.writeText(json.value).then(done);
      return;
    }
    json.select();
    // eslint-disable-next-line @typescript-eslint/no-deprecated -- запасной путь без Clipboard API
    if (document.execCommand('copy')) done();
  });
  panel.append(title, status, run, copy, out, json);
  document.body.append(panel);

  let load: ReturnType<typeof loadMetrics> | null = null;
  void waitFor(map, 'idle', 60000).then(() => {
    load = loadMetrics(performance.now());
    status.textContent = t`Map is ready. Keep this tab in front and do not touch the map during the run (~30 s).`;
    run.disabled = false;
  });

  run.addEventListener('click', () => {
    void (async () => {
      if (!load) return;
      run.disabled = true;
      const before = { center: map.getCenter(), zoom: map.getZoom(), projection: map.getProjection().type };
      const phases: Record<string, FrameStats> = {};
      const all: number[] = [];
      for (const phase of PHASES) {
        status.textContent = t`Running: ${phase.name}`;
        phase.setup(map);
        await waitFor(map, 'idle');
        const deltas = await recordMove(map, () => {
          phase.move(map);
        });
        phases[phase.name] = summarize(deltas);
        all.push(...deltas);
      }
      map.setProjection({ type: before.projection === 'mercator' ? 'mercator' : 'globe' });
      map.jumpTo({ center: before.center, zoom: before.zoom });
      const overall = summarize(all);
      const valid = !throttled(all) && document.visibilityState === 'visible';
      const report: PerfReport = {
        url: window.location.href,
        user_agent: navigator.userAgent,
        device_pixel_ratio: window.devicePixelRatio,
        viewport: [window.innerWidth, window.innerHeight],
        ...load,
        phases,
        overall,
        valid,
        within_budget: valid ? { desktop: withinBudget(overall, 'desktop'), mobile: withinBudget(overall, 'mobile') } : null,
      };
      window.__netscopePerf = report;
      out.textContent = format(report);
      json.value = JSON.stringify(report);
      json.style.display = 'block';
      copy.style.display = 'inline-block';
      copy.textContent = t`Copy JSON`;
      status.textContent = t`Done. Press “Copy JSON” and paste the whole result into the chat.`;
      console.info('[netscope-perf]', JSON.stringify(report));
      run.disabled = false;
    })();
  });
}
