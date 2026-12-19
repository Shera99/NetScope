// Карточка логического маршрута (09 §7.3): класс доказательства, подстановка,
// достоверность и репрезентативность, сети пути по порядку, основания, происхождение.
import type { MessageDescriptor } from '@lingui/core';
import { msg } from '@lingui/core/macro';
import { Trans, useLingui } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';

import type { LogicalObserved, Meta } from '../api/client';
import { slotColor } from '../routes/drawing';
import { cityLabel, levelLabel, shortAsName } from '../routes/format';
import styles from './RoutePanel.module.css';

const BASIS_TEXT: Record<string, MessageDescriptor> = {
  CAVEAT_HOT_POTATO: msg`Hot-potato routing: networks hand traffic off at the nearest exit, so the return path B→A may differ.`,
  CAVEAT_SAME_AS_ENDPOINTS: msg`A and B are in the same network: there is no path between networks.`,
  CAVEAT_REGIONAL_POLICY: msg`The path is seen from one BGP session: from other regions the networks may route traffic differently.`,
  CAVEAT_ADD_PATH_AT_COLLECTOR: msg`The collector session uses add-path: several paths of one router are visible at once.`,
  DST_PREFIX_MOAS: msg`B's prefix is announced by several networks (MOAS).`,
  AS_SET_PRESENT: msg`The path contains an AS_SET: the order inside it is unknown.`,
  POISONING_SUSPECT: msg`The path looks like it may contain AS path poisoning.`,
  DATA_AGE: msg`The data is older than 10 hours.`,
};

const FROM_A: Record<LogicalObserved['representativeness']['level'], MessageDescriptor> = {
  S0: msg`Yes — A's own BGP session (S0)`,
  S1: msg`Yes — observed from A's network (S1)`,
  S2: msg`Partly — via A's neighbour; A's choice not seen (S2)`,
  S3: msg`No — substituted by a session in the same country (S3)`,
  S4: msg`No — only the common tail of paths to B (S4)`,
};

export function Meter({ level }: { level: LogicalObserved['final_level'] }) {
  const filled = { high: 4, medium: 3, low: 2, speculative: 1 }[level];
  return (
    <span className={styles.meterWrap}>
      <span className={styles.meter} aria-hidden="true">
        {[0, 1, 2, 3].map((i) => (
          <span key={i} className={i < filled ? styles.barOn : styles.barOff} />
        ))}
      </span>
      {levelLabel(level)}
    </span>
  );
}

/** Состояние маршрута в наборе сравнения (09 §11.4): в наборе, набор полон. */
export interface CompareControl {
  inSet: boolean;
  full: boolean;
  onToggle: () => void;
}

interface Props {
  route: LogicalObserved;
  slot: number;
  meta: Meta;
  hiddenSpeculative: boolean;
  onReveal: () => void;
  onCopyLink: () => void;
  compare: CompareControl;
}

