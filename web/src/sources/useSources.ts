// Список источников для страницы «Источники и атрибуция» (07 §11.14) через TanStack Query.
// Список короткий, но курсорный (07 §3.3): страницы собираются по links.next.
import { useQuery } from '@tanstack/react-query';

import { api, toProblemError, type Meta, type ProblemError, type Schemas } from '../api/client';

export type SourceInfo = Schemas['SourceInfo'];

export interface SourcesResult {
  items: SourceInfo[];
  meta: Meta;
}

const PAGE_LIMIT = 100;

export function useSources() {
  return useQuery<SourcesResult, ProblemError>({
    queryKey: ['sources'],
    queryFn: async ({ signal }) => {
      const items: SourceInfo[] = [];
      let cursor: string | undefined;
      for (;;) {
        const { data, error, response } = await api.GET('/v1/sources', {
          params: { query: { limit: PAGE_LIMIT, cursor } },
          signal,
        });
        if (!data) throw toProblemError(error, response);
        items.push(...data.data);
        const next = data.links.next ? new URL(data.links.next, window.location.origin).searchParams.get('cursor') : null;
        if (!next) return { items, meta: data.meta };
        cursor = next;
      }
    },
  });
}
