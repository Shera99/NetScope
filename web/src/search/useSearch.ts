// Подсказки омнипоиска (07 §11.1): запрос с задержкой ~150 мс после ввода (09 §12).
// Сети (AS, IP, префикс) подставляются в поле; город — не сеть: к нему перемещается карта;
// подводный кабель открывает свою карточку.
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { api, type Schemas } from '../api/client';

export type SearchResult = Schemas['SearchResultOut'];

function useDebounced(value: string, ms: number): string {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebounced(value);
    }, ms);
    return () => {
      window.clearTimeout(timer);
    };
  }, [value, ms]);
  return debounced;
}

export function useSearch(text: string, enabled: boolean) {
  const q = useDebounced(text.trim(), 150);
  return useQuery<SearchResult[]>({
    queryKey: ['search', q],
    enabled: enabled && q.length >= 2,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    queryFn: async ({ signal }) => {
      const { data } = await api.GET('/v1/search', {
        params: { query: { q, types: 'asn,ip,prefix,cable,city', limit: 5 } },
        signal,
      });
      return data?.data.results ?? [];
    },
  });
}