export function RouteCard({ route, slot, meta, hiddenSpeculative, onReveal, onCopyLink, compare }: Props) {
  const { t, i18n } = useLingui();
  const nodes = route.path.nodes;
  const vp = route.vantage_point;
  const positioned = Boolean(route.source_endpoint.place && route.destination_endpoint.place);
  const asOf = Object.values(meta.data_as_of).sort()[0];
  const roles = { source: 'A', origin: 'B', vantage: t`vantage`, transit: '' };

  const evidence =
    vp.level === 'S4'
      ? t`Common tail of paths to B, seen by ${String(vp.observed_by)} sessions`
      : t`Observed at peer AS${String(vp.peer_asn ?? '?')} on ${vp.collector ?? '—'}`;

  const substitution = route.source_endpoint.substitution;
  const aAsn = route.source_endpoint.effective.asn;
  const vantage = substitution?.vantage ? `AS${String(substitution.vantage.asn)}` : t`another network`;
  const banner = !substitution?.banner
    ? null
    : substitution.banner === 'common_tail_only'
      ? t`Only the common tail of paths to B is shown; the path from A is not claimed.`
      : aAsn
        ? t`Path shown from ${vantage}, not from A (AS${String(aAsn)}).`
        : t`Path shown from ${vantage}, not from A.`;

  const copyId = () => {
    void navigator.clipboard.writeText(route.route_id);
  };
  const place = (p: LogicalObserved['source_endpoint']['place']) => (p ? cityLabel(p.city, p.country_code) : '—');

  return (
    <article className={styles.card}>
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>
            <Trans>Logical path · AS level</Trans>
          </span>
          <span className={styles.chip}>{route.representativeness.level}</span>
        </div>
        <h2 className={styles.title}>{evidence}</h2>
      </div>

      {banner && (
        <div role="note" className={styles.banner}>
          {banner}
        </div>
      )}

      {hiddenSpeculative && (
        <div className={styles.speculative}>
          <strong>
            <Trans>A speculative hypothesis is hidden</Trans>
          </strong>
          {vp.level === 'S4' && (
            <p>
              <Trans>No session sees a path from A or its neighbours. Only the common tail of paths to B is known.</Trans>
            </p>
          )}
          {vp.level === 'S3' && (
            <p>
              <Trans>No session sees a path from A or its neighbours. This path belongs to another network in the same country.</Trans>
            </p>
          )}
          <button type="button" className={styles.secondary} onClick={onReveal}>
            <Trans>Show on map</Trans>
          </button>
        </div>
      )}

      <div className={styles.box}>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Confidence</Trans>
          </span>
          <Meter level={route.final_level} />
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Observation</Trans>
          </span>
          <span>{levelLabel(route.confidence.observation_level)}</span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Path from A?</Trans>
          </span>
          <span className={styles.right}>{i18n._(FROM_A[route.representativeness.level])}</span>
        </div>
      </div>

      <div>
        <div className={styles.subhead}>
          <Trans>Path: {nodes.length} networks</Trans>
        </div>
        <ol className={styles.path}>
          {nodes.map((node, i) => {
            const end = node.role === 'source' || node.role === 'origin';
            return (
              <li key={node.index} className={styles.pathRow}>
                <span className={end ? styles.numEnd : styles.num} style={end ? undefined : { background: slotColor(slot) }}>
                  {i + 1}
                </span>
                <Link to="/as/$asn" params={{ asn: String(node.asn) }} search={(prev) => prev} className={styles.inlineLink}>
                  AS{node.asn}
                </Link>
                <span className={styles.asName}>{shortAsName(node.name)}</span>
                <span className={styles.muted}>{[node.registration_cc, roles[node.role]].filter(Boolean).join(' · ')}</span>
              </li>
            );
          })}
        </ol>
        <p className={styles.small}>
          <Trans>Country: where the network is registered, not where traffic went.</Trans>
        </p>
        {!positioned && (
          <p className={styles.small}>
            <Trans>
              The path is not drawn on the map: an endpoint has no place (an AS or a prefix has no position, only an IP
              address does).
            </Trans>
          </p>
        )}
      </div>

      {route.confidence.basis.length > 0 && (
        <details className={styles.details}>
          <summary>
            <Trans>Why this level ({route.confidence.basis.length})</Trans>
          </summary>
          <ul>
            {route.confidence.basis.map((b) => {
              const text = BASIS_TEXT[b.code];
              return <li key={b.code}>{text ? i18n._(text) : b.code}</li>;
            })}
          </ul>
        </details>
      )}

      <dl className={styles.facts}>
        <dt>
          <Trans>Source</Trans>
        </dt>
        <dd>
          {meta.sources
            .filter((s) => s.id === 'ripe_ris' || s.id === 'routeviews')
            .map((s) => `${s.name} · ${s.license_code}`)
            .join(', ') || '—'}
        </dd>
        <dt>
          <Trans>Data as of</Trans>
        </dt>
        <dd>
          {asOf
            ? `${new Intl.DateTimeFormat(i18n.locale, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(asOf))} UTC`
            : '—'}
        </dd>
        <dt>
          <Trans>Dataset</Trans>
        </dt>
        <dd className={styles.mono}>
          <Trans>release {meta.dataset_version ?? '—'}</Trans>
        </dd>
        <dt>
          <Trans>A and B places</Trans>
        </dt>
        <dd>
          <Trans>
            {place(route.source_endpoint.place)} → {place(route.destination_endpoint.place)}, DB-IP geo-IP, not verified
          </Trans>
        </dd>
      </dl>

      <button
        type="button"
        className={styles.secondary}
        aria-pressed={compare.inSet}
        disabled={!compare.inSet && compare.full}
        title={!compare.inSet && compare.full ? t`The comparison is full: remove a route first` : undefined}
        onClick={compare.onToggle}
      >
        {compare.inSet ? <Trans>In comparison ✓ (remove)</Trans> : <Trans>Add to comparison</Trans>}
      </button>
      <div className={styles.actions}>
        <button type="button" className={styles.secondary} onClick={onCopyLink}>
          <Trans>Copy link</Trans>
        </button>
        <button type="button" className={styles.secondary} onClick={copyId}>
          <Trans>Copy route ID</Trans>
        </button>
      </div>
    </article>
  );
}
