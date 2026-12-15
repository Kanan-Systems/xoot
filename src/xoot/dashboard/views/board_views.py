"""
The Board tab: the project's seats, goal relations and messages, and the one
board write the dashboard makes, freeing a seat.

The dashboard is not a seat, so it only reads: showing a message never marks
it read, since read state is how conversations know what is new to them.
"""

import sqlite3

from xoot.dashboard.requests.seat_free_request import SeatFreeRequest
from xoot.dashboard.schemas.board_view import (
    BoardMessageView,
    BoardReadView,
    BoardRelationView,
    BoardSeatView,
    BoardView,
)
from xoot.dashboard.views.lookup import project_of
from xoot.dashboard.views.write_views import Work
from xoot.models.board.board_message import BoardMessage
from xoot.models.board.board_seat import BoardSeat
from xoot.models.board.goal_relation import GoalRelation
from xoot.models.fields import format_timestamp
from xoot.repositories.board import message_db, relation_db, seat_db
from xoot.server.board_render import BoardBook, message_entry
from xoot.services.board_seats import free, holder_of
from xoot.store.store import Store

MESSAGES_MAX = 200


def board_view(conn: sqlite3.Connection, prefix: str) -> BoardView:
    """
    Show a project's board.

    Args:
        - conn (sqlite3.Connection): a connection inside a read transaction.
        - prefix (str): the project prefix from the path.

    Returns:
        - view (BoardView): every seat, every relation, and the newest
          MESSAGES_MAX messages with who has and has not read them.

    Raises:
        - ApiError: 404, no such project.
    """
    project = project_of(conn, prefix)
    book = BoardBook(conn)
    seats = seat_db.of_project(conn, project.id)
    messages = message_db.recent(conn, project.id, MESSAGES_MAX)
    total, _, _ = message_db.totals(conn, project.id)
    readers: dict[int, list[tuple[int, str]]] = {}
    for message_id, seat_id, read_at in message_db.reads_of(
        conn, project.id, [m.id for m in messages]
    ):
        readers.setdefault(message_id, []).append((seat_id, read_at))
    return BoardView(
        project=project.key_prefix,
        seats=[_seat(conn, book, seat) for seat in seats],
        relations=[
            _relation(book, relation)
            for relation in relation_db.of_project(conn, project.id)
        ],
        messages=[
            _message(book, seats, message, readers.get(message.id, []))
            for message in messages
        ],
        older=total - len(messages),
    )


def free_seat_work(
    prefix: str, seat_id: str, request: SeatFreeRequest
) -> Work[BoardView]:
    """
    Free a seat a conversation left behind (board_seats.free).

    Args:
        - prefix (str): the project prefix from the path.
        - seat_id (str): the seat id from the path; the route admits digits
          only.
        - request (SeatFreeRequest): the holder the page showed.

    Returns:
        - work (Work[BoardView]): frees the seat, then shows the board.
    """

    def work(store: Store) -> BoardView:
        with store.read() as conn:
            project_id = project_of(conn, prefix).id
        free(store, project_id, int(seat_id), request.holder)
        with store.read() as conn:
            return board_view(conn, prefix)

    return work


def _seat(conn: sqlite3.Connection, book: BoardBook, seat: BoardSeat) -> BoardSeatView:
    key, title = book.goal(seat.goal_item_id)
    unread = 0
    if seat.left_at is None:
        unread = sum(count for _, count in message_db.unread_by_sender(conn, seat))
    return BoardSeatView(
        id=seat.id,
        label=seat.label,
        goal=key,
        goal_title=title,
        client=str(seat.client),
        joined_at=format_timestamp(seat.created_at),
        left_at=None if seat.left_at is None else format_timestamp(seat.left_at),
        holder=holder_of(seat.session),
        unread=unread,
    )


def _relation(book: BoardBook, relation: GoalRelation) -> BoardRelationView:
    from_key, from_title = book.goal(relation.from_item_id)
    to_key, to_title = book.goal(relation.to_item_id)
    return BoardRelationView(
        from_goal=from_key,
        from_title=from_title,
        to_goal=to_key,
        to_title=to_title,
        kind=relation.kind,
        reason=relation.reason,
        by=book.label(relation.seat_id),
        created_at=format_timestamp(relation.created_at),
    )


def _message(
    book: BoardBook,
    seats: list[BoardSeat],
    message: BoardMessage,
    reads: list[tuple[int, str]],
) -> BoardMessageView:
    read_ids = {seat_id for seat_id, _ in reads}
    entry = message_entry(book, message, with_body=True)
    return BoardMessageView(
        **entry.model_dump(exclude={"body"}),
        body=message.body,
        read_by=[
            BoardReadView(label=book.label(seat_id), read_at=read_at)
            for seat_id, read_at in reads
        ],
        unread_by=[
            seat.label
            for seat in _audience(seats, message)
            if seat.left_at is None and seat.id not in read_ids
        ],
    )


def _audience(seats: list[BoardSeat], message: BoardMessage) -> list[BoardSeat]:
    # The same rule as message_db._VISIBLE: the addressee, or for a message
    # to all, every other seat that was already seated when it was sent.
    if message.to_seat_id is not None:
        return [seat for seat in seats if seat.id == message.to_seat_id]
    return [
        seat
        for seat in seats
        if seat.id != message.from_seat_id and seat.created_at <= message.created_at
    ]
