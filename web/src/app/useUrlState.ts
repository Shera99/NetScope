// Состояние экрана в URL: точки A и B и проекция карты — ссылкой можно поделиться (09 §4.2).
// TanStack Router придёт со вторым экраном (карточки AS/префикса/IP); пока хватает URLSearchParams.
import { useCallback, useEffect, useState } from 'react';

import type { Projection } from '../map/types';

export interface UrlState {
  a: string;
  b: string;
  proj: Projection;
}

function read(): UrlState {
  const params = new URLSearchParams(window.location.search);
  return {
    a: params.get('a') ?? '',
    b: params.get('b') ?? '',
    proj: params.get('proj') === '2d' ? 'mercator' : 'globe',
  };
}

function write(state: UrlState): void {
  const params = new URLSearchParams();
  if (state.a) params.set('a', state.a);
  if (state.b) params.set('b', state.b);
  if (state.proj === 'mercator') params.set('proj', '2d');
  const query = params.toString();
  window.history.pushState(null, '', query ? `?${query}` : window.location.pathname);
}

export function useUrlState(): [UrlState, (patch: Partial<UrlState>) => void] {
  const [state, setState] = useState<UrlState>(read);

  useEffect(() => {
    const onPop = () => {
      setState(read());
    };
    window.addEventListener('popstate', onPop);
    return () => {
      window.removeEventListener('popstate', onPop);
    };
  }, []);

  const update = useCallback((patch: Partial<UrlState>) => {
    setState((prev) => {
      const next = { ...prev, ...patch };
      write(next);
      return next;
    });
  }, []);

  return [state, update];
}
