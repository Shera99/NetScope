// Запрос RouteSet для пары A→B через TanStack Query.
import { useQuery } from '@tanstack/react-query';

import { api, toProblemError, type Meta, type ProblemError, type RouteSet } from '../api/client';

export interface RouteSpec {
  a: string;
  b: string;
}

export interface RouteSetResult {
  data: RouteSet;
  meta: Meta;
}

export function useRouteSet(spec: RouteSpec | null) {
  return useQuery<RouteSetResult, ProblemError>({
    queryKey: ['routes', spec?.a, spec?.b],
    enabled: spec !== null,
    queryFn: async ({ signal }) => {
      if (!spec) throw new Error('Нет пары A→B');
      const { data, error, response } = await api.GET('/v1/routes', {
        params: { query: { a: spec.a, b: spec.b } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return { data: data.data, meta: data.meta };
    },
  });
}
