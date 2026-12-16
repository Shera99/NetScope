// Inspector (09 §10.1): карточки AS, префикса и IP в правой панели. Карта и маршрут
// остаются на месте; «← Back to the route» возвращает к ним с теми же параметрами.
import { Trans, useLingui } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';
import { useState } from 'react';

import { useAddressCard, useAsCard, useAsNeighbors, useAsPrefixes } from '../cards/useCards';
import { cityLabel, problemMessage, shortAsName } from '../routes/format';
import { type AttributionItem, attributionKey, uniqueAttribution } from './attribution';
import styles from './RoutePanel.module.css';

/** Источники значений карточки — ссылками: атрибуция обязательна рядом с результатом
 *  (DB-IP — ссылка на db-ip.com, RIS и RouteViews — на карточках AS и префикса; 03 §9). */
function SourceLinks({ items }: { items: readonly AttributionItem[] }) {
  const list = uniqueAttribution(items);
  if (list.length === 0) return <>—</>;
  return (
    <>
      {list.map((a, i) => (
        <span key={attributionKey(a)}>
          {i > 0 && ', '}
          <a href={a.url} target="_blank" rel="noopener noreferrer">
            {a.text}
          </a>
        </span>
      ))}
    </>
  );
}

interface Common {
  /** Открыт ли маршрут (есть A и B или ссылка на маршрут) — тогда «назад к маршруту». */
  hasRoute: boolean;
  onUseAsA: (value: string) => void;
  onRouteTo: (value: string) => void;
}

function BackLink({ hasRoute }: { hasRoute: boolean }) {
  return (
    <Link to="/" search={(prev) => prev} className={styles.back}>
      {hasRoute ? <Trans>← Back to the route</Trans> : <Trans>← Close</Trans>}
    </Link>
  );
}

function AsLink({ asn }: { asn: number }) {
  return (
    <Link to="/as/$asn" params={{ asn: String(asn) }} search={(prev) => prev} className={styles.inlineLink}>
      AS{asn}
    </Link>
  );
}

const PAGE = 10;

