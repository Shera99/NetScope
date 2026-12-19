// Маршруты SPA (09 §3.3): карта на всех путях; /as, /ip, /prefix открывают карточку в панели.
// Состояние экрана — в search-параметрах (a, b, r, c, proj, l, lang), без JSON-кодирования значений.
// l — отличия слоёв карты от вида по умолчанию через запятую (09 §5.3): dc — включены ЦОД и
// станции высадки (OSM), nocables — выключены подводные кабели.
// c — набор сравнения: route_id через запятую (07 §11.9), /compare показывает сравнение.
import {
  createRootRoute,
  createRoute,
  createRouter,
  parseSearchWith,
  stringifySearchWith,
} from '@tanstack/react-router';

import { App } from './App';
import { trackScreens } from './useBack';

export interface AppSearch {
  a?: string;
  b?: string;
  r?: string;
  c?: string;
  proj?: '2d';
  l?: string;
  lang?: string;
}

/** Слои карты в l: dc — включить ЦОД, nocables — выключить кабели (они видны по умолчанию). */
export const OPTIONAL_LAYERS = ['dc', 'nocables'];

function text(value: unknown): string | undefined {
  return typeof value === 'string' && value !== '' ? value : undefined;
}

const rootRoute = createRootRoute({
  component: App,
  validateSearch: (search: Record<string, unknown>): AppSearch => {
    const out: AppSearch = {};
    const a = text(search.a);
    const b = text(search.b);
    const r = text(search.r);
    const c = text(search.c);
    const lang = text(search.lang);
    if (a) out.a = a;
    if (b) out.b = b;
    if (r) out.r = r;
    if (c) out.c = c;
    if (search.proj === '2d') out.proj = '2d';
    const layers = text(search.l)
      ?.split(',')
      .filter((x) => OPTIONAL_LAYERS.includes(x));
    if (layers?.length) out.l = layers.join(',');
    if (lang) out.lang = lang;
    return out;
  },
});

const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/' });
// Карточки рисует App по параметрам пути; собственного компонента у маршрутов нет.
export const asRoute = createRoute({ getParentRoute: () => rootRoute, path: '/as/$asn' });
export const ipRoute = createRoute({ getParentRoute: () => rootRoute, path: '/ip/$ip' });
export const prefixRoute = createRoute({ getParentRoute: () => rootRoute, path: '/prefix/$ip/$len' });
// Карточка подводного кабеля каталога NetScope.
export const cableRoute = createRoute({ getParentRoute: () => rootRoute, path: '/cable/$cableId' });
// «Источники и атрибуция» (09 §3.3): панель поверх той же карты.
export const sourcesRoute = createRoute({ getParentRoute: () => rootRoute, path: '/sources' });
// Политика приватности (11 §12): панель поверх той же карты.
export const privacyRoute = createRoute({ getParentRoute: () => rootRoute, path: '/privacy' });
// Сравнение маршрутов набора c (09 §11): панель поверх той же карты.
export const compareRoute = createRoute({ getParentRoute: () => rootRoute, path: '/compare' });

const routeTree = rootRoute.addChildren([
  indexRoute,
  asRoute,
  ipRoute,
  prefixRoute,
  cableRoute,
  sourcesRoute,
  privacyRoute,
  compareRoute,
]);

export const router = createRouter({
  routeTree,
  parseSearch: parseSearchWith((value: string) => value),
  stringifySearch: stringifySearchWith((value: unknown) => String(value)),
});

trackScreens(router.history);

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
