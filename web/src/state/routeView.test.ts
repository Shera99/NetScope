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

  it('maps the projection to proj=2d and back', () => {
    expect(applyPatch({}, { proj: 'mercator' })).toEqual({ proj: '2d' });
    expect(applyPatch({ proj: '2d' }, { proj: 'globe' })).toEqual({});
  });
});
