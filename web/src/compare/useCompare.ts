// Сравнение маршрутов (07 §11.9, 09 §11): выравнивание и метрики считает backend, клиент
// только рисует. GET по route_id; если URL не помещается (414 URI_TOO_LONG) — POST.
import { useQueries, useQuery } from '@tanstack/react-query';

import { api, toProblemError, type LogicalObserved, type Meta, type ProblemError } from '../api/client';

function getCompare(ids: string[], signal: AbortSignal) {
  return api.GET('/v1/routes/compare', { params: { query: { ids: ids.join(',') } }, signal });
}

/** Тип данных сравнения — как его отдаёт клиент API (openapi-fetch: кортежи ops → массивы). */
export type CompareData = NonNullable<Awaited<ReturnType<typeof getCompare>>['data']>['data'];

export interface CompareResult {
  data: CompareData;
  meta: Meta;
}

/** Лимит набора сравнения: 8 на desktop, 5 на mobile (клиентский, 09 §11.4). */
export function compareLimit(): number {
  return window.matchMedia('(width < 768px)').matches ? 5 : 8;
}

export function useCompare(ids: string[]) {
  return useQuery<CompareResult, ProblemError>({
    queryKey: ['compare', ids],
    enabled: ids.length >= 2,
    queryFn: async ({ signal }) => {
      const byIds = await getCompare(ids, signal);
      if (byIds.data) return { data: byIds.data.data, meta: byIds.data.meta };
      if (byIds.response.status !== 414) throw toProblemError(byIds.error, byIds.response);
      const bySpecs = await api.POST('/v1/routes/compare', {
        body: { routes: ids.map((route_id) => ({ route_id })), granularity: 'as' },
        signal,
      });
      if (!bySpecs.data) throw toProblemError(bySpecs.error, bySpecs.response);
      return { data: bySpecs.data.data, meta: bySpecs.data.meta };
    },
  });
}

/** Сами маршруты набора — для карты и имён AS; порядок — порядок набора. */
export function useComparedRoutes(ids: string[]): (LogicalObserved | undefined)[] {
  return useQueries({
    queries: ids.map((routeId) => ({
      queryKey: ['route', routeId],
      queryFn: async ({ signal }: { signal: AbortSignal }) => {
        const { data, error, response } = await api.GET('/v1/routes/{route_id}', {
          params: { path: { route_id: routeId } },
          signal,
        });
        if (!data) throw toProblemError(error, response);
        return { route: data.data, meta: data.meta };
      },
    })),
    combine: (results) => results.map((r) => r.data?.route),
  });
}
