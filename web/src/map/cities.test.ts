import { describe, expect, it } from 'vitest';

import { CITIES_HIT, CITIES_HOVER, cityLabel, cityLayers, geonameId } from './cities';

describe('cities', () => {
  it('id результата поиска города → geonameid; не город — null', () => {
    expect(geonameId('gn_524901')).toBe(524901);
    expect(geonameId('15169')).toBeNull();
    expect(geonameId('gn_')).toBeNull();
  });

  it('подпись подсказки: имя и страна', () => {
    expect(cityLabel({ name: 'Frankfurt am Main', cc: 'DE' })).toBe('Frankfurt am Main · DE');
    expect(cityLabel({ name: 'Moscow' })).toBe('Moscow');
    expect(cityLabel({})).toBeNull();
    expect(cityLabel(undefined)).toBeNull();
  });

  it('слои: невидимая зона наведения и точка с постоянными id', () => {
    const layers = cityLayers('open@geonames-2026-12-16-c2');
    expect(layers.map((l) => l.id)).toEqual([CITIES_HIT, CITIES_HOVER]);
    const hit = layers[0];
    expect(hit && 'paint' in hit ? hit.paint : undefined).toMatchObject({ 'circle-opacity': 0 });
  });
});
