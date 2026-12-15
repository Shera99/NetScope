// Временная страница проверки API: вводим A и B, смотрим ответ GET /v1/routes.
// Настоящий экран маршрута (карта, панели) делается после утверждения дизайна
// (17, шаг 1 — вертикальные срезы). Стили здесь намеренно минимальные.
import { useState, type SubmitEvent } from 'react';

import type { LogicalObserved, RouteSetItem } from '../api/client';
import { asChain, levelLabel, problemMessage, substitutionBanner } from '../routes/format';
import { useRouteSet, type RouteSpec } from '../routes/useRouteSet';

const EXAMPLES: RouteSpec[] = [
  { a: '216.218.186.2', b: '193.0.14.129' },
  { a: 'AS17117', b: '8.8.8.8' },
  { a: '195.34.32.11', b: '8.8.8.8' },
  { a: '77.88.8.1', b: '1.1.1.1' },
];

export function App() {
  const [a, setA] = useState('AS17117');
  const [b, setB] = useState('8.8.8.8');
  const [spec, setSpec] = useState<RouteSpec | null>(null);
  const query = useRouteSet(spec);

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSpec({ a: a.trim(), b: b.trim() });
  };
  const pick = (next: RouteSpec) => {
    setA(next.a);
    setB(next.b);
    setSpec(next);
  };

  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 880, margin: '24px auto', padding: '0 16px' }}>
      <h1 style={{ fontSize: 22 }}>NetScope — API check</h1>
      <p style={{ color: '#4E5562' }}>
        Temporary page: shows the raw GET /v1/routes answer. The map and panels follow the approved design.
      </p>

      <form onSubmit={submit} style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <label>
          A <input value={a} onChange={(e) => { setA(e.target.value); }} />
        </label>
        <label>
          B <input value={b} onChange={(e) => { setB(e.target.value); }} />
        </label>
        <button type="submit">Show route</button>
      </form>
      <p>
        Examples:{' '}
        {EXAMPLES.map((example) => (
          <button key={`${example.a}-${example.b}`} type="button" onClick={() => { pick(example); }} style={{ marginRight: 6 }}>
            {example.a} → {example.b}
          </button>
        ))}
      </p>

      {query.isFetching && <p>Loading…</p>}

      {query.error && (
        <section role="alert" style={{ border: '1px solid #C9CFD7', borderRadius: 8, padding: 12 }}>
          <strong>{query.error.problem.code}</strong> — {problemMessage(query.error.problem)}
          {query.error.problem.candidates && (
            <p>
              {query.error.problem.candidates.map((c) => (
                <button key={c.asn} type="button" onClick={() => { pick({ a: `AS${String(c.asn)}`, b: spec?.b ?? b }); }} style={{ marginRight: 6 }}>
                  AS{c.asn}
                </button>
              ))}
            </p>
          )}
        </section>
      )}

      {query.data && (
        <section>
          {query.data.data.items.map((item, index) => (
            <Item key={item.route_id ?? index} item={item} />
          ))}
          <p style={{ fontSize: 12, color: '#4E5562' }}>
            Dataset {query.data.meta.dataset_version} ·{' '}
            {query.data.meta.attribution.map((ref) => (
              <a key={ref.source_id} href={ref.url} style={{ marginRight: 8 }}>
                {ref.text}
              </a>
            ))}
          </p>
          <details>
            <summary>Raw JSON</summary>
            <pre style={{ fontSize: 12, overflowX: 'auto' }}>{JSON.stringify(query.data, null, 2)}</pre>
          </details>
        </section>
      )}
    </main>
  );
}

function Item({ item }: { item: RouteSetItem }) {
  if (item.status !== 'ready' || !item.route) {
    return (
      <article style={{ borderTop: '1px solid #E1E5EA', padding: '12px 0' }}>
        <strong>Unavailable:</strong> {item.reason_code}
      </article>
    );
  }
  return <Route route={item.route} rank={item.rank} />;
}

function Route({ route, rank }: { route: LogicalObserved; rank: number | null }) {
  const banner = substitutionBanner(route);
  return (
    <article style={{ borderTop: '1px solid #E1E5EA', padding: '12px 0' }}>
      <div>
        #{rank} · {route.representativeness.level} · <strong>{levelLabel(route.final_level)}</strong> · observed at peer AS
        {route.vantage_point.peer_asn ?? '—'} ({route.vantage_point.collector ?? 'common tail'})
      </div>
      {banner && <p style={{ background: '#FFF4DB', padding: 8, borderRadius: 6 }}>{banner}</p>}
      <p style={{ fontFamily: 'ui-monospace, monospace' }}>{asChain(route)}</p>
      <ol>
        {route.path.nodes.map((node) => (
          <li key={node.index}>
            AS{node.asn} {node.name ?? ''} — {node.role}
            {node.pos && ` · ${node.pos.lat.toFixed(2)}, ${node.pos.lon.toFixed(2)} (geo-IP, not verified)`}
          </li>
        ))}
      </ol>
      <p style={{ fontSize: 12, color: '#4E5562' }}>
        Basis: {route.confidence.basis.map((x) => x.code).join(', ') || '—'} · prefix {route.dst_prefix_matched}
      </p>
    </article>
  );
}
