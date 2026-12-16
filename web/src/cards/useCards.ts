// Запросы карточек AS, префикса и IP (07 §11.3–11.4) через TanStack Query.
import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { api, toProblemError, type Meta, type ProblemError, type Schemas } from '../api/client';

export type AsCard = Schemas['AsCard'];
export type AddressCard = Schemas['AddressCard'];
export type Neighbor = Schemas['NeighborOut'];
export type OriginPrefix = Schemas['OriginPrefixOut'];

export interface CardResult<T> {
  data: T;
  meta: Meta;
}

/** Страница списка (07 §3.3): элементы и признак следующей страницы (meta.page.has_more). */
export interface ListPage<T> {
  items: T[];
  hasMore: boolean;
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

// Панель растит limit («Show more»), а не листает курсором: первая страница нужного размера.
export function useAsNeighbors(asn: number, limit: number) {
  return useQuery<ListPage<Neighbor>, ProblemError>({
    queryKey: ['as', asn, 'neighbors', limit],
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/asns/{asn}/neighbors', {
        params: { path: { asn }, query: { limit } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return { items: data.data, hasMore: data.meta.page?.has_more ?? false };
    },
  });
}

export function useAsPrefixes(asn: number, limit: number) {
  return useQuery<ListPage<OriginPrefix>, ProblemError>({
    queryKey: ['as', asn, 'prefixes', limit],
    placeholderData: keepPreviousData,
    queryFn: async ({ signal }) => {
      const { data, error, response } = await api.GET('/v1/asns/{asn}/prefixes', {
        params: { path: { asn }, query: { limit } },
        signal,
      });
      if (!data) throw toProblemError(error, response);
      return { items: data.data, hasMore: data.meta.page?.has_more ?? false };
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
