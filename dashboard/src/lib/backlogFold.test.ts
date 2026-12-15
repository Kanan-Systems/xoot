import { describe, expect, it } from 'vitest';

import {
  B1,
  B1_BACKLOG,
  G1,
  G1_BACKLOG,
  P_BACKLOG,
  sampleTree,
} from '../test/fixtures.ts';
import {
  backlogCounts,
  backlogFolded,
  backlogMarkers,
  backlogToggle,
  flipBacklog,
  foldedBacklogs,
  liveMarkers,
  PROJECT_BACKLOG,
  PROJECT_BACKLOG_FOLDED,
  PROJECT_BACKLOG_OPEN,
  toggledHolder,
} from './backlogFold.ts';
import {
  buildGraph,
  PROJECT_ID,
  type GraphOptions,
  type ItemNodeData,
  type ProjectNodeData,
} from './tree.ts';

const OPTIONS: GraphOptions = {
  showDone: false,
  rootKey: null,
  project: { name: 'Xproj', prefix: 'x' },
  decisionCounts: new Map(),
  blocked: new Map(),
};

function itemData(graph: ReturnType<typeof buildGraph>, key: string): ItemNodeData {
  return graph.nodes.find((node) => node.id === key)?.data as ItemNodeData;
}

describe('backlog fold keys', () => {
  it('keeps the 1.1.0 project markers and gives items their own', () => {
    expect(backlogToggle(PROJECT_ID)).toBe(PROJECT_BACKLOG);
    expect(backlogMarkers(PROJECT_ID)).toEqual({
      folded: PROJECT_BACKLOG_FOLDED,
      open: PROJECT_BACKLOG_OPEN,
    });
    expect(backlogMarkers(B1)).toEqual({
      folded: `${B1}@backlog:folded`,
      open: `${B1}@backlog:open`,
    });
  });

  it('a toggle key names its holder; a plain item key names none', () => {
    expect(toggledHolder(PROJECT_BACKLOG)).toBe(PROJECT_ID);
    expect(toggledHolder(backlogToggle(G1))).toBe(G1);
    expect(toggledHolder(G1)).toBeNull();
  });

  it('live markers cover the project and every given key', () => {
    expect(liveMarkers([G1])).toEqual([
      PROJECT_BACKLOG_FOLDED,
      PROJECT_BACKLOG_OPEN,
      `${G1}@backlog:folded`,
      `${G1}@backlog:open`,
    ]);
  });
});

describe('the backlog fold', () => {
  it('counts every backlog item and the open ones, per holder', () => {
    const counts = backlogCounts(sampleTree());
    expect(counts.get(PROJECT_ID)).toEqual({ total: 2, open: 1 });
    expect(counts.get(G1)).toEqual({ total: 1, open: 1 });
    expect(counts.get(B1)).toEqual({ total: 1, open: 1 });
    expect(counts.has('goal-1/batch-2')).toBe(false);
  });

  it('folds by default only past the threshold', () => {
    expect(backlogFolded(new Set(), G1, 5)).toBe(false);
    expect(backlogFolded(new Set(), G1, 6)).toBe(true);
  });

  it('an explicit choice wins over the default either way', () => {
    expect(backlogFolded(new Set([`${G1}@backlog:open`]), G1, 50)).toBe(false);
    expect(backlogFolded(new Set([PROJECT_BACKLOG_FOLDED]), PROJECT_ID, 0)).toBe(true);
    // One holder's choice does not touch another's.
    expect(backlogFolded(new Set([PROJECT_BACKLOG_FOLDED]), G1, 0)).toBe(false);
  });

  it('collects the folded holders', () => {
    const keys = new Set([`${B1}@backlog:folded`]);
    expect([...foldedBacklogs(sampleTree(), keys)]).toEqual([B1]);
  });

  it('a flip stores the opposite choice and drops the other', () => {
    expect(flipBacklog(PROJECT_ID, true)).toEqual({
      remove: [PROJECT_BACKLOG_FOLDED, PROJECT_BACKLOG_OPEN],
      add: [PROJECT_BACKLOG_OPEN],
    });
    expect(flipBacklog(G1, false).add).toEqual([`${G1}@backlog:folded`]);
  });
});

describe('a folded backlog in the graph', () => {
  it('drops project backlog and the project node counts it', () => {
    const graph = buildGraph(sampleTree(), {
      ...OPTIONS,
      foldedBacklog: new Set([PROJECT_ID]),
    });
    expect(graph.nodes.map((node) => node.id)).not.toContain(P_BACKLOG);
    const targets = graph.edges
      .filter((e) => e.source === PROJECT_ID)
      .map((e) => e.target);
    expect(targets).toEqual([G1]);
    const root = graph.nodes.find((node) => node.id === PROJECT_ID)
      ?.data as ProjectNodeData;
    expect(root.backlog).toEqual({ total: 2, open: 1, folded: true });
    // The done project backlog item is folded away, not counted as hidden done.
    expect(root.hidden).toEqual({ done: 1 });
  });

  it('drops only the folded batch backlog and keeps its counts', () => {
    const graph = buildGraph(sampleTree(), {
      ...OPTIONS,
      foldedBacklog: new Set([B1]),
    });
    const ids = graph.nodes.map((node) => node.id);
    expect(ids).not.toContain(B1_BACKLOG);
    expect(ids).toContain(G1_BACKLOG);
    expect(itemData(graph, B1).backlog).toEqual({ total: 1, open: 1, folded: true });
    expect(itemData(graph, G1).backlog).toEqual({ total: 1, open: 1, folded: false });
    // The batch's child counts still include the folded backlog.
    expect(itemData(graph, B1).fold).toMatchObject({ children: 3, open: 1 });
    expect(itemData(graph, 'goal-1/batch-2').backlog).toBeNull();
  });

  it('a focused tree folds the backlog under its root too', () => {
    const graph = buildGraph(sampleTree(), {
      ...OPTIONS,
      rootKey: G1,
      foldedBacklog: new Set([PROJECT_ID, G1]),
    });
    const ids = graph.nodes.map((node) => node.id);
    expect(ids).not.toContain(PROJECT_ID);
    expect(ids).not.toContain(G1_BACKLOG);
    expect(ids).toContain(B1_BACKLOG);
  });
});
