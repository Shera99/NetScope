// Манифест слоёв карты (09 §5.3, 07 §11.6): файл current.json рядом с тайлами.
// SPA читает файл, а не GET /v1/map/layers: карта работает и без API. Запись та же, поэтому
// тип — из OpenAPI (ручных DTO нет). Модуль без MapLibre: его использует и оболочка.
import { useQuery } from '@tanstack/react-query';

import type { Schemas } from '../api/client';

export type MapLayers = Schemas['MapLayers'];
export type MapLayer = Schemas['MapLayer'];
export type LayerAttribution = Schemas['LayerAttribution'];

/**
 * Origin раздачи тайлов. Локально пусто: /tiles на том же origin (прокси Vite или nginx).
 * В проде — поддомен тайлов (R2 за CDN), задаётся при сборке: VITE_TILES_ORIGIN.
 */
const TILES_ORIGIN = (import.meta.env.VITE_TILES_ORIGIN ?? '').replace(/\/$/, '');
export const MANIFEST_URL = `${TILES_ORIGIN}/tiles/current.json`;
/** Совпадает с max-age манифеста: клиент перечитывает его раз в 60 с. */
export const MANIFEST_REFRESH_MS = 60_000;

function isManifest(value: unknown): value is MapLayers {
  return typeof value === 'object' && value !== null && Array.isArray((value as { layers?: unknown }).layers);
}

export async function fetchManifest(signal?: AbortSignal): Promise<MapLayers> {
  const response = await fetch(MANIFEST_URL, { signal, headers: { Accept: 'application/json' } });
  if (!response.ok) throw new Error(`manifest: HTTP ${String(response.status)}`);
  const body: unknown = await response.json();
  if (!isManifest(body)) throw new Error('manifest: unexpected format');
  return body;
}

export function useLayerManifest() {
  return useQuery<MapLayers>({
    queryKey: ['manifest'],
    queryFn: ({ signal }) => fetchManifest(signal),
    staleTime: MANIFEST_REFRESH_MS,
    refetchInterval: MANIFEST_REFRESH_MS,
    retry: 1,
  });
}

/** Доступный слой с файлом; недоступный или неизвестный — undefined (его source убирается). */
export function availableLayer(manifest: MapLayers | undefined, id: string): MapLayer | undefined {
  const layer = manifest?.layers.find((l) => l.id === id);
  return layer?.available && layer.url && layer.version ? layer : undefined;
}

/**
 * Атрибуция видимых слоёв без повторов: показывается всегда, пока слой на карте (09 §14).
 * Повтор — та же пара «источник, текст»: у слоя IXP поставщики различаются текстом.
 */
export function layerAttribution(manifest: MapLayers | undefined, hidden: readonly string[] = []): LayerAttribution[] {
  const seen = new Set<string>();
  const out: LayerAttribution[] = [];
  for (const layer of manifest?.layers ?? []) {
    if (!layer.available || hidden.includes(layer.id)) continue;
    for (const a of layer.attribution ?? []) {
      const key = `${a.source_id}|${a.text}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(a);
    }
  }
  return out;
}
