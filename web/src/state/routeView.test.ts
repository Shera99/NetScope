import { beforeEach, describe, expect, it } from 'vitest';

import { applyPatch } from '../app/useUrlState';
import { useRouteViewStore } from './routeView';

describe('route view store', () => {
  beforeEach(() => {
    useRouteViewStore.setState({ key: '', selected: 0, showAll: false, revealed: false });
  });

  it('keeps the choice for the same pair', () => {
    const { select, toggleAll } = useRouteViewStore.getState();
    select('a|b|', 2);
    toggleAll('a|b|');
    expect(useRouteViewStore.getState()).toMatchObject({ key: 'a|b|', selected: 2, showAll: true });
  });

  it('starts from defaults for a new pair', () => {
    const { select, reveal } = useRouteViewStore.getState();
    select('a|b|', 2);
    reveal('a|c|');
    expect(useRouteViewStore.getState()).toMatchObject({ key: 'a|c|', selected: 0, showAll: false, revealed: true });
  });
});

describe('url patch', () => {
  it('merges, clears empty values and keeps the language', () => {
    const next = applyPatch({ a: 'AS1', b: '8.8.8.8', r: 'r1.x.1', lang: 'ru' }, { a: 'AS2', r: '' });
    expect(next).toEqual({ a: 'AS2', b: '8.8.8.8', lang: 'ru' });
  });

  it('starts over without losing the comparison set, projection and language', () => {
    const prev = { a: '80.81.192.1', b: '133.242.0.1', r: 'r1.x.1', c: 'r1.a.1,r1.b.1', proj: '2d' as const, lang: 'ru' };
    expect(applyPatch(prev, { a: '', b: '', r: '' })).toEqual({ c: 'r1.a.1,r1.b.1', proj: '2d', lang: 'ru' });
  });

  it('clearing one endpoint drops it and the route link, the other stays', () => {
    const prev = { a: '80.81.192.1', b: '133.242.0.1', proj: '2d' as const };
    expect(applyPatch(prev, { a: '', b: '133.242.0.1', r: '' })).toEqual({ b: '133.242.0.1', proj: '2d' });
    // Маршрут по ссылке ?r=: вторая точка берётся из маршрута и остаётся в URL.
    expect(applyPatch({ r: 'r1.x.1' }, { a: 'AS8551', b: '', r: '' })).toEqual({ a: 'AS8551' });
  });

  it('optional map layers are written to l and cleared', () => {
    expect(applyPatch({ a: 'AS1' }, { layers: ['dc'], replace: true })).toEqual({ a: 'AS1', l: 'dc' });
    expect(applyPatch({ a: 'AS1', l: 'dc' }, { layers: [] })).toEqual({ a: 'AS1' });
  });

  it('view settings do not change the screen', () => {
    expect(applyPatch({ a: 'AS1', b: '8.8.8.8' }, { proj: 'mercator', replace: true })).toEqual({
      a: 'AS1',
      b: '8.8.8.8',
      proj: '2d',
    });
  });

  it('writes and clears the comparison set', () => {
    expect(applyPatch({}, { c: ['r1.a.1', 'r1.b.1'] })).toEqual({ c: 'r1.a.1,r1.b.1' });
    expect(applyPatch({ c: 'r1.a.1' }, { c: [] })).toEqual({});
  });

  it('maps the projection to proj=2d and back', () => {
    expect(applyPatch({}, { proj: 'mercator' })).toEqual({ proj: '2d' });
    expect(applyPatch({ proj: '2d' }, { proj: 'globe' })).toEqual({});
  });
});
