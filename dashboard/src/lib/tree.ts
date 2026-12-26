// Pure tree logic: the project root, done/dropped collapse, collapsed goals
// and batches, the focus root, what open backlog blocks, and graph building.
// Tree entries arrive in pre-order, so a parent is always seen before its
// children.
import type { BlockedEntry, ItemSummary, TreeEntry } from '../api/types.gen.ts';
import { backlogCounts, backlogHolder, PROJECT_ID } from './backlogFold.ts';

export { PROJECT_ID } from './backlogFold.ts';

export type Closed = 'done' | 'dropped';
export type HiddenCounts = Readonly<Partial<Record<Closed, number>>>;

export function closedCategory(item: ItemSummary): Closed | null {
  return item.category === 'done' || item.category === 'dropped' ? item.category : null;
}

// Where an entry hangs: its parent, or the project for goals and
// project-level backlog.
export function parentId(entry: TreeEntry): string {
  return entry.item.parent ?? PROJECT_ID;
}

export interface Collapsed {
  visible: TreeEntry[];
  // Per parent id: the done and dropped direct children that are hidden.
  hidden: ReadonlyMap<string, HiddenCounts>;
}

// Only these kinds fold; a stored key of any other kind is ignored.
export function isCollapsible(item: ItemSummary): boolean {
  return item.kind === 'goal' || item.kind === 'batch';
}

// keep names the entries that stay visible even when closed: the roots.
// folded names the goals and batches whose children are all hidden; their
// children are not counted as hidden done or dropped.
export function collapseDone(
  entries: readonly TreeEntry[],
  showDone: boolean,
  keep: ReadonlySet<string> = new Set(),
  folded: ReadonlySet<string> = new Set(),
): Collapsed {
  const gone = new Set<string>();
  const hidden = new Map<string, Partial<Record<Closed, number>>>();
  const visible: TreeEntry[] = [];
  for (const entry of entries) {
    const parent = parentId(entry);
    const closed = closedCategory(entry.item);
    if (gone.has(parent) || folded.has(parent)) {
      gone.add(entry.item.key);
    } else if (!showDone && !keep.has(entry.item.key) && closed !== null) {
      gone.add(entry.item.key);
      const counts = hidden.get(parent) ?? {};
      counts[closed] = (counts[closed] ?? 0) + 1;
      hidden.set(parent, counts);
    } else {
      visible.push(entry);
    }
  }
  return { visible, hidden };
}

// The roots and everything below them; empty when no key is there.
export function subtree(
  entries: readonly TreeEntry[],
  roots: ReadonlySet<string>,
): TreeEntry[] {
  const inside = new Set(roots);
  const result: TreeEntry[] = [];
  for (const entry of entries) {
    if (roots.has(entry.item.key) || inside.has(parentId(entry))) {
      inside.add(entry.item.key);
      result.push(entry);
    }
  }
  return result;
}

export interface Blocked {
  count: number;
  // What every one of is closed: a batch's subtasks, a goal's batches.
  children: 'subtasks' | 'batches';
  // The open backlog items sitting on the node, when the tree has them.
  backlog: readonly string[];
}

// Open backlog keys per holder, from the entries the tree returned.
export function openBacklog(entries: readonly TreeEntry[]): Map<string, string[]> {
  const byHolder = new Map<string, string[]>();
  for (const { item } of entries) {
    if (item.kind === 'backlog' && closedCategory(item) === null) {
      const holder = item.parent ?? PROJECT_ID;
      byHolder.set(holder, [...(byHolder.get(holder) ?? []), item.key]);
    }
  }
  return byHolder;
}

export function blockedOf(
  item: ItemSummary,
  counts: ReadonlyMap<string, number>,
  backlog: ReadonlyMap<string, readonly string[]>,
): Blocked | null {
  const count = counts.get(item.key);
  if (count === undefined || (item.kind !== 'goal' && item.kind !== 'batch')) {
    return null;
  }
  return {
    count,
    children: item.kind === 'goal' ? 'batches' : 'subtasks',
    backlog: backlog.get(item.key) ?? [],
  };
}

export function blockedLine(blocked: Blocked): string {
  return `all ${blocked.children} done · ${String(blocked.count)} backlog open`;
}

// Where to act: open backlog is covered or pushed from the Backlog tab.
export function blockedHint(key: string, blocked: Blocked): string {
  const target = blocked.backlog.length > 0 ? blocked.backlog.join(', ') : key;
  return `Cover or push ${target} in the Backlog tab`;
}

export function blockedCounts(blocked: readonly BlockedEntry[]): Map<string, number> {
  return new Map(blocked.map((entry) => [entry.key, entry.open_backlog]));
}

// Direct children in the tree data, and whether a goal or batch hides them.
// children (any category) decides whether it can fold; open (neither done
// nor dropped, backlog included) is the count a folded node shows.
export interface Fold {
  children: number;
  open: number;
  collapsed: boolean;
}

