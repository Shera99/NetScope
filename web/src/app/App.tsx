// Оболочка экрана по утверждённому дизайну (09 §7, §10): поиск, карта с глобусом и 2D,
// фокус на выбранном маршруте; в панели — маршрут, карточка AS, префикса, IP (Inspector),
// источники или сравнение набора маршрутов (?c=, /compare).
// Строки — через Lingui.
import { plural } from '@lingui/core/macro';
import { Trans, useLingui } from '@lingui/react/macro';
import { Link, useCanGoBack, useLocation, useNavigate, useParams } from '@tanstack/react-router';
import { lazy, Suspense, useCallback, useMemo, useRef, useState } from 'react';

import type { LogicalObserved, RouteSetItem } from '../api/client';
import { compareLimit, useCompare, useComparedRoutes } from '../compare/useCompare';
import { LanguageSwitch } from '../i18n/LanguageSwitch';
import { useCable } from '../cards/useCable';
import { geonameId } from '../map/cities';
import { availableLayer, layerAttribution, useLayerManifest } from '../map/manifest';
import type { MapHandle } from '../map/MapView';
import { EMPTY_DRAWING } from '../map/types';
import { AddressCardPanel, AsCardPanel } from '../panels/CardPanels';
import { CablePanel } from '../panels/CablePanel';
import { ComparePanel } from '../panels/ComparePanel';
import { PrivacyPanel } from '../panels/PrivacyPanel';
import { RoutePanel, type PanelState } from '../panels/RoutePanel';
import { attributionKey, uniqueAttribution } from '../panels/attribution';
import { SourcesPanel } from '../panels/SourcesPanel';
import { shortAsName } from '../routes/format';
import { useRouteDrawing, type VisibleRoute } from '../routes/useRouteDrawing';
import { useRouteById, useRouteSet } from '../routes/useRouteSet';
import { SearchBar } from '../search/SearchBar';
import type { SearchResult } from '../search/useSearch';
import { useRouteView } from '../state/routeView';
import styles from './App.module.css';
import { useBack } from './useBack';
import { applyPatch, useUrlState } from './useUrlState';

// Чанк карты (MapLibre) грузится отдельно от оболочки (09 §3.4).
const MapView = lazy(() => import('../map/MapView').then((m) => ({ default: m.MapView })));

type ReadyItem = RouteSetItem & { route: LogicalObserved };

