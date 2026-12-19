// Панель маршрутов: список вариантов RouteSet, карточка выбранного и состояния
// (пусто, загрузка, ошибка по коду, элемент unavailable) — 09 §10.
import type { MessageDescriptor } from '@lingui/core';
import { msg } from '@lingui/core/macro';
import { Trans, useLingui } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';

import type { LogicalObserved, Meta, ProblemError, RouteSetItem } from '../api/client';
import { slotColor } from '../routes/drawing';
import { levelLabel, problemMessage } from '../routes/format';
import { RouteCard, type CompareControl } from './RouteCard';
import styles from './RoutePanel.module.css';

// Подписи примеров — географические названия, не переводятся.
export const EXAMPLES = [
  { a: '80.81.192.1', b: '133.242.0.1', label: 'Cologne → Tokyo' },
  { a: '216.218.186.2', b: '193.0.14.129', label: 'Fremont → Amsterdam' },
  { a: '195.34.32.11', b: '8.8.8.8', label: 'Moscow → Google DNS' },
  { a: 'AS17117', b: '8.8.8.8', label: 'AS17117 → 8.8.8.8' },
];

const UNAVAILABLE: Record<string, [MessageDescriptor, MessageDescriptor]> = {
  TARGET_NOT_IN_RIB: [
    msg`Not covered by our routing table`,
    msg`None of the BGP sessions in this dataset sees a prefix for this address. Try another address in the same network.`,
  ],
  NO_VANTAGE_FOR_SUBSTITUTION: [
    msg`No source gave a path`,
    msg`B is in the routing table, but no session gave a path we could show. Try another destination.`,
  ],
};

export type PanelState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'error'; error: ProblemError }
  | { kind: 'data'; items: RouteSetItem[]; meta: Meta; superseded: boolean };

interface Props {
  state: PanelState;
  selected: number;
  showAll: boolean;
  revealed: boolean;
  onSelect: (index: number) => void;
  onReveal: () => void;
  onPick: (a: string, b: string) => void;
  onRetry: () => void;
  onCopyLink: (routeId: string) => void;
  /** Кнопка сравнения для маршрута с этим route_id. */
  compareFor: (routeId: string) => CompareControl;
  b: string;
}

export function RoutePanel({ state, selected, showAll, revealed, onSelect, onReveal, onPick, onRetry, onCopyLink, compareFor, b }: Props) {
  const { t, i18n } = useLingui();

  if (state.kind === 'idle') {
    return (
      <div className={styles.intro}>
        <h2 className={styles.title}>
          <Trans>Show how traffic gets from A to B</Trans>
        </h2>
        <p className={styles.muted}>
          <Trans>
            Enter an IP address, a prefix or an AS number as A and an IP or a prefix as B. The path is the order of
            networks seen in BGP, with how much it can be trusted.
          </Trans>
        </p>
        <p className={styles.muted}>
          <Trans>The same fields find submarine cables and cities by name, for example MAREA.</Trans>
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
        <Link to="/privacy" search={(prev) => prev} className={styles.back}>
          <Trans>Privacy policy</Trans>
        </Link>
      </div>
    );
  }

  if (state.kind === 'loading') {
    return (
      <div className={styles.intro} aria-busy="true">
        <p className={styles.muted}>
          <Trans>Building the route…</Trans>
        </p>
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
          <div role="listbox" aria-label={t`Choose a network`} className={styles.candidates}>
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
            <Trans>Retry now</Trans>
          </button>
        )}
      </div>
    );
  }

  const ready = state.items.filter((i): i is RouteSetItem & { route: LogicalObserved } => i.status === 'ready' && i.route !== null);
  const first = state.items[0];
  if (ready.length === 0) {
    const texts = UNAVAILABLE[first?.reason_code ?? ''];
    return (
      <div className={styles.intro}>
        <h2 className={styles.title}>{texts ? i18n._(texts[0]) : t`No route`}</h2>
        <p className={styles.muted}>{texts ? i18n._(texts[1]) : (first?.reason_code ?? '')}</p>
      </div>
    );
  }

  const current = ready[selected] ?? ready[0];
  if (!current) return null;
  const slot = ready.indexOf(current);
  return (
    <>
      {state.superseded && (
        <div role="status" className={styles.list}>
          <p className={styles.small}>
            <Trans>The link pointed to older data; the route was recalculated on the current dataset.</Trans>
          </p>
        </div>
      )}
      {ready.length > 1 && (
        <div className={styles.list}>
          <div className={styles.subhead}>
            <Trans>Routes ({ready.length})</Trans>
          </div>
          {ready.map((item, i) => {
            const active = i === slot;
            const peer = String(item.route.vantage_point.peer_asn ?? '—');
            const collector = item.route.vantage_point.collector ?? t`common tail`;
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
                  <Trans>
                    via AS{peer} · {collector}
                  </Trans>
                </span>
                <span className={styles.itemLevel}>{active || showAll ? levelLabel(item.route.final_level) : t`Hidden`}</span>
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
        onCopyLink={() => { onCopyLink(current.route.route_id); }}
        compare={compareFor(current.route.route_id)}
      />
    </>
  );
}
