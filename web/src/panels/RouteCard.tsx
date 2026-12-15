// Карточка логического маршрута (09 §7.3): класс доказательства, подстановка,
// достоверность и репрезентативность, сети пути по порядку, основания, происхождение.
import type { LogicalObserved, Meta } from '../api/client';
import { slotColor } from '../routes/drawing';
import { cityLabel, levelLabel, shortAsName } from '../routes/format';
import styles from './RoutePanel.module.css';

const BASIS_TEXT: Record<string, string> = {
  CAVEAT_HOT_POTATO: 'Hot-potato routing: networks hand traffic off at the nearest exit, so the return path B→A may differ.',
  CAVEAT_SAME_AS_ENDPOINTS: 'A and B are in the same network: there is no path between networks.',
  DST_PREFIX_MOAS: "B's prefix is announced by several networks (MOAS).",
  AS_SET_PRESENT: 'The path contains an AS_SET: the order inside it is unknown.',
  POISONING_SUSPECT: 'The path looks like it may contain AS path poisoning.',
  DATA_AGE: 'The data is older than 10 hours.',
};

const FROM_A: Record<LogicalObserved['representativeness']['level'], string> = {
  S0: "Yes — A's own BGP session (S0)",
  S1: "Yes — observed from A's network (S1)",
  S2: "Partly — via A's neighbour; A's choice not seen (S2)",
  S3: 'No — substituted by a session in the same country (S3)',
  S4: 'No — only the common tail of paths to B (S4)',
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

function evidence(route: LogicalObserved): string {
  const vp = route.vantage_point;
  if (vp.level === 'S4') return `Common tail of paths to B, seen by ${String(vp.observed_by)} sessions`;
  return `Observed at peer AS${String(vp.peer_asn ?? '?')} on ${vp.collector ?? '—'}`;
}

function banner(route: LogicalObserved): string | null {
  const s = route.source_endpoint.substitution;
  if (!s?.banner) return null;
  const a = route.source_endpoint.effective.asn;
  if (s.banner === 'common_tail_only') {
    return 'Only the common tail of paths to B is shown; the path from A is not claimed.';
  }
  const vantage = s.vantage ? `AS${String(s.vantage.asn)}` : 'another network';
  return `Path shown from ${vantage}, not from A${a ? ` (AS${String(a)})` : ''}.`;
}

interface Props {
  route: LogicalObserved;
  slot: number;
  meta: Meta;
  hiddenSpeculative: boolean;
  onReveal: () => void;
}

export function RouteCard({ route, slot, meta, hiddenSpeculative, onReveal }: Props) {
  const nodes = route.path.nodes;
  const note = banner(route);
  const positioned = Boolean(route.source_endpoint.place && route.destination_endpoint.place);
  const asOf = Object.values(meta.data_as_of).sort()[0];
  const share = () => {
    void navigator.clipboard.writeText(window.location.href);
  };
  const copyId = () => {
    void navigator.clipboard.writeText(route.route_id);
  };

  return (
    <article className={styles.card}>
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>Logical path · AS level</span>
          <span className={styles.chip}>{route.representativeness.level}</span>
        </div>
        <h2 className={styles.title}>{evidence(route)}</h2>
      </div>

      {note && (
        <div role="note" className={styles.banner}>
          {note}
        </div>
      )}

      {hiddenSpeculative && (
        <div className={styles.speculative}>
          <strong>A speculative hypothesis is hidden</strong>
          <p>No session sees a path from A or its neighbours. Only the common tail of paths to B is known.</p>
          <button type="button" className={styles.secondary} onClick={onReveal}>
            Show on map
          </button>
        </div>
      )}

      <div className={styles.box}>
        <div className={styles.row}>
          <span className={styles.muted}>Confidence</span>
          <Meter level={route.final_level} />
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>Observation</span>
          <span>{levelLabel(route.confidence.observation_level)}</span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>Path from A?</span>
          <span className={styles.right}>{FROM_A[route.representativeness.level]}</span>
        </div>
      </div>

      <div>
        <div className={styles.subhead}>
          Path: {nodes.length} {nodes.length === 1 ? 'network' : 'networks'}
        </div>
        <ol className={styles.path}>
          {nodes.map((node, i) => {
            const end = node.role === 'source' || node.role === 'origin';
            const role = { source: 'A', origin: 'B', vantage: 'vantage', transit: '' }[node.role];
            return (
              <li key={node.index} className={styles.pathRow}>
                <span
                  className={end ? styles.numEnd : styles.num}
                  style={end ? undefined : { background: slotColor(slot) }}
                >
                  {i + 1}
                </span>
                <span className={styles.mono}>AS{node.asn}</span>
                <span className={styles.asName}>{shortAsName(node.name)}</span>
                <span className={styles.muted}>{[node.registration_cc, role].filter(Boolean).join(' · ')}</span>
              </li>
            );
          })}
        </ol>
        <p className={styles.small}>Country: where the network is registered, not where traffic went.</p>
        {!positioned && (
          <p className={styles.small}>
            The path is not drawn on the map: an endpoint has no place (an AS or a prefix has no position, only an
            IP address does).
          </p>
        )}
      </div>

      {route.confidence.basis.length > 0 && (
        <details className={styles.details}>
          <summary>Why this level ({route.confidence.basis.length})</summary>
          <ul>
            {route.confidence.basis.map((b) => (
              <li key={b.code}>{BASIS_TEXT[b.code] ?? b.code}</li>
            ))}
          </ul>
        </details>
      )}

      <dl className={styles.facts}>
        <dt>Source</dt>
        <dd>{meta.sources.filter((s) => s.id === 'ripe_ris' || s.id === 'routeviews').map((s) => `${s.name} · ${s.license_code}`).join(', ') || '—'}</dd>
        <dt>Data as of</dt>
        <dd>{asOf ? new Date(asOf).toUTCString().replace(':00 GMT', ' UTC') : '—'}</dd>
        <dt>Dataset</dt>
        <dd className={styles.mono}>release {meta.dataset_version ?? '—'}</dd>
        <dt>A and B places</dt>
        <dd>
          {route.source_endpoint.place
            ? cityLabel(route.source_endpoint.place.city, route.source_endpoint.place.country_code)
            : '—'}{' '}
          →{' '}
          {route.destination_endpoint.place
            ? cityLabel(route.destination_endpoint.place.city, route.destination_endpoint.place.country_code)
            : '—'}
          , DB-IP geo-IP, not verified
        </dd>
      </dl>

      <div className={styles.actions}>
        <button type="button" className={styles.secondary} onClick={share}>
          Copy link
        </button>
        <button type="button" className={styles.secondary} onClick={copyId}>
          Copy route ID
        </button>
      </div>
    </article>
  );
}
