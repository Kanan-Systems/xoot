// The button that folds one backlog group into the node it sits on (the
// project, a goal or a batch); folded, it says how many open items it hides.
// It stops the click so the node behind it does not open the drawer.
import type { MouseEvent } from 'react';

import type { BacklogFold } from '../lib/tree.ts';

interface BacklogToggleProps {
  fold: BacklogFold;
  // Who holds the backlog, in the label: 'project' or an item key.
  owner: string;
  onToggle: () => void;
}

export function BacklogToggle({ fold, owner, onToggle }: BacklogToggleProps) {
  const open = String(fold.open);
  const click = (event: MouseEvent) => {
    event.stopPropagation();
    onToggle();
  };
  return (
    <button
      type="button"
      className="node-toggle"
      title={`${open} open ${owner} backlog`}
      aria-expanded={!fold.folded}
      aria-label={`${fold.folded ? 'Show' : 'Hide'} the ${owner} backlog (${open} open)`}
      onClick={click}
    >
      {fold.folded ? `▸ ${open} backlog` : '▾ backlog'}
    </button>
  );
}
