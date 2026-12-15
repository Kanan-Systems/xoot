// Board messages as threads: a message and the replies under it, each reply
// under the message it answers. The API sends the newest messages first and
// may stop before a thread's start, so a reply whose parent is not shown
// starts a thread of its own and says what it answers.
import type {
  BoardMessageView,
  BoardSeatView,
  RelationKind,
} from '../api/types.gen.ts';

export interface ThreadNode {
  message: BoardMessageView;
  replies: ThreadNode[];
  // The id this message answers when that message is not shown.
  answersHidden: number | null;
}

// Threads with the most recent activity first; inside a thread, oldest
// first, as a conversation reads.
export function threads(messages: readonly BoardMessageView[]): ThreadNode[] {
  const nodes = new Map<number, ThreadNode>();
  const oldestFirst = [...messages].sort((a, b) => a.id - b.id);
  for (const message of oldestFirst) {
    nodes.set(message.id, { message, replies: [], answersHidden: null });
  }
  const roots: ThreadNode[] = [];
  for (const message of oldestFirst) {
    const node = nodes.get(message.id);
    if (node === undefined) {
      continue;
    }
    const parent = message.reply_to === null ? undefined : nodes.get(message.reply_to);
    if (parent === undefined) {
      node.answersHidden = message.reply_to;
      roots.push(node);
    } else {
      parent.replies.push(node);
    }
  }
  return roots.sort((a, b) => latestId(b) - latestId(a));
}

function latestId(node: ThreadNode): number {
  return node.replies.reduce(
    (latest, reply) => Math.max(latest, latestId(reply)),
    node.message.id,
  );
}

export interface SeatGroups {
  active: BoardSeatView[];
  left: BoardSeatView[];
}

export function seatGroups(seats: readonly BoardSeatView[]): SeatGroups {
  return {
    active: seats.filter((seat) => seat.left_at === null),
    left: seats.filter((seat) => seat.left_at !== null),
  };
}

// The words for kinds of goal relation, as a sentence reads them.
export const RELATION_KIND: Record<RelationKind, string> = {
  depends_on: 'depends on',
  blocks: 'blocks',
  shares_contract: 'shares a contract with',
  related: 'is related to',
};
