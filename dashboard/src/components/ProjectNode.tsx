// The root of the project-root tree: every goal and every project-level
// backlog item hangs from it. It only draws, apart from the button that
// folds the project-level backlog away (BacklogToggle). The drawer is for
// items.
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';

import { backlogToggle, PROJECT_ID } from '../lib/backlogFold.ts';
import type { ProjectNodeData } from '../lib/tree.ts';
import { BacklogToggle } from './BacklogToggle.tsx';
import { HiddenBadges } from './HiddenBadges.tsx';
import { useNodeActions } from './nodeActions.ts';

export type ProjectFlowNode = Node<ProjectNodeData, 'project'>;

export function ProjectNode({ data }: NodeProps<ProjectFlowNode>) {
  const actions = useNodeActions();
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
          {data.backlog.total > 0 && (
            <BacklogToggle
              fold={data.backlog}
              owner="project"
              onToggle={() => {
                actions.toggle(backlogToggle(PROJECT_ID));
              }}
            />
          )}
        </span>
      </div>
      <HiddenBadges hidden={data.hidden} />
      <Handle type="source" position={Position.Right} isConnectable={false} />
    </div>
  );
}
