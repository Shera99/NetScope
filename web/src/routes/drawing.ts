// Route Visualization Engine (09 §6), логический путь: из ответа API — линии и маркеры карты.
//
// A и B стоят по geo-IP (place). Сети пути (AS) пронумерованы и равномерно стоят на дуге:
// их место на линии схематично (D-30). Если путь показан не из A (S3, S4), первый участок —
// соединитель A → точка наблюдения; при S2 первый сегмент — присоединение A → U.
import type { LogicalObserved } from '../api/client';
import type { DrawnLine, DrawnMarker, MapDrawing } from '../map/types';
import { cityLabel, shortAsName } from './format';
import { pointAt, slice, type LngLat } from './geometry';

/** Цвета слотов маршрутов для тёмной темы (09 §7.4). */
export const SLOT_COLORS = ['#56B4E9', '#E69F00', '#009E73', '#CC79A7', '#F0E442', '#D55E00', '#0072B2', '#D9DEE4'];
const DOT_COLORS = ['#CFEBFB', '#F5C766', '#7FE0C2', '#EBC3DA', '#FAF3A8', '#F2A675', '#8FC2E8', '#F2F4F7'];

/** Прозрачность линии по итоговому уровню (09 §7.3). */
export const LEVEL_OPACITY = { high: 1, medium: 0.75, low: 0.5, speculative: 0.3 } as const;

export function slotColor(slot: number): string {
  return SLOT_COLORS[slot % SLOT_COLORS.length] ?? '#56B4E9';
}

export function placeOf(route: LogicalObserved, end: 'a' | 'b'): LngLat | null {
  const place = (end === 'a' ? route.source_endpoint : route.destination_endpoint).place;
  return place ? [place.lon, place.lat] : null;
}

/** Доли пути, на которых стоят сети, и есть ли соединитель от A. */
export function stopFractions(route: LogicalObserved): { stops: number[]; connector: number } {
  const nodes = route.path.nodes;
  const n = nodes.length;
  const startsAtA = nodes[0]?.role === 'source';
  if (n <= 1) return { stops: startsAtA ? [0] : [1], connector: startsAtA ? 0 : 1 };
  if (startsAtA) return { stops: nodes.map((_, i) => i / (n - 1)), connector: 0 };
  return { stops: nodes.map((_, i) => (i + 1) / n), connector: 1 / n };
}

export function buildDrawing(route: LogicalObserved, slot: number, arc: LngLat[] | null): MapDrawing {
  const color = slotColor(slot);
  const dotColor = DOT_COLORS[slot % DOT_COLORS.length] ?? '#CFEBFB';
  const opacity = LEVEL_OPACITY[route.final_level];
  const nodes = route.path.nodes;
  const a = placeOf(route, 'a');
  const b = placeOf(route, 'b');
  const key = `${route.route_id}:${String(slot)}`;
  const markers: DrawnMarker[] = [];
  const srcPlace = route.source_endpoint.place;
  const dstPlace = route.destination_endpoint.place;
  const first = nodes[0];
  const last = nodes.at(-1);
  const startsAtA = first?.role === 'source';
  const nodeTitle = (i: number) => {
    const node = nodes[i];
    if (!node) return '';
    return `${String(i + 1)} · AS${String(node.asn)}${node.registration_cc ? ` · ${node.registration_cc}` : ''}`;
  };

  if (a && srcPlace) {
    markers.push({
      id: `${key}:a`,
      lngLat: a,
      kind: 'endpoint-a',
      title: startsAtA ? nodeTitle(0).replace(' · AS', ' · A · AS') : `A · AS${String(route.source_endpoint.effective.asn ?? '?')}`,
      subtitle: `${cityLabel(srcPlace.city, srcPlace.country_code)} · geo-IP`,
      color,
      labelSide: 'below',
    });
  }
  if (b && dstPlace && last) {
    markers.push({
      id: `${key}:b`,
      lngLat: b,
      kind: 'endpoint-b',
      title: nodeTitle(nodes.length - 1).replace(' · AS', ' · B · AS'),
      subtitle: `${cityLabel(dstPlace.city, dstPlace.country_code)} · geo-IP`,
      color,
      labelSide: 'below',
    });
  }
  if (!arc) return { key, lines: [], markers };

  const { stops, connector } = stopFractions(route);
  const lines: DrawnLine[] = [];
  const attachment = route.path.segments[0]?.geometry_kind === 'attachment';
  if (connector > 0) {
    lines.push({ id: `${key}:conn`, coords: slice(arc, 0, connector), style: 'substitution', color, dotColor, opacity });
  }
  if (attachment && stops.length > 1) {
    const second = stops[1] ?? 1;
    lines.push({ id: `${key}:att`, coords: slice(arc, 0, second), style: 'attachment', color, dotColor, opacity });
    lines.push({ id: `${key}:path`, coords: slice(arc, second, 1), style: 'logical', color, dotColor, opacity });
  } else {
    lines.push({ id: `${key}:path`, coords: slice(arc, connector, 1), style: 'logical', color, dotColor, opacity });
  }

  stops.forEach((t, i) => {
    const node = nodes[i];
    const atA = startsAtA && i === 0;
    const atB = i === nodes.length - 1;
    if (!node || atA || atB) return;
    markers.push({
      id: `${key}:stop:${String(i)}`,
      lngLat: pointAt(arc, t),
      kind: 'stop',
      number: i + 1,
      title: `AS${String(node.asn)}${node.registration_cc ? ` · ${node.registration_cc}` : ''}`,
      subtitle: shortAsName(node.name),
      color,
      labelSide: i % 2 === 0 ? 'below' : 'above',
    });
  });
  return { key, lines, markers };
}
