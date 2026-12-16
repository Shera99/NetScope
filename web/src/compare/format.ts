// Отображение сравнения: строки выравнивания, имена AS, проценты. Расчёта здесь нет —
// выравнивание (alignment.ops) приходит с backend (09 §2, п. 3).
import type { LogicalObserved } from '../api/client';
import { shortAsName } from '../routes/format';
import type { CompareData } from './useCompare';

/** Операция выравнивания с backend: ``[op, asn]``; op — match, gap_a или gap_b. */
export type AlignmentOp = CompareData['alignment']['ops'][number];

export interface AlignmentRow {
  /** AS первого маршрута пары или null, если в этой строке её нет. */
  left: number | null;
  /** AS второго маршрута пары или null. */
  right: number | null;
  match: boolean;
}

/** Операции LCS → строки «левый | правый»: match — в обоих, gap_a — слева, gap_b — справа.
 * Пара непонятной формы пропускается: клиент отображает, а не проверяет расчёт. */
export function alignmentRows(ops: readonly AlignmentOp[]): AlignmentRow[] {
  return ops.flatMap(([op, asn]): AlignmentRow[] => {
    if (typeof asn !== 'number') return [];
    if (op === 'match') return [{ left: asn, right: asn, match: true }];
    if (op === 'gap_a') return [{ left: asn, right: null, match: false }];
    if (op === 'gap_b') return [{ left: null, right: asn, match: false }];
    return [];
  });
}

/** Имена AS из путей загруженных маршрутов (реестр iptoasn); у каждой AS — первое найденное. */
export function asNames(routes: (LogicalObserved | undefined)[]): Map<number, string> {
  const names = new Map<number, string>();
  for (const route of routes) {
    for (const node of route?.path.nodes ?? []) {
      const name = shortAsName(node.name);
      if (name && !names.has(node.asn)) names.set(node.asn, name);
    }
  }
  return names;
}

/** Доля 0–1 в процентах без дробной части: 0.333 → «33%». */
export function percent(value: number): string {
  return `${String(Math.round(value * 100))}%`;
}

/** Номер маршрута (label_index) по route_id; неизвестный — 0. */
export function labelOf(data: CompareData, routeId: string): number {
  return data.routes.find((r) => r.route_id === routeId)?.label_index ?? 0;
}
