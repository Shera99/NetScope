// Сравнение маршрутов (09 §11): список маршрутов набора и три вкладки — метрики, различия
// (выровненные AS-цепочки), общее. Метрики и выравнивание считает backend (07 §9.6); здесь
// только отображение. Маршруты на карте рисует App в цветах слотов (номер = label_index).
import { Trans, useLingui } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';
import { useEffect, useState } from 'react';

import type { LogicalObserved, ProblemError } from '../api/client';
import { alignmentRows, asNames, labelOf, percent } from '../compare/format';
import type { CompareData, CompareResult } from '../compare/useCompare';
import { slotColor } from '../routes/drawing';
import { levelLabel, problemMessage } from '../routes/format';
import own from './ComparePanel.module.css';
import styles from './RoutePanel.module.css';

type Tab = 'metrics' | 'diff' | 'shared';

interface Props {
  ids: string[];
  routes: (LogicalObserved | undefined)[];
  query: { data?: CompareResult; error: ProblemError | null; isPending: boolean };
  hasRoute: boolean;
  onRemove: (routeId: string) => void;
  onReplace: (ids: string[]) => void;
}

function Badge({ label }: { label: number }) {
  return (
    <span className={styles.slot} style={{ background: slotColor(label - 1) }}>
      {label}
    </span>
  );
}

function BackLink({ hasRoute }: { hasRoute: boolean }) {
  return (
    <Link to="/" search={(prev) => prev} className={styles.back}>
      {hasRoute ? <Trans>← Back to the route</Trans> : <Trans>← Close</Trans>}
    </Link>
  );
}

function AsLabel({ asn, names }: { asn: number; names: Map<number, string> }) {
  return (
    <>
      <Link to="/as/$asn" params={{ asn: String(asn) }} search={(prev) => prev} className={styles.inlineLink}>
        AS{asn}
      </Link>
      <span className={own.name}>{names.get(asn) ?? ''}</span>
    </>
  );
}

function utc(iso: string | null | undefined, locale: string): string {
  if (!iso) return '—';
  return `${new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(iso))} UTC`;
}

export function ComparePanel({ ids, routes, query, hasRoute, onRemove, onReplace }: Props) {
  const { t, i18n } = useLingui();
  const [tab, setTab] = useState<Tab>('metrics');
  const data = query.data?.data;

  // Идентификатор старого выпуска пересчитан сервером: в URL — новые id (09 §4.3).
  useEffect(() => {
    if (data?.routes.some((r) => r.superseded_route_id)) onReplace(data.routes.map((r) => r.route_id));
  }, [data, onReplace]);

  if (ids.length < 2) {
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <h2 className={styles.title}>
          <Trans>Compare routes</Trans>
        </h2>
        <p className={styles.muted}>
          <Trans>Add at least two routes: open a route and press “Add to comparison”.</Trans>
        </p>
      </div>
    );
  }
  if (query.isPending) {
    return (
      <div className={styles.intro} aria-busy="true">
        <BackLink hasRoute={hasRoute} />
        <p className={styles.muted}>
          <Trans>Comparing routes…</Trans>
        </p>
      </div>
    );
  }
  if (query.error || !data) {
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <div role="alert" className={styles.banner}>
          {query.error ? problemMessage(query.error.problem) : t`Comparison is unavailable.`}
        </div>
      </div>
    );
  }

  const names = asNames(routes);
  const byId = new Map(ids.map((id, i) => [id, routes[i]]));
  const observed = data.observed_window;
  const tabs: [Tab, string][] = [
    ['metrics', t`Metrics`],
    ['diff', t`Differences`],
    ['shared', t`Shared`],
  ];

  return (
    <article className={styles.card}>
      <BackLink hasRoute={hasRoute} />
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>
            <Trans>Comparison · AS level</Trans>
          </span>
        </div>
        <h2 className={styles.title}>
          <Trans>{data.routes.length} routes</Trans>
        </h2>
        <p className={styles.small}>
          {observed.from === observed.to ? (
            <Trans>Observed {utc(observed.from, i18n.locale)}</Trans>
          ) : (
            <Trans>
              Observed {utc(observed.from, i18n.locale)} – {utc(observed.to, i18n.locale)}
            </Trans>
          )}
        </p>
      </div>

      {data.warnings.map((w) => (
        <div key={w.reason_code} role="status" className={styles.banner}>
          <Trans>
            The routes were observed {String(w.span_hours ?? '')} h apart: paths may have changed in between. The
            comparison is still shown.
          </Trans>
        </div>
      ))}

      <ul className={own.routes}>
        {data.routes.map((r) => {
          const route = byId.get(r.route_id);
          return (
            <li key={r.route_id} className={own.routeRow}>
              <Badge label={r.label_index} />
              <span className={own.pair}>
                {route ? `${route.source_endpoint.requested} → ${route.destination_endpoint.requested}` : '…'}
              </span>
              <span className={styles.itemLevel}>{route ? levelLabel(route.final_level) : ''}</span>
              <button
                type="button"
                className={own.remove}
                aria-label={t`Remove route ${String(r.label_index)} from comparison`}
                onClick={() => { onRemove(r.route_id); }}
              >
                ×
              </button>
            </li>
          );
        })}
      </ul>

      <div role="tablist" aria-label={t`Comparison views`} className={own.tabs}>
        {tabs.map(([id, label]) => (
          <button
            key={id}
            id={`cmp-tab-${id}`}
            type="button"
            role="tab"
            aria-selected={tab === id}
            aria-controls={`cmp-panel-${id}`}
            className={tab === id ? own.tabActive : own.tab}
            onClick={() => { setTab(id); }}
          >
            {label}
          </button>
        ))}
      </div>

      <section id={`cmp-panel-${tab}`} role="tabpanel" aria-labelledby={`cmp-tab-${tab}`}>
        {tab === 'metrics' && <Metrics data={data} byId={byId} />}
        {tab === 'diff' && <Differences data={data} names={names} />}
        {tab === 'shared' && <Shared data={data} names={names} />}
      </section>

      <dl className={styles.facts}>
        <dt>
          <Trans>Sources</Trans>
        </dt>
        <dd>{query.data?.meta.sources.map((s) => s.name).join(', ') || '—'}</dd>
        <dt>
          <Trans>Dataset</Trans>
        </dt>
        <dd className={styles.mono}>
          <Trans>release {query.data?.meta.dataset_version ?? '—'}</Trans>
        </dd>
      </dl>
    </article>
  );
}

