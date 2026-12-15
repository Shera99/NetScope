// Экран маршрута A→B по утверждённому дизайну (09 §7, §10): поиск, карта с глобусом
// и 2D, фокус на выбранном маршруте, панель с карточкой. Строки — английские, как в
// плане 1a; перевод через Lingui подключается отдельной задачей.
import { lazy, Suspense, useMemo, useRef, useState } from 'react';

import type { LogicalObserved, RouteSetItem } from '../api/client';
import type { MapHandle } from '../map/MapView';
import { RoutePanel } from '../panels/RoutePanel';
import { shortAsName } from '../routes/format';
import { useRouteDrawing, type VisibleRoute } from '../routes/useRouteDrawing';
import { useRouteSet } from '../routes/useRouteSet';
import { SearchBar } from '../search/SearchBar';
import styles from './App.module.css';
import { useUrlState } from './useUrlState';

// Чанк карты (MapLibre) грузится отдельно от оболочки (09 §3.4).
const MapView = lazy(() => import('../map/MapView').then((m) => ({ default: m.MapView })));

type ReadyItem = RouteSetItem & { route: LogicalObserved };

export function App() {
  const [url, setUrl] = useUrlState();
  const spec = url.a && url.b ? { a: url.a, b: url.b } : null;
  const query = useRouteSet(spec);
  const [selected, setSelected] = useState(0);
  const [showAll, setShowAll] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const mapRef = useRef<MapHandle>(null);
  // На телефоне атрибуция свёрнута в кнопку «©» (09 §10.1, доступна в одно касание).
  const [compact] = useState(() => window.matchMedia('(width < 768px)').matches);
  const specKey = `${url.a}|${url.b}`;

  // Новая пара A→B — выбор и раскрытия сбрасываются (подстройка состояния во время рендера).
  const [viewKey, setViewKey] = useState(specKey);
  if (viewKey !== specKey) {
    setViewKey(specKey);
    setSelected(0);
    setShowAll(false);
    setRevealed(false);
  }

  const ready = useMemo<ReadyItem[]>(
    () => (query.data?.data.items ?? []).filter((i): i is ReadyItem => i.status === 'ready' && i.route !== null),
    [query.data],
  );
  const visible = useMemo<VisibleRoute[]>(() => {
    const chosen = showAll ? ready.map((item, slot) => ({ item, slot })) : ready.slice(selected, selected + 1).map((item) => ({ item, slot: selected }));
    return chosen
      .filter(({ item }) => item.route.final_level !== 'speculative' || revealed)
      .map(({ item, slot }) => ({ route: item.route, slot }));
  }, [ready, selected, showAll, revealed]);
  const drawing = useRouteDrawing(visible);
  const hidden = ready.length - visible.length;

  const first = ready[0]?.route;
  const hintA = first ? `AS${String(first.source_endpoint.effective.asn ?? '?')}${first.path.nodes[0]?.role === 'source' ? ` · ${shortAsName(first.path.nodes[0].name)}` : ''}` : null;
  const hintB = first ? `AS${String(first.destination_endpoint.effective.asn ?? '?')} · ${first.destination_endpoint.effective.prefix ?? ''}` : null;

  const panelState = !spec
    ? ({ kind: 'idle' } as const)
    : query.isPending
      ? ({ kind: 'loading' } as const)
      : query.error
        ? ({ kind: 'error', error: query.error } as const)
        : ({ kind: 'data', items: query.data.data.items, meta: query.data.meta } as const);

  return (
    <div className={styles.app}>
      <header className={styles.header}>
        <div className={styles.brand}>
          <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
            <circle cx="5" cy="20" r="3" fill="none" stroke="#E8EEF6" strokeWidth="2" />
            <circle cx="23" cy="20" r="3" fill="#E8EEF6" />
            <path d="M7 17 Q14 2 21 17" fill="none" stroke="#56B4E9" strokeWidth="2" strokeLinecap="round" strokeDasharray="0.1 4" />
          </svg>
          <span>NetScope</span>
        </div>
        <SearchBar
          a={url.a}
          b={url.b}
          hintA={hintA}
          hintB={hintB}
          onSubmit={(a, b) => {
            setUrl({ a, b });
          }}
        />
      </header>

      <div className={styles.body}>
        <main className={styles.map}>
          <Suspense fallback={<div className={styles.mapLoading}>Loading map…</div>}>
            <MapView ref={mapRef} drawing={drawing} projection={url.proj} />
          </Suspense>

          {ready.length > 1 && (
            <div className={styles.focus}>
              <span>
                {showAll ? `All ${String(ready.length)} routes shown` : `Route ${String(selected + 1)} in focus · ${String(hidden)} other ${hidden === 1 ? 'route' : 'routes'} hidden`}
              </span>
              <button type="button" onClick={() => { setShowAll(!showAll); }}>
                {showAll ? 'Focus' : 'Show all'}
              </button>
            </div>
          )}

          <div className={styles.controls}>
            <div role="radiogroup" aria-label="Map projection" className={styles.segmented}>
              <button type="button" role="radio" aria-checked={url.proj === 'globe'} onClick={() => { setUrl({ proj: 'globe' }); }}>
                Globe
              </button>
              <button type="button" role="radio" aria-checked={url.proj === 'mercator'} onClick={() => { setUrl({ proj: 'mercator' }); }}>
                2D
              </button>
            </div>
            <div className={styles.zoom}>
              <button type="button" aria-label="Zoom in" onClick={() => mapRef.current?.zoomIn()}>+</button>
              <button type="button" aria-label="Zoom out" onClick={() => mapRef.current?.zoomOut()}>−</button>
              <button type="button" aria-label="Fit route" onClick={() => mapRef.current?.fit()}>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                  <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
                </svg>
              </button>
            </div>
          </div>

          <details className={styles.legend} open>
            <summary>Legend</summary>
            <div className={styles.legendRow}>
              <svg width="44" height="10" aria-hidden="true"><path d="M3 5H41" stroke="#CFEBFB" strokeWidth="4" strokeLinecap="round" strokeDasharray="0.1 7" /></svg>
              <span>Logical path (AS path) — schematic, not geography</span>
            </div>
            <div className={styles.legendRow}>
              <svg width="44" height="16" aria-hidden="true">
                <rect x="2" y="1" width="14" height="14" rx="4" fill="#56B4E9" />
                <text x="9" y="12" textAnchor="middle" fontSize="10" fontWeight="700" fill="#04070D">2</text>
              </svg>
              <span>Networks on the path, in order; their place on the line is schematic</span>
            </div>
            <div className={styles.legendRow}>
              <svg width="44" height="10" aria-hidden="true"><circle cx="8" cy="5" r="4" fill="#04070D" stroke="#E8EEF6" strokeWidth="2" /><circle cx="34" cy="5" r="4" fill="#E8EEF6" /></svg>
              <span>A and B, placed by IP geolocation (not verified)</span>
            </div>
          </details>

          <details className={styles.attribution} open={!compact}>
            <summary aria-label="Sources and attribution">©</summary>
            <div className={styles.attributionList}>
              {(query.data?.meta.attribution ?? []).map((a) => (
                <a key={a.source_id} href={a.url} target="_blank" rel="noreferrer">
                  {a.text}
                </a>
              ))}
              <span>Borders: Natural Earth</span>
              <a href="https://maplibre.org" target="_blank" rel="noreferrer">MapLibre</a>
            </div>
          </details>
        </main>

        <section className={styles.panel} aria-label="Routes">
          <RoutePanel
            state={panelState}
            selected={selected}
            showAll={showAll}
            revealed={revealed}
            b={url.b}
            onSelect={(i) => {
              setSelected(i);
              setShowAll(false);
            }}
            onReveal={() => { setRevealed(true); }}
            onPick={(a, b) => { setUrl({ a, b }); }}
            onRetry={() => { void query.refetch(); }}
          />
        </section>
      </div>
    </div>
  );
}
