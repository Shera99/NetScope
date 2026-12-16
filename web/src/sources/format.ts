// Подписи страницы «Источники и атрибуция»: частота обновления, момент данных, статус.
// Строки — через Lingui (макрос t берёт активный язык в момент вызова).
import { t } from '@lingui/core/macro';

import type { SourceInfo } from './useSources';

/** Частота обновления из API («8h», «24h», «1mo»); null — набор статичен. */
export function cadenceLabel(cadence: string | null | undefined): string {
  if (!cadence) return t`Static`;
  const match = /^(\d+)(h|mo)$/.exec(cadence);
  if (!match) return cadence;
  const n = Number(match[1]);
  if (match[2] === 'mo') return n === 1 ? t`Monthly` : t`Every ${String(n)} months`;
  if (n === 24) return t`Daily`;
  return t`Every ${String(n)} h`;
}

/** Момент данных в UTC без секунд: «2026-12-15 16:00 UTC»; нет данных — «—». */
export function asOfLabel(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '—';
  return `${date.toISOString().slice(0, 16).replace('T', ' ')} UTC`;
}

/** Статус источника для интерфейса. */
export function statusLabel(status: SourceInfo['status']): string {
  switch (status) {
    case 'active':
      return t`Up to date`;
    case 'degraded':
      return t`Out of date`;
    case 'revoked':
      return t`Withdrawn`;
    case 'not_displayed':
      return t`Not displayed`;
  }
}
