// The top bar's goal menu: tick the goals to see. It narrows the tree and
// the timeline, so it shows on those tabs only. Finished goals are listed on
// request, and always while ticked. Escape or a click elsewhere closes it.
import { useEffect, useId, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import { useTree } from '../api/queries.ts';
import { useGoalChoice } from '../hooks/useGoalChoice.ts';
import { chooseGoals } from '../lib/goalChoice.ts';
import { PARAM, withParam } from '../lib/search.ts';
import { closedCategory } from '../lib/tree.ts';
import { KeyTag } from './Titled.tsx';

export function GoalMenu({ prefix }: { prefix: string }) {
  const chosen = useGoalChoice(prefix);
  const [open, setOpen] = useState(false);
  const panel = useId();
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) {
      return undefined;
    }
    const onPointer = (event: PointerEvent) => {
      if (
        event.target instanceof Node &&
        root.current?.contains(event.target) !== true
      ) {
        setOpen(false);
      }
    };
    // Captured, so Escape closes the menu and not also the drawer.
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setOpen(false);
        button.current?.focus();
      }
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey, true);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey, true);
    };
  }, [open]);
  return (
    <div ref={root} className="goal-menu">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={panel}
        className={chosen.size > 0 ? 'goal-menu-on' : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      >
        Goals: {chosen.size === 0 ? 'all' : `${String(chosen.size)} selected`}{' '}
        <span aria-hidden="true">▾</span>
      </button>
      {open && <GoalList id={panel} prefix={prefix} chosen={chosen} />}
    </div>
  );
}

interface GoalListProps {
  id: string;
  prefix: string;
  chosen: ReadonlySet<string>;
}

function GoalList({ id, prefix, chosen }: GoalListProps) {
  const tree = useTree(prefix);
  const [search, setSearch] = useSearchParams();
  const [words, setWords] = useState('');
  const [finished, setFinished] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    field.current?.focus();
  }, []);
  const goals = (tree.data?.nodes ?? [])
    .map((entry) => entry.item)
    .filter((item) => item.kind === 'goal');
  const wanted = words.trim().toLowerCase();
  const listed = goals.filter(
    (goal) =>
      (finished || chosen.has(goal.key) || closedCategory(goal) === null) &&
      `${goal.title} ${goal.key}`.toLowerCase().includes(wanted),
  );
  const choose = (keys: readonly string[]) => {
    chooseGoals(prefix, keys);
    // A focus shows one item whatever is ticked, so a new choice ends it.
    if (search.has(PARAM.focus)) {
      setSearch(new URLSearchParams(withParam(search, PARAM.focus, null)));
    }
  };
  return (
    <section id={id} className="goal-panel" aria-label="Goals to show">
      <input
        ref={field}
        type="search"
        aria-label="Search goals"
        placeholder="Search goals…"
        value={words}
        onChange={(event) => {
          setWords(event.target.value);
        }}
      />
      <ul className="list goal-list">
        {listed.map((goal) => (
          <li key={goal.key}>
            <label>
              <input
                type="checkbox"
                checked={chosen.has(goal.key)}
                onChange={(event) => {
                  const keys = goals
                    .map((candidate) => candidate.key)
                    .filter((key) =>
                      key === goal.key ? event.target.checked : chosen.has(key),
                    );
                  choose(keys);
                }}
              />
              <span>
                {goal.title} <KeyTag value={goal.key} />
                {closedCategory(goal) !== null && (
                  <span className="muted"> {goal.state}</span>
                )}
              </span>
            </label>
          </li>
        ))}
      </ul>
      {listed.length === 0 && <p className="muted">No goal matches.</p>}
      <div className="goal-panel-foot">
        <label>
          <input
            type="checkbox"
            checked={finished}
            onChange={(event) => {
              setFinished(event.target.checked);
            }}
          />{' '}
          Show finished goals
        </label>
        <button
          type="button"
          disabled={chosen.size === 0}
          onClick={() => {
            choose([]);
          }}
        >
          All goals
        </button>
      </div>
    </section>
  );
}
