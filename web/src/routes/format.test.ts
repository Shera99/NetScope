import { describe, expect, it } from 'vitest';

import type { LogicalObserved, Problem } from '../api/client';
import { asChain, cityLabel, levelLabel, problemMessage, shortAsName, substitutionBanner } from './format';

// Минимальный путь S2 по образцу реального ответа GET /v1/routes (AS17117 → 8.8.8.8).
function route(banner: 'path_from_vantage_not_from_a' | 'common_tail_only' | null): LogicalObserved {
  const node = (index: number, asn: number) => ({
    index,
    asn,
    name: null,
    role: 'transit' as const,
    pos: null,
    geo_precision: 'none' as const,
    geo_source: null,
    anchor_kind: null,
    note: null,
  });
  return {
    path: { nodes: [node(0, 17117), node(1, 6939), node(2, 15169)], segments: [] },
    source_endpoint: {
      requested: 'AS17117',
      effective: { type: 'asn', asn: 17117, prefix: null, ip: null },
      resolution_method: 'asn',
      substitution: banner
        ? { level: 'S2', method: 'NEIGHBOR_VIEW', vantage: { type: 'asn', asn: 6939 }, banner }
        : null,
    },
    final_level: 'medium',
  } as unknown as LogicalObserved;
}

describe('format', () => {
  it('builds the AS chain', () => {
    expect(asChain(route(null))).toBe('AS17117 → AS6939 → AS15169');
  });

  it('capitalizes the level', () => {
    expect(levelLabel('speculative')).toBe('Speculative');
  });

  it('shows a substitution banner only when the path is not from A', () => {
    expect(substitutionBanner(route(null))).toBeNull();
    expect(substitutionBanner(route('path_from_vantage_not_from_a'))).toBe(
      'Path shown from AS6939, not from A.',
    );
    expect(substitutionBanner(route('common_tail_only'))).toMatch(/common tail/);
  });

  it('maps problem codes to messages without the server detail', () => {
    const problem = {
      type: 'https://netscope.example/problems/validation-error',
      title: 'Invalid request',
      status: 422,
      code: 'VALIDATION_ERROR',
      request_id: 'req_01',
      detail: 'server text',
      errors: [{ pointer: 'b', message: 'Field required', code: 'missing' }],
    } satisfies Problem;
    expect(problemMessage(problem)).toBe('Check the input: b');
  });
});

describe('labels', () => {
  it('drops the district from the city and adds the country', () => {
    expect(cityLabel('Moscow (Tsentralnyy administrativnyy okrug)', 'RU')).toBe('Moscow, RU');
    expect(cityLabel(null, 'JP')).toBe('JP');
    expect(cityLabel(null, null)).toBe('Unknown place');
  });

  it('shortens AS names', () => {
    expect(shortAsName('COGENT-174 - Cogent Communications, LLC')).toBe('Cogent Communications');
    expect(shortAsName('TRUENETWORK Truenetwork LLC')).toBe('Truenetwork');
    expect(shortAsName(null)).toBe('');
  });
});
