// The root of the project-root tree: every goal and every project-level
// backlog item hangs from it. It only draws, apart from one button that
// folds the project-level backlog away; folded, it says how many open items
// it hides. The drawer is for items.
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';
import type { MouseEvent } from 'react';

import { PROJECT_BACKLOG } from '../lib/projectBacklog.ts';
import type { ProjectNodeData } from '../lib/tree.ts';
import { HiddenBadges } from './HiddenBadges.tsx';
import { useNodeActions } from './nodeActions.ts';

export type ProjectFlowNode = Node<ProjectNodeData, 'project'>;

export function ProjectNode({ data }: NodeProps<ProjectFlowNode>) {
  const actions = useNodeActions();
  const { backlog } = data;
  const open = String(backlog.open);
  const toggle = (event: MouseEvent) => {
    event.stopPropagation();
    actions.toggle(PROJECT_BACKLOG);
  };
  return (
    <div className="node node-project">
      <div className="node-card">
        <span className="node-title">
          <span className="node-kind" aria-hidden="true">
            ⌂
          </span>{' '}
          <span className="node-kind-label">Project</span> · {data.name}
        </span>
        <span className="node-meta">
          <span className="key">{data.prefix}</span>
          {backlog.total > 0 && (
            <button
              type="button"
              className="node-toggle"
              title={`${open} open project backlog`}
              aria-expanded={!backlog.folded}
              aria-label={`${backlog.folded ? 'Show' : 'Hide'} the project backlog (${open} open)`}
              onClick={toggle}
            >
              {backlog.folded ? `▸ ${open} backlog` : '▾ backlog'}
            </button>
          )}
        </span>
      </div>
      <HiddenBadges hidden={data.hidden} />
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </div>
  );
}
