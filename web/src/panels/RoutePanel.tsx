// Панель маршрутов: список вариантов RouteSet, карточка выбранного и состояния
// (пусто, загрузка, ошибка по коду, элемент unavailable) — 09 §10.
import type { LogicalObserved, Meta, ProblemError, RouteSetItem } from '../api/client';
import { slotColor } from '../routes/drawing';
import { levelLabel, problemMessage } from '../routes/format';
import { RouteCard } from './RouteCard';
import styles from './RoutePanel.module.css';

export const EXAMPLES = [
  { a: '80.81.192.1', b: '133.242.0.1', label: 'Cologne → Tokyo' },
  { a: '216.218.186.2', b: '193.0.14.129', label: 'Fremont → Amsterdam' },
  { a: '195.34.32.11', b: '8.8.8.8', label: 'Moscow → Google DNS' },
  { a: 'AS17117', b: '8.8.8.8', label: 'AS17117 → 8.8.8.8' },
];

const UNAVAILABLE: Record<string, [string, string]> = {
  TARGET_NOT_IN_RIB: [
    'Not covered by our routing table',
    'None of the BGP sessions in this dataset sees a prefix for this address. Try another address in the same network.',
  ],
  NO_VANTAGE_FOR_SUBSTITUTION: [
    'No source gave a path',
    'B is in the routing table, but no session gave a path we could show. Try another destination.',
  ],
};

interface Props {
  state:
    | { kind: 'idle' }
    | { kind: 'loading' }
    | { kind: 'error'; error: ProblemError }
    | { kind: 'data'; items: RouteSetItem[]; meta: Meta };
  selected: number;
  showAll: boolean;
  revealed: boolean;
  onSelect: (index: number) => void;
  onReveal: () => void;
  onPick: (a: string, b: string) => void;
  onRetry: () => void;
  b: string;
}

export function RoutePanel({ state, selected, showAll, revealed, onSelect, onReveal, onPick, onRetry, b }: Props) {
  if (state.kind === 'idle') {
    return (
      <div className={styles.intro}>
        <h2 className={styles.title}>Show how traffic gets from A to B</h2>
        <p className={styles.muted}>
          Enter an IP address, a prefix or an AS number as A and an IP or a prefix as B. The path is the order of
          networks seen in BGP, with how much it can be trusted.
        </p>
        <div className={styles.examples}>
          {EXAMPLES.map((e) => (
            <button key={e.label} type="button" className={styles.example} onClick={() => { onPick(e.a, e.b); }}>
              <span>{e.label}</span>
              <span className={styles.mono}>
                {e.a} → {e.b}
              </span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  if (state.kind === 'loading') {
    return (
      <div className={styles.intro} aria-busy="true">
        <p className={styles.muted}>Building the route…</p>
      </div>
    );
  }

  if (state.kind === 'error') {
    const problem = state.error.problem;
    return (
      <div className={styles.intro}>
        <div role="alert" className={problem.code === 'DATA_REBUILDING' ? styles.status : styles.banner}>
          {problemMessage(problem)}
        </div>
        {problem.candidates && (
          <div role="listbox" aria-label="Choose a network" className={styles.candidates}>
            {problem.candidates.map((c) => (
              <button
                key={c.asn}
                role="option"
                aria-selected="false"
                type="button"
                className={styles.candidate}
                onClick={() => { onPick(`AS${String(c.asn)}`, b); }}
              >
                <span className={styles.mono}>AS{c.asn}</span>
              </button>
            ))}
          </div>
        )}
        {problem.code === 'DATA_REBUILDING' && (
          <button type="button" className={styles.secondary} onClick={onRetry}>
            Retry now
          </button>
        )}
      </div>
    );
  }

  const ready = state.items.filter((i): i is RouteSetItem & { route: LogicalObserved } => i.status === 'ready' && i.route !== null);
  const first = state.items[0];
  if (ready.length === 0) {
    const [title, text] = UNAVAILABLE[first?.reason_code ?? ''] ?? ['No route', first?.reason_code ?? ''];
    return (
      <div className={styles.intro}>
        <h2 className={styles.title}>{title}</h2>
        <p className={styles.muted}>{text}</p>
      </div>
    );
  }

  const current = ready[selected] ?? ready[0];
  if (!current) return null;
  const slot = ready.indexOf(current);
  return (
    <>
      {ready.length > 1 && (
        <div className={styles.list}>
          <div className={styles.subhead}>Routes ({ready.length})</div>
          {ready.map((item, i) => {
            const active = i === slot;
            return (
              <button
                key={item.route_id ?? i}
                type="button"
                className={active ? styles.itemActive : styles.item}
                onClick={() => { onSelect(i); }}
                aria-pressed={active}
              >
                <span className={styles.slot} style={{ background: slotColor(i) }}>
                  {i + 1}
                </span>
                <span className={styles.itemText}>
                  via AS{item.route.vantage_point.peer_asn ?? '—'} · {item.route.vantage_point.collector ?? 'tail'}
                </span>
                <span className={styles.itemLevel}>{active || showAll ? levelLabel(item.route.final_level) : 'Hidden'}</span>
              </button>
            );
          })}
        </div>
      )}
      <RouteCard
        route={current.route}
        slot={slot}
        meta={state.meta}
        hiddenSpeculative={current.route.final_level === 'speculative' && !revealed}
        onReveal={onReveal}
      />
    </>
  );
}
