// Builders for lanes and dated items.
import type { LaneView, TimeEntry } from '../api/types.gen.ts';
import { B1, B2, G1, item } from './fixtures.ts';

export const SEEN = '2026-12-26T10:00:00.000000Z';

export function dated(key: string, fields: Partial<TimeEntry> = {}): TimeEntry {
  const due = fields.due ?? '2027-01-10';
  return {
    key,
    kind: 'goal',
    title: `title of ${key}`,
    state: 'open',
    status: 'on_track',
    start: null,
    due,
    first_due: due,
    moves: 0,
    days_left: 15,
    done_on: null,
    progress: null,
    later_than: null,
    ...fields,
  };
}

// On batch-1, with the goal queued after it.
export function laneView(fields: Partial<LaneView> = {}): LaneView {
  return {
    label: 'lane1',
    enabled: true,
    repos: 'frontend',
    note: '',
    updated_at: SEEN,
    steps: [item(B1, 'batch', G1), item(B2, 'batch', G1)],
    queue: [item(B1, 'batch', G1), item(G1, 'goal', null)],
    progress: '1 of 2 done',
    open_backlog: 1,
    seats: [
      { label: 'lane1', unread: 0 },
      { label: 'lane1-build', unread: 2 },
    ],
    ...fields,
  };
}