export function AsCardPanel({ asn, hasRoute, onUseAsA }: Common & { asn: number }) {
  const { t } = useLingui();
  const card = useAsCard(asn);
  const [neighborLimit, setNeighborLimit] = useState(PAGE);
  const [prefixLimit, setPrefixLimit] = useState(PAGE);
  const neighbors = useAsNeighbors(asn, neighborLimit);
  const prefixes = useAsPrefixes(asn, prefixLimit);

  if (card.isPending) {
    return (
      <div className={styles.intro} aria-busy="true">
        <BackLink hasRoute={hasRoute} />
        <p className={styles.muted}>
          <Trans>Loading…</Trans>
        </p>
      </div>
    );
  }
  if (card.error) {
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <div role="alert" className={styles.banner}>
          {card.error.problem.code === 'NOT_FOUND' ? t`AS${String(asn)} is not observed in our data.` : problemMessage(card.error.problem)}
        </div>
      </div>
    );
  }
  const c = card.data.data;
  const role = c.observed_role;
  const vis = c.visibility;
  return (
    <article className={styles.card}>
      <BackLink hasRoute={hasRoute} />
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>
            <Trans>Autonomous system</Trans>
          </span>
          {c.country && <span className={styles.chip}>{c.country}</span>}
        </div>
        <h2 className={styles.title}>
          AS{c.asn} · {shortAsName(c.name?.value) || t`Unknown name`}
        </h2>
        {c.name && <p className={styles.small}>{c.name.value}</p>}
      </div>

      <div className={styles.box}>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Role in paths</Trans>
          </span>
          <span className={styles.right}>
            {role.is_stub === null ? '—' : role.is_stub ? t`Stub: never seen as transit` : t`Transit network`}
          </span>
        </div>
        {role.transit_degree !== null && (
          <div className={styles.row}>
            <span className={styles.muted}>
              <Trans>Transit degree</Trans>
            </span>
            <span>{role.transit_degree}</span>
          </div>
        )}
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Visibility</Trans>
          </span>
          <span className={styles.right}>
            {vis.peers_seen !== null && vis.peers_total !== null
              ? t`Prefixes seen by up to ${String(vis.peers_seen)} of ${String(vis.peers_total)} sessions`
              : '—'}
          </span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Neighbors · prefixes</Trans>
          </span>
          <span>
            {c.counts.neighbors} · {c.counts.prefixes_v4} IPv4 · {c.counts.prefixes_v6} IPv6
          </span>
        </div>
      </div>

      <div className={styles.actions}>
        <button type="button" className={styles.secondary} onClick={() => { onUseAsA(`AS${String(c.asn)}`); }}>
          <Trans>Use as A</Trans>
        </button>
      </div>

      <section>
        <div className={styles.subhead}>
          <Trans>Neighbors</Trans>
        </div>
        <ol className={styles.path}>
          {(neighbors.data?.items ?? []).map((n) => (
            <li key={n.asn} className={styles.pathRow}>
              <AsLink asn={n.asn} />
              <span className={styles.asName}>{shortAsName(n.name)}</span>
              {n.upstream_candidate && <span className={styles.chip} title={t`Seen closer to the vantage point at least once`}>{t`upstream?`}</span>}
              <span className={styles.muted}>{[n.registration_cc, `${String(n.seen_at_peers)}×`].filter(Boolean).join(' · ')}</span>
            </li>
          ))}
        </ol>
        {neighbors.data?.hasMore && (
          <button type="button" className={styles.more} onClick={() => { setNeighborLimit((l) => Math.min(100, l + 20)); }} disabled={neighborLimit >= 100}>
            <Trans>Show more</Trans>
          </button>
        )}
        <p className={styles.small}>
          <Trans>
            Observed adjacency only: provider and customer relationships are not published yet. “×” — sessions that see
            the link.
          </Trans>
        </p>
      </section>

      <section>
        <div className={styles.subhead}>
          <Trans>Announced prefixes</Trans>
        </div>
        <ol className={styles.path}>
          {(prefixes.data?.items ?? []).map((p) => {
            const [ip = '', len = ''] = p.prefix.split('/');
            return (
              <li key={p.prefix} className={styles.pathRow}>
                <Link to="/prefix/$ip/$len" params={{ ip, len }} search={(prev) => prev} className={styles.inlineLink}>
                  {p.prefix}
                </Link>
                <span className={styles.asName} />
                <span className={styles.muted}>{`${String(p.peers_seen)}×`}</span>
              </li>
            );
          })}
        </ol>
        {prefixes.data?.hasMore && (
          <button type="button" className={styles.more} onClick={() => { setPrefixLimit((l) => Math.min(100, l + 20)); }} disabled={prefixLimit >= 100}>
            <Trans>Show more</Trans>
          </button>
        )}
      </section>

      <dl className={styles.facts}>
        <dt>
          <Trans>Sources</Trans>
        </dt>
        <dd>
          <SourceLinks items={card.data.meta.attribution} />
        </dd>
        <dt>
          <Trans>Dataset</Trans>
        </dt>
        <dd className={styles.mono}>
          <Trans>release {card.data.meta.dataset_version ?? '—'}</Trans>
        </dd>
      </dl>
    </article>
  );
}

