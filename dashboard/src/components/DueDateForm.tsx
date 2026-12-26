// Sets, moves or removes one item's dates. The form sends both dates as they
// should be: an empty start means none. DueDateControl is the item drawer's
// version, which also says how the date stands.
import { useState, type SubmitEvent } from 'react';

import { useSetTimeGoal } from '../api/mutations.ts';
import { useTimetable } from '../api/queries.ts';
import type { ItemSummary, TimeEntry } from '../api/types.gen.ts';
import { datesProblem, standing } from '../lib/timeline.ts';
import { Disclosure } from './Disclosure.tsx';
import { WriteError } from './WriteError.tsx';

interface DueDateFormProps {
  prefix: string;
  itemKey: string;
  // The item's dates now, or undefined when it has none.
  entry?: TimeEntry | undefined;
  onDone: (message: string) => void;
  onCancel: () => void;
}

export function DueDateForm({
  prefix,
  itemKey,
  entry,
  onDone,
  onCancel,
}: DueDateFormProps) {
  const [due, setDue] = useState(entry?.due ?? '');
  const [start, setStart] = useState(entry?.start ?? '');
  const [problem, setProblem] = useState<string | null>(null);
  const save = useSetTimeGoal(prefix);
  const submit = (event: SubmitEvent) => {
    event.preventDefault();
    const found = datesProblem(start, due);
    setProblem(found);
    if (found === null) {
      save.mutate(
        { key: itemKey, body: { due, start: start === '' ? null : start } },
        {
          onSuccess: () => {
            onDone(`${itemKey} is due ${due}.`);
          },
        },
      );
    }
  };
  return (
    <form
      className="write-form date-form"
      aria-label={`Dates of ${itemKey}`}
      // The browser's own bubbles would replace the inline message.
      noValidate
      onSubmit={submit}
    >
      <div className="date-fields">
        <DateField label="Start (optional)" value={start} onChange={setStart} />
        <DateField label="Due" value={due} onChange={setDue} />
      </div>
      {problem !== null && (
        <p role="alert" className="write-error">
          {problem}
        </p>
      )}
      <WriteError error={save.error} />
      <div className="form-actions">
        <button type="submit" disabled={save.isPending}>
          Save dates
        </button>
        {entry !== undefined && (
          <button
            type="button"
            disabled={save.isPending}
            onClick={() => {
              save.mutate(
                { key: itemKey, body: { due: null } },
                {
                  onSuccess: () => {
                    onDone(`${itemKey} is off the timeline.`);
                  },
                },
              );
            }}
          >
            Remove dates
          </button>
        )}
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function DateField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input
        type="date"
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
    </label>
  );
}

interface DueDateControlProps {
  prefix: string;
  item: Pick<ItemSummary, 'key' | 'category'>;
  onDone: (message: string) => void;
}

export function DueDateControl({ prefix, item, onDone }: DueDateControlProps) {
  const timetable = useTimetable(prefix);
  if (timetable.data === undefined) {
    return null;
  }
  const entry = timetable.data.entries.find((row) => row.key === item.key);
  const closed = item.category === 'done' || item.category === 'dropped';
  if (entry === undefined && closed) {
    return null;
  }
  return (
    <>
      {entry !== undefined && (
        <p className="due-line">
          Due {entry.due} <span className="muted">({standing(entry)})</span>
        </p>
      )}
      <Disclosure label={entry === undefined ? 'Set due date' : 'Change due date'}>
        {(close) => (
          <DueDateForm
            prefix={prefix}
            itemKey={item.key}
            entry={entry}
            onDone={(message) => {
              close();
              onDone(message);
            }}
            onCancel={close}
          />
        )}
      </Disclosure>
    </>
  );
}
