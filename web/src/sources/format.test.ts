import { describe, expect, it } from 'vitest';

import { asOfLabel, cadenceLabel, statusLabel } from './format';

describe('cadenceLabel', () => {
  it('formats NetScope update cadences', () => {
    expect(cadenceLabel('8h')).toBe('Every 8 h');
    expect(cadenceLabel('24h')).toBe('Daily');
    expect(cadenceLabel('1mo')).toBe('Monthly');
    expect(cadenceLabel('3mo')).toBe('Every 3 months');
  });

  it('treats a missing cadence as a static dataset and keeps unknown formats', () => {
    expect(cadenceLabel(null)).toBe('Static');
    expect(cadenceLabel('weekly')).toBe('weekly');
  });
});

describe('asOfLabel', () => {
  it('shows the data moment in UTC without seconds', () => {
    expect(asOfLabel('2026-12-15T16:00:00Z')).toBe('2026-12-15 16:00 UTC');
    expect(asOfLabel('2026-12-15T19:30:00+03:00')).toBe('2026-12-15 16:30 UTC');
  });

  it('shows a dash when there is no data', () => {
    expect(asOfLabel(null)).toBe('—');
    expect(asOfLabel('not a date')).toBe('—');
  });
});

describe('statusLabel', () => {
  it('names every API status', () => {
    expect(statusLabel('active')).toBe('Up to date');
    expect(statusLabel('degraded')).toBe('Out of date');
    expect(statusLabel('revoked')).toBe('Withdrawn');
    expect(statusLabel('not_displayed')).toBe('Not displayed');
  });
});
