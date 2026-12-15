// /:project/board: the shared board, where parallel conversations on the
// project coordinate. Seats, goal relations and message threads; the only
// write is freeing a seat a closed conversation left behind.
import { useParams } from 'react-router-dom';

import { useBoard } from '../api/queries.ts';
import {
  MessagesSection,
  RelationsSection,
  SeatsSection,
} from '../components/BoardSections.tsx';
import { QueryState } from '../components/QueryState.tsx';
import { TabHelp } from '../components/TabHelp.tsx';

export function BoardPage() {
  const { project = '' } = useParams();
  const query = useBoard(project);
  return (
    <div className="view">
      <h1 className="view-title">Board</h1>
      <TabHelp tab="board" />
      <QueryState query={query} what="board">
        {(view) =>
          view.seats.length === 0 && view.messages.length === 0 ? (
            <p className="muted">
              Nobody has used the board yet. A conversation takes a seat with
              board_join, naming its goal and a label such as backend; in Claude Code
              the xoot hook gives it its board token.
            </p>
          ) : (
            <>
              <SeatsSection prefix={project} seats={view.seats} />
              <RelationsSection relations={view.relations} />
              <MessagesSection messages={view.messages} older={view.older} />
            </>
          )
        }
      </QueryState>
    </div>
  );
}
