import { describe, expect, it } from 'vitest';

import { operatorFromEnv, POLICY_UPDATED } from './PrivacyPanel';

describe('политика приватности', () => {
  it('оператор берётся из переменных сборки', () => {
    expect(operatorFromEnv({ VITE_OPERATOR_NAME: ' Jane Doe ', VITE_PRIVACY_EMAIL: 'privacy@example.org' })).toEqual({
      name: 'Jane Doe',
      email: 'privacy@example.org',
    });
  });

  it('без имени или адреса оператора нет: страница показывает предупреждение', () => {
    expect(operatorFromEnv({})).toBeNull();
    expect(operatorFromEnv({ VITE_OPERATOR_NAME: 'Jane Doe', VITE_PRIVACY_EMAIL: ' ' })).toBeNull();
    expect(operatorFromEnv({ VITE_PRIVACY_EMAIL: 'privacy@example.org' })).toBeNull();
  });

  it('дата изменения — настоящая дата ISO', () => {
    expect(new Date(POLICY_UPDATED).toISOString().slice(0, 10)).toBe(POLICY_UPDATED);
  });
});
