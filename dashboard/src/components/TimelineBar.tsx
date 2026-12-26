// One item's line on the calendar: from start to due date, with a diamond at
// the due date; a due date alone is the diamond. It is dragged to move both
// dates, by an end to change one, and clicked to open the item. A late item
// trails a dashed line up to today. The item's panel is the way to change
// dates without a pointer.
import type { ReactNode } from 'react';

import type { TimeEntry } from '../api/types.gen.ts';
import { useBarDrag } from '../hooks/useBarDrag.ts';
import {
  dragged,
  entryLines,
  standing,
  type Calendar,
  type Dates,
} from '../lib/timeline.ts';

// What the tooltip shows, and where: above the line it belongs to.
export interface Tip {
  title: string;
  lines: string[];
  left: number;
  top: number;
}

interface TimelineBarProps {
  title: string;
  entry: TimeEntry;
  calendar: Calendar;
  today: string;
  // The dates being saved, shown until the timetable is back.
  saving: Dates | null;
  onDates: (dates: Dates) => void;
  onOpen: () => void;
  onTip: (tip: Tip | null) => void;
}

export function TimelineBar(props: TimelineBarProps) {
  const { title, entry, calendar, today, saving, onDates, onOpen, onTip } = props;
  const { drag, grab, handlers } = useBarDrag({
    pixels: calendar.pixels,
    onClick: onOpen,
    onDrop: (grip, days) => {
      onDates(dragged(entry, grip, days));
    },
  });
  const dates =
    drag === null ? (saving ?? entry) : dragged(entry, drag.grip, drag.days);
  const right = calendar.x(dates.due) + calendar.pixels;
  const left = dates.start === null ? right : calendar.x(dates.start);
  const lines = entryLines(entry);
  const late = entry.status === 'late' && saving === null && drag === null;
  const tip = (element: Element) => {
    const box = element.getBoundingClientRect();
    onTip({ title, lines, left: Math.max(box.left, 8), top: box.top });
  };
  let label: ReactNode = null;
  if (drag !== null) {
    label = dates.start === null ? dates.due : `${dates.start} to ${dates.due}`;
  } else if (late) {
    label = standing(entry);
  }
  const labelAt = late ? calendar.x(today) + calendar.pixels : right;
  return (
    <>
      {late && (
        <span
          className="tl-late"
          style={{ left: right, width: Math.max(0, calendar.x(today) - right) }}
        />
      )}
      <button
        type="button"
        className={drag === null ? 'tl-bar' : 'tl-bar tl-dragging'}
        style={{ left, width: right - left }}
        aria-label={`${title}: ${lines.join(', ')}`}
        onPointerDown={grab('move')}
        {...handlers}
        // Enter and Space; a pointer click is handled by the drag.
        onClick={(event) => {
          if (event.detail === 0) {
            onOpen();
          }
        }}
        onMouseEnter={(event) => {
          tip(event.currentTarget);
        }}
        onMouseLeave={() => {
          onTip(null);
        }}
        onFocus={(event) => {
          tip(event.currentTarget);
        }}
        onBlur={() => {
          onTip(null);
        }}
      >
        {dates.start !== null && <span className="tl-line" />}
        {dates.start !== null && (
          <span className="tl-grip tl-grip-start" onPointerDown={grab('start')} />
        )}
        <span className="tl-due" />
        <span className="tl-grip tl-grip-due" onPointerDown={grab('due')} />
      </button>
      {label !== null && (
        <span className="tl-label" style={{ left: labelAt }} aria-hidden="true">
          {label}
        </span>
      )}
    </>
  );
}
