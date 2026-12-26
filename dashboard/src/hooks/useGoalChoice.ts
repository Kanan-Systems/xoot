// The chosen goals that still exist; empty means every goal is shown.
import { useMemo, useSyncExternalStore } from 'react';

import { useTree } from '../api/queries.ts';
import { parseChoice, storedChoice, subscribe } from '../lib/goalChoice.ts';

export function useGoalChoice(prefix: string): ReadonlySet<string> {
  const stored = useSyncExternalStore(subscribe, () => storedChoice(prefix));
  const nodes = useTree(prefix).data?.nodes;
  return useMemo(() => {
    const known = new Set(nodes?.map((entry) => entry.item.key));
    return new Set(parseChoice(stored).filter((key) => known.has(key)));
  }, [stored, nodes]);
}
