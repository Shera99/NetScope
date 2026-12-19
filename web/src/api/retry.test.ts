import { describe, expect, it } from 'vitest';

import { ProblemError, type Problem } from './client';
import { retryDelay, shouldRetry } from './retry';

const error = (code: Problem['code'], retry_after?: number) =>
  new ProblemError({ type: 'about:blank', title: 'x', status: 503, code, request_id: 'req_01', retry_after });

describe('повтор при занятом сервере', () => {
  it('503 с коротким Retry-After повторяется, но не бесконечно', () => {
    expect(shouldRetry(0, error('SERVICE_UNAVAILABLE', 1))).toBe(true);
    expect(shouldRetry(3, error('SERVICE_UNAVAILABLE', 1))).toBe(false);
  });

  it('остальные ошибки показываются сразу', () => {
    expect(shouldRetry(0, error('SERVICE_UNAVAILABLE'))).toBe(false);
    expect(shouldRetry(0, error('SERVICE_UNAVAILABLE', 30))).toBe(false);
    expect(shouldRetry(0, error('DATA_REBUILDING', 1))).toBe(false);
    expect(shouldRetry(0, new Error('network'))).toBe(false);
  });

  it('пауза не короче Retry-After', () => {
    const delay = retryDelay(0, error('SERVICE_UNAVAILABLE', 2));
    expect(delay).toBeGreaterThanOrEqual(2000);
    expect(delay).toBeLessThanOrEqual(3000);
  });
});
