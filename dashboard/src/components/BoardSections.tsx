// The Board tab's three parts: who sits on which goal (with Free seat for a
// seat a closed conversation left behind), how the goals relate, and the
// message threads with who has read what. Titles, reasons and bodies come
// from other conversations and render as text only. Viewing marks nothing
// read: the dashboard is not a seat.
import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useFreeSeat } from '../api/mutations.ts';
import type {
  BoardMessageView,
  BoardRelationView,
  BoardSeatView,
} from '../api/types.gen.ts';
import { useDrawer } from '../hooks/useDrawer.ts';
import { RELATION_KIND, seatGroups, threads, type ThreadNode } from '../lib/board.ts';
import { when } from '../lib/display.ts';
import { Disclosure } from './Disclosure.tsx';
import { TitleRef } from './Titled.tsx';
import { WriteError } from './WriteError.tsx';

function GoalLink({ goal, title }: { goal: string; title: string }) {
  const { hrefFor } = useDrawer();
  return (
    <Link to={hrefFor(goal)}>
      <TitleRef title={title} itemKey={goal} />
    </Link>
  );
}

export function SeatsSection({
  prefix,
  seats,
}: {
  prefix: string;
  seats: readonly BoardSeatView[];
}) {
  const [notice, setNotice] = useState<string | null>(null);
  const groups = seatGroups(seats);
  return (
    <section aria-labelledby="board-seats" className="board-section">
      <h2 id="board-seats">Seats</h2>
      <p role="status" className="notice">
        {notice}
      </p>
      {groups.active.length === 0 ? (
        <p className="muted">No conversation holds a seat.</p>
      ) : (
        <table className="board-seats">
          <thead>
            <tr>
              <th scope="col">Label</th>
              <th scope="col">Goal</th>
              <th scope="col">Client</th>
              <th scope="col">Joined</th>
              <th scope="col">Unread</th>
              <th scope="col">
                <span className="visually-hidden">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {groups.active.map((seat) => (
              <SeatRow key={seat.id} prefix={prefix} seat={seat} onDone={setNotice} />
            ))}
          </tbody>
        </table>
      )}
      {groups.left.length > 0 && (
        <Disclosure label={`Left seats (${String(groups.left.length)})`}>
          {() => (
            <ul className="list">
              {groups.left.map((seat) => (
                <li key={seat.id}>
                  <span className="seat-label">{seat.label}</span> on{' '}
                  <GoalLink goal={seat.goal} title={seat.goal_title} />, left{' '}
                  {when(seat.left_at ?? '')}
                </li>
              ))}
            </ul>
          )}
        </Disclosure>
      )}
    </section>
  );
}

function SeatRow({
  prefix,
  seat,
  onDone,
}: {
  prefix: string;
  seat: BoardSeatView;
  onDone: (message: string) => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const free = useFreeSeat(prefix);
  return (
    <>
      <tr>
        <td className="seat-label">{seat.label}</td>
        <td>
          <GoalLink goal={seat.goal} title={seat.goal_title} />
        </td>
        <td>{seat.client}</td>
        <td>{when(seat.joined_at)}</td>
        <td>{seat.unread}</td>
        <td>
          <button
            type="button"
            aria-expanded={confirming}
            aria-label={`Free seat ${seat.label}`}
            onClick={() => {
              setConfirming(!confirming);
              free.reset();
            }}
          >
            Free seat
          </button>
        </td>
      </tr>
      {confirming && (
        <tr className="seat-confirm">
          <td colSpan={6}>
            <p>
              Free seat <span className="seat-label">{seat.label}</span>? The
              conversation holding it loses the seat, as if it had called board_leave.
              Its messages are kept, and a conversation can join under the label again.
            </p>
            <div className="form-actions">
              <button
                type="button"
                disabled={free.isPending}
                onClick={() => {
                  free.mutate(
                    { seatId: seat.id, body: { holder: seat.holder } },
                    {
                      onSuccess: () => {
                        setConfirming(false);
                        onDone(`Freed seat ${seat.label}.`);
                      },
                    },
                  );
                }}
              >
                Free
              </button>
              <button
                type="button"
                onClick={() => {
                  setConfirming(false);
                  free.reset();
                }}
              >
                Cancel
              </button>
            </div>
            <WriteError error={free.error} />
          </td>
        </tr>
      )}
    </>
  );
}

export function RelationsSection({
  relations,
}: {
  relations: readonly BoardRelationView[];
}) {
  return (
    <section aria-labelledby="board-relations" className="board-section">
      <h2 id="board-relations">Goal relations</h2>
      {relations.length === 0 ? (
        <p className="muted">No goal relations recorded.</p>
      ) : (
        <ul className="list board-relations">
          {relations.map((relation) => (
            <li key={`${relation.from_goal} ${relation.kind} ${relation.to_goal}`}>
              <GoalLink goal={relation.from_goal} title={relation.from_title} />{' '}
              <span className="relation-kind">{RELATION_KIND[relation.kind]}</span>{' '}
              <GoalLink goal={relation.to_goal} title={relation.to_title} />
              <p className="relation-reason">{relation.reason}</p>
              <p className="muted">
                by <span className="seat-label">{relation.by}</span>,{' '}
                {when(relation.created_at)}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function MessagesSection({
  messages,
  older,
}: {
  messages: readonly BoardMessageView[];
  older: number;
}) {
  const roots = threads(messages);
  return (
    <section aria-labelledby="board-messages" className="board-section">
      <h2 id="board-messages">Messages</h2>
      {roots.length === 0 ? (
        <p className="muted">No messages yet.</p>
      ) : (
        <ul className="board-threads">
          {roots.map((node) => (
            <MessageNode key={node.message.id} node={node} />
          ))}
        </ul>
      )}
      {older > 0 && (
        <p className="muted">
          {String(older)} older {older === 1 ? 'message is' : 'messages are'} not shown.
        </p>
      )}
    </section>
  );
}

function MessageNode({ node }: { node: ThreadNode }) {
  const { message } = node;
  return (
    <li className="board-message" id={`message-${String(message.id)}`}>
      <p className="message-head">
        <span className="seat-label">{message.sender}</span>{' '}
        <span aria-label="to">→</span> <span className="seat-label">{message.to}</span>{' '}
        <span className="message-title">{message.title}</span>{' '}
        <span className="key">#{String(message.id)}</span>
      </p>
      <p className="muted">
        {when(message.sent_at)}
        {node.answersHidden !== null &&
          `, replying to #${String(node.answersHidden)} (not shown)`}
      </p>
      <ReadState message={message} />
      <Disclosure label="Message">
        {() => <pre className="body">{message.body}</pre>}
      </Disclosure>
      {node.replies.length > 0 && (
        <ul className="board-replies" aria-label={`Replies to #${String(message.id)}`}>
          {node.replies.map((reply) => (
            <MessageNode key={reply.message.id} node={reply} />
          ))}
        </ul>
      )}
    </li>
  );
}

function ReadState({ message }: { message: BoardMessageView }) {
  return (
    <p className="read-state">
      {message.read_by.length > 0 && (
        <span className="read-by">
          Read by{' '}
          {message.read_by
            .map((read) => `${read.label} (${when(read.read_at)})`)
            .join(', ')}
        </span>
      )}
      {message.read_by.length > 0 && message.unread_by.length > 0 && '; '}
      {message.unread_by.length > 0 && (
        <span className="unread-by">Unread by {message.unread_by.join(', ')}</span>
      )}
    </p>
  );
}