export function App() {
  const { t } = useLingui();
  const [url, setUrl] = useUrlState();
  // Ссылка на маршрут (?r=) важнее пары A, B: открывается ровно тот вариант пути.
  const spec = !url.r && url.a && url.b ? { a: url.a, b: url.b } : null;
  const query = useRouteSet(spec);
  const byId = useRouteById(url.r || null);
  const params = useParams({ strict: false });
  const onSources = useLocation({ select: (location) => location.pathname === '/sources' });
  const onPrivacy = useLocation({ select: (location) => location.pathname === '/privacy' });
  const onCompare = useLocation({ select: (location) => location.pathname === '/compare' });
  // Сравнение набора c: само сравнение и маршруты (для карты и имён AS) — только на /compare.
  const comparison = useCompare(onCompare ? url.c : []);
  const compared = useComparedRoutes(onCompare ? url.c : []);
  const [limit] = useState(compareLimit);
  const mapRef = useRef<MapHandle>(null);
  // На телефоне и планшете атрибуция свёрнута в кнопку «©» (09 §10.1, доступна в одно касание).
  const [compact] = useState(() => window.matchMedia('(width < 960px)').matches);
  // Выбор варианта и раскрытия привязаны к паре A→B (Zustand): у новой пары — по умолчанию.
  const { selected, showAll, revealed, select, toggleAll, reveal } = useRouteView(`${url.a}|${url.b}|${url.r}`);

  const items = useMemo<RouteSetItem[]>(() => {
    if (url.r) {
      const route = byId.data?.route;
      return route ? [{ route_id: route.route_id, kind: route.kind, status: 'ready', rank: 1, reason_code: null, route }] : [];
    }
    return query.data?.data.items ?? [];
  }, [url.r, byId.data, query.data]);
  const meta = url.r ? byId.data?.meta : query.data?.meta;
  const ready = useMemo<ReadyItem[]>(
    () => items.filter((i): i is ReadyItem => i.status === 'ready' && i.route !== null),
    [items],
  );
  const visible = useMemo<VisibleRoute[]>(() => {
    // На /compare — все маршруты набора, цвет по номеру в сравнении.
    if (onCompare) return compared.flatMap((route, slot) => (route ? [{ route, slot }] : []));
    const chosen = showAll ? ready.map((item, slot) => ({ item, slot })) : ready.slice(selected, selected + 1).map((item) => ({ item, slot: selected }));
    return chosen
      .filter(({ item }) => item.route.final_level !== 'speculative' || revealed)
      .map(({ item, slot }) => ({ route: item.route, slot }));
  }, [onCompare, compared, ready, selected, showAll, revealed]);
  const drawing = useRouteDrawing(visible);
  const hidden = ready.length - visible.length;

  const first = ready[0]?.route;
  const hintA = first ? `AS${String(first.source_endpoint.effective.asn ?? '?')}${first.path.nodes[0]?.role === 'source' ? ` · ${shortAsName(first.path.nodes[0].name)}` : ''}` : null;
  const hintB = first ? `AS${String(first.destination_endpoint.effective.asn ?? '?')} · ${first.destination_endpoint.effective.prefix ?? ''}` : null;

  const active = url.r ? byId : query;
  const panelState: PanelState =
    !spec && !url.r
      ? { kind: 'idle' }
      : active.isPending
        ? { kind: 'loading' }
        : active.error
          ? { kind: 'error', error: active.error }
          : meta
            ? { kind: 'data', items, meta, superseded: Boolean(meta.superseded_route_id) }
            : { kind: 'loading' };
  const shownA = url.r ? (first?.source_endpoint.requested ?? '') : url.a;
  const shownB = url.r ? (first?.destination_endpoint.requested ?? '') : url.b;
  const compareFor = (routeId: string) => ({
    inSet: url.c.includes(routeId),
    full: url.c.length >= limit,
    onToggle: () => {
      setUrl({ c: url.c.includes(routeId) ? url.c.filter((id) => id !== routeId) : [...url.c, routeId], replace: true });
    },
  });
  const replaceCompare = useCallback(
    (ids: string[]) => {
      setUrl({ c: ids, compare: true });
    },
    [setUrl],
  );
  const shownMeta = onCompare ? comparison.data?.meta : meta;
  // Манифест слоёв (09 §5.3): подложка и её атрибуция — пока слой на карте, всегда (09 §14).
  const manifest = useLayerManifest();
  const basemap = availableLayer(manifest.data, 'base');
  const imagery = availableLayer(manifest.data, 'imagery');
  const cities = availableLayer(manifest.data, 'open');
  const ixp = availableLayer(manifest.data, 'ixp');
  // ЦОД и станции высадки (OSM) — необязательный слой, по умолчанию выключен (09 UI-1).
  const osm = availableLayer(manifest.data, 'osm');
  const showDc = url.layers.includes('dc');
  // Подводные кабели видны при входе и скрыты, пока на карте маршрут (09 §7, фокус маршрута);
  // карточка кабеля показывает слой всегда.
  const cableId = params.cableId ?? null;
  const cableQuery = useCable(cableId);
  const cableLandings = cableQuery.data?.data.landings;
  const cable = useMemo(
    () => (cableId && cableLandings ? { id: cableId, points: cableLandings.map((x): [number, number] => [x.lon, x.lat]) } : null),
    [cableId, cableLandings],
  );
  const cablesLayer = availableLayer(manifest.data, 'cables');
  const cablesOn = !url.layers.includes('nocables');
  const routeShown = visible.length > 0;
  const showCables = cableId !== null || (cablesOn && !routeShown);
  const toggleCables = () => {
    setUrl({ layers: cablesOn ? [...url.layers, 'nocables'] : url.layers.filter((x) => x !== 'nocables'), replace: true });
  };
  const navigate = useNavigate();
  const openCable = (id: string) => {
    void navigate({ to: '/cable/$cableId', params: { cableId: id }, search: (prev) => prev });
  };
  const toggleDc = () => {
    setUrl({ layers: showDc ? url.layers.filter((x) => x !== 'dc') : [...url.layers, 'dc'], replace: true });
  };
  // Город из поиска: это не сеть (07 §11.1, 09 UI-4) — карта перемещается к нему, а над
  // картой — пояснение, что указать как A или B. Кандидаты сетей города — с resolve.
  const [place, setPlace] = useState<SearchResult | null>(null);
  const showPlace = (result: SearchResult) => {
    setPlace(result);
    if (result.pos) mapRef.current?.flyTo([result.pos.lon, result.pos.lat], 6);
    mapRef.current?.markCity(geonameId(result.id));
  };
  const hidePlace = () => {
    setPlace(null);
    mapRef.current?.markCity(null);
  };
  const attribution = useMemo(
    () => uniqueAttribution(shownMeta?.attribution, layerAttribution(manifest.data, [...(showDc ? [] : ['osm']), ...(showCables ? [] : ['cables'])])),
    [shownMeta, manifest.data, showDc, showCables],
  );
  // «×» в поле: точка убирается из маршрута (и ссылка ?r=), вторая остаётся в своём поле.
  const clearEndpoint = (side: 'A' | 'B') => {
    setUrl(side === 'A' ? { a: '', b: shownB, r: '' } : { a: shownA, b: '', r: '' });
  };
  // «Reset»: обе точки убираются с любого экрана; настройки вида и набор сравнения остаются.
  const reset = () => {
    hidePlace();
    setUrl({ a: '', b: '', r: '', home: true });
  };
  const { back } = useBack();
  const canGoBack = useCanGoBack();
  const copyLink = (routeId: string) => {
    const link = new URLSearchParams({ r: routeId });
    if (url.proj === 'mercator') link.set('proj', '2d');
    void navigator.clipboard.writeText(`${window.location.origin}/?${link.toString()}`);
  };

  return (
    <div className={styles.app}>
      <header className={styles.header}>
        {/* Логотип — к началу: без точек A и B, со списком примеров; проекция, язык и набор
            сравнения сохраняются. */}
        <Link
          to="/"
          search={(prev) => applyPatch(prev, { a: '', b: '', r: '' })}
          className={styles.brand}
          aria-label={t`NetScope — start over`}
          title={t`Start over`}
        >
          <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
            <circle cx="5" cy="20" r="3" fill="none" stroke="#E8EEF6" strokeWidth="2" />
            <circle cx="23" cy="20" r="3" fill="#E8EEF6" />
            <path d="M7 17 Q14 2 21 17" fill="none" stroke="#56B4E9" strokeWidth="2" strokeLinecap="round" strokeDasharray="0.1 4" />
          </svg>
          <span>NetScope</span>
        </Link>
        <SearchBar
          a={shownA}
          b={shownB}
          hintA={hintA}
          hintB={hintB}
          onSubmit={(a, b) => {
            hidePlace();
            setUrl({ a, b, r: '', home: true });
          }}
          onClear={clearEndpoint}
          onReset={reset}
          onPlace={showPlace}
          onCable={(id) => {
            hidePlace();
            openCable(id);
          }}
        />
        <LanguageSwitch />
      </header>

      <div className={styles.body}>
        <main className={styles.map}>
          <Suspense fallback={<div className={styles.mapLoading}><Trans>Loading map…</Trans></div>}>
            <MapView
              ref={mapRef}
              drawing={cableId ? EMPTY_DRAWING : drawing}
              projection={url.proj}
              basemap={basemap}
              imagery={imagery}
              cities={cities}
              ixp={ixp}
              osm={showDc ? osm : undefined}
              cables={showCables ? cablesLayer : undefined}
              cable={cable}
              onPickCable={openCable}
            />
          </Suspense>

          {place && (
            <div className={styles.place} role="status">
              <span>
                <Trans>
                  {place.label} is a city, not a network. As A or B, enter an IP address, a prefix or an AS located
                  there.
                </Trans>
              </span>
              <button type="button" aria-label={t`Dismiss`} onClick={hidePlace}>
                ×
              </button>
            </div>
          )}

          {ready.length > 1 && !onCompare && !place && (
            <div className={styles.focus}>
              <span>
                {showAll
                  ? t`All ${String(ready.length)} routes shown`
                  : `${t`Route ${String(selected + 1)} in focus`} · ${plural(hidden, { one: '# other route hidden', other: '# other routes hidden' })}`}
              </span>
              <button type="button" onClick={toggleAll}>
                {showAll ? t`Focus` : t`Show all`}
              </button>
            </div>
          )}

          <div className={styles.controls}>
            <div role="radiogroup" aria-label={t`Map projection`} className={styles.segmented}>
              <button type="button" role="radio" aria-checked={url.proj === 'globe'} onClick={() => { setUrl({ proj: 'globe', replace: true }); }}>
                <Trans>Globe</Trans>
              </button>
              <button type="button" role="radio" aria-checked={url.proj === 'mercator'} onClick={() => { setUrl({ proj: 'mercator', replace: true }); }}>
                2D
              </button>
            </div>
            <div className={styles.zoom}>
              <button type="button" aria-label={t`Zoom in`} onClick={() => mapRef.current?.zoomIn()}>+</button>
              <button type="button" aria-label={t`Zoom out`} onClick={() => mapRef.current?.zoomOut()}>−</button>
              <button type="button" aria-label={t`Fit route`} onClick={() => mapRef.current?.fit()}>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                  <path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" />
                </svg>
              </button>
            </div>
          </div>

          <details className={styles.legend} open={!compact}>
            <summary><Trans>Legend</Trans></summary>
            <div className={styles.legendRow}>
              <svg width="44" height="10" aria-hidden="true"><path d="M3 5H41" stroke="#CFEBFB" strokeWidth="4" strokeLinecap="round" strokeDasharray="0.1 7" /></svg>
              <span><Trans>Logical path (AS path) — schematic, not geography</Trans></span>
            </div>
            <div className={styles.legendRow}>
              <svg width="44" height="16" aria-hidden="true">
                <rect x="2" y="1" width="14" height="14" rx="4" fill="#56B4E9" />
                <text x="9" y="12" textAnchor="middle" fontSize="10" fontWeight="700" fill="#04070D">2</text>
              </svg>
              <span><Trans>Networks on the path, in order; their place on the line is schematic</Trans></span>
            </div>
            <div className={styles.legendRow}>
              <svg width="44" height="10" aria-hidden="true"><circle cx="8" cy="5" r="4" fill="#04070D" stroke="#E8EEF6" strokeWidth="2" /><circle cx="34" cy="5" r="4" fill="#E8EEF6" /></svg>
              <span><Trans>A and B, placed by IP geolocation (not verified)</Trans></span>
            </div>
            {ixp && (
              <div className={styles.legendRow}>
                <svg width="44" height="10" aria-hidden="true"><circle cx="8" cy="5" r="4" fill="#C9D4E3" stroke="#04070D" strokeWidth="1" /></svg>
                <span><Trans>Internet exchange (IXP) from IX-F exports — incomplete data</Trans></span>
              </div>
            )}
            {cablesLayer && (
              <label className={styles.legendToggle}>
                <input type="checkbox" checked={cablesOn} onChange={toggleCables} />
                <svg width="44" height="10" aria-hidden="true">
                  <path d="M2 8 Q14 0 27 5" stroke="#4DB6CB" strokeWidth="1.5" fill="none" />
                  <circle cx="27" cy="5" r="2.5" fill="#A9DCE6" />
                </svg>
                <span>
                  {routeShown && !cableId ? (
                    <Trans>Submarine cables and landing points — hidden while a route is shown</Trans>
                  ) : (
                    <Trans>Submarine cables and landing points: main systems, schematic lines</Trans>
                  )}
                </span>
              </label>
            )}
            {osm && (
              <label className={styles.legendToggle}>
                <input type="checkbox" checked={showDc} onChange={toggleDc} />
                <svg width="44" height="10" aria-hidden="true">
                  <circle cx="8" cy="5" r="2.5" fill="#8C9BB0" />
                  <circle cx="22" cy="5" r="3.5" fill="#04070D" stroke="#8C9BB0" strokeWidth="1.5" />
                </svg>
                <span><Trans>Data centers and cable landing stations (OSM, incomplete)</Trans></span>
              </label>
            )}
          </details>

          <details className={styles.attribution} open={!compact}>
            <summary aria-label={t`Sources and attribution`}>©</summary>
            <div className={styles.attributionList}>
              {attribution.map((a) => (
                <a key={attributionKey(a)} href={a.url} target="_blank" rel="noopener noreferrer">
                  {a.text}
                </a>
              ))}
              <a href="https://maplibre.org" target="_blank" rel="noreferrer">MapLibre</a>
              <Link to="/sources" search={(prev) => prev}>
                <Trans>All sources and licenses</Trans>
              </Link>
              <Link to="/privacy" search={(prev) => prev}>
                <Trans>Privacy</Trans>
              </Link>
            </div>
          </details>
        </main>

        <section
          className={styles.panel}
          aria-label={
            onSources ? t`Sources and attribution` : onPrivacy ? t`Privacy policy` : onCompare ? t`Comparison` : params.asn || params.ip || cableId ? t`Details` : t`Routes`
          }
        >
          {onSources ? (
            <SourcesPanel hasRoute={Boolean(spec ?? url.r)} />
          ) : onPrivacy ? (
            <PrivacyPanel hasRoute={Boolean(spec ?? url.r)} />
          ) : onCompare ? (
            <ComparePanel
              ids={url.c}
              routes={compared}
              query={comparison}
              hasRoute={Boolean(spec ?? url.r)}
              onRemove={(routeId) => { replaceCompare(url.c.filter((id) => id !== routeId)); }}
              onReplace={replaceCompare}
            />
          ) : cableId ? (
            <CablePanel query={cableQuery} hasRoute={Boolean(spec ?? url.r)} />
          ) : params.asn ? (
            <AsCardPanel
              key={params.asn}
              asn={Number(params.asn)}
              hasRoute={Boolean(spec ?? url.r)}
              onUseAsA={(a) => { setUrl({ a, r: '', home: true }); }}
              onRouteTo={(b) => { setUrl({ b, r: '', home: true }); }}
            />
          ) : params.ip ? (
            <AddressCardPanel
              key={`${params.ip}/${params.len ?? ''}`}
              ip={params.ip}
              len={params.len ?? null}
              hasRoute={Boolean(spec ?? url.r)}
              onUseAsA={(a) => { setUrl({ a, r: '', home: true }); }}
              onRouteTo={(b) => { setUrl({ b, r: '', home: true }); }}
            />
          ) : (
            <>
              {panelState.kind !== 'idle' && (
                <button type="button" className={styles.back} onClick={back} title={canGoBack ? t`Back to the previous screen` : t`Back to the start`}>
                  <Trans>← Back</Trans>
                </button>
              )}
              {url.c.length > 0 && (
                <div className={styles.compareTray} role="region" aria-label={t`Comparison`}>
                  <span>{plural(url.c.length, { one: '# route in comparison', other: '# routes in comparison' })}</span>
                  <button type="button" disabled={url.c.length < 2} onClick={() => { setUrl({ compare: true }); }}>
                    <Trans>Compare</Trans>
                  </button>
                  <button type="button" onClick={() => { setUrl({ c: [], replace: true }); }}>
                    <Trans>Clear</Trans>
                  </button>
                </div>
              )}
              <RoutePanel
                state={panelState}
                selected={selected}
                showAll={showAll}
                revealed={revealed}
                b={shownB}
                onSelect={select}
                onReveal={reveal}
                onPick={(a, b) => { setUrl({ a, b, r: '', home: true }); }}
                onRetry={() => { void active.refetch(); }}
                onCopyLink={copyLink}
                compareFor={compareFor}
              />
            </>
          )}
        </section>
      </div>
    </div>
  );
}
