// Рисунок для карты из выбранных маршрутов: дуги считаются в Web Worker.
import { useEffect, useState } from 'react';

import type { LogicalObserved } from '../api/client';
import { EMPTY_DRAWING, type MapDrawing } from '../map/types';
import { buildDrawing, placeOf } from './drawing';
import { computeArc } from './geometryClient';

export interface VisibleRoute {
  route: LogicalObserved;
  slot: number;
}

export function useRouteDrawing(visible: VisibleRoute[]): MapDrawing {
  const [drawing, setDrawing] = useState<MapDrawing>(EMPTY_DRAWING);
  const key = visible.map((v) => `${v.route.route_id}:${String(v.slot)}`).join('|');

  useEffect(() => {
    let cancelled = false;
    void Promise.all(
      visible.map(async ({ route, slot }) => {
        const a = placeOf(route, 'a');
        const b = placeOf(route, 'b');
        const arc = a && b ? await computeArc(a, b) : null;
        return buildDrawing(route, slot, arc);
      }),
    ).then((parts) => {
      if (cancelled) return;
      setDrawing({
        key: key || 'empty',
        lines: parts.flatMap((p) => p.lines),
        markers: parts.flatMap((p) => p.markers),
      });
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- пересчёт при смене набора маршрутов
  }, [key]);

  return drawing;
}
