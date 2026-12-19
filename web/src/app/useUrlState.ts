// Состояние экрана в URL (09 §4.2): точки A и B, маршрут по route_id, набор сравнения и проекция.
// Поверх TanStack Router: ссылкой можно поделиться, «назад» работает.
import { useNavigate, useSearch } from '@tanstack/react-router';
import { useCallback } from 'react';

import type { Projection } from '../map/types';
import type { AppSearch } from './router';

export interface UrlState {
  a: string;
  b: string;
  /** route_id одного маршрута (ссылка «Copy link», 07 §11.8); при нём a и b не нужны. */
  r: string;
  /** Набор сравнения: route_id по порядку (номер маршрута = позиция + 1). */
  c: string[];
  proj: Projection;
  /** Отличия слоёв от вида по умолчанию (l): dc — ЦОД и станции OSM, nocables — без кабелей. */
  layers: string[];
}

export interface UrlPatch extends Partial<UrlState> {
  /** Вернуться на карту маршрута (закрыть карточку). */
  home?: boolean;
  /** Открыть сравнение набора c. */
  compare?: boolean;
  /** Заменить текущую запись истории, а не добавить: для настроек вида (проекция,
   *  набор сравнения), чтобы «назад» возвращал к прошлому экрану, а не к прошлой настройке. */
  replace?: boolean;
}

export function applyPatch(prev: AppSearch, patch: UrlPatch): AppSearch {
  const merged = {
    a: patch.a ?? prev.a,
    b: patch.b ?? prev.b,
    r: patch.r ?? prev.r,
    c: patch.c === undefined ? prev.c : patch.c.join(','),
    proj: patch.proj === undefined ? prev.proj : patch.proj === 'mercator' ? '2d' : undefined,
    l: patch.layers === undefined ? prev.l : patch.layers.join(','),
    lang: prev.lang,
  };
  // Пустые значения в URL не пишутся.
  const next: AppSearch = {};
  if (merged.a) next.a = merged.a;
  if (merged.b) next.b = merged.b;
  if (merged.r) next.r = merged.r;
  if (merged.c) next.c = merged.c;
  if (merged.proj) next.proj = merged.proj;
  if (merged.l) next.l = merged.l;
  if (merged.lang) next.lang = merged.lang;
  return next;
}

export function useUrlState(): [UrlState, (patch: UrlPatch) => void] {
  const search = useSearch({ from: '__root__' });
  const navigate = useNavigate();
  const state: UrlState = {
    a: search.a ?? '',
    b: search.b ?? '',
    r: search.r ?? '',
    c: (search.c ?? '').split(',').filter(Boolean),
    proj: search.proj === '2d' ? 'mercator' : 'globe',
    layers: (search.l ?? '').split(',').filter(Boolean),
  };
  const update = useCallback(
    (patch: UrlPatch) => {
      const to = patch.compare ? '/compare' : patch.home ? '/' : '.';
      void navigate({ to, search: (prev: AppSearch) => applyPatch(prev, patch), replace: patch.replace });
    },
    [navigate],
  );
  return [state, update];
}
