// Live refresh: /changes is polled every POLL_MS, in the background too;
// when the latest event id or a mark moves, every query of the project
// (each view, and any open item or decision) is invalidated, so only a real
// change costs more than one tiny request. The board, and lanes with due
// dates, need marks of their own because their writes record no events.
import type { QueryClient } from '@tanstack/react-query';

export const POLL_MS = 2000;

export const queryKeys = {
  projects: () => ['projects'] as const,
  changes: (prefix: string) => ['changes', prefix] as const,
  project: (prefix: string) => ['project', prefix] as const,
  tree: (prefix: string) => ['project', prefix, 'tree'] as const,
  backlog: (prefix: string) => ['project', prefix, 'backlog'] as const,
  decisions: (prefix: string) => ['project', prefix, 'decisions'] as const,
  item: (prefix: string, key: string) => ['project', prefix, 'item', key] as const,
  decision: (prefix: string, key: string) =>
    ['project', prefix, 'decision', key] as const,
  workflow: (prefix: string) => ['project', prefix, 'workflow'] as const,
  board: (prefix: string) => ['project', prefix, 'board'] as const,
  lanes: (prefix: string) => ['project', prefix, 'lanes'] as const,
  timetable: (prefix: string) => ['project', prefix, 'timetable'] as const,
};

// What one /changes reading says, as one comparable value.
export function changeMark(view: {
  latest_event_id: number;
  board_mark: string;
  planning_mark: string;
}): string {
  return `${String(view.latest_event_id)}/${view.board_mark}/${view.planning_mark}`;
}

// The first reading is a baseline, not a change.
export function changed(
  previous: number | string | undefined,
  next: number | string | undefined,
): boolean {
  return previous !== undefined && next !== undefined && previous !== next;
}

export async function invalidateProject(
  client: QueryClient,
  prefix: string,
): Promise<void> {
  await client.invalidateQueries({ queryKey: queryKeys.project(prefix) });
}
