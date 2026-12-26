// The timeline: one calendar that scrolls sideways under two header rows,
// with the item titles kept in view on the left. It opens on today, and
// stays on the same day when the zoom changes.
import { useCallback, useLayoutEffect, useMemo, useRef, useState } from 'react';

import type { TimeEntry } from '../api/types.gen.ts';
import { calendar, type Cell, type Zoom } from '../lib/timeline.ts';
import type { TimelineRow as Row } from '../lib/timelineRows.ts';
import type { Tip } from './TimelineBar.tsx';
import { TimelineRow, type Changed } from './TimelineRow.tsx';

// Today sits this far from the titles when the view opens on it, so the
// recent past stays visible.
const BEFORE_TODAY = 160;

interface TimelineChartProps {
  prefix: string;
  today: string;
  entries: readonly TimeEntry[];
  rows: readonly Row[];
  zoom: Zoom;
  // Changes when the user asks to go back to today.
  jump: number;
  onToggle: (goal: string, open: boolean) => void;
  onChanged: (changed: Changed) => void;
  onError: (error: unknown) => void;
}

function HeaderCells({ cells, name }: { cells: readonly Cell[]; name: string }) {
  return (
    <div className={`tl-cells ${name}`}>
      {cells.map((cell) => (
        <span key={cell.key} style={{ left: cell.left, width: cell.width }}>
          <span className="tl-cell-label">{cell.label}</span>
        </span>
      ))}
    </div>
  );
}

export function TimelineChart(props: TimelineChartProps) {
  const { prefix, today, entries, rows, zoom, jump } = props;
  const { onToggle, onChanged, onError } = props;
  const [tip, setTip] = useState<Tip | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const days = useMemo(() => calendar(entries, today, zoom), [entries, today, zoom]);
  const todayAt = days.x(today) + days.pixels / 2;
  const target = useRef(todayAt);
  useLayoutEffect(() => {
    target.current = todayAt;
  }, [todayAt]);
  useLayoutEffect(() => {
    if (scroller.current !== null) {
      scroller.current.scrollLeft = target.current - BEFORE_TODAY;
    }
  }, [zoom, jump]);
  const hideTip = useCallback(() => {
    setTip(null);
  }, []);
  return (
    <>
      <div ref={scroller} className={`tl tl-zoom-${zoom}`} onScroll={hideTip}>
        <div className="tl-inner">
          <div className="tl-head" aria-hidden="true">
            <div className="tl-name" />
            <div className="tl-dates" style={{ width: days.width }}>
              <HeaderCells cells={days.major} name="tl-major" />
              <HeaderCells cells={days.minor} name="tl-minor" />
              <span className="tl-today-label" style={{ left: todayAt }}>
                Today
              </span>
            </div>
          </div>
          <div className="tl-body">
            <div className="tl-grid" style={{ width: days.width }} aria-hidden="true">
              {days.minor.map((cell) => (
                <span key={cell.key} style={{ left: cell.left }} />
              ))}
              <span className="tl-today" style={{ left: todayAt }} />
            </div>
            <ul className="tl-rows" aria-label="Timeline">
              {rows.map((row) => (
                <TimelineRow
                  key={row.item.key}
                  prefix={prefix}
                  row={row}
                  calendar={days}
                  today={today}
                  onToggle={onToggle}
                  onTip={setTip}
                  onChanged={onChanged}
                  onError={onError}
                />
              ))}
            </ul>
          </div>
        </div>
      </div>
      {tip !== null && (
        <div className="tl-tip" role="tooltip" style={{ left: tip.left, top: tip.top }}>
          <strong>{tip.title}</strong>
          {tip.lines.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>
      )}
    </>
  );
}
