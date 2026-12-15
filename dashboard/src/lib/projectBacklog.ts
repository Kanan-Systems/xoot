import type { TreeEntry } from '../api/types.gen.ts';

// The project-level backlog folds as one group. Two stored markers record
// the viewer's explicit choice; with neither, a backlog longer than
// PROJECT_BACKLOG_FOLD_OVER open items starts folded, so a growing list
// never takes over the canvas. Like PROJECT_ID they cannot name an item.
export const PROJECT_BACKLOG = '@project-backlog';
export const PROJECT_BACKLOG_FOLDED = '@project-backlog:folded';
export const PROJECT_BACKLOG_OPEN = '@project-backlog:open';
export const PROJECT_BACKLOG_FOLD_OVER = 5;

export function isProjectBacklog(entry: TreeEntry): boolean {
  return entry.item.kind === 'backlog' && entry.item.parent === null;
}

export function projectBacklogOpen(entries: readonly TreeEntry[]): number {
  return entries.filter(
    (entry) =>
      isProjectBacklog(entry) &&
      entry.item.category !== 'done' &&
      entry.item.category !== 'dropped',
  ).length;
}

export function projectBacklogFolded(
  keys: ReadonlySet<string>,
  openCount: number,
): boolean {
  if (keys.has(PROJECT_BACKLOG_FOLDED)) {
    return true;
  }
  if (keys.has(PROJECT_BACKLOG_OPEN)) {
    return false;
  }
  return openCount > PROJECT_BACKLOG_FOLD_OVER;
}

// The markers to drop and to store when the viewer flips the fold.
export function flipProjectBacklog(folded: boolean): {
  remove: string[];
  add: string[];
} {
  return {
    remove: [PROJECT_BACKLOG_FOLDED, PROJECT_BACKLOG_OPEN],
    add: [folded ? PROJECT_BACKLOG_OPEN : PROJECT_BACKLOG_FOLDED],
  };
}
