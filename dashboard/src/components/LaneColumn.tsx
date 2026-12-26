// One lane: what it is on, what comes next, its queue with the edits the
// user can make, and its conversations' unread messages. The server works
// out "now" and "next" from the items' states; only the queue is stored.
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useUpdateLane } from '../api/mutations.ts';
import type { ItemSummary, LaneView } from '../api/types.gen.ts';
import { useDrawer } from '../hooks/useDrawer.ts';
import { categoryClass, categoryGlyph } from '../lib/display.ts';
import { moved, without } from '../lib/laneQueue.ts';
import { Disclosure } from './Disclosure.tsx';
import { ItemPicker } from './ItemPicker.tsx';
import { Titled } from './Titled.tsx';
import { WriteError } from './WriteError.tsx';

const NEXT_MAX = 3;

interface LaneColumnProps {
  prefix: string;
  lane: LaneView;
  // Every open item of the project, to queue from.
  open: readonly ItemSummary[];
}

function ItemLink({ item }: { item: ItemSummary }) {
  const { hrefFor } = useDrawer();
  return (
    <Link to={hrefFor(item.key)}>
      <Titled title={item.title} itemKey={item.key} />
    </Link>
  );
}

export function LaneColumn({ prefix, lane, open }: LaneColumnProps) {
  const update = useUpdateLane(prefix);
  const heading = `lane-${lane.label}`;
  // Buttons stay enabled while a change is on its way, so the keyboard
  // focus is not lost; a second change is ignored until the lane is back.
  const send = (change: { enabled?: boolean; queue?: string[] }, done?: () => void) => {
    if (!update.isPending) {
      update.mutate(
        { key: lane.label, body: { seen: lane.updated_at, ...change } },
        { onSuccess: () => done?.() },
      );
    }
  };
  return (
    <section
      className={lane.enabled ? 'lane' : 'lane lane-paused'}
      aria-labelledby={heading}
      aria-busy={update.isPending}
    >
      <header className="lane-head">
        <h2 id={heading} className="seat-label">
          {lane.label}
        </h2>
        <span className="chip">{lane.enabled ? '▶ On' : '‖ Paused'}</span>
        <button
          type="button"
          aria-label={`${lane.enabled ? 'Pause' : 'Resume'} ${lane.label}`}
          onClick={() => {
            send({ enabled: !lane.enabled });
          }}
        >
          {lane.enabled ? 'Pause' : 'Resume'}
        </button>
      </header>
      {lane.repos !== '' && <p className="lane-repos muted">{lane.repos}</p>}
      <WriteError error={update.error} />
      <LaneWork lane={lane} />
      <LaneQueue lane={lane} open={open} send={send} />
      <h3>Conversations</h3>
      {lane.seats.length === 0 ? (
        <p className="muted">None seated.</p>
      ) : (
        <ul className="list">
          {lane.seats.map((seat) => (
            <li key={seat.label}>
              <span className="seat-label">{seat.label}</span>:{' '}
              {seat.unread === 0 ? (
                <span className="muted">nothing unread</span>
              ) : (
                <span className="unread-by">{seat.unread} unread</span>
              )}
            </li>
          ))}
        </ul>
      )}
      {lane.note !== '' && (
        <>
          <h3>Note</h3>
          <p className="lane-note">{lane.note}</p>
        </>
      )}
    </section>
  );
}

function LaneWork({ lane }: { lane: LaneView }) {
  const [now, ...next] = lane.steps;
  const backlog = lane.open_backlog;
  return (
    <>
      <h3>Now</h3>
      {now === undefined ? (
        <p className="warning">Nothing left: the queue is used up.</p>
      ) : (
        <div className="lane-now">
          <ItemLink item={now} />
          <p className="time-facts muted">
            {[lane.progress, `${String(backlog)} open backlog`]
              .filter((text) => text !== null)
              .join(' · ')}
          </p>
        </div>
      )}
      {next.length > 0 && (
        <>
          <h3>Next</h3>
          <ol className="lane-next">
            {next.slice(0, NEXT_MAX).map((item) => (
              <li key={item.key}>
                <ItemLink item={item} />
              </li>
            ))}
          </ol>
          {next.length > NEXT_MAX && (
            <p className="muted">and {next.length - NEXT_MAX} more</p>
          )}
        </>
      )}
    </>
  );
}

interface LaneQueueProps {
  lane: LaneView;
  open: readonly ItemSummary[];
  send: (change: { queue: string[] }, done?: () => void) => void;
}

function LaneQueue({ lane, open, send }: LaneQueueProps) {
  const keys = lane.queue.map((item) => item.key);
  const move = (index: number, by: -1 | 1) => {
    const queue = moved(keys, index, by);
    if (queue !== null) {
      send({ queue });
    }
  };
  return (
    <>
      <h3>Queue</h3>
      {lane.queue.length === 0 && <p className="muted">Empty.</p>}
      <ol className="lane-queue" aria-label={`Queue of ${lane.label}`}>
        {lane.queue.map((item, index) => {
          const state = categoryGlyph(item.category);
          return (
            <li key={item.key}>
              <span
                className={categoryClass(item.category)}
                role="img"
                aria-label={state.label}
                title={state.label}
              >
                {state.icon}
              </span>
              <span className="lane-queued">
                <ItemLink item={item} />
              </span>
              <span className="lane-moves">
                <button
                  type="button"
                  aria-label={`Move ${item.key} up`}
                  aria-disabled={index === 0}
                  onClick={() => {
                    move(index, -1);
                  }}
                >
                  ↑
                </button>
                <button
                  type="button"
                  aria-label={`Move ${item.key} down`}
                  aria-disabled={index === keys.length - 1}
                  onClick={() => {
                    move(index, 1);
                  }}
                >
                  ↓
                </button>
                <button
                  type="button"
                  aria-label={`Take ${item.key} off the queue`}
                  onClick={() => {
                    send({ queue: without(keys, item.key) });
                  }}
                >
                  ✕
                </button>
              </span>
            </li>
          );
        })}
      </ol>
      <Disclosure label="Add to queue">
        {(close) => (
          <AddToQueue
            items={open.filter((item) => !keys.includes(item.key))}
            onAdd={(key) => {
              send({ queue: [...keys, key] }, close);
            }}
          />
        )}
      </Disclosure>
    </>
  );
}

function AddToQueue({
  items,
  onAdd,
}: {
  items: readonly ItemSummary[];
  onAdd: (key: string) => void;
}) {
  const [key, setKey] = useState('');
  return (
    <div className="write-form">
      <ItemPicker label="Item" value={key} items={items} onChange={setKey} />
      <div className="form-actions">
        <button
          type="button"
          disabled={key === ''}
          onClick={() => {
            onAdd(key);
          }}
        >
          Add at the end
        </button>
      </div>
    </div>
  );
}