export function AddressCardPanel({ ip, len, hasRoute, onUseAsA, onRouteTo }: Common & { ip: string; len: string | null }) {
  const { t } = useLingui();
  const card = useAddressCard(ip, len);
  const query = len === null ? ip : `${ip}/${len}`;

  if (card.isPending) {
    return (
      <div className={styles.intro} aria-busy="true">
        <BackLink hasRoute={hasRoute} />
        <p className={styles.muted}>
          <Trans>Loading…</Trans>
        </p>
      </div>
    );
  }
  if (card.error) {
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <div role="alert" className={styles.banner}>
          {problemMessage(card.error.problem)}
        </div>
      </div>
    );
  }
  const c = card.data.data;
  const matched = c.matched_prefix;
  const [mIp = '', mLen = ''] = matched?.split('/') ?? [];
  return (
    <article className={styles.card}>
      <BackLink hasRoute={hasRoute} />
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>{len === null ? <Trans>IP address</Trans> : <Trans>Prefix</Trans>}</span>
        </div>
        <h2 className={[styles.title, styles.mono].filter(Boolean).join(' ')}>{c.query}</h2>
      </div>

      <div className={styles.box}>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Prefix in BGP</Trans>
          </span>
          <span className={styles.right}>
            {matched ? (
              c.match_type === 'exact' ? (
                <span className={styles.mono}>{matched}</span>
              ) : (
                <Link to="/prefix/$ip/$len" params={{ ip: mIp, len: mLen }} search={(prev) => prev} className={styles.inlineLink}>
                  {matched}
                </Link>
              )
            ) : (
              t`Not covered by our routing table`
            )}
          </span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Origin</Trans>
          </span>
          <span className={styles.right}>
            {c.origin_asns.length === 0
              ? '—'
              : c.origin_asns.map((o, i) => (
                  <span key={o.asn}>
                    {i > 0 && ', '}
                    <AsLink asn={o.asn} /> {shortAsName(o.name)}
                  </span>
                ))}
          </span>
        </div>
        {c.origin_asns.length > 1 && (
          <p className={styles.small}>
            <Trans>Several networks announce this prefix (MOAS).</Trans>
          </p>
        )}
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Visibility</Trans>
          </span>
          <span className={styles.right}>
            {c.visibility.peers_seen !== null && c.visibility.peers_total !== null
              ? t`Seen by ${String(c.visibility.peers_seen)} of ${String(c.visibility.peers_total)} sessions`
              : '—'}
          </span>
        </div>
        {c.geo && (
          <div className={styles.row}>
            <span className={styles.muted}>
              <Trans>Place</Trans>
            </span>
            <span className={styles.right}>
              <Trans>{cityLabel(c.geo.city, c.geo.country)} · geo-IP, not verified</Trans>
            </span>
          </div>
        )}
        {c.ixp && (
          <>
            <div className={styles.row}>
              <span className={styles.muted}>
                <Trans>Internet exchange</Trans>
              </span>
              <span className={styles.right}>
                {c.ixp.name} · <span className={styles.mono}>{c.ixp.lan_prefix}</span>
              </span>
            </div>
            {c.ixp.member_asn !== null && (
              <div className={styles.row}>
                <span className={styles.muted}>
                  {c.ixp.is_route_server ? <Trans>Route server of</Trans> : <Trans>Member network</Trans>}
                </span>
                <span className={styles.right}>
                  <AsLink asn={c.ixp.member_asn} /> · <Trans>from the IXP's IX-F export</Trans>
                </span>
              </div>
            )}
          </>
        )}
      </div>

      <div className={styles.actions}>
        <button type="button" className={styles.secondary} onClick={() => { onUseAsA(query); }}>
          <Trans>Use as A</Trans>
        </button>
        <button type="button" className={styles.secondary} onClick={() => { onRouteTo(query); }}>
          <Trans>Route to here (B)</Trans>
        </button>
      </div>

      <dl className={styles.facts}>
        <dt>
          <Trans>Sources</Trans>
        </dt>
        <dd>
          <SourceLinks items={card.data.meta.attribution} />
        </dd>
        <dt>
          <Trans>Dataset</Trans>
        </dt>
        <dd className={styles.mono}>
          <Trans>release {card.data.meta.dataset_version ?? '—'}</Trans>
        </dd>
      </dl>
    </article>
  );
}
