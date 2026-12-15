import type { TreeEntry } from '../api/types.gen.ts';

// Keys never contain '@', so the project node cannot collide with an item.
export const PROJECT_ID = '@project';

// Each backlog group folds on its own: the project-level backlog into the
// project node, a goal's or batch's backlog into that goal or batch. Two
// stored markers per holder record the viewer's explicit choice; with
// neither, a group of more than BACKLOG_FOLD_OVER open items starts folded,
// so a growing list never takes over the canvas. Markers contain '@', so
// none can name an item. The project's markers keep their 1.1.0 spelling so
// a choice stored then still holds.
export const PROJECT_BACKLOG = '@project-backlog';
export const PROJECT_BACKLOG_FOLDED = '@project-backlog:folded';
export const PROJECT_BACKLOG_OPEN = '@project-backlog:open';
export const BACKLOG_FOLD_OVER = 5;

const ITEM_BACKLOG = '@backlog';

// The key a node's backlog button sends: a goal or batch key plus
// '@backlog', or PROJECT_BACKLOG for the project.
export function backlogToggle(holder: string): string {
  return holder === PROJECT_ID ? PROJECT_BACKLOG : `${holder}${ITEM_BACKLOG}`;
}

// The holder a toggled key names, or null for an ordinary goal or batch key.
export function toggledHolder(key: string): string | null {
  if (key === PROJECT_BACKLOG) {
    return PROJECT_ID;
  }
  return key.endsWith(ITEM_BACKLOG) ? key.slice(0, -ITEM_BACKLOG.length) : null;
}

export function backlogMarkers(holder: string): { folded: string; open: string } {
  if (holder === PROJECT_ID) {
    return { folded: PROJECT_BACKLOG_FOLDED, open: PROJECT_BACKLOG_OPEN };
  }
  const toggle = backlogToggle(holder);
  return { folded: `${toggle}:folded`, open: `${toggle}:open` };
}

// What a backlog entry hangs from: its goal or batch, or the project.
export function backlogHolder(entry: TreeEntry): string | null {
  return entry.item.kind === 'backlog' ? (entry.item.parent ?? PROJECT_ID) : null;
}

export function isProjectBacklog(entry: TreeEntry): boolean {
  return backlogHolder(entry) === PROJECT_ID;
}

export interface BacklogCount {
  total: number;
  open: number;
}

// Per holder: its backlog items of any category, and the open ones.
export function backlogCounts(
  entries: readonly TreeEntry[],
): Map<string, BacklogCount> {
  const counts = new Map<string, BacklogCount>();
  for (const entry of entries) {
    const holder = backlogHolder(entry);
    if (holder === null) {
      continue;
    }
    const count = counts.get(holder) ?? { total: 0, open: 0 };
    const { category } = entry.item;
    counts.set(holder, {
      total: count.total + 1,
      open: count.open + (category === 'done' || category === 'dropped' ? 0 : 1),
    });
  }
  return counts;
}

export function backlogFolded(
  keys: ReadonlySet<string>,
  holder: string,
  openCount: number,
): boolean {
  const markers = backlogMarkers(holder);
  if (keys.has(markers.folded)) {
    return true;
  }
  if (keys.has(markers.open)) {
    return false;
  }
  return openCount > BACKLOG_FOLD_OVER;
}

// The holders whose backlog is folded away.
export function foldedBacklogs(
  entries: readonly TreeEntry[],
  keys: ReadonlySet<string>,
): Set<string> {
  const folded = new Set<string>();
  for (const [holder, count] of backlogCounts(entries)) {
    if (backlogFolded(keys, holder, count.open)) {
      folded.add(holder);
    }
  }
  return folded;
}

// The markers to drop and to store when the viewer flips one holder's fold.
export function flipBacklog(
  holder: string,
  folded: boolean,
): { remove: string[]; add: string[] } {
  const markers = backlogMarkers(holder);
  return {
    remove: [markers.folded, markers.open],
    add: [folded ? markers.open : markers.folded],
  };
}

// Every marker the given item keys can still back, the project's included,
// so pruning a complete tree keeps them and drops those of vanished items.
export function liveMarkers(itemKeys: Iterable<string>): string[] {
  const holders = [PROJECT_ID, ...itemKeys];
  return holders.flatMap((holder) => {
    const markers = backlogMarkers(holder);
    return [markers.folded, markers.open];
  });
}
