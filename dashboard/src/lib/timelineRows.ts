// The Timeline tab's rows: every open goal with its open batches, dated or
// not, plus any dated subtask or backlog item under them; dated project
// backlog comes last. Finished items appear on request, and only with a date.
import type { ItemSummary, TimeEntry, TreeEntry } from '../api/types.gen.ts';
import { goalOf } from './keys.ts';
import { closedCategory } from './tree.ts';

export interface TimelineRow {
  item: ItemSummary;
  depth: number;
  entry: TimeEntry | null;
  // Whether a goal's rows are open; null when it has none.
  open: boolean | null;
}

export interface RowOptions {
  // The goals to show; empty for all, project backlog included.
  goals: ReadonlySet<string>;
  finished: boolean;
  // What the viewer opened or closed, as openMark keys.
  marks: ReadonlySet<string>;
}

export function openMark(goal: string, open: boolean): string {
  return `${goal}:${open ? 'open' : 'closed'}`;
}

// Until the viewer says otherwise, a goal is open when something in it has
// a date.
function isOpen(
  goal: string,
  rows: readonly TimelineRow[],
  marks: ReadonlySet<string>,
) {
  if (marks.has(openMark(goal, true))) {
    return true;
  }
  return !marks.has(openMark(goal, false)) && rows.some((row) => row.entry !== null);
}

export function timelineRows(
  nodes: readonly TreeEntry[],
  entries: readonly TimeEntry[],
  { goals, finished, marks }: RowOptions,
): TimelineRow[] {
  const dated = new Map(entries.map((entry) => [entry.key, entry]));
  const shown = (item: ItemSummary) =>
    dated.has(item.key)
      ? finished || closedCategory(item) === null
      : item.kind === 'batch' && closedCategory(item) === null;
  const row = ({ item, depth }: TreeEntry): TimelineRow => ({
    item,
    depth,
    entry: dated.get(item.key) ?? null,
    open: null,
  });
  const inside = new Map<string | null, TimelineRow[]>();
  for (const node of nodes) {
    if (node.item.kind !== 'goal' && shown(node.item)) {
      const goal = goalOf(node.item.key);
      inside.set(goal, [...(inside.get(goal) ?? []), row(node)]);
    }
  }
  const rows: TimelineRow[] = [];
  for (const node of nodes) {
    const { key } = node.item;
    if (node.item.kind !== 'goal' || (goals.size > 0 && !goals.has(key))) {
      continue;
    }
    const under = inside.get(key) ?? [];
    const wanted =
      goals.has(key) ||
      closedCategory(node.item) === null ||
      shown(node.item) ||
      under.length > 0;
    if (wanted) {
      const open = under.length === 0 ? null : isOpen(key, under, marks);
      rows.push({ ...row(node), open }, ...(open === true ? under : []));
    }
  }
  return goals.size > 0 ? rows : [...rows, ...(inside.get(null) ?? [])];
}
