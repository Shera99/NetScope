import { describe, expect, it } from 'vitest';

import type { LogicalObserved } from '../api/client';
import { buildDrawing, stopFractions } from './drawing';
import { bowedArc } from './geometry';

type Role = 'source' | 'vantage' | 'transit' | 'origin';
type Kind = 'schematic' | 'attachment';

// Путь по образцу реального ответа GET /v1/routes: 80.81.192.1 → 133.242.0.1, S1, 5 сетей.
function route(roles: Role[], opts: { level?: string; segments?: Kind[]; placed?: boolean } = {}): LogicalObserved {
  const asns = [8551, 174, 2497, 9370, 7684];
  const placed = opts.placed ?? true;
  return {
    route_id: 'r1.test.13',
    final_level: 'high',
    representativeness: { level: opts.level ?? 'S1', substituted_from: null, cap: 'high' },
    source_endpoint: {
      requested: '80.81.192.1',
      effective: { type: 'ip', asn: 8551, prefix: null, ip: '80.81.192.1' },
      resolution_method: 'lpm',
      substitution: null,
      place: placed
        ? { lon: 6.909, lat: 50.949, city: 'Cologne (Ehrenfeld)', country_code: 'DE', geo_source: 'dbip_lite', note: 'geo_ip_not_verified' }
        : null,
    },
    destination_endpoint: {
      requested: '133.242.0.1',
      effective: { type: 'ip', asn: 7684, prefix: '133.242.0.0/16', ip: '133.242.0.1' },
      resolution_method: 'lpm',
      substitution: null,
      place: { lon: 139.754, lat: 35.694, city: 'Chiyoda City', country_code: 'JP', geo_source: 'dbip_lite', note: 'geo_ip_not_verified' },
    },
    path: {
      nodes: roles.map((role, index) => ({
        index,
        asn: asns[index] ?? 64512 + index,
        name: 'COGENT-174 - Cogent Communications, LLC',
        registration_cc: 'US',
        role,
        pos: null,
        geo_precision: 'none',
        geo_source: null,
        anchor_kind: null,
        note: null,
      })),
      segments: (opts.segments ?? roles.slice(1).map(() => 'schematic' as const)).map((kind, i) => ({
        from: i,
        to: i + 1,
        geometry_kind: kind,
      })),
    },
  } as unknown as LogicalObserved;
}

const S1: Role[] = ['source', 'transit', 'transit', 'transit', 'origin'];
const S3: Role[] = ['vantage', 'transit', 'origin'];

describe('stopFractions', () => {
  it('spreads networks evenly from A to B when the path starts at A', () => {
    expect(stopFractions(route(S1))).toEqual({ stops: [0, 0.25, 0.5, 0.75, 1], connector: 0 });
  });

  it('leaves a connector from A when the path starts at a vantage (S3, S4)', () => {
    const { stops, connector } = stopFractions(route(S3, { level: 'S3' }));
    expect(connector).toBeCloseTo(1 / 3);
    expect(stops.at(-1)).toBe(1);
  });
});

describe('buildDrawing', () => {
  const arc = bowedArc([6.909, 50.949], [139.754, 35.694]);

  it('draws one logical line, pins for A and B and numbered transit stops', () => {
    const d = buildDrawing(route(S1), 0, arc);
    expect(d.lines.map((l) => l.style)).toEqual(['logical']);
    expect(d.markers.filter((m) => m.kind === 'stop').map((m) => m.number)).toEqual([2, 3, 4]);
    const a = d.markers.find((m) => m.kind === 'endpoint-a');
    expect(a?.title).toBe('1 · A · AS8551 · US');
    expect(a?.subtitle).toBe('Cologne, DE · geo-IP');
  });

  it('adds a substitution connector for S3', () => {
    const d = buildDrawing(route(S3, { level: 'S3' }), 1, arc);
    expect(d.lines.map((l) => l.style)).toEqual(['substitution', 'logical']);
    expect(d.markers.filter((m) => m.kind === 'stop').map((m) => m.number)).toEqual([1, 2]);
  });

  it('marks the S2 attachment segment', () => {
    const d = buildDrawing(route(['source', 'transit', 'origin'], { level: 'S2', segments: ['attachment', 'schematic'] }), 0, arc);
    expect(d.lines.map((l) => l.style)).toEqual(['attachment', 'logical']);
  });

  it('draws no line when an endpoint has no place', () => {
    const d = buildDrawing(route(S1, { placed: false }), 0, null);
    expect(d.lines).toEqual([]);
    expect(d.markers.map((m) => m.kind)).toEqual(['endpoint-b']);
  });
});
