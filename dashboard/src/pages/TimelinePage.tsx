// /:project/timeline: goals and batches on one calendar. Lines are dragged
// to change dates, and the last change can be taken back.
import { useMemo, useState } from 'react';
import { useParams } from 'react-router-dom';

import { useSetTimeGoal } from '../api/mutations.ts';
import { useTimetable, useTree } from '../api/queries.ts';
import type { TimetableOutput, TreeView } from '../api/types.gen.ts';
import { QueryState } from '../components/QueryState.tsx';
import { TabHelp } from '../components/TabHelp.tsx';
import { TimelineChart } from '../components/TimelineChart.tsx';
import type { Changed } from '../components/TimelineRow.tsx';
import { WriteError } from '../components/WriteError.tsx';
import { useCollapsed } from '../hooks/useCollapsed.ts';
import { useGoalChoice } from '../hooks/useGoalChoice.ts';
import { isClosed, ZOOMS, type Zoom } from '../lib/timeline.ts';
import { openMark, timelineRows } from '../lib/timelineRows.ts';

export function TimelinePage() {
  const { project = '' } = useParams();
  const timetable = useTimetable(project);
  const tree = useTree(project);
  return (
    <div className="view timeline-view">
      <h1 className="view-title">Timeline</h1>
      <TabHelp tab="timeline" />
      <QueryState query={timetable} what="timeline">
        {(view) => (
          <QueryState query={tree} what="goals">
            {(items) => (
              <Timeline key={project} prefix={project} view={view} tree={items} />
            )}
          </QueryState>
        )}
      </QueryState>
    </div>
  );
}

interface TimelineProps {
  prefix: string;
  view: TimetableOutput;
  tree: TreeView;
}

function Timeline({ prefix, view, tree }: TimelineProps) {
  const [zoom, setZoom] = useState<Zoom>('months');
  const [jump, setJump] = useState(0);
  const [finished, setFinished] = useState(false);
  const [changed, setChanged] = useState<Changed | null>(null);
  const [error, setError] = useState<unknown>(null);
  const goals = useGoalChoice(prefix);
  const marks = useCollapsed(prefix, 'timeline');
  const undo = useSetTimeGoal(prefix);
  const closed = view.entries.filter(isClosed).length;
  const rows = useMemo(
    () =>
      timelineRows(tree.nodes, view.entries, { goals, finished, marks: marks.keys }),
    [tree.nodes, view.entries, goals, finished, marks.keys],
  );
  const takeBack = ({ key, before }: Changed) => {
    const body = before === null ? { due: null } : { ...before, undo: true };
    undo.mutate(
      { key, body },
      {
        onSuccess: () => {
          setChanged(null);
        },
        onError: setError,
      },
    );
  };
  return (
    <>
      <div className="tl-toolbar">
        <fieldset className="tl-zoom">
          <legend className="visually-hidden">Zoom</legend>
          {ZOOMS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              aria-pressed={zoom === value}
              onClick={() => {
                setZoom(value);
              }}
            >
              {label}
            </button>
          ))}
        </fieldset>
        <button
          type="button"
          onClick={() => {
            setJump(jump + 1);
          }}
        >
          Today
        </button>
        {closed > 0 && (
          <label>
            <input
              type="checkbox"
              checked={finished}
              onChange={(event) => {
                setFinished(event.target.checked);
              }}
            />{' '}
            Show finished ({closed})
          </label>
        )}
        <span role="status" className="notice">
          {changed?.text}
        </span>
        {changed !== null && (
          <button
            type="button"
            disabled={undo.isPending}
            onClick={() => {
              takeBack(changed);
            }}
          >
            Undo
          </button>
        )}
      </div>
      <WriteError error={error} />
      {rows.length === 0 ? (
        <p className="muted">No open goals.</p>
      ) : (
        <TimelineChart
          prefix={prefix}
          today={view.today}
          entries={view.entries}
          rows={rows}
          zoom={zoom}
          jump={jump}
          onToggle={(goal, open) => {
            marks.replace([openMark(goal, !open)], [openMark(goal, open)]);
          }}
          onChanged={(done) => {
            setError(null);
            setChanged(done);
          }}
          onError={(refused) => {
            setChanged(null);
            setError(refused);
          }}
        />
      )}
    </>
  );
}
