// Клиентское состояние экрана маршрута (Zustand, 09 §4.4): какой вариант в фокусе,
// показаны ли все, раскрыта ли гипотеза S4. Привязано к паре A→B: для новой пары —
// значения по умолчанию, без сброса в эффектах.
import { create } from 'zustand';

interface RouteViewState {
  key: string;
  selected: number;
  showAll: boolean;
  revealed: boolean;
  select: (key: string, index: number) => void;
  toggleAll: (key: string) => void;
  reveal: (key: string) => void;
}

const DEFAULTS = { selected: 0, showAll: false, revealed: false };

export const useRouteViewStore = create<RouteViewState>((set) => ({
  key: '',
  ...DEFAULTS,
  select: (key, index) => {
    set((s) => ({ ...(s.key === key ? s : DEFAULTS), key, selected: index, showAll: false }));
  },
  toggleAll: (key) => {
    set((s) => {
      const base = s.key === key ? s : { ...DEFAULTS };
      return { ...base, key, showAll: !base.showAll };
    });
  },
  reveal: (key) => {
    set((s) => ({ ...(s.key === key ? s : DEFAULTS), key, revealed: true }));
  },
}));

/** Состояние для пары ``key``: чужое (от прошлой пары) не протекает. */
export function useRouteView(key: string) {
  const state = useRouteViewStore();
  const own = state.key === key;
  return {
    selected: own ? state.selected : DEFAULTS.selected,
    showAll: own ? state.showAll : DEFAULTS.showAll,
    revealed: own ? state.revealed : DEFAULTS.revealed,
    select: (index: number) => {
      state.select(key, index);
    },
    toggleAll: () => {
      state.toggleAll(key);
    },
    reveal: () => {
      state.reveal(key);
    },
  };
}