function Metrics({ data, byId }: { data: CompareData; byId: Map<string, LogicalObserved | undefined> }) {
  const { t } = useLingui();
  const metrics = new Map(data.metrics.map((m) => [m.route_id, m]));
  return (
    <>
      <div className={own.tableWrap}>
        <table className={own.table}>
          <thead>
            <tr>
              <th scope="col">
                <Trans>Route</Trans>
              </th>
              <th scope="col">
                <Trans>Networks</Trans>
              </th>
              <th scope="col">
                <Trans>RTT lower bound</Trans>
              </th>
              <th scope="col">
                <Trans>Confidence</Trans>
              </th>
            </tr>
          </thead>
          <tbody>
            {data.routes.map((r) => {
              const m = metrics.get(r.route_id);
              const route = byId.get(r.route_id);
              return (
                <tr key={r.route_id}>
                  <th scope="row">
                    <Badge label={r.label_index} />
                  </th>
                  <td>{m?.as_count ?? '—'}</td>
                  <td title={m?.rtt_lb_ms == null ? t`A or B has no place (an AS number or an address without a city)` : undefined}>
                    {m?.rtt_lb_ms == null ? '—' : `≥ ${String(m.rtt_lb_ms)} ms`}
                  </td>
                  <td>{route ? levelLabel(route.final_level) : '—'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className={styles.small}>
        <Trans>
          RTT lower bound: distance between the places of A and B at two thirds of the speed of light — an estimate from
          below, not a measurement; places are by geo-IP. Hop count, measured RTT and reachability come with traceroute
          measurements.
        </Trans>
      </p>
    </>
  );
}

function Differences({ data, names }: { data: CompareData; names: Map<number, string> }) {
  const reference = data.routes[0]?.route_id;
  const pairs = data.pairs.filter((p) => p.a === reference);
  return (
    <div className={own.pairs}>
      {pairs.map((p) => {
        const left = labelOf(data, p.a);
        const right = labelOf(data, p.b);
        const div = p.alignment.divergence_point;
        const conv = p.alignment.convergence_point;
        return (
          <section key={p.b} className={own.pairBlock}>
            <div className={own.pairHead}>
              <Badge label={left} />
              <span className={styles.muted}>vs</span>
              <Badge label={right} />
              <span className={own.pairStats}>
                <Trans>
                  same order {percent(p.similarity.lcs)} · shared networks {percent(p.similarity.jaccard)}
                </Trans>
              </span>
            </div>
            {(div !== null || conv !== null) && (
              <p className={styles.small}>
                {div !== null && <Trans>Paths split after AS{div}. </Trans>}
                {conv !== null && <Trans>They join again at AS{conv}.</Trans>}
              </p>
            )}
            <ol className={own.alignment} aria-label={`${String(left)} vs ${String(right)}`}>
              {alignmentRows(p.alignment.ops).map((row, i) => (
                <li key={i} className={row.match ? own.rowMatch : own.row}>
                  <span className={own.cell}>{row.left !== null && <AsLabel asn={row.left} names={names} />}</span>
                  <span className={own.mark} aria-hidden="true">
                    {row.match ? '=' : row.left !== null ? '◂' : '▸'}
                  </span>
                  <span className={own.cell}>{row.right !== null && <AsLabel asn={row.right} names={names} />}</span>
                </li>
              ))}
            </ol>
          </section>
        );
      })}
      <p className={styles.small}>
        <Trans>
          Networks in order, without AS prepending. “=” — in both paths; ◂ only in the left one, ▸ only in the right one.
          A shared network does not mean a shared router or city.
        </Trans>
      </p>
    </div>
  );
}

function Shared({ data, names }: { data: CompareData; names: Map<number, string> }) {
  const all = data.shared.as;
  return (
    <div className={own.pairs}>
      <section>
        <div className={styles.subhead}>
          <Trans>In all routes ({all.length})</Trans>
        </div>
        {all.length === 0 ? (
          <p className={styles.muted}>
            <Trans>No network is shared by all routes.</Trans>
          </p>
        ) : (
          <ol className={styles.path}>
            {all.map((asn) => (
              <li key={asn} className={styles.pathRow}>
                <AsLabel asn={asn} names={names} />
              </li>
            ))}
          </ol>
        )}
      </section>
      {data.shared.as_partial.length > 0 && (
        <section>
          <div className={styles.subhead}>
            <Trans>In some routes</Trans>
          </div>
          <ol className={styles.path}>
            {data.shared.as_partial.map((s) => (
              <li key={s.asn} className={styles.pathRow}>
                <AsLabel asn={s.asn} names={names} />
                <span className={own.badges}>
                  {s.route_ids.map((id) => (
                    <Badge key={id} label={labelOf(data, id)} />
                  ))}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
      <p className={styles.small}>
        <Trans>Exchange points and cities are compared only between measured routes.</Trans>
      </p>
    </div>
  );
}
