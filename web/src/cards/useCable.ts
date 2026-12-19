// Карточка подводного кабеля: GET /v1/cables/{cable_id}.
import { useQuery } from '@tanstack/react-query';

import { api, toProblemError, type ProblemError, type Schemas } from '../api/client';
import type { CardResult } from './useCards';

export type CableCard = Schemas['CableCard'];

export function useCable(cableId: string | null) {
  return useQuery<CardResult<CableCard>, ProblemError>({
    queryKey: ['cable', cableId],
    enabled: cableId !== null,
    queryFn: async ({ signal }) => {
      if (!cableId) throw new Error('Нет id кабеля');
      const { data, error, response } = await api.GET('/v1/cables/{cable_id}', {
        params: { path: { cable_id: cableId } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return { data: data.data, meta: data.meta };
    },
  });
}
