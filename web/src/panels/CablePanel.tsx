// Карточка подводного кабеля: факты каталога NetScope и страницы, по которым они проверены.
// Запрос делает App: точки высадки нужны и карте, чтобы показать кабель целиком.
import { Trans, useLingui } from '@lingui/react/macro';

import type { ProblemError } from '../api/client';
import type { CableCard } from '../cards/useCable';
import type { CardResult } from '../cards/useCards';
import { problemMessage } from '../routes/format';
import { BackLink } from './BackLink';
import styles from './RoutePanel.module.css';

interface Props {
  query: { data?: CardResult<CableCard>; error: ProblemError | null; isPending: boolean };
  hasRoute: boolean;
}

const host = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
};

export function CablePanel({ query, hasRoute }: Props) {
  const { t, i18n } = useLingui();
  if (query.isPending) {
    return (
      <div className={styles.intro} aria-busy="true">
        <BackLink hasRoute={hasRoute} />
        <p className={styles.muted}>
          <Trans>Loading…</Trans>
        </p>
      </div>
    );
  }
  if (query.error || !query.data) {
    const problem = query.error?.problem;
    return (
      <div className={styles.intro}>
        <BackLink hasRoute={hasRoute} />
        <div role="alert" className={styles.banner}>
          {!problem || problem.code === 'NOT_FOUND' ? t`This cable is not in our catalogue.` : problemMessage(problem)}
        </div>
      </div>
    );
  }
  const c = query.data.data;
  const length = c.length_km === null ? '—' : new Intl.NumberFormat(i18n.locale, { style: 'unit', unit: 'kilometer' }).format(c.length_km);
  return (
    <article className={styles.card}>
      <BackLink hasRoute={hasRoute} />
      <div className={styles.cardHead}>
        <div className={styles.kicker}>
          <span>
            <Trans>Submarine cable</Trans>
          </span>
          {c.status === 'planned' && <span className={styles.chip}>{t`under construction`}</span>}
        </div>
        <h2 className={styles.title}>{c.name}</h2>
      </div>

      <div className={styles.box}>
        <div className={styles.row}>
          <span className={styles.muted}>{c.status === 'planned' ? <Trans>Planned for</Trans> : <Trans>In service since</Trans>}</span>
          <span>{c.rfs_year ?? '—'}</span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Length</Trans>
          </span>
          <span>{length}</span>
        </div>
        <div className={styles.row}>
          <span className={styles.muted}>
            <Trans>Owners</Trans>
          </span>
          <span className={styles.right}>{c.owners.join(', ') || '—'}</span>
        </div>
      </div>

      <section>
        <div className={styles.subhead}>
          <Trans>Landing points ({c.landings.length})</Trans>
        </div>
        {!c.landings_confirmed && (
          <p role="note" className={styles.small}>
            <Trans>
              Landing towns are not fully confirmed: for some, sources give only the country or indirect evidence.
            </Trans>
          </p>
        )}
        <ol className={styles.path}>
          {c.landings.map((x) => (
            <li key={`${x.name}|${x.country}`} className={styles.pathRow}>
              <span className={styles.asName}>{x.name}</span>
              <span className={styles.muted}>{x.country}</span>
            </li>
          ))}
        </ol>
      </section>

      <p className={styles.small}>
        <Trans>
          The line on the map is schematic: it joins the landing points by sea and is not the real route. Which cable
          carries the traffic of a route is not known.
        </Trans>
      </p>

      <dl className={styles.facts}>
        <dt>
          <Trans>Facts checked at</Trans>
        </dt>
        <dd>
          {c.references.map((url, i) => (
            <span key={url}>
              {i > 0 && ', '}
              <a href={url} target="_blank" rel="noopener noreferrer">
                {host(url)}
              </a>
            </span>
          ))}
        </dd>
        <dt>
          <Trans>Positions</Trans>
        </dt>
        <dd>
          <a href="https://www.geonames.org/" target="_blank" rel="noopener noreferrer">
            GeoNames
          </a>
          <span className={styles.muted}> · {t`nearest town where the landing place is not in it`}</span>
        </dd>
      </dl>
    </article>
  );
}
