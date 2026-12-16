import { describe, expect, it } from 'vitest';

import type { LogicalObserved } from '../api/client';
import { alignmentRows, asNames, percent } from './format';

describe('alignmentRows', () => {
  it('turns LCS operations into left/right rows', () => {
    expect(
      alignmentRows([
        ['match', 3356],
        ['gap_a', 1299],
        ['gap_b', 6939],
        ['match', 15169],
      ]),
    ).toEqual([
      { left: 3356, right: 3356, match: true },
      { left: 1299, right: null, match: false },
      { left: null, right: 6939, match: false },
      { left: 15169, right: 15169, match: true },
    ]);
  });
});

describe('asNames', () => {
  it('collects short AS names from route paths, first one wins', () => {
    const route = (nodes: { asn: number; name: string | null }[]) => ({ path: { nodes } }) as unknown as LogicalObserved;
    const names = asNames([
      route([{ asn: 3356, name: 'LEVEL3 - Level 3 Parent, LLC' }, { asn: 15169, name: null }]),
      undefined,
      route([{ asn: 3356, name: 'Something else' }, { asn: 15169, name: 'GOOGLE - Google LLC' }]),
    ]);
    expect(names.get(3356)).toBe('Level 3 Parent');
    expect(names.get(15169)).toBe('Google');
  });
});

describe('percent', () => {
  it('rounds a share to whole percent', () => {
    expect(percent(0.333)).toBe('33%');
    expect(percent(1)).toBe('100%');
  });
});
