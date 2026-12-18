// Политика приватности (11 §12, 17 §4 D-31): открывается в правой панели по /privacy.
// Текст описывает то, что система делает на самом деле. Меняется обработка данных (логи,
// мониторинг, провайдер, вход) — в том же изменении меняются текст и POLICY_UPDATED.
// Имя оператора и адрес — переменные сборки (.env.prod): в репозитории их нет.
import { Trans } from '@lingui/react/macro';
import { Link } from '@tanstack/react-router';
import type { ReactNode } from 'react';

import styles from './RoutePanel.module.css';
import own from './PrivacyPanel.module.css';

/** Дата последнего изменения текста политики. */
export const POLICY_UPDATED = '2026-12-19';

export interface Operator {
  name: string;
  email: string;
}

/** Оператор из переменных сборки; не заданы (локальная сборка) — null. */
export function operatorFromEnv(env: Pick<ImportMetaEnv, 'VITE_OPERATOR_NAME' | 'VITE_PRIVACY_EMAIL'>): Operator | null {
  const name = env.VITE_OPERATOR_NAME?.trim();
  const email = env.VITE_PRIVACY_EMAIL?.trim();
  return name && email ? { name, email } : null;
}

function Section({ title, children }: { title: ReactNode; children: ReactNode }) {
  return (
    <section className={own.section}>
      <h3 className={own.heading}>{title}</h3>
      {children}
    </section>
  );
}

function External({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={own.link}>
      {children}
    </a>
  );
}

interface Props {
  hasRoute: boolean;
  operator?: Operator | null;
}

export function PrivacyPanel({ hasRoute, operator = operatorFromEnv(import.meta.env) }: Props) {
  return (
    <article className={styles.card}>
      <Link to="/" search={(prev) => prev} className={styles.back}>
        {hasRoute ? <Trans>← Back to the route</Trans> : <Trans>← Close</Trans>}
      </Link>
      <div className={styles.cardHead}>
        <h2 className={styles.title}>
          <Trans>Privacy policy</Trans>
        </h2>
        <p className={styles.small}>
          <Trans>Last updated: {POLICY_UPDATED}</Trans>
        </p>
      </div>

      <div className={own.text}>
        <p>
          <Trans>
            NetScope has no accounts, no advertising and no analytics. We do not build profiles of visitors and do not
            sell data. The site still has to process your IP address to deliver pages to you; this policy explains how.
          </Trans>
        </p>

        <Section title={<Trans>Who is responsible</Trans>}>
          {operator ? (
            <p>
              <Trans>
                NetScope is a non-commercial project run by a private individual: {operator.name}. Contact for any
                question about your data:
              </Trans>{' '}
              <a href={`mailto:${operator.email}`} className={own.link}>
                {operator.email}
              </a>
            </p>
          ) : (
            <p role="note" className={styles.banner}>
              <Trans>The operator is not configured in this build. It must not be published.</Trans>
            </p>
          )}
        </Section>

        <Section title={<Trans>Your IP address</Trans>}>
          <p>
            <Trans>
              All traffic to the site passes through Cloudflare, which sees your IP address, the address of the page you
              request and technical details of your browser. It uses them to deliver the site and to block attacks and
              excessive requests.
            </Trans>
          </p>
          <p>
            <Trans>
              Our own server does not record your IP address or browser details in its request logs, database or
              backups.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Addresses and networks you look up</Trans>}>
          <p>
            <Trans>
              The IP addresses, prefixes, networks and cities you enter are sent to our server to build the answer. We
              do not keep a history of searches. The answer is computed from data we already hold: nothing is sent to
              the addresses you enter, and they are not passed to the suppliers of our data.
            </Trans>
          </p>
          <p>
            <Trans>
              What you enter becomes part of the page address, so it stays in your browser history and in any link you
              share. If you look up your own IP address, anyone who gets the link will see it. Cloudflare may keep a
              copy of an answer for a short time to serve it faster; the copy is not linked to you.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Server logs</Trans>}>
          <p>
            <Trans>
              For each request we log the time, the type of page or API method, the result code and the duration, without
              the IP address or the values you entered. If something fails, a technical error entry may contain the
              requested address, including those values. Logs are limited in size, and new entries replace the oldest
              ones.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Cookies and browser storage</Trans>}>
          <p>
            <Trans>
              NetScope sets no cookies. If you choose a language through a link, the choice is saved in your browser’s
              local storage; you can delete it in the browser settings. If Cloudflare suspects an attack, it may set its
              own strictly technical cookie to tell people from bots.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Who else processes data</Trans>}>
          <ul className={own.list}>
            <li>
              <Trans>
                Cloudflare — delivery and protection of the site, storage of map files and encrypted database backups.
                It may process data in the United States and other countries under the EU–U.S. Data Privacy Framework and
                standard contractual clauses.
              </Trans>{' '}
              <External href="https://www.cloudflare.com/privacypolicy/">
                <Trans>Cloudflare privacy policy</Trans>
              </External>
            </li>
            <li>
              <Trans>Hetzner — hosting of our server.</Trans>{' '}
              <External href="https://www.hetzner.com/legal/privacy-policy/">
                <Trans>Hetzner privacy policy</Trans>
              </External>
            </li>
            <li>
              <Trans>
                Only if you open the API documentation (/v1/docs, /v1/redoc): your browser loads scripts, fonts and icons
                from jsDelivr, Google Fonts, FastAPI and Redocly, and these services see your IP address. The map and the
                rest of the site load nothing from other companies’ servers except Cloudflare.
              </Trans>
            </li>
          </ul>
          <p>
            <Trans>Links to data sources lead to other sites with their own privacy policies.</Trans>
          </p>
        </Section>

        <Section title={<Trans>Why we are allowed to do this</Trans>}>
          <p>
            <Trans>
              The legal basis is our legitimate interest in running the site and keeping it secure (Article 6(1)(f) of
              the GDPR). Without processing your IP address the site cannot be delivered to you.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>If you write to us</Trans>}>
          <p>
            <Trans>
              We use your email address and message only to answer you and delete the correspondence no later than 12
              months after the last message. Email providers on both sides also process it.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Your rights</Trans>}>
          <p>
            <Trans>
              Depending on where you live, you can ask for access to your data, its correction or deletion, a limit on
              its processing, and you can object to it. Write to the address above; we answer within one month. We
              usually hold nothing that would let us recognise you, so we may need details from you to find anything. You
              can also complain to the data protection authority of your country.
            </Trans>
          </p>
        </Section>

        <Section title={<Trans>Data about networks</Trans>}>
          <p>
            <Trans>
              Routes, network names and approximate locations come from public datasets about internet infrastructure,
              listed in Sources and attribution. The location of an IP address is an estimate, usually a city, and does
              not identify a person.
            </Trans>{' '}
            <Link to="/sources" search={(prev) => prev} className={own.link}>
              <Trans>Sources and attribution</Trans>
            </Link>
          </p>
        </Section>

        <Section title={<Trans>Changes</Trans>}>
          <p>
            <Trans>
              If the way we process data changes, we update this page and the date at the top before the change takes
              effect.
            </Trans>
          </p>
        </Section>
      </div>
    </article>
  );
}
