// Маршруты SPA (09 §3.3): карта на всех путях; /as, /ip, /prefix открывают карточку в панели.
// Состояние экрана — в search-параметрах (a, b, r, proj, lang), без JSON-кодирования значений.
import {
  createRootRoute,
  createRoute,
  createRouter,
  parseSearchWith,
  stringifySearchWith,
} from '@tanstack/react-router';

import { App } from './App';

export interface AppSearch {
  a?: string;
  b?: string;
  r?: string;
  proj?: '2d';
  lang?: string;
}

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
    const lang = text(search.lang);
    if (a) out.a = a;
    if (b) out.b = b;
    if (r) out.r = r;
    if (search.proj === '2d') out.proj = '2d';
    if (lang) out.lang = lang;
    return out;
  },
});

const indexRoute = createRoute({ getParentRoute: () => rootRoute, path: '/' });
// Карточки рисует App по параметрам пути; собственного компонента у маршрутов нет.
export const asRoute = createRoute({ getParentRoute: () => rootRoute, path: '/as/$asn' });
export const ipRoute = createRoute({ getParentRoute: () => rootRoute, path: '/ip/$ip' });
export const prefixRoute = createRoute({ getParentRoute: () => rootRoute, path: '/prefix/$ip/$len' });
// «Источники и атрибуция» (09 §3.3): панель поверх той же карты.
export const sourcesRoute = createRoute({ getParentRoute: () => rootRoute, path: '/sources' });

const routeTree = rootRoute.addChildren([indexRoute, asRoute, ipRoute, prefixRoute, sourcesRoute]);

export const router = createRouter({
  routeTree,
  parseSearch: parseSearchWith((value: string) => value),
  stringifySearch: stringifySearchWith((value: unknown) => String(value)),
});

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
