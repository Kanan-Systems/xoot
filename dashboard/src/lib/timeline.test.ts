import { describe, expect, it } from 'vitest';

import type { TimeEntry } from '../api/types.gen.ts';
import { dated } from '../test/planning.ts';
import {
  calendar,
  datesProblem,
  dayNumber,
  dragged,
  movedText,
  standing,
  ZOOMS,
  type Grip,
} from './timeline.ts';

const TODAY = '2026-12-26';

describe('the calendar', () => {
  const entries = [dated('goal-1', { start: '2026-11-20', due: '2027-02-01' })];

  it.each(ZOOMS.map((zoom) => zoom.value))('in %s holds every date', (zoom) => {
    const days = calendar(entries, TODAY, zoom);
    const at = ['2026-11-20', TODAY, '2027-02-01'].map(days.x);
    expect(at).toEqual([...at].sort((a, b) => a - b));
    expect(at[0]).toBeGreaterThan(0);
    expect(at[2]).toBeLessThan(days.width);
    for (const cells of [days.major, days.minor]) {
      expect(new Set(cells.map((cell) => cell.key)).size).toBe(cells.length);
      const last = cells.at(-1);
      expect((last?.left ?? 0) + (last?.width ?? 0)).toBe(days.width);
    }
  });

  it('names the day under a point', () => {
    const days = calendar(entries, TODAY, 'months');
    expect(days.dayAt(days.x('2027-01-15'))).toBe('2027-01-15');
    expect(days.dayAt(days.x('2027-01-15') + days.pixels - 1)).toBe('2027-01-15');
  });

  it('heads months with weeks from Monday, and quarters with months', () => {
    const months = calendar([], TODAY, 'months');
    expect(months.major[0]?.label).toBe('Dec 2026');
    expect(months.minor.slice(0, 2).map((c) => c.key)).toEqual([
      '2026-12-07',
      '2026-12-14',
    ]);
    const quarters = calendar([], TODAY, 'quarters');
    expect(quarters.major.slice(0, 2).map((c) => c.label)).toEqual([
      'Q4 2026',
      'Q1 2027',
    ]);
    expect(quarters.minor[0]?.label).toBe('Dec');
  });

  it('counts whole days across a clock change', () => {
    expect(dayNumber('2027-03-29') - dayNumber('2027-03-27')).toBe(2);
  });
});

describe('dragging', () => {
  const dates = { start: '2027-01-10', due: '2027-01-20' };

  it.each<[Grip, number, string | null, string]>([
    ['move', 5, '2027-01-15', '2027-01-25'],
    ['move', -12, '2026-12-29', '2027-01-08'],
    ['due', 3, '2027-01-10', '2027-01-23'],
    ['due', -30, '2027-01-10', '2027-01-10'],
    ['start', -3, '2027-01-07', '2027-01-20'],
    ['start', 30, '2027-01-20', '2027-01-20'],
  ])('%s by %i days', (grip, days, start, due) => {
    expect(dragged(dates, grip, days)).toEqual({ start, due });
  });

  it('moves a due date alone by any part of it', () => {
    const only = { start: null, due: '2027-01-20' };
    expect(dragged(only, 'start', 2)).toEqual({ start: null, due: '2027-01-22' });
  });
});

it.each<[Partial<TimeEntry>, string]>([
  [{ days_left: 12 }, '12 days left'],
  [{ days_left: 1 }, '1 day left'],
  [{ days_left: 0, status: 'due_soon' }, 'due today'],
  [{ days_left: -3, status: 'late' }, '3 days late'],
  [{ days_left: null, status: 'met', done_on: '2026-12-20' }, 'done 2026-12-20'],
  [{ days_left: null, status: 'dropped', done_on: '2026-12-20' }, 'dropped'],
])('%o stands at "%s"', (fields, text) => {
  expect(standing(dated('goal-1', fields))).toBe(text);
});

it('says how often a date moved', () => {
  expect(movedText(dated('goal-1'))).toBeNull();
  const entry = dated('goal-1', { moves: 2, first_due: '2026-12-30' });
  expect(movedText(entry)).toBe('moved 2 times, first 2026-12-30');
});

it('refuses dates that cannot be saved', () => {
  expect(datesProblem('', '')).toMatch(/required/);
  expect(datesProblem('2027-01-02', '2027-01-01')).toMatch(/after the due date/);
  expect(datesProblem('2027-01-01', '2027-01-01')).toBeNull();
  expect(datesProblem('', '2027-01-01')).toBeNull();
});