// A backlog group's fold: how many items it has (any category), how many
// are open, and whether they are folded away into their holder.
export interface BacklogFold {
  total: number;
  open: number;
  folded: boolean;
}

export type ItemNodeData = {
  item: ItemSummary;
  hidden: HiddenCounts;
  // null for kinds that do not fold.
  fold: Fold | null;
  // null when no backlog sits on the item.
  backlog: BacklogFold | null;
  decisions: number;
  blocked: Blocked | null;
};

export type ProjectNodeData = {
  name: string;
  prefix: string;
  hidden: HiddenCounts;
  backlog: BacklogFold;
};

export type GraphNode =
  | { id: string; type: 'item'; data: ItemNodeData }
  | { id: string; type: 'project'; data: ProjectNodeData };

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
}

export interface Graph {
  nodes: GraphNode[];
  edges: GraphEdge[];
  rootMissing: boolean;
}

export interface GraphOptions {
  showDone: boolean;
  // A goal or batch as the root; null for the project-root tree.
  rootKey: string | null;
  // Without a root: the goals to show, each as a tree of its own; every goal
  // and the project's backlog when empty or absent.
  goals?: ReadonlySet<string>;
  project: { name: string; prefix: string };
  decisionCounts: ReadonlyMap<string, number>;
  blocked: ReadonlyMap<string, number>;
  // Goal and batch keys the viewer collapsed; none when absent.
  collapsed?: ReadonlySet<string>;
  // The holders (goal and batch keys, PROJECT_ID) whose backlog is folded
  // into them; none when absent.
  foldedBacklog?: ReadonlySet<string>;
}

export function childCounts(
  entries: readonly TreeEntry[],
  onlyOpen = false,
): Map<string, number> {
  const counts = new Map<string, number>();
  for (const entry of entries) {
    if (onlyOpen && closedCategory(entry.item) !== null) {
      continue;
    }
    const parent = parentId(entry);
    counts.set(parent, (counts.get(parent) ?? 0) + 1);
  }
  return counts;
}

const NO_KEYS: ReadonlySet<string> = new Set();

export function buildGraph(
  entries: readonly TreeEntry[],
  options: GraphOptions,
): Graph {
  const { rootKey } = options;
  const roots = rootKey === null ? (options.goals ?? NO_KEYS) : new Set([rootKey]);
  const whole = roots.size === 0 ? entries : subtree(entries, roots);
  const foldedBacklog = options.foldedBacklog ?? new Set<string>();
  const scoped = whole.filter((entry) => {
    const holder = backlogHolder(entry);
    return holder === null || !foldedBacklog.has(holder);
  });
  const collapsed = options.collapsed ?? new Set<string>();
  const folded = new Set(
    scoped
      .filter((entry) => isCollapsible(entry.item) && collapsed.has(entry.item.key))
      .map((entry) => entry.item.key),
  );
  const { visible, hidden } = collapseDone(scoped, options.showDone, roots, folded);
  // Counted on the whole tree, so folding a backlog changes no count.
  const backlogs = backlogCounts(whole);
  const backlogFold = (holder: string): BacklogFold | null => {
    const count = backlogs.get(holder);
    return count === undefined ? null : { ...count, folded: foldedBacklog.has(holder) };
  };
  const backlog = openBacklog(whole);
  const children = childCounts(whole);
  const open = childCounts(whole, true);
  const shown = new Set(visible.map((entry) => entry.item.key));
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];
  if (roots.size === 0) {
    shown.add(PROJECT_ID);
    nodes.push({
      id: PROJECT_ID,
      type: 'project',
      data: {
        ...options.project,
        hidden: hidden.get(PROJECT_ID) ?? {},
        backlog: backlogFold(PROJECT_ID) ?? { total: 0, open: 0, folded: false },
      },
    });
  }
  for (const entry of visible) {
    const { key } = entry.item;
    nodes.push({
      id: key,
      type: 'item',
      data: {
        item: entry.item,
        hidden: hidden.get(key) ?? {},
        fold: isCollapsible(entry.item)
          ? {
              children: children.get(key) ?? 0,
              open: open.get(key) ?? 0,
              collapsed: folded.has(key),
            }
          : null,
        backlog: backlogFold(key),
        decisions: options.decisionCounts.get(key) ?? 0,
        blocked: blockedOf(entry.item, options.blocked, backlog),
      },
    });
    const parent = parentId(entry);
    if (!roots.has(key) && shown.has(parent)) {
      edges.push({ id: `${parent}->${key}`, source: parent, target: key });
    }
  }
  return { nodes, edges, rootMissing: rootKey !== null && scoped.length === 0 };
}

export function countByOwner(
  decisions: readonly { owner: string | null }[],
): Map<string, number> {
  const counts = new Map<string, number>();
  for (const decision of decisions) {
    if (decision.owner !== null) {
      counts.set(decision.owner, (counts.get(decision.owner) ?? 0) + 1);
    }
  }
  return counts;
}
