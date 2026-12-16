import { describe, expect, it } from 'vitest';

import { OSM_HIT, OSM_POINTS, osmLabel, osmLayers } from './osm';

const kinds = { dataCenter: 'Data center', landing: 'Cable landing station' };

describe('osm', () => {
  it('подсказка: имя и оператор; без имени — вид объекта', () => {
    expect(osmLabel({ kind: 'data_center', name: 'FR5', operator: 'Equinix' }, kinds)).toBe('FR5 · Equinix');
    expect(osmLabel({ kind: 'data_center', name: 'Equinix', operator: 'Equinix' }, kinds)).toBe('Equinix');
    expect(osmLabel({ kind: 'cable_landing_station' }, kinds)).toBe('Cable landing station');
    expect(osmLabel({ kind: 'exchange' }, kinds)).toBeNull();
  });

  it('точки и зона наведения с постоянными id', () => {
    expect(osmLayers('osm@v-o1').map((l) => l.id)).toEqual([OSM_POINTS, OSM_HIT]);
  });
});
