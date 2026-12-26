import { describe, expect, it } from 'vitest';

import {
  B1,
  B1_BACKLOG,
  B2,
  entry,
  G1,
  G2,
  item,
  P_BACKLOG,
} from '../test/fixtures.ts';
import { dated } from '../test/planning.ts';
import { openMark, timelineRows, type RowOptions } from './timelineRows.ts';

const DONE_BATCH = 'goal-1/batch-3';
const NODES = [
  entry(item(P_BACKLOG, 'backlog', null), 0),
  entry(item(G1, 'goal', null), 0),
  entry(item(B1, 'batch', G1), 1),
  entry(item(B1_BACKLOG, 'backlog', B1), 2),
  entry(item(B2, 'batch', G1), 1),
  entry(item(DONE_BATCH, 'batch', G1, 'done'), 1),
  entry(item(G2, 'goal', null, 'done'), 0),
];

function keys(entries: string[], options: Partial<RowOptions> = {}) {
  const all = { goals: new Set<string>(), finished: false, marks: new Set<string>() };
  return timelineRows(
    NODES,
    entries.map((key) => dated(key)),
    { ...all, ...options },
  ).map((row) => row.item.key);
}

describe('timeline rows', () => {
  it('list open goals, closed up while nothing in them has a date', () => {
    expect(keys([])).toEqual([G1]);
  });

  it('open a goal that has a date in it, with its undated batches', () => {
    expect(keys([B1])).toEqual([G1, B1, B2]);
  });

  it('follow what the viewer opened or closed', () => {
    expect(keys([], { marks: new Set([openMark(G1, true)]) })).toEqual([G1, B1, B2]);
    expect(keys([B1], { marks: new Set([openMark(G1, false)]) })).toEqual([G1]);
  });

  it('show dated backlog, the project backlog last', () => {
    expect(keys([P_BACKLOG, B1_BACKLOG])).toEqual([G1, B1, B1_BACKLOG, B2, P_BACKLOG]);
  });

  it('show finished items on request, and only with a date', () => {
    expect(keys([DONE_BATCH, G2])).toEqual([G1]);
    expect(keys([DONE_BATCH], { finished: true })).toEqual([G1, B1, B2, DONE_BATCH]);
    expect(keys([G2], { finished: true })).toEqual([G1, G2]);
  });

  it('keep to the chosen goals, finished ones and all', () => {
    expect(keys([B1, P_BACKLOG], { goals: new Set([G2]) })).toEqual([G2]);
  });
});
