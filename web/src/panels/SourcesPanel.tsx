// «Источники и атрибуция» (09 §3.3, §14; 07 §11.14): все наборы данных с лицензией,
// атрибуцией, версией в работе и свежестью. Открывается в правой панели по /sources,
// карта и маршрут остаются на месте. Тексты источников приходят из API (английские), не HTML.
import { Trans, useLingui } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';
import type { ReactNode } from 'react';

import { problemMessage } from '../routes/format';
import { asOfLabel, cadenceLabel, statusLabel } from '../sources/format';
import { useSources, type SourceInfo } from '../sources/useSources';
import styles from './RoutePanel.module.css';
import own from './SourcesPanel.module.css';

function BackLink({ hasRoute }: { hasRoute: boolean }) {
  return (
    <Link to="/" search={(prev) => prev} className={styles.back}>
      {hasRoute ? <Trans>← Back to the route</Trans> : <Trans>← Close</Trans>}
    </Link>
  );
}

function External({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={own.link}>
      {children}
    </a>
  );
}

function SourceEntry({ source, names }: { source: SourceInfo; names: Map<string, string> }) {
  const { t } = useLingui();
  const chip = source.status === 'active' ? own.ok : own.warn;
  if (source.status === 'not_displayed') {
    return (
      <li className={styles.box}>
        <div className={own.head}>
          <span className={styles.mono}>{source.id}</span>
          <span className={[styles.chip, chip].join(' ')}>{statusLabel(source.status)}</span>
        </div>
      </li>
    );
  }
  return (
    <li className={styles.box}>
      <div className={own.head}>
        <h3 className={own.name}>{source.name}</h3>
        <span className={[styles.chip, chip].join(' ')}>{statusLabel(source.status)}</span>
      </div>
      {source.used_for && <p className={styles.small}>{source.used_for}</p>}
      <dl className={own.facts}>
        {source.license && (
          <>
            <dt>
              <Trans>License</Trans>
            </dt>
            <dd>
              <External href={source.license.url}>{source.license.name}</External>
              {source.license.share_alike && <span className={styles.muted}> · {t`share-alike`}</span>}
            </dd>
          </>
        )}
        {source.attribution && (
          <>
            <dt>
              <Trans>Attribution</Trans>
            </dt>
            <dd>
              {source.attribution.logo_url && (
                <img className={own.logo} src={source.attribution.logo_url} alt={t`${source.name ?? source.id} logo`} />
              )}
              <External href={source.attribution.url}>{source.attribution.text}</External>
              {source.license && !source.license.cite_required && (
                <span className={styles.muted}> · {t`not required`}</span>
              )}
              {source.attribution.notice && (
                // Обязательное описание источника дословно с его страницы условий (03 §9):
                // текст источника на английском, не переводится.
                <blockquote className={own.notice} lang="en">
                  {source.attribution.notice.split('\n').map((line) => (
                    <p key={line}>{line}</p>
                  ))}
                </blockquote>
              )}
            </dd>
          </>
        )}
        {source.derived_from.length > 0 && (
          <>
            <dt>
              <Trans>Built from</Trans>
            </dt>
            <dd>{source.derived_from.map((id) => names.get(id) ?? id).join(', ')}</dd>
          </>
        )}
        <dt>
          <Trans>Version</Trans>
        </dt>
        <dd className={styles.mono}>{source.dataset_version ?? '—'}</dd>
        <dt>
          <Trans>Data as of</Trans>
        </dt>
        <dd className={styles.mono}>{asOfLabel(source.data_as_of)}</dd>
        <dt>
          <Trans>Updates</Trans>
        </dt>
        <dd>{cadenceLabel(source.update_cadence)}</dd>
        {source.collectors.length > 0 && (
          <>
            <dt>
              <Trans>Collectors</Trans>
            </dt>
            <dd className={styles.mono}>{source.collectors.join(', ')}</dd>
          </>
        )}
      </dl>
    </li>
  );
}

export function SourcesPanel({ hasRoute }: { hasRoute: boolean }) {
  const sources = useSources();

  if (sources.isPending) {
    return (
      <div className={styles.intro} aria-busy="true">
        <BackLink hasRoute={hasRoute} />
        <p className={styles.muted}>
          <Trans>Loading…</Trans>
        </p>
      </div>
    );
  }
  if (sources.error) {
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <div role="alert" className={styles.banner}>
          {problemMessage(sources.error.problem)}
        </div>
      </div>
    );
  }
  const { items, meta } = sources.data;
  const names = new Map(items.map((s) => [s.id, s.name ?? s.id]));
  const external = items.filter((s) => s.kind !== 'derived');
  const derived = items.filter((s) => s.kind === 'derived');
  return (
    <article className={styles.card}>
      <BackLink hasRoute={hasRoute} />
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>
            <Trans>Data</Trans>
          </span>
        </div>
        <h2 className={styles.title}>
          <Trans>Sources and attribution</Trans>
        </h2>
        <p className={styles.small}>
          <Trans>
            NetScope uses only open datasets whose terms allow it. Every answer names its sources, and their attribution
            is shown next to the data. “Out of date” means the data is older than its refresh threshold.
          </Trans>
        </p>
      </div>

      <section>
        <div className={styles.subhead}>
          <Trans>External datasets</Trans>
        </div>
        <ul className={own.list}>
          {external.map((s) => (
            <SourceEntry key={s.id} source={s} names={names} />
          ))}
        </ul>
      </section>

      {derived.length > 0 && (
        <section>
          <div className={styles.subhead}>
            <Trans>Built by NetScope</Trans>
          </div>
          <ul className={own.list}>
            {derived.map((s) => (
              <SourceEntry key={s.id} source={s} names={names} />
            ))}
          </ul>
        </section>
      )}

      <dl className={styles.facts}>
        <dt>
          <Trans>Dataset</Trans>
        </dt>
        <dd className={styles.mono}>
          <Trans>release {meta.dataset_version ?? '—'}</Trans>
        </dd>
        <dt>
          <Trans>Map</Trans>
        </dt>
        <dd>
          <External href="https://maplibre.org">MapLibre GL JS</External>
        </dd>
      </dl>
    </article>
  );
}
