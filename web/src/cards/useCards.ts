// Запросы карточек AS, префикса и IP (07 §11.3–11.4) через TanStack Query.
import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { api, toProblemError, type Meta, type ProblemError, type Schemas } from '../api/client';

export type AsCard = Schemas['AsCard'];
export type AddressCard = Schemas['AddressCard'];
export type NeighborsPage = Schemas['NeighborsPage'];
export type PrefixesPage = Schemas['PrefixesPage'];

export interface CardResult<T> {
  data: T;
  meta: Meta;
}

export function useAsCard(asn: number) {
  return useQuery<CardResult<AsCard>, ProblemError>({
    queryKey: ['as', asn],
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/asns/{asn}', { params: { path: { asn } }, signal });
      if (!data) throw toProblemError(error, response);
      return { data: data.data, meta: data.meta };
    },
  });
}

export function useAsNeighbors(asn: number, limit: number) {
  return useQuery<NeighborsPage, ProblemError>({
    queryKey: ['as', asn, 'neighbors', limit],
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/asns/{asn}/neighbors', {
        params: { path: { asn }, query: { limit } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return data.data;
    },
  });
}

export function useAsPrefixes(asn: number, limit: number) {
  return useQuery<PrefixesPage, ProblemError>({
    queryKey: ['as', asn, 'prefixes', limit],
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/asns/{asn}/prefixes', {
        params: { path: { asn }, query: { limit } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return data.data;
    },
  });
}

/** Карточка IP (``ip``) или префикса (``ip`` + ``len``). */
export function useAddressCard(ip: string, len: string | null) {
  return useQuery<CardResult<AddressCard>, ProblemError>({
    queryKey: ['address', ip, len],
    queryFn: async ({ signal }) => {
      const result =
        len === null
          ? await api.GET('/v1/ips/{ip}', { params: { path: { ip } }, signal })
          : await api.GET('/v1/prefixes/{network}/{length}', {
              params: { path: { network: ip, length: Number(len) } },
              signal,
            });
      if (!result.data) throw toProblemError(result.error, result.response);
      return { data: result.data.data, meta: result.data.meta };
    },
  });
}
