// One row: the item's title on the left, which stays in view, and its line
// on the calendar. Clicking the calendar of an item without a date gives it
// the day under the pointer.
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useSetTimeGoal } from '../api/mutations.ts';
import { useDrawer } from '../hooks/useDrawer.ts';
import { KIND } from '../lib/display.ts';
import { datesText, sameDates, type Calendar, type Dates } from '../lib/timeline.ts';
import type { TimelineRow as Row } from '../lib/timelineRows.ts';
import { TimelineBar, type Tip } from './TimelineBar.tsx';

// What the last change did, and the dates that take it back.
export interface Changed {
  text: string;
  key: string;
  before: Dates | null;
}

interface TimelineRowProps {
  prefix: string;
  row: Row;
  calendar: Calendar;
  today: string;
  onToggle: (goal: string, open: boolean) => void;
  onTip: (tip: Tip | null) => void;
  onChanged: (changed: Changed) => void;
  onError: (error: unknown) => void;
}

export function TimelineRow(props: TimelineRowProps) {
  const { prefix, row, calendar, today, onToggle, onTip, onChanged, onError } = props;
  const { item, entry, open } = row;
  const drawer = useDrawer();
  const save = useSetTimeGoal(prefix);
  const [saving, setSaving] = useState<Dates | null>(null);
  const store = (dates: Dates) => {
    if (save.isPending || (entry !== null && sameDates(entry, dates))) {
      return;
    }
    onTip(null);
    setSaving(dates);
    save.mutate(
      { key: item.key, body: dates },
      {
        onSuccess: () => {
          const before = entry === null ? null : { start: entry.start, due: entry.due };
          onChanged({
            text: `${item.key}: ${datesText(dates)}.`,
            key: item.key,
            before,
          });
        },
        onError,
        onSettled: () => {
          setSaving(null);
        },
      },
    );
  };
  return (
    <li
      className={`tl-row tl-${item.kind} time-${entry?.status ?? 'none'}${row.depth === 0 ? ' tl-top' : ''}`}
    >
      <div className="tl-name" style={{ paddingLeft: `${String(row.depth * 1.1)}rem` }}>
        {open === null ? (
          <span className="tl-toggle" />
        ) : (
          <button
            type="button"
            className="tl-toggle"
            aria-expanded={open}
            aria-label={`Batches of ${item.title}`}
            onClick={() => {
              onToggle(item.key, !open);
            }}
          >
            {open ? '▾' : '▸'}
          </button>
        )}
        <span className="tl-kind" aria-hidden="true">
          {KIND[item.kind].icon}
        </span>
        <Link to={drawer.hrefFor(item.key)} title={`${item.title} (${item.key})`}>
          {item.title}
        </Link>
      </div>
      {entry === null ? (
        // A pointer shortcut; "Set due date" in the item's panel is the way
        // to do the same from the keyboard.
        // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions
        <div
          className="tl-track tl-empty"
          style={{ width: calendar.width }}
          title={`Click a day to set when ${item.key} is due`}
          onClick={(event) => {
            const box = event.currentTarget.getBoundingClientRect();
            const day = calendar.dayAt(event.clientX - box.left);
            store({ start: null, due: day });
          }}
        >
          {saving !== null && (
            <span className="tl-new" style={{ left: calendar.x(saving.due) }} />
          )}
        </div>
      ) : (
        <div className="tl-track" style={{ width: calendar.width }}>
          <TimelineBar
            title={item.title}
            entry={entry}
            calendar={calendar}
            today={today}
            saving={saving}
            onDates={store}
            onOpen={() => {
              drawer.open(item.key);
            }}
            onTip={onTip}
          />
        </div>
      )}
    </li>
  );
}
