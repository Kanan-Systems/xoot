// /:project/lanes: the lanes side by side. Lanes are created and removed in
// the terminal; here the user reorders their queues, and pauses them.
import { useMemo } from 'react';
import { useParams } from 'react-router-dom';

import { useLanes, useTree } from '../api/queries.ts';
import { LaneColumn } from '../components/LaneColumn.tsx';
import { QueryState } from '../components/QueryState.tsx';
import { TabHelp } from '../components/TabHelp.tsx';
import { openItems } from '../lib/itemRules.ts';

export function LanesPage() {
  const { project = '' } = useParams();
  const query = useLanes(project);
  const tree = useTree(project);
  const open = useMemo(() => openItems(tree.data?.nodes ?? []), [tree.data]);
  return (
    <div className="view">
      <h1 className="view-title">Lanes</h1>
      <TabHelp tab="lanes" />
      <QueryState query={query} what="lanes">
        {(view) =>
          view.lanes.length === 0 ? (
            <p className="muted">
              No lanes yet. Create one in a terminal:{' '}
              <code>xoot lane set lane1 --queue goal-1 --project {project}</code>
            </p>
          ) : (
            <div className="lanes">
              {view.lanes.map((lane) => (
                <LaneColumn key={lane.label} prefix={project} lane={lane} open={open} />
              ))}
            </div>
          )
        }
      </QueryState>
    </div>
  );
}
