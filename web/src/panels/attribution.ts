// Атрибуция источников (03 §9, 07 §489): у каждого значения на экране — ссылка на его
// источник. Повтор — та же пара «источник, текст»: у слоя IXP один source_id «ixf» на
// несколько поставщиков, они различаются текстом.

export interface AttributionItem {
  source_id: string;
  text: string;
  url: string;
}

/** Ключ строки атрибуции: пара «источник, текст». */
export const attributionKey = (a: AttributionItem): string => `${a.source_id}|${a.text}`;

/** Списки атрибуции в одном без повторов, в порядке появления. */
export function uniqueAttribution(...lists: readonly (readonly AttributionItem[] | undefined)[]): AttributionItem[] {
  const seen = new Set<string>();
  const out: AttributionItem[] = [];
  for (const a of lists.flatMap((l) => l ?? [])) {
    const key = attributionKey(a);
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(a);
  }
  return out;
}
