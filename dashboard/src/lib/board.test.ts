// Threads: replies under what they answer, oldest first inside a thread,
// the most recently active thread first; a reply to a message not shown
// starts its own thread and says so.
import { describe, expect, it } from 'vitest';

import type { BoardMessageView, BoardSeatView } from '../api/types.gen.ts';
import { seatGroups, threads, type ThreadNode } from './board.ts';

function message(id: number, replyTo: number | null = null): BoardMessageView {
  return {
    id,
    sender: 'api',
    to: 'ui',
    reply_to: replyTo,
    title: `m${String(id)}`,
    body: '',
    sent_at: 't',
    read_by: [],
    unread_by: [],
  };
}

// A thread as nested ids, e.g. [1, [[2, []]]].
type Shape = [number, Shape[]];
function shape(node: ThreadNode): Shape {
  return [node.message.id, node.replies.map(shape)];
}

describe('threads', () => {
  it('nests replies and orders threads by their latest message', () => {
    // Newest first, as the API sends them.
    const view = [5, 4, 3, 2, 1].map((id) =>
      message(id, { 2: 1, 4: 2, 5: null, 3: null, 1: null }[id] ?? null),
    );
    expect(threads(view).map(shape)).toEqual([
      [5, []],
      [1, [[2, [[4, []]]]]],
      [3, []],
    ]);
  });

  it('keeps sibling replies oldest first', () => {
    const roots = threads([message(3, 1), message(2, 1), message(1)]);
    expect(roots.map(shape)).toEqual([
      [
        1,
        [
          [2, []],
          [3, []],
        ],
      ],
    ]);
  });

  it('starts a thread at a reply whose parent is not shown', () => {
    const [root] = threads([message(9, 4)]);
    expect(root?.answersHidden).toBe(4);
    expect(threads([message(1)])[0]?.answersHidden).toBeNull();
  });

  it('is empty without messages', () => {
    expect(threads([])).toEqual([]);
  });
});

describe('seatGroups', () => {
  it('splits active from left seats, keeping their order', () => {
    const seat = (id: number, left: string | null): BoardSeatView => ({
      id,
      label: `s${String(id)}`,
      goal: 'goal-1',
      goal_title: 'g',
      client: 'code',
      joined_at: 't',
      left_at: left,
      holder: '0'.repeat(12),
      unread: 0,
    });
    const groups = seatGroups([seat(1, null), seat(2, 't'), seat(3, null)]);
    expect(groups.active.map((s) => s.id)).toEqual([1, 3]);
    expect(groups.left.map((s) => s.id)).toEqual([2]);
  });
});
