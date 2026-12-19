// «Назад» в интерфейсе (09 §3.3): к прошлому экрану и из карточки к маршруту — по записям
// истории (trail). Настройки вида после возврата остаются текущими.
import { useRouter, type RouterHistory } from '@tanstack/react-router';

import type { AppSearch } from './router';
import { screenKey, Trail } from './trail';
import { applyPatch } from './useUrlState';

const trail = new Trail();

function here(history: RouterHistory) {
  const { pathname, search, state } = history.location;
  const params = new URLSearchParams(search);
  const points = { a: params.get('a') ?? '', b: params.get('b') ?? '', r: params.get('r') ?? '' };
  return { index: state.__TSR_index, key: screenKey(pathname, points), points };
}

/** Запоминать экраны по записям истории; вызывает router.tsx один раз. */
export function trackScreens(history: RouterHistory): void {
  const remember = () => {
    const { index, key } = here(history);
    trail.record(index, key);
  };
  remember();
  history.subscribe(remember);
}

export function useBack() {
  const router = useRouter();

  const go = (offset: number) => {
    const { proj, c, l } = router.state.location.search;
    const unsubscribe = router.subscribe('onResolved', () => {
      unsubscribe();
      const prev = router.state.location.search;
      if (prev.proj === proj && prev.c === c && prev.l === l) return;
      const { a, b, r, lang } = prev;
      const next: AppSearch = { a, b, r, c, proj, l, lang };
      void router.navigate({ to: '.', search: applyPatch(next, {}), replace: true });
    });
    router.history.go(offset);
  };

  return {
    /** К прошлому экрану; раньше ничего не было — к началу со списком примеров. */
    back: () => {
      const { index, key } = here(router.history);
      const offset = trail.offsetToPrevious(key, index);
      if (offset !== null) go(offset);
      else void router.navigate({ to: '/', search: (prev) => applyPatch(prev, { a: '', b: '', r: '' }), replace: true });
    },
    /** Закрыть карточку: к записи с тем же маршрутом; её нет (прямая ссылка) — заменить запись. */
    close: () => {
      const { index, points } = here(router.history);
      const offset = trail.offsetTo(screenKey('/', points), index);
      if (offset !== null) go(offset);
      else void router.navigate({ to: '/', search: (prev) => prev, replace: true });
    },
  };
}
