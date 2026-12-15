import { describe, expect, it } from 'vitest';

import { G1, P_BACKLOG, sampleTree } from '../test/fixtures.ts';
import {
  flipProjectBacklog,
  PROJECT_BACKLOG_FOLDED,
  PROJECT_BACKLOG_OPEN,
  projectBacklogFolded,
  projectBacklogOpen,
} from './projectBacklog.ts';
import {
  buildGraph,
  PROJECT_ID,
  type GraphOptions,
  type ProjectNodeData,
} from './tree.ts';

const OPTIONS: GraphOptions = {
  showDone: false,
  rootKey: null,
  project: { name: 'Xproj', prefix: 'x' },
  decisionCounts: new Map(),
  blocked: new Map(),
};

describe('the project backlog fold', () => {
  it('counts only open project-level backlog', () => {
    // backlog-1 is open, backlog-2 done; goal and batch backlog do not count.
    expect(projectBacklogOpen(sampleTree())).toBe(1);
  });

  it('folds by default only past the threshold', () => {
    expect(projectBacklogFolded(new Set(), 5)).toBe(false);
    expect(projectBacklogFolded(new Set(), 6)).toBe(true);
  });

  it('an explicit choice wins over the default either way', () => {
    expect(projectBacklogFolded(new Set([PROJECT_BACKLOG_OPEN]), 50)).toBe(false);
    expect(projectBacklogFolded(new Set([PROJECT_BACKLOG_FOLDED]), 0)).toBe(true);
  });

  it('a flip stores the opposite choice and drops the other', () => {
    expect(flipProjectBacklog(true)).toEqual({
      remove: [PROJECT_BACKLOG_FOLDED, PROJECT_BACKLOG_OPEN],
      add: [PROJECT_BACKLOG_OPEN],
    });
    expect(flipProjectBacklog(false).add).toEqual([PROJECT_BACKLOG_FOLDED]);
  });

  it('folded, the graph drops project backlog and the project node counts it', () => {
    const graph = buildGraph(sampleTree(), { ...OPTIONS, projectBacklogFolded: true });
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

  it('a focused tree ignores the fold', () => {
    const graph = buildGraph(sampleTree(), {
      ...OPTIONS,
      rootKey: G1,
      projectBacklogFolded: true,
    });
    expect(graph.nodes.some((node) => node.id === PROJECT_ID)).toBe(false);
  });
});
