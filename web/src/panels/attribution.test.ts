import { describe, expect, it } from 'vitest';

import { attributionKey, uniqueAttribution } from './attribution';

const dbip = { source_id: 'dbip_lite', text: 'IP geolocation: DB-IP', url: 'https://db-ip.com' };
const ixfA = { source_id: 'ixf', text: 'IXP: AMS-IX', url: 'https://www.ams-ix.net' };
const ixfB = { source_id: 'ixf', text: 'IXP: DE-CIX', url: 'https://www.de-cix.net' };

describe('attribution', () => {
  it('объединяет списки без повторов, поставщики IX-F различаются текстом', () => {
    expect(uniqueAttribution([dbip, ixfA], undefined, [ixfB, dbip])).toEqual([dbip, ixfA, ixfB]);
  });

  it('ключ уникален для пары источник-текст', () => {
    expect(attributionKey(ixfA)).not.toBe(attributionKey(ixfB));
  });
});
